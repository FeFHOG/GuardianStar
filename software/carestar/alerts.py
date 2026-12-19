"""CareStar safety reporting. No microphone, display or network listener of its own."""
import json
import sys
import threading
import time
from pathlib import Path
from urllib.parse import quote, urlsplit
from uuid import uuid4

installed = Path("/root/guardianstar-merged")
if installed.is_dir() and str(installed) not in sys.path:
    sys.path.append(str(installed))

from hardware.guardian.common import now_ms, request
from hardware.guardian.safety import FallDetector, Safety
from hardware.guardian.storage import Store


def fresh_fix(gps):
    if gps is None or not gps.valid or not 0 <= time.time() - gps.updated <= 30:
        return None
    if gps.lat is None or gps.lon is None or not (-90 <= gps.lat <= 90 and -180 <= gps.lon <= 180):
        return None
    return {"lat": gps.lat, "lon": gps.lon, "timestamp_ms": int(gps.updated * 1000)}


class Alerts:
    def __init__(self, directory, config, speak, gps):
        base = config["cloud_url"].rstrip("/")
        addr = urlsplit(base)
        if not addr.hostname or addr.query or addr.fragment or addr.username is not None or not (
            addr.scheme == "https" or addr.scheme == "http" and addr.hostname in ("127.0.0.1", "::1", "localhost")
        ):
            raise ValueError("告警服务需要 HTTPS")
        device = config["device_id"].strip()
        self.token = config["device_token"].strip()
        if not device or len(self.token) < 24:
            raise ValueError("请检查设备 ID 和令牌")
        self.url = base + "/v1/devices/" + quote(device, safe="") + "/sync"
        self.key_code = config.get("sos_key_code", 352)
        self.store = Store(directory / "alerts.sqlite3")
        self.stop = threading.Event()
        self.wake = threading.Event()
        self.speak = speak
        self.safety = Safety(self.store, self, lambda: fresh_fix(gps()))
        self.detector = FallDetector()

    def say(self, text, **options):
        if options.get("priority") == 1:
            self.wake.set()
        try:
            self.speak(text)
        except Exception as exc:
            print("告警播报失败", type(exc).__name__, flush=True)

    def report(self, sensor_type, metrics):
        event = dict(trace_id=uuid4().hex, sensor_type=sensor_type, metrics=metrics,
                     source="pinecam", timestamp_ms=now_ms(), position=self.safety.location())
        self.safety.event(event)
        return event["trace_id"]

    def sample(self, values, seconds):
        if len(values) >= 6:
            event = self.detector.sample(tuple(values[:3]), tuple(values[3:6]), seconds)
            if event:
                return self.report(**event)

    def voice(self, text):
        if not self.safety.voice(text):
            return None
        return "正在尝试通知家属。" if self.safety.busy() else "好的，已取消这次跌倒提醒。"

    def sync(self):
        batch = self.store.pending(50)
        reply = request(self.url, {"events": batch}, self.token, timeout=4)
        accepted = set(reply["accepted"]) & {event["event_id"] for event in batch}
        if accepted:
            self.store.sent(accepted)
        ack = self.store.active_alerts().intersection(reply["acknowledged"])
        if ack:
            self.safety.tick(ack)
            self.say("家属已确认收到告警。")
        return len(accepted)

    def _upload(self):
        delay = 1
        while not self.stop.is_set():
            self.wake.clear()
            try:
                self.sync()
                delay = 1
                wait = 2 if self.safety.busy() else 15
                if self.store.pending(1):
                    wait = 1
            except Exception as exc:
                print("告警同步失败，稍后重试", type(exc).__name__, getattr(exc, "code", ""), flush=True)
                wait = delay
                delay = min(30, delay * 2)
            self.wake.wait(wait)

    def _monitor(self):
        pressed = threading.Event()
        try:
            from maix.peripheral import key

            def press(code, state):
                if int(code) == self.key_code and state == key.State.KEY_LONG_PRESSED:
                    pressed.set()

            button = key.Key(callback=press, long_press_time=2000)  # keep callback registered
        except Exception as exc:
            print("SOS 按键不可用", type(exc).__name__, flush=True)
        while not self.stop.is_set():
            try:
                if pressed.is_set():
                    self.report("PHYSICAL_SOS", {"held_ms": 2000})
                    pressed.clear()
                self.safety.tick()
            except Exception as exc:
                print("告警状态处理失败", type(exc).__name__, flush=True)
            self.stop.wait(0.2)

    def _motion(self):
        while not self.stop.is_set():
            try:
                from maix.ext_dev import imu
                sensor = imu.IMU("default", mode=imu.Mode.DUAL, acc_scale=imu.AccScale.ACC_SCALE_8G)
                while not self.stop.is_set():
                    self.sample(sensor.read(), time.monotonic())
                    self.stop.wait(0.02)
            except Exception as exc:
                print("跌倒传感器不可用，稍后重试", type(exc).__name__, flush=True)
                self.stop.wait(10)

    def start(self):
        for target in (self._monitor, self._upload, self._motion):
            threading.Thread(target=target, daemon=True).start()

    def close(self):
        self.stop.set()
        self.wake.set()


def start_alerts(path, speak, gps):
    service = Alerts(path.parent, json.loads(path.read_text(encoding="utf-8-sig")), speak, gps)
    service.start()
    return service
