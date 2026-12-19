import json
from tempfile import TemporaryDirectory
from threading import Event
import time
import unittest
from unittest.mock import Mock

from hardware.guardian.audio import Speaker
from hardware.guardian.board_main import local_request, make_local_handler
from hardware.guardian.bus import Bus
from hardware.guardian.runtime import HERE, VOICE_CONFIG, Runtime, read
from hardware.voice.intent_router import CallApplication


class BoardMainTests(unittest.TestCase):
    def test_bus_local_publish_delivers_dict(self):
        bus = Bus("", {})
        delivered = []
        bus.local_handler = delivered.append
        call = CallApplication(trace_id="t1", intent="COMPANION_CHAT", slots={}, raw_text="聊聊天")
        bus.publish(call)
        self.assertEqual(len(delivered), 1)
        self.assertEqual(delivered[0]["intent"], "COMPANION_CHAT")
        self.assertEqual(delivered[0]["trace_id"], "t1")

    def test_bus_local_serve_exits_when_stopped(self):
        bus = Bus("", {})
        bus.local_handler = lambda call: None
        stop = Event()
        stop.set()
        bus.serve(stop, lambda call: None)

    def test_local_handler_acknowledges_navigation_once(self):
        with TemporaryDirectory() as temp:
            config = read(HERE / "settings.toml")
            config["edge"].update(state_dir=temp, listen_port=0, amqp_url="")
            speaker = Mock()
            runtime = Runtime(
                config, {"cam_token": "device-test-only"},
                read(VOICE_CONFIG / "settings.toml"), {}, speaker=speaker,
            )
            try:
                handler = make_local_handler(runtime)
                payload = {
                    "trace_id": "nav-dest-1", "intent": "NAV_DESTINATION",
                    "slots": {"destination": "中心医院"}, "raw_text": "去中心医院",
                }
                handler(payload)
                handler(payload)
                handler({"trace_id": "nav-home-1", "intent": "NAV_HOME", "slots": {}, "raw_text": "带我回家"})
                texts = [c.args[0] for c in speaker.say.call_args_list]
                self.assertEqual(texts, ["好的，正在为您导航去中心医院。", "好的，正在为您导航回家。"])
            finally:
                runtime.close()

    def test_speaker_cam_mode_queues_text_without_espeak(self):
        speaker = Speaker({"output": "cam", "voxcpm_endpoint": "", "offline_voice": "cmn"})
        try:
            speaker.say("测试播报", offline=True)
            item = {}
            for _ in range(40):
                item = speaker.playback("")
                if item:
                    break
                time.sleep(0.05)
            self.assertEqual(item.get("text"), "测试播报")
            self.assertEqual(item.get("wav"), "")
        finally:
            speaker.close()

    def test_local_request_dispatch(self):
        with TemporaryDirectory() as temp:
            config = read(HERE / "settings.toml")
            config["edge"].update(state_dir=temp, listen_port=0, amqp_url="")
            speaker = Mock()
            speaker.playback = lambda after: {"id": "p1", "text": "你好"}
            runtime = Runtime(
                config, {"cam_token": "device-test-only"},
                read(VOICE_CONFIG / "settings.toml"), {}, speaker=speaker,
            )
            try:
                self.assertIsNotNone(runtime.bus.local_handler)
                request = local_request(runtime)
                answer = request("/v1/audio/text", json.dumps({"text": "守护星"}).encode())
                self.assertEqual(answer, {"status": "awake"})
                with self.assertRaises(ValueError):
                    request("/v1/audio/text", json.dumps({"text": ""}).encode())
                self.assertEqual(request("/v1/playback?after="), {"id": "p1", "text": "你好"})
                accepted = request(
                    "/v1/sensor",
                    json.dumps(
                        {"sensor_type": "POSITION", "position": {"lat": 36.21, "lon": 117.12, "heading_deg": 80}}
                    ).encode(),
                )
                self.assertEqual(accepted, {"status": "accepted"})
                self.assertIsNotNone(runtime.navigation_context()["position"])
                with self.assertRaises(ValueError):
                    request("/v1/obstacle", json.dumps({"intent": "NAV_HOME"}).encode())
            finally:
                runtime.close()


if __name__ == "__main__":
    unittest.main()
