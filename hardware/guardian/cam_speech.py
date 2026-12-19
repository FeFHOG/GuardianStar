"""On-device SenseVoice ASR and MeloTTS playback for PineCAM (MaixCAM2).

Imports of ``maix`` are deferred to first use so this module stays importable
on the Raspberry Pi and in PC unit tests. Both models run on the AX630C NPU
with a small background service, so the client/TTS objects are created lazily
once and reused instead of being loaded per utterance.
"""

import io
from threading import Event, Lock
import time
import wave

ASR_RATE = 16000
TTS_RATE = 44100
DEFAULT_ASR_MODEL = "/root/models/sensevoice-maixcam2/model.mud"
DEFAULT_TTS_MODEL = "/root/models/melotts/melotts-zh.mud"


def wav_to_pcm(raw):
    """Return the PCM frames of a 16 kHz mono 16-bit WAV clip."""
    with wave.open(io.BytesIO(raw), "rb") as source:
        params = source.getparams()
        if (params.framerate, params.sampwidth, params.nchannels) != (ASR_RATE, 2, 1):
            raise ValueError("语音片段必须是 16 kHz 单声道 16 位 WAV")
        return source.readframes(params.nframes)


class SenseVoiceASR:
    """Transcribe one 16 kHz WAV clip to text with the on-device model."""

    def __init__(self, model=DEFAULT_ASR_MODEL):
        self.model = model or DEFAULT_ASR_MODEL
        self._client = None
        self._failures = 0
        self._lock = Lock()

    def _ensure(self):
        if self._client is None:
            if self._failures >= 3:
                raise RuntimeError("SenseVoice 初始化连续失败，已停用板端识别")
            from maix import sensevoice

            client = sensevoice.Sensevoice(model=self.model, stream=False)
            client.start()
            if client.is_ready(block=True) is False:
                try:
                    client.stop()
                except Exception:
                    pass
                self._failures += 1
                raise RuntimeError("SenseVoice 模型未就绪")
            self._failures = 0
            self._client = client
        return self._client

    def transcribe(self, wav):
        pcm = wav_to_pcm(wav)
        with self._lock:
            return self._ensure().refer(audio_data=pcm).strip()

    def close(self):
        with self._lock:
            if self._client is not None:
                try:
                    self._client.stop()
                except Exception:
                    pass
                self._client = None


class MeloTTSPlayer:
    """Synthesize text with MeloTTS and play it on the board speaker."""

    def __init__(self, model=DEFAULT_TTS_MODEL, speed=0.8, volume=80):
        self.model = model or DEFAULT_TTS_MODEL
        self.speed = speed
        self.volume = volume
        self._tts = None
        self._player = None
        self._stop_event = Event()
        self.interrupted = False
        self._lock = Lock()

    def _ensure(self):
        if self._tts is None:
            from maix import nn

            self._tts = nn.MeloTTS(model=self.model, speed=self.speed, language="zh")
        if self._player is None:
            from maix import audio

            self._player = audio.Player(sample_rate=TTS_RATE)
            self._player.volume(self.volume)
        return self._tts, self._player

    def say(self, text):
        """Speak one reply; returns synthesized PCM byte count (0 if empty)."""
        if not text or not text.strip():
            return 0
        with self._lock:
            self._stop_event.clear()
            self.interrupted = False
            tts, player = self._ensure()
            pcm = tts.infer(text, output_pcm=True)
            player.play(pcm)
            # Player.play returns immediately; wait in short slices so stop()
            # from the playback loop can preempt promptly.
            deadline = time.time() + len(pcm) / (TTS_RATE * 2)
            while time.time() < deadline:
                if self._stop_event.is_set():
                    self.interrupted = True
                    return 0
                time.sleep(0.05)
            return len(pcm)

    def stop(self):
        self._stop_event.set()
        player = self._player
        if player is not None and hasattr(player, "stop"):
            try:
                player.stop()
            except Exception:
                pass

    def close(self):
        self.stop()
        with self._lock:
            self._tts = None
            self._player = None
