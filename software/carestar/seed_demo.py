"""Luna synthetic fixture. Run explicitly once, never reseed at app startup."""
from pathlib import Path
if __package__:
    from .companion import open_graph, DEMO_DIR
else:
    from companion import open_graph, DEMO_DIR


def node(kind, name, topic, summary, follow="", **extra):
    return dict(type=kind, name=name, attributes=dict(topic=topic, summary=summary, follow=follow, **extra))


PERSON = "林秀兰"
NODES = [
    node("PERSON", PERSON, "profile", "您叫林秀兰，今年七十八岁，住在青岛市南区。", "想聊聊年轻时候的事吗？"),
    node("LOCATION", "青岛市南区", "home", "您在市南住了许多年，熟悉这里的街巷和海风。", "您最想念哪条老街？"),
    node("EVENT", "2026年12月18日跌倒", "fall", "您不小心摔了一跤。", date="2026-12-18"),
    node("PERSON", "周建国", "family", "您的老伴叫周建国。你们常一起去海边散步。", "你们最喜欢哪一段海边？"),
    node("ERA_TIME", "年轻时", "youth", "您年轻时在农村信用社工作，常和乡亲们打交道。", "还记得第一天上班吗？"),
    node("LOCATION", "胶州农村信用社", "work", "您年轻时在胶州农村信用社工作，常用算盘记账。", "还记得那颗跑丢的算盘珠吗？"),
    node("EVENT", "算盘珠子滚进茶缸", "story", "有回一颗算盘珠滚进了茶缸，大伙儿找了半天才发现。", "您还记得是谁先找到的吗？"),
    node("OBJECT", "老算盘", "abacus", "您在信用社常用算盘记账。", "当年的打算盘口诀，您还记得几句？"),
    node("OBJECT", "针线盒", "hobby", "您喜欢做针线活，针线盒里收着各色线团。", "最近又在缝什么呀？"),
    node("EVENT", "和老伴海边散步", "walk", "您常和老伴去海边走走，听听海浪声。", "你们更喜欢清早还是傍晚去？"),
]
LINKS = [(0,1,"居住在"),(0,2,"经历"),(0,3,"配偶"),(0,4,"回忆"),(4,5,"工作于"),
         (0,5,"曾任职于"),(5,7,"使用"),(0,6,"讲过趣事"),(6,7,"涉及"),(0,8,"喜欢"),
         (0,9,"常做"),(3,9,"参与")]


def seed(directory=DEMO_DIR):
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    graph = open_graph(directory)
    with graph.store.db() as db:
        if db.execute("SELECT count(*) FROM kg_nodes").fetchone()[0]:
            raise FileExistsError("已有图谱，跳过写入")
    edges = [dict(source=NODES[i]["name"], target=NODES[j]["name"], relation=r) for i,j,r in LINKS]
    graph.remember(dict(nodes=NODES, edges=edges))
    assert len(graph.recall(PERSON)) == len(NODES)
    with graph.store.db() as db:
        assert db.execute("SELECT count(*) FROM kg_edges").fetchone()[0] == len(edges)
    (directory / "enabled").write_text(PERSON, encoding="utf8")
    return graph


if __name__ == "__main__":
    seed()
    print("demo ready", len(NODES), len(LINKS))
