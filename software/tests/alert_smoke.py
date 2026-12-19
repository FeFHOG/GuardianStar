"""Run from repo root: python -m software.tests.alert_smoke. Uses loopback only."""
import os
from pathlib import Path
import secrets
import socket
import subprocess
from tempfile import TemporaryDirectory
import time
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError

from hardware.guardian.common import request
from software.carestar.alerts import Alerts


def must_fail(url, payload, token):
    try:
        request(url, payload, token)
    except HTTPError as exc:
        assert exc.code == 401
    else:
        raise AssertionError("wrong role accepted")


def main(folder):
    dotnet = os.environ.get("DOTNET_EXE", "dotnet")
    cloud, receiver = folder / "cloud", folder / "receiver"
    for project, dest in (("software/GuardianStar.Cloud", cloud), ("software/tests/AlertReceiver", receiver)):
        subprocess.run([dotnet, "build", project, "-o", str(dest), "--nologo"], check=True)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    device, family = secrets.token_hex(24), secrets.token_hex(24)
    config = dict(cloud_url=base, device_id="test-board", device_token=device)
    env = dict(os.environ, DeviceToken=device, FamilyToken=family, DeviceId="test-board",
               StatePath=str(folder / "state.json"), AlertWebhook="", Logging__LogLevel__Default="Warning")
    gps = SimpleNamespace(lat=36.1, lon=120.2, valid=True, updated=time.time())
    board = Alerts(folder, config, print, lambda: gps)
    board.report("FALL_DETECT", {})
    assert board.voice("我没事。") and not board.store.pending()
    for t, acc in [(0,(0,0,1)),(.1,(0,0,.2)),(.3,(2.9,0,0)),(.4,(1,0,0)),(2.5,(1,0,0))]:
        fall = board.sample(acc + (0,0,0), t)
    assert fall and not board.store.pending()
    board = Alerts(folder, config, print, lambda: gps)
    with patch("hardware.guardian.safety.now_ms", return_value=board.safety.pending.deadline):
        board.safety.tick()
    batch = board.store.pending()
    assert batch[0]["data"]["position"]["lat"] == 36.1
    try:
        board.sync()
    except OSError:
        pass
    assert board.store.pending() == batch
    board = Alerts(folder, config, print, lambda: None)
    server = subprocess.Popen([dotnet, str(cloud / "GuardianStar.Cloud.dll"), "--urls", base],
                              cwd=cloud, env=env)
    phone = None
    try:
        for _ in range(100):
            try:
                if request(base + "/health")["status"] == "ok":
                    break
            except OSError:
                time.sleep(.1)
        else:
            raise RuntimeError("Cloud startup failed")
        events = base + "/v1/devices/test-board/events"
        must_fail(events, None, device)
        must_fail(board.url, {"events": batch}, family)
        cursor = 0
        for expected in ("跌倒", "SOS"):
            if cursor:
                # Phone disconnected. Upload first, then resume after the saved cursor.
                event_id = board.report("PHYSICAL_SOS", {"held_ms": 2000})
                assert board.sync() == 1
            else:
                event_id = fall
            phone = subprocess.Popen([dotnet, str(receiver / "AlertReceiver.dll"), str(port), str(cursor)],
                                     stdout=subprocess.PIPE, encoding="utf8", env=dict(os.environ, FamilyToken=family))
            assert phone.stdout.readline().strip() == "READY"
            if not cursor:
                assert board.sync() == 1
                request(board.url, {"events": batch}, device)
            output, _ = phone.communicate(timeout=25)
            print(output)
            assert phone.returncode == 0 and expected in output and "ACK " + event_id in output
            if not cursor:
                assert "2.9 g" in output and "90°" in output
            cursor = int(output.split()[-1])
            board.sync()
            assert not board.store.pending() and not board.safety.busy()
        history = request(events + "?kind=alert", token=family)
        assert len(history) == 2 and all(e["acknowledged_at_ms"] for e in history)
        print("PASS: IMU, cancel, timeout, restart, retry, roles, dedup, SOS, WS replay, ACK")
    finally:
        for process in (phone, server):
            if process and process.poll() is None:
                process.terminate()
                process.wait(timeout=5)


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        main(Path(directory))
