import io
import json
import sys
from threading import Thread
import time
from types import ModuleType, SimpleNamespace
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock
import wave

from hardware.guardian.cam_speech import MeloTTSPlayer, SenseVoiceASR, wav_to_pcm


def make_wav(frames, rate=16000):
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setparams((1, 2, rate, 0, "NONE", ""))
        file.writeframes(frames)
    return out.getvalue()


class CamSpeechTests(unittest.TestCase):
    def setUp(self):
        self.played = []

        sensevoice_mod = ModuleType("maix.sensevoice")

        class FakeSenseClient:
            def __init__(self, model, stream):
                self.model = model
                self.stream = stream
                self.data = None

            def start(self):
                pass

            def is_ready(self, block=False):
                return True

            def refer(self, audio_data=None, path=None):
                self.data = audio_data
                return "带我回家"

        sensevoice_mod.Sensevoice = FakeSenseClient

        nn_mod = ModuleType("maix.nn")

        class FakeTTS:
            def __init__(self, model, speed, language):
                self.model = model
                self.speed = speed
                self.language = language

            def infer(self, text, output_pcm=True):
                assert output_pcm
                return b"\x00\x00" * 441

        nn_mod.MeloTTS = FakeTTS

        audio_mod = ModuleType("maix.audio")
        played = self.played

        class FakePlayer:
            def __init__(self, sample_rate):
                self.sample_rate = sample_rate
                self.volume_value = None

            def volume(self, value):
                self.volume_value = value

            def play(self, pcm):
                played.append(pcm)

        audio_mod.Player = FakePlayer

        maix_mod = ModuleType("maix")
        maix_mod.sensevoice = sensevoice_mod
        maix_mod.nn = nn_mod
        maix_mod.audio = audio_mod
        fakes = {
            "maix": maix_mod,
            "maix.sensevoice": sensevoice_mod,
            "maix.nn": nn_mod,
            "maix.audio": audio_mod,
        }
        self._saved = {name: sys.modules.get(name) for name in fakes}
        sys.modules.update(fakes)
        self.addCleanup(self._restore)

    def _restore(self):
        for name, module in self._saved.items():
            if module is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = module

    def test_wav_to_pcm_strips_header(self):
        frames = b"\x02\x00" * 100
        self.assertEqual(wav_to_pcm(make_wav(frames)), frames)

    def test_wav_to_pcm_rejects_wrong_rate(self):
        with self.assertRaises(ValueError):
            wav_to_pcm(make_wav(b"\x00\x00" * 10, rate=8000))

    def test_asr_transcribe_sends_pcm(self):
        frames = b"\x01\x00" * 320
        asr = SenseVoiceASR("model.mud")
        self.assertEqual(asr.transcribe(make_wav(frames)), "带我回家")
        self.assertEqual(asr._client.data, frames)

    def test_tts_say_plays_pcm(self):
        player = MeloTTSPlayer("tts.mud", speed=0.8, volume=70)
        self.assertEqual(player.say("你好"), 882)
        self.assertEqual(self.played, [b"\x00\x00" * 441])
        self.assertEqual(player._player.volume_value, 70)
        self.assertEqual(player._player.sample_rate, 44100)

    def test_tts_empty_text_is_noop(self):
        player = MeloTTSPlayer("tts.mud")
        self.assertEqual(player.say("  "), 0)
        self.assertEqual(self.played, [])

    def test_cam_upload_uses_asr_text_and_falls_back(self):
        from hardware.guardian.cam2_agent import CamBridge

        with TemporaryDirectory() as temp:
            cfg = {"edge_url": "http://127.0.0.1:8090", "cam_token": "t", "state_dir": temp}
            bridge = CamBridge(cfg)
            calls = []
            bridge.request = lambda path, body=None, kind="application/json", seconds=2: calls.append(
                (path, body, kind)
            )
            bridge.asr = SimpleNamespace(transcribe=lambda raw: "带我回家")
            bridge.upload(b"RIFFxxxx")
            self.assertEqual(calls[0][0], "/v1/audio/text")
            self.assertEqual(json.loads(calls[0][1]), {"text": "带我回家"})

            calls.clear()

            def boom(raw):
                raise RuntimeError("no model")

            bridge.asr = SimpleNamespace(transcribe=boom)
            bridge.upload(b"RIFFxxxx")
            self.assertEqual(calls[0][0], "/v1/audio")
            self.assertEqual(calls[0][2], "audio/wav")
            bridge.speech.shutdown(wait=False)

    def test_cam_upload_post_failure_skips_wav_reupload(self):
        from hardware.guardian.cam2_agent import CamBridge

        with TemporaryDirectory() as temp:
            cfg = {"edge_url": "http://127.0.0.1:8090", "cam_token": "t", "state_dir": temp}
            bridge = CamBridge(cfg)
            calls = []

            def failing_request(path, body=None, kind="application/json", seconds=2):
                calls.append(path)
                raise OSError("response lost")

            bridge.request = failing_request
            bridge.asr = SimpleNamespace(transcribe=lambda raw: "带我回家")
            bridge.upload(b"RIFFxxxx")
            self.assertEqual(calls, ["/v1/audio/text"])
            bridge.speech.shutdown(wait=False)

    def test_cam_upload_no_classifier_falls_back_to_wav(self):
        from hardware.guardian.cam2_agent import CamBridge

        with TemporaryDirectory() as temp:
            cfg = {"edge_url": "http://127.0.0.1:8090", "cam_token": "t", "state_dir": temp}
            bridge = CamBridge(cfg)
            calls = []

            def fake_request(path, body=None, kind="application/json", seconds=2):
                calls.append(path)
                return {"status": "no_classifier"} if path.endswith("/text") else {}

            bridge.request = fake_request
            bridge.asr = SimpleNamespace(transcribe=lambda raw: "带我回家")
            bridge.upload(b"RIFFxxxx")
            self.assertEqual(calls, ["/v1/audio/text", "/v1/audio"])
            bridge.speech.shutdown(wait=False)

    def test_tts_stop_interrupts_say(self):
        player = MeloTTSPlayer("tts.mud")
        big = b"\x00\x00" * (44100 * 5)
        player._tts = SimpleNamespace(infer=lambda text, output_pcm=True: big)
        played = self.played

        class Player:
            def play(self, pcm):
                played.append(pcm)

            def stop(self):
                pass

        player._player = Player()
        result = {}
        worker = Thread(target=lambda: result.update(n=player.say("长句子")), daemon=True)
        worker.start()
        time.sleep(0.2)
        player.stop()
        worker.join(timeout=2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(result.get("n"), 0)
        self.assertTrue(player.interrupted)

    def test_asr_init_failure_stops_client(self):
        stopped = []

        class BadClient:
            def __init__(self, model, stream):
                pass

            def start(self):
                pass

            def is_ready(self, block=False):
                return False

            def stop(self):
                stopped.append(True)

        sys.modules["maix.sensevoice"].Sensevoice = BadClient
        asr = SenseVoiceASR("bad.mud")
        with self.assertRaises(RuntimeError):
            asr.transcribe(make_wav(b"\x00\x00" * 10))
        self.assertEqual(stopped, [True])
        self.assertEqual(asr._failures, 1)

    def test_audio_text_endpoint(self):
        from urllib.error import HTTPError
        from urllib.request import Request, urlopen

        from hardware.guardian.runtime import HERE, VOICE_CONFIG, EdgeServer, Runtime, read

        with TemporaryDirectory() as temp:
            config = read(HERE / "settings.toml")
            config["edge"].update(state_dir=temp, listen_port=0)
            runtime = Runtime(
                config, {"cam_token": "device-test-only"},
                read(VOICE_CONFIG / "settings.toml"), {}, speaker=Mock(),
            )
            try:
                with EdgeServer(runtime) as server:
                    worker = Thread(target=server.serve_forever, daemon=True)
                    worker.start()
                    try:
                        endpoint = f"http://127.0.0.1:{server.server_port}/v1/audio/text"
                        headers = {"Authorization": "Bearer device-test-only", "Content-Type": "application/json"}

                        def post(payload):
                            req = Request(endpoint, json.dumps(payload).encode(), headers=headers)
                            return urlopen(req)

                        with post({"text": "带我回家"}) as response:
                            self.assertEqual(response.status, 200)
                            self.assertEqual(json.load(response), {"status": "no_classifier"})
                        for payload, code in (({"text": ""}, 400), ({"nope": 1}, 400)):
                            with self.assertRaises(HTTPError) as failure:
                                post(payload)
                            self.assertEqual(failure.exception.code, code)
                        plain = Request(endpoint, json.dumps({"text": "带我回家"}).encode())
                        with self.assertRaises(HTTPError) as failure:
                            urlopen(plain)
                        self.assertEqual(failure.exception.code, 401)
                    finally:
                        server.shutdown()
                        worker.join(timeout=2)
            finally:
                runtime.close()

    def test_voice_text_without_classifier(self):
        from hardware.guardian.runtime import Runtime

        runtime = Runtime.__new__(Runtime)
        runtime.provider = None
        runtime.clarification = None
        runtime.keywords = SimpleNamespace(wake="守护星")
        runtime.speaker = Mock()
        self.assertEqual(runtime.voice_text("带我回家"), {"status": "no_classifier"})
        runtime.speaker.say.assert_not_called()


if __name__ == "__main__":
    unittest.main()
