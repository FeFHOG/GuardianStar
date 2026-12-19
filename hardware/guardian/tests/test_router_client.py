import io
import json
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from hardware.guardian.runtime import HERE, VOICE_CONFIG, Runtime, read
from hardware.voice.deepseek import DeepSeekError
from hardware.voice.router_client import RemoteRouter


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeOpener:
    def __init__(self, payload=None, error=None):
        self.payload = payload
        self.error = error
        self.requests = []

    def open(self, request, timeout=None):
        self.requests.append((request, timeout))
        if self.error is not None:
            raise self.error
        return FakeResponse(json.dumps(self.payload).encode())


class RemoteRouterTests(unittest.TestCase):
    def test_classify_sends_combined_text_and_returns_contract(self):
        opener = FakeOpener({"status": "matched", "intent": "NAV_HOME", "slots": {}, "score": 0.99, "question": None})
        router = RemoteRouter("http://127.0.0.1:18090/", token="secret", timeout=3)
        router._opener = opener
        result = router.classify("prompt", {"original": "帮我", "answer": "带我回家"})
        self.assertEqual(result["intent"], "NAV_HOME")
        request, timeout = opener.requests[0]
        self.assertEqual(timeout, 3.0)
        self.assertEqual(request.get_header("X-router-token"), "secret")
        self.assertEqual(json.loads(request.data), {"text": "帮我 带我回家"})
        self.assertTrue(request.full_url.endswith("/classify"))

    def test_classify_rejects_invalid_result(self):
        router = RemoteRouter("http://127.0.0.1:18090")
        router._opener = FakeOpener({"status": "weird", "score": "high"})
        with self.assertRaises(DeepSeekError):
            router.classify("prompt", {"original": "带我回家"})

    def test_classify_network_error_becomes_deepseek_error(self):
        router = RemoteRouter("http://127.0.0.1:18090")
        router._opener = FakeOpener(error=OSError("unreachable"))
        with self.assertRaises(DeepSeekError):
            router.classify("prompt", {"original": "带我回家"})

    def test_transcribe_is_unavailable(self):
        router = RemoteRouter("http://127.0.0.1:18090")
        with self.assertRaises(DeepSeekError):
            router.transcribe(b"RIFFxxxx")

    def test_runtime_selects_remote_router_without_deepseek_key(self):
        with TemporaryDirectory() as temp:
            config = read(HERE / "settings.toml")
            config["edge"].update(state_dir=temp, listen_port=0)
            voice_settings = read(VOICE_CONFIG / "settings.toml")
            voice_settings["router"].update(endpoint="http://127.0.0.1:18090", minimum_score=0.5)
            runtime = Runtime(
                config,
                {"cam_token": "device-test-only"},
                voice_settings,
                {"router": {"token": "secret"}},
                speaker=Mock(),
            )
            try:
                self.assertIsInstance(runtime.provider, RemoteRouter)
                self.assertEqual(runtime.provider.token, "secret")
                self.assertEqual(runtime.router.minimum_score, 0.5)
            finally:
                runtime.close()

    def test_utterance_shapes(self):
        self.assertEqual(RemoteRouter._utterance({"original": "带我回家"}), "带我回家")
        self.assertEqual(RemoteRouter._utterance({"utterance": "聊聊"}), "聊聊")
        self.assertEqual(RemoteRouter._utterance("直接文本"), "直接文本")
        self.assertEqual(RemoteRouter._utterance({}), "")


if __name__ == "__main__":
    unittest.main()
