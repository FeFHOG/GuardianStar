"""Single-process PineCAM entry: hardware bridge + Runtime in one process.

The two-board design talked HTTP/UART between cam2_agent and the Pi-side
Runtime. On a single PineCAM those hops become direct function calls:
``local_request`` replaces ``CamBridge.request`` and dispatches each path to
the matching Runtime method. Intent classification goes to the server-hosted
router (RemoteRouter) because the torch router cannot run in 447 MiB, and
the message Bus runs in local mode (no RabbitMQ broker on the board).
"""

import argparse
import json
from urllib.parse import parse_qs, urlsplit

from .cam2_agent import CamBridge, run_bridge
from .common import now_ms
from .runtime import HERE, VOICE_CONFIG, Runtime, read


def local_request(runtime):
    """Return a CamBridge.request-compatible callable backed by Runtime."""

    def request(path, body=None, kind="application/json", seconds=2):
        route = urlsplit(path).path
        if route == "/v1/audio/text":
            data = json.loads(body)
            text = data.get("text") if isinstance(data, dict) else None
            if not isinstance(text, str) or not text.strip() or len(text) > 2000:
                raise ValueError("invalid text")
            if not runtime.voice_lock.acquire(blocking=False):
                return {"status": "busy"}
            try:
                return runtime.voice_text(text.strip())
            finally:
                runtime.voice_lock.release()
        if route == "/v1/audio":
            return runtime.voice_audio(body)
        if route == "/v1/sensor":
            runtime.receive_sensor(json.loads(body))
            return {"status": "accepted"}
        if route == "/v1/scene":
            runtime.receive_scene(json.loads(body))
            return {"status": "accepted"}
        if route == "/v1/obstacle":
            data = json.loads(body)
            if not isinstance(data, dict) or data.get("intent") not in ("OBSTACLE_ALERT", "VISUAL_STATUS"):
                raise ValueError("invalid obstacle intent")
            runtime.handle_call(data)
            return {"status": "accepted"}
        if route == "/v1/playback":
            cursor = parse_qs(urlsplit(path).query).get("after", [""])[0]
            return runtime.speaker.playback(cursor)
        if route == "/v1/scene-target":
            return {"alert_id": runtime.scene_target()}
        if route == "/v1/display":
            return runtime.store.get("heart_rate", {})
        if route == "/v1/navigation/context":
            return runtime.navigation_context()
        if route == "/v1/obstacles/status":
            return {
                "contract_version": "2.1",
                "server_time_ms": now_ms(),
                "visual": runtime.store.get("visual_status"),
            }
        raise ValueError(f"unknown local route {path}")

    return request


def make_local_handler(runtime):
    """Wrap Runtime.handle_call with on-board navigation acknowledgement.

    In the two-board design NAV_HOME/NAV_DESTINATION went to an external
    navigation app over RabbitMQ. Single-board, nothing consumed them, so
    a matched voice command was silently dropped. Acknowledge audibly on
    device (actual turn-by-turn guidance still needs a navigation source),
    then delegate for dedup/storage.
    """

    def handle(payload):
        intent = payload.get("intent") if isinstance(payload, dict) else None
        trace = payload.get("trace_id") if isinstance(payload, dict) else None
        already = bool(trace) and runtime.store.handled(trace)
        if intent in ("NAV_HOME", "NAV_DESTINATION") and not already and not runtime.safety.busy():
            if intent == "NAV_HOME":
                runtime.speaker.say("好的，正在为您导航回家。")
            else:
                slots = payload.get("slots") or {}
                destination = slots.get("destination", "")
                runtime.speaker.say(f"好的，正在为您导航去{destination}。" if destination else "好的，正在为您导航。")
        return runtime.handle_call(payload)

    return handle


def build():
    """Construct Runtime + bridge with local dispatch; starts no hardware."""
    cam_local = HERE / "cam.local.toml"
    local = HERE / "local.toml"
    voice_local = VOICE_CONFIG / "local.toml"
    runtime = Runtime(
        read(HERE / "settings.toml"),
        read(local) if local.is_file() else {},
        read(VOICE_CONFIG / "settings.toml"),
        read(voice_local) if voice_local.is_file() else {},
    )
    runtime.bus.local_handler = make_local_handler(runtime)
    bridge = CamBridge(read(cam_local))
    bridge.request = local_request(runtime)
    return runtime, bridge


def main():
    parser = argparse.ArgumentParser(description="GuardianStar single-board PineCAM service")
    parser.add_argument("--check", action="store_true", help="construct only and probe local dispatch, then exit")
    arguments = parser.parse_args()
    runtime, bridge = build()
    try:
        if arguments.check:
            answer = bridge.request("/v1/audio/text", json.dumps({"text": "守护星"}).encode())
            print(
                "CHECK_OK provider={} local_bus={} wake_answer={} asr={} tts={}".format(
                    type(runtime.provider).__name__ if runtime.provider else None,
                    runtime.bus.local_handler is not None,
                    answer,
                    bridge.asr is not None,
                    bridge.tts_player is not None,
                ),
                flush=True,
            )
            return
        runtime.start()
        print("GuardianStar PineCAM merged service starting", flush=True)
        run_bridge(bridge)
    finally:
        runtime.close()


if __name__ == "__main__":
    main()
