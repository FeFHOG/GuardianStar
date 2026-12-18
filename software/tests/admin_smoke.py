"""Exercise the real Cloud and Admin processes against isolated loopback data."""
import http.cookiejar
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

SOFTWARE = Path(__file__).resolve().parents[1]
DOTNET = os.environ.get("DOTNET_EXE", "dotnet")


def endpoint():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return f"http://127.0.0.1:{sock.getsockname()[1]}"


def launch(name, url, **options):
    folder = SOFTWARE / f"GuardianStar.{name}"
    dll = folder / "bin" / "Release" / "net10.0" / f"GuardianStar.{name}.dll"
    env = {k: v for k, v in os.environ.items()
           if not k.lower().startswith(("targets__", "alertwebhook", "aspnetcore_urls", "kestrel__"))}
    env.update(options, ASPNETCORE_URLS=url, Logging__LogLevel__Default="Error")
    return subprocess.Popen([DOTNET, str(dll)], cwd=folder, env=env)


def wait_for(url, process):
    for _ in range(100):
        if process.poll() is not None:
            raise RuntimeError("Server stopped")
        try:
            with urllib.request.urlopen(url, timeout=1):
                return
        except OSError:
            time.sleep(0.1)
    raise TimeoutError(url)


def check():
    device, family, password = (secrets.token_hex(24) for _ in range(3))
    cloud, admin = endpoint(), endpoint()
    api = cloud + "/v1/devices/guardian-01/"
    browser = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def request(path, body=None, method=None):
        token = device if path == "sync" else family
        req = urllib.request.Request(api + path, None if body is None else json.dumps(body).encode(),
                                     {"Authorization": "Bearer " + token, "Content-Type": "application/json"},
                                     method=method)
        with urllib.request.urlopen(req, timeout=10) as response:
            return json.load(response)

    def visit(path, **fields):
        payload = urllib.parse.urlencode(fields).encode() if fields else None
        with browser.open(admin + path, payload, timeout=10) as response:
            html = response.read().decode()
            assert family not in html and password not in html
            return html

    def csrf(html):
        return re.search(r'name="__RequestVerificationToken" type="hidden" value="([^"]+)"', html)[1]

    with tempfile.TemporaryDirectory() as folder:
        processes = []
        try:
            processes.append(launch("Cloud", cloud, StatePath=str(Path(folder) / "sample.json"),
                                    DeviceId="guardian-01", DeviceToken=device, FamilyToken=family))
            wait_for(cloud + "/health", processes[-1])
            processes.append(launch("Admin", admin, Targets__0__Id="guardian-01", Targets__0__Url=cloud,
                                    Targets__0__Token=family, AdminPassword=password))
            wait_for(admin + "/Login", processes[-1])
            profile = {"contacts": [{"name": "甲"}], "guides": [{"id": "home"}]}
            request("profile", {"profile_version": 0, "profile": profile}, "PUT")
            for start in [0, 51]:
                request("sync", {"events": [
                    {"event_id": f"case-{i}", "timestamp_ms": int(time.time()*1000)-i*6000000,
                     "kind": "alert", "data": {"sensor_type": "PHYSICAL_SOS", "risk_level": "CRITICAL"}}
                    for i in range(start, start+51)]})
            login = visit("/")
            assert 'type="password"' in login
            html = visit("/Login", password=password, __RequestVerificationToken=csrf(login))
            assert ">102</strong>" in html
            assert visit("/?tab=alerts&number=6").count('class="ack"') == 2
            ack = "/?id=guardian-01&handler=Ack"
            try:
                visit(ack, incident="case-0")
                raise AssertionError("Missing CSRF token accepted")
            except urllib.error.HTTPError as exc:
                assert exc.code == 400
            visit(ack, incident="case-0", __RequestVerificationToken=csrf(html))
            assert request("sync", {"events": []})["acknowledged"] == ["case-0"]
            fields = dict(version=1, home="家", terms="甲，乙", phone="", enabled="true",
                          lat=31.2, lon=121.5, radius=80, __RequestVerificationToken=csrf(html))
            save = "/?id=guardian-01&handler=Save"
            visit(save, **fields)
            visit(save, **(fields | {"radius": 140}))
            updated = request("profile")
            assert updated["profile_version"] == 2 and updated["profile"]["geofence"]["radius_m"] == 80
            assert all(updated["profile"][k] == v for k, v in profile.items())
            visit(save, **(fields | {"version": 2, "enabled": "false"}))
            assert "geofence" not in request("profile")["profile"]
            visit("/?handler=Logout", __RequestVerificationToken=csrf(html))
            assert 'type="password"' in visit("/")
            print("Admin smoke test passed")
        finally:
            for proc in reversed(processes):
                proc.terminate()
                proc.wait(timeout=10)


if __name__ == "__main__":
    check()
