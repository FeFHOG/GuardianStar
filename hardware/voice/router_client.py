"""Server-hosted GuardianStar V3 intent router as a Runtime provider.

Drop-in alternative to DeepSeek for the classify step when the edge device
has no DeepSeek key: SenseVoice (on PineCAM) produces text, this client asks
the server-hosted router for the {status, intent, slots, score, question}
contract that IntentRouter.interpret already validates. It provides no ASR:
transcribe() raises DeepSeekError so callers fall back to offline handling.
"""

import json
import urllib.error
import urllib.request

from .deepseek import DeepSeekError


class RemoteRouter:
    def __init__(self, endpoint: str, token: str = "", timeout: float = 10):
        if not isinstance(endpoint, str) or not endpoint.strip():
            raise ValueError("服务器路由 endpoint 未配置")
        self.endpoint = endpoint.rstrip("/")
        self.token = token or ""
        self.timeout = float(timeout)
        self._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def _post(self, path: str, payload: dict) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.token:
            headers["X-Router-Token"] = self.token
        request = urllib.request.Request(
            self.endpoint + path,
            json.dumps(payload, ensure_ascii=False).encode(),
            headers=headers,
            method="POST",
        )
        try:
            with self._opener.open(request, timeout=self.timeout) as response:
                raw = response.read(1_048_577)
        except urllib.error.HTTPError as error:
            raise DeepSeekError(f"服务器意图路由返回 HTTP {error.code}") from error
        except (OSError, urllib.error.URLError) as error:
            raise DeepSeekError("无法连接服务器意图路由或请求超时") from error
        if len(raw) > 1_048_576:
            raise DeepSeekError("服务器意图路由返回内容过大")
        try:
            result = json.loads(raw)
        except (ValueError, UnicodeError) as error:
            raise DeepSeekError("服务器意图路由返回了无效的 JSON") from error
        if not isinstance(result, dict):
            raise DeepSeekError("服务器意图路由返回了无效的 JSON 对象")
        return result

    @staticmethod
    def _utterance(user_input) -> str:
        if isinstance(user_input, dict):
            original = str(user_input.get("original") or "")
            answer = str(user_input.get("answer") or "")
            text = f"{original} {answer}".strip() if answer else original
            return text or str(user_input.get("text") or user_input.get("utterance") or "")
        return str(user_input or "")

    def classify(self, system_prompt: str, user_input: dict, *, max_tokens=400) -> dict:
        result = self._post("/classify", {"text": self._utterance(user_input)})
        status = result.get("status")
        score = result.get("score")
        if status not in ("matched", "clarify", "unsupported") or not isinstance(score, (int, float)):
            raise DeepSeekError("服务器意图路由返回了无效的分类结果")
        return result

    def transcribe(self, wav: bytes) -> str:
        raise DeepSeekError("服务器意图路由不提供语音转写")
