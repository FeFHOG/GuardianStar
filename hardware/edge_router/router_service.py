"""GuardianStar V3 intent router as a small HTTP service.

Loads the q25 bundle (network.py SpanRouter + weights) once, serializes
inference behind a lock (the backbone cache mutates layers), and answers
POST /classify with the same JSON contract IntentRouter.interpret expects:
{"status", "intent", "slots", "score", "question"}.

Config via environment:
  GUARDIAN_ROUTER_BUNDLE  bundle dir (default: weights/q25 next to this file)
  GUARDIAN_ROUTER_HOST    bind host (default: 0.0.0.0)
  GUARDIAN_ROUTER_PORT    bind port (default: 18090)
  GUARDIAN_ROUTER_TOKEN   shared token; falls back to router_token.txt
                          next to this file. Header: X-Router-Token.
"""

import hmac
import json
import os
from pathlib import Path
from threading import Lock
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = Path(__file__).resolve().parent
import network as router_net

LABELS = router_net.LABELS
MAX_TEXT = 128
DEFAULT_QUESTION = "您能再说清楚一点吗？"

BUNDLE = None
INFER_LOCK = Lock()
TOKEN = ""


def load_token():
    token = os.environ.get("GUARDIAN_ROUTER_TOKEN", "").strip()
    if not token:
        token_file = HERE / "router_token.txt"
        if token_file.is_file():
            token = token_file.read_text("utf8").strip()
    return token


def classify(text):
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT or "<|" in text:
        return {"status": "clarify", "intent": None, "slots": {}, "score": 0.0, "question": DEFAULT_QUESTION}
    with INFER_LOCK:
        result = router_net.infer(BUNDLE, [text.strip()])[0]
    decision = result["intent"]
    score = float(result["score"])
    score = min(1.0, max(0.0, score))
    if decision == "CLARIFY":
        return {"status": "clarify", "intent": None, "slots": {}, "score": score, "question": DEFAULT_QUESTION}
    if decision == "UNSUPPORTED":
        return {"status": "unsupported", "intent": None, "slots": {}, "score": score, "question": None}
    if decision not in LABELS[:6]:
        return {"status": "clarify", "intent": None, "slots": {}, "score": score, "question": DEFAULT_QUESTION}
    slots = {k: v for k, v in result.get("slots", {}).items() if isinstance(v, str)}
    return {"status": "matched", "intent": decision, "slots": slots, "score": score, "question": None}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, payload):
        data = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _authorized(self):
        if not TOKEN:
            return self.client_address[0] in ("127.0.0.1", "::1")
        given = self.headers.get("X-Router-Token", "")
        return hmac.compare_digest(given.encode(), TOKEN.encode())

    def do_GET(self):
        if self.path != "/health":
            self._send(404, {"error": "not_found"})
            return
        if not self._authorized():
            self._send(401, {"error": "unauthorized"})
            return
        bundle_info = router_net.json.loads((Path(BUNDLE_DIR) / "model.json").read_text("utf8"))
        self._send(200, {"status": "ok", "bundle": bundle_info.get("key"), "device": router_net.DEVICE})

    def do_POST(self):
        if self.path != "/classify":
            self._send(404, {"error": "not_found"})
            return
        if not self._authorized():
            self._send(401, {"error": "unauthorized"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 8192:
                raise ValueError("invalid length")
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict) or not isinstance(payload.get("text"), str):
                raise ValueError("invalid text")
            self._send(200, classify(payload["text"]))
        except ValueError:
            self._send(400, {"error": "invalid_request"})
        except Exception:
            traceback.print_exc()
            self._send(500, {"error": "internal_error"})

    def log_message(self, fmt, *args):
        print(f"{self.client_address[0]} {fmt % args}", flush=True)


BUNDLE_DIR = os.environ.get("GUARDIAN_ROUTER_BUNDLE") or str(HERE / "weights" / "q25")


def main():
    global BUNDLE, TOKEN
    TOKEN = load_token()
    host = os.environ.get("GUARDIAN_ROUTER_HOST", "0.0.0.0")
    port = int(os.environ.get("GUARDIAN_ROUTER_PORT", "18090"))
    if host not in ("127.0.0.1", "localhost", "::1") and not TOKEN:
        raise SystemExit("非回环监听需要 GUARDIAN_ROUTER_TOKEN 或 router_token.txt")
    print(f"loading bundle {BUNDLE_DIR} ...", flush=True)
    BUNDLE = router_net.load_bundle(BUNDLE_DIR)
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"GuardianStar router listening on {host}:{port} device={router_net.DEVICE}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
