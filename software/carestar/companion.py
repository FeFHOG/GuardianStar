"""Offline retrieval for the explicitly enabled CareStar demo profile."""
from datetime import date, timedelta
from pathlib import Path
import re
import sys
import time

DEMO_DIR = Path(__file__).resolve().parent / "run" / "luna-demo-v1"

_NAV_PREFIX = re.compile(r"^(请|麻烦|帮我)?(带我去|导航|我要去|我想去|去|前往)")
_URGENT = re.compile(r"(摔|跌|撞).*(头|脖子|髋部|后背)|站不起来|起不来了")
_CONTINUE = re.compile(r"然后呢|后来呢|接着|继续|再讲|再说|还有呢|还有吗|好啊|不记得|忘了|为什么|怎么回事|还记得吗")
_ERA_WORDS = (
    ("童年", ("童年", "小时候", "儿时")),
    ("信用社", ("信用社", "柜台", "上班")),
    ("成家", ("成家", "结婚", "成家后")),
    ("退休", ("退休", "海边", "合唱团")),
    ("近况", ("近况", "最近", "近来")),
)
_STORY_ASK = re.compile(r"讲讲|说说|有什么|的事|回忆|故事|那时候|当年|以前|印象最深|最难忘|最开心")
_STOP_GRAMS = {
    "什么", "怎么", "记得", "我的", "你的", "您还", "你还", "以前", "时候", "我们", "你们",
    "那个", "这个", "哪个", "哪里", "知道", "告诉", "说说", "聊聊", "还记", "得吗", "是哪",
    "叫什", "么名", "有什", "么爱", "年轻", "时候", "您最", "最喜", "喜欢", "一下", "可以",
    "您还", "还记", "记得", "我年", "年前", "那年", "后来", "然后", "怎么", "样了",
}
_TOPICS = (
    ("outing", re.compile(r"去(哪[里儿]?|什么地方)|上哪|往哪|去哪玩|出门好|能出门|适合出门|出去走走|今天.*(安排|干什么|做什么|去哪|去哪儿|出不出去)|建议.*出门")),
    ("fall", re.compile(r"摔|跌倒|昨天.*(怎么|发生|什么事)|为何.*休息|为什么.*休息")),
    ("story", re.compile(r"茶缸|珠子|算盘珠|趣事|讲个故事")),
    ("abacus", re.compile(r"算盘")),
    ("work", re.compile(r"信用社|信用舍|上班|工作|单位|干什么的|以前.*做什么|过去的事|聊聊过去|往事|从前")),
    ("family", re.compile(r"老伴|周建国|爱人")),
    ("hobby", re.compile(r"针线|缝纫|爱好|喜欢做")),
    ("walk", re.compile(r"海边|散步")),
    ("profile", re.compile(r"我是谁|我叫什么|多大(了|岁)|几岁|认识我|记得我吗")),
    ("home", re.compile(r"住在哪|住哪|我家在哪")),
)
_NEXT_TOPIC = {"work": "story", "story": "abacus", "abacus": "youth", "family": "walk",
               "outing": "fall", "fall": "hobby", "profile": "work", "hobby": "family"}


def open_graph(directory):
    # Reuse the installed GuardianStar modules without starting board_main.
    if Path("/root/guardianstar-merged/hardware/guardian/memory.py").is_file():
        sys.path.append("/root/guardianstar-merged")
    from hardware.guardian.memory import Graph
    from hardware.guardian.storage import Store
    return Graph(directory, Store(directory / "local-only.sqlite3"))


def _grams(text):
    text = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", text)
    return {text[i:i + 2] for i in range(len(text) - 1)} - _STOP_GRAMS


class Companion:
    def __init__(self, directory=DEMO_DIR):
        self.directory = Path(directory)
        self.graph = None
        self.previous = None
        self.until = 0
        self.last_event = None
        self.last_topic = None
        self._loaded = False
        self._nodes = {}
        self._events = []
        self._topics = {}
        self._links = {}
        self._related = {}

    def _load(self):
        # 每次问答都从本地加密图谱读取，避免缓存与图谱更新/删除不一致
        self._loaded = True
        marker = (self.directory / "enabled").read_text(encoding="utf8").strip()
        if self.graph is None:
            self.graph = open_graph(self.directory)
        with self.graph.store.db() as db:
            node_rows = db.execute("SELECT node_id,data FROM kg_nodes").fetchall()
            edge_rows = db.execute("SELECT edge_id,source_id,target_id,data FROM kg_edges").fetchall()
        all_nodes = {}
        for node_id, data in node_rows:
            try:
                node = self.graph.decrypt(node_id, data)
                node["node_id"] = node_id
                all_nodes[node_id] = node
            except Exception:
                continue
        edges = []
        for edge_id, source, target, data in edge_rows:
            try:
                relation = self.graph.decrypt(edge_id, data).get("relation_type", "")
            except Exception:
                relation = ""
            edges.append((source, target, relation))
        seeds = [nid for nid, node in all_nodes.items()
                 if node.get("canonical_name") == marker or marker in (node.get("aliases") or [])]
        if not seeds:
            return
        adj = {}
        for source, target, relation in edges:
            adj.setdefault(source, []).append((target, relation))
            adj.setdefault(target, []).append((source, relation))
        order, frontier = list(seeds), list(seeds)
        for _ in range(2):
            nxt = []
            for node_id in frontier:
                for other, _rel in adj.get(node_id, ()):
                    if other in all_nodes and other not in order and len(order) < 300:
                        order.append(other)
                        nxt.append(other)
            frontier = nxt
        reachable = set(order)
        self._nodes = {nid: all_nodes[nid] for nid in order}
        self._links = {nid: [] for nid in order}
        self._related = {nid: [] for nid in order}
        for source, target, relation in edges:
            if source in reachable and target in reachable:
                self._links[source].append((target, relation))
                self._links[target].append((source, relation))
                if relation == "回望":
                    self._related[source].append(target)
                    self._related[target].append(source)
        self._events = [n for n in self._nodes.values() if n.get("node_type") == "EVENT"]
        self._events.sort(key=lambda n: n.get("attributes", {}).get("date", ""))
        self._topics = {}
        for node in self._nodes.values():
            topic = (node.get("attributes") or {}).get("topic")
            if isinstance(topic, str) and topic in {name for name, _ in _TOPICS} | {"youth"}:
                self._topics[topic] = node

    @staticmethod
    def _summary(node):
        attrs = node.get("attributes") or {}
        return attrs.get("summary", "")

    @staticmethod
    def _follow(node):
        return (node.get("attributes") or {}).get("follow", "")

    def _linked_names(self, node_id):
        names = []
        for other, _rel in self._links.get(node_id, ()):
            node = self._nodes.get(other)
            if node is None:
                continue
            attrs = node.get("attributes") or {}
            role = attrs.get("role", "")
            names.append((role + " " if role else "") + node.get("canonical_name", ""))
        return names

    @staticmethod
    def _era_in(text):
        for era, words in _ERA_WORDS:
            if any(word in text for word in words):
                return era
        return None

    def _node_score(self, node, text, grams):
        attrs = node.get("attributes") or {}
        name = node.get("canonical_name", "")
        score = 0
        for label in [name] + list(node.get("aliases") or []):
            if isinstance(label, str) and len(label) >= 2 and label in text:
                score += 60 + len(label) * 3
        if node.get("node_type") == "EVENT":
            title = attrs.get("era", "") + " " + name
            score += 8 * len(_grams(title) & grams)
            score += 3 * len(_grams(attrs.get("summary", "")) & grams)
            year = attrs.get("date", "")[:4]
            if year and year in text:
                score += 50
            era = attrs.get("era", "")
            if era and (era in text or self._era_in(text) == era):
                score += 25
            for linked in self._linked_names(node.get("node_id", "")):
                for part in linked.split():
                    if len(part) >= 2 and part in text:
                        score += 20
        else:
            summary = attrs.get("summary", "")
            if summary:
                score += 3 * len(_grams(summary) & grams)
        return score

    def _search_best(self, text, exclude_event=None):
        if not self._nodes:
            return None, None
        grams = _grams(text)
        best = None
        for node in self._nodes.values():
            if node.get("node_id") == exclude_event:
                continue
            score = self._node_score(node, text, grams)
            if score <= 0:
                continue
            if node.get("node_type") != "EVENT" and not self._summary(node) and not (node.get("attributes") or {}).get("follow"):
                score -= 15
            if best is None or score > best[0]:
                best = (score, node)
        if best is None or best[0] < 8:
            return None, None
        return best

    def _search(self, text, exclude_event=None, minimum=8):
        score, node = self._search_best(text, exclude_event)
        return node if node is not None and score >= minimum else None

    def _event_reply(self, node):
        self.last_event = node.get("node_id")
        summary = self._summary(node)
        follow = self._follow(node)
        return summary + follow if follow else summary

    def _describe(self, node):
        if node.get("node_type") == "EVENT":
            return self._event_reply(node)
        self.last_event = None
        summary = self._summary(node)
        if summary:
            return summary + self._follow(node)
        name = node.get("canonical_name", "")
        attrs = node.get("attributes") or {}
        role = attrs.get("role", "")
        lead = "您%s叫%s。" % (role, name) if role and role != "本人" else (name + "。")
        linked = [self._nodes[nid] for nid, _rel in self._links.get(node.get("node_id", ""), ())
                  if self._nodes.get(nid, {}).get("node_type") == "EVENT"]
        linked.sort(key=lambda n: (n.get("attributes") or {}).get("date", ""))
        if linked:
            event = linked[-1]
            return lead + self._summary(event) + self._follow(event)
        return lead if lead != "。" else None

    def _continue(self, text):
        if self.last_event:
            current = self._nodes.get(self.last_event)
            candidates = list(self._related.get(self.last_event, []))
            if current is not None:
                era = (current.get("attributes") or {}).get("era")
                same = [e.get("node_id") for e in self._events
                        if e.get("node_id") != self.last_event and (e.get("attributes") or {}).get("era") == era]
                candidates += same
            for nid in candidates:
                node = self._nodes.get(nid)
                if node is not None and node.get("node_type") == "EVENT":
                    return self._event_reply(node)
        topic = _NEXT_TOPIC.get(self.last_topic or self.previous or "", "work")
        node = self._topics.get(topic)
        if node is not None:
            self.last_topic = topic
            self.previous = topic
            return self._event_reply(node) if node.get("node_type") == "EVENT" else (
                self._summary(node) + self._follow(node))
        return None

    def answer(self, said, today=None):
        marker = self.directory / "enabled"
        if not marker.is_file():
            return None
        text = re.sub(r"[\s，。！？、,.!?]", "", said)
        if not text:
            return None
        today = today or date.today()
        last = self.previous if time.monotonic() < self.until else None
        if _URGENT.search(text):
            return "请马上呼叫急救，让身边的人来帮忙，不要勉强起身。"
        if _NAV_PREFIX.search(text):
            self.previous = None
            self.last_event = None
            self.last_topic = None
            return None
        self._load()
        if not self._nodes:
            return None
        topic = None
        for name, pattern in _TOPICS:
            if pattern.search(text):
                topic = name
                break
        if topic is None and (last or self.last_event) and _CONTINUE.search(text):
            reply = self._continue(text)
            self.previous, self.until = self.last_topic or last, time.monotonic() + 180
            if reply:
                return reply
        if topic is None and re.search(r"聊聊|陪我|说说话|寂寞", text):
            topic = "hobby"
        if topic is not None:
            self.previous, self.until = topic, time.monotonic() + 180
            self.last_topic = topic
            if topic in ("fall", "outing"):
                event = self._topics.get("fall")
                event_attrs = (event or {}).get("attributes") or {}
                yesterday = today - timedelta(days=1)
                if event and event_attrs.get("date") == yesterday.isoformat():
                    return "您昨天不小心摔了一跤。今天先在家休息吧。要是还疼或不舒服，请尽快就医。"
                if topic == "outing":
                    return "今天想在家做点针线活，还是和老伴一起散散步？"
                if event and "昨天" not in text and event_attrs.get("date", "") <= today.isoformat():
                    day = date.fromisoformat(event_attrs["date"])
                    return f"记录里，您在{day.month}月{day.day}日摔了一跤。您现在感觉怎么样？"
                return "这一天我没有找到相关记录。您愿意跟我说说吗。"
            node = self._topics.get(topic)
            if node is not None:
                # 话语里带有更具体的往事线索时优先匹配对应回忆
                specific = self._search(text, minimum=30)
                if specific is not None and specific.get("node_type") == "EVENT":
                    return self._event_reply(specific)
                if node.get("node_type") == "EVENT":
                    return self._event_reply(node)
                reply = self._summary(node) + self._follow(node)
                self.last_event = None
                return reply
            # 话题节点不在图谱中时继续尝试关键词检索
        node = self._search(text, exclude_event=self.last_event if _CONTINUE.search(text) else None)
        if node is None and _STORY_ASK.search(text):
            era = self._era_in(text)
            if era:
                same = [e for e in self._events if (e.get("attributes") or {}).get("era") == era]
                if same:
                    node = same[-1]
        if node is not None:
            self.previous, self.until = None, time.monotonic() + 180
            return self._describe(node)
        return None

    def context(self, said, limit=3):
        """为在线对话模型补充与当前话语相关的人生档案要点"""
        marker = self.directory / "enabled"
        if not marker.is_file():
            return []
        try:
            self._load()
        except Exception:
            return []
        if not self._nodes:
            return []
        text = re.sub(r"[\s，。！？、,.!?]", "", said or "")
        grams = _grams(text) if text else set()
        scored = []
        for node in self._nodes.values():
            attrs = node.get("attributes") or {}
            summary = attrs.get("summary")
            if not summary:
                continue
            score = self._node_score(node, text, grams) if text else 0
            if score > 0:
                scored.append((score, attrs.get("date", ""), node.get("canonical_name", ""), summary))
        if not scored:
            return []
        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        seen, lines = set(), []
        for _score, _date, name, summary in scored:
            if summary in seen:
                continue
            seen.add(summary)
            lines.append(name + "：" + summary)
            if len(lines) >= limit:
                break
        return lines

    def profile_summary(self, limit=6):
        """供实时语音对话系统提示词使用的基础档案摘要"""
        marker = self.directory / "enabled"
        if not marker.is_file():
            return []
        try:
            self._load()
        except Exception:
            return []
        lines = []
        for topic in ("profile", "home", "family", "work", "abacus", "hobby", "walk"):
            node = self._topics.get(topic)
            if node is not None and self._summary(node):
                lines.append(self._summary(node))
            if len(lines) >= limit:
                break
        return lines


companion = Companion()
