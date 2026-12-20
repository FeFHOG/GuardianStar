from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from .companion import Companion
from .seed_demo import seed


class CompanionTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)
        self.graph = seed(self.path)
        self.chat = Companion(self.path)

    def test_date_and_evidence(self):
        self.assertIn("休息", self.chat.answer("我今天去哪里好？", date(2026,12,19)))
        self.assertNotIn("摔", self.chat.answer("今天去哪儿", date(2026,12,20)))
        with self.graph.store.db() as db:
            db.execute("DELETE FROM kg_edges")
        self.assertNotIn("摔", self.chat.answer("今天去哪里", date(2026,12,19)))

    def test_story(self):
        self.assertIn("信用社", self.chat.answer("我年轻的时候干什么的"))
        self.assertIn("茶缸", self.chat.answer("后来呢"))
        self.assertIn("周建国", self.chat.answer("我老伴叫什么"))
        self.assertIn("针线", self.chat.answer("我有什么爱好"))

    def test_explicit_navigation(self):
        for text in ["去中心医院", "带我去信用社", "我想去海边散步"]:
            self.assertIsNone(self.chat.answer(text))

    def test_isolation(self):
        with self.assertRaises(FileExistsError):
            seed(self.path)
        (self.path / "enabled").unlink()
        self.assertIsNone(self.chat.answer("我以前在哪里工作"))

    def test_urgent(self):
        self.assertIn("急救", self.chat.answer("摔了以后站不起来"))

    def test_life_archive_stories(self):
        self.assertIn("周敏", self.chat.answer("我女儿叫什么"))
        self.assertIn("陈小禾", self.chat.answer("我外孙女叫什么"))
        self.assertIn("蓝袖套", self.chat.answer("我在信用社第一天上班怎么样"))
        self.assertIn("黑白合影", self.chat.answer("讲讲我结婚那年的事"))
        self.assertTrue(self.chat.context("老算盘"))
        self.assertTrue(self.chat.profile_summary())
