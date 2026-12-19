from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from .alerts import Alerts, fresh_fix

with patch.dict(sys.modules, {"maix_lvgl": Mock()}):
    from . import main as app


class AlertTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.cfg = dict(cloud_url="https://example.org", device_id="test", device_token="x" * 32)
        self.board = Alerts(self.folder, self.cfg, Mock(), lambda: None)

    def test_no_plain_http_for_remote(self):
        self.cfg["cloud_url"] = "http://example.org"
        with self.assertRaises(ValueError):
            Alerts(self.folder, self.cfg, Mock(), lambda: None)

    def test_stale_fix(self):
        gps = SimpleNamespace(valid=True, updated=time.time()-31, lat=36, lon=120)
        self.assertIsNone(fresh_fix(gps))
        gps.updated = time.time()
        gps.valid = False
        self.assertIsNone(fresh_fix(gps))

    def test_partial_acceptance_and_ack(self):
        a, b = [self.board.report("PHYSICAL_SOS", {"held_ms": 2000}) for _ in range(2)]
        with patch("software.carestar.alerts.request", return_value={"accepted":[a], "acknowledged":[]}) as send:
            self.assertEqual(self.board.sync(), 1)
            self.assertEqual(set(send.call_args.args[1]), {"events"})
        self.assertEqual(self.board.store.active_alerts(), {a, b})
        self.assertEqual([e["event_id"] for e in self.board.store.pending()], [b])
        with patch("software.carestar.alerts.request", return_value={"accepted":[b], "acknowledged":[a]}):
            self.board.sync()
        self.assertEqual(self.board.store.active_alerts(), {b})

    def test_voice_beats_search_and_chat(self):
        for chat, text in [(False,"我没事。"), (True,"救命！")]:
            self.board.report("FALL_DETECT", {})
            messages = []
            with patch.object(app, "ALERTS", self.board), patch.object(app, "call_v47") as model:
                app.VoiceSession(messages.append, chat=chat)._find_and_post("", text)
                model.assert_not_called()
            self.assertTrue(messages[0]["private"])
            self.assertEqual(self.board.safety.busy(), chat)
        self.assertEqual(len(self.board.store.pending()), 1)

    def test_demo_does_not_raise_alarm(self):
        self.assertIsNone(self.board.voice("我昨天摔倒了"))
        self.assertFalse(self.board.store.pending())
