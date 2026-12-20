"""Build one synthetic family archive. Import into a fresh demo DB only on explicit request."""
import argparse
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

HERE = Path(__file__).resolve().parent
PEOPLE = {
    "林秀兰":"本人", "王桂香":"母亲", "林德全":"父亲", "林海生":"弟弟", "周建国":"老伴",
    "周敏":"女儿", "陈小禾":"外孙女", "赵师傅":"信用社师父", "孙淑琴":"老同事", "刘芳":"徒弟", "许玉珍":"邻居"
}
PLACES = "胶州老家 胶州农村信用社 青岛市南区 栈桥 第三海水浴场 社区活动室 中山公园".split()
TOPICS = {"林秀兰":"profile", "青岛市南区":"home", "周建国":"family", "胶州农村信用社":"work",
          "老算盘":"abacus", "针线盒":"hobby", "信用社":"youth", "海边散步的约定":"walk",
          "在家不慎摔倒":"fall", "算盘珠子滚进茶缸":"story"}


def build():
    nodes, edges = {}, []
    def node(name, kind, **attrs):
        if name in nodes:
            raise ValueError(name)
        key = uuid5(NAMESPACE_URL, "guardianstar/demo/lin/" + name).hex
        attrs.update(synthetic=True, topic=TOPICS.get(name, key))
        aliases = [PEOPLE[name]] if name in PEOPLE else []
        if name == "胶州农村信用社":
            aliases.append("信用社")
        nodes[name] = dict(node_id=key, node_type=kind, canonical_name=name, aliases=aliases, attributes=attrs)

    def link(a, b, relation):
        x, y = nodes[a]["node_id"], nodes[b]["node_id"]
        edges.append(dict(edge_id=uuid5(NAMESPACE_URL, x + relation + y).hex,
                          source_id=x, target_id=y, relation_type=relation))

    for name, role in PEOPLE.items():
        node(name, "PERSON", role=role)
        if name != "林秀兰":
            link("林秀兰", name, role)
    for name in PLACES:
        node(name, "LOCATION")
    for name in "针线盒 老算盘 蓝布袖套 搪瓷茶缸 二八自行车 红皮账本 老相册 收音机 蓝边信封 歌本".split():
        node(name, "OBJECT")
    for name in ["童年","信用社","成家","退休","近况"]:
        node(name, "ERA_TIME")
    for name, relation in [("青岛市南区","居住在"),("胶州农村信用社","曾任职于"),("针线盒","喜欢"),("老算盘","使用"),("信用社","回忆")]:
        link("林秀兰", name, relation)
    for name, text in {
        "林秀兰":"林秀兰，1948 年出生，生活在青岛市南区。",
        "青岛市南区":"您退休后和建国在青岛市南区安家。",
        "周建国":"您的老伴叫周建国，常陪您去海边散步。",
        "胶州农村信用社":"您年轻时在胶州农村信用社工作，常用算盘记账。",
        "老算盘":"您父亲教您打算盘，后来您用它在信用社记账。",
        "针线盒":"您喜欢做针线活，针线盒是母亲给的牡丹花铁盒。",
        "信用社":"您年轻时在信用社跟赵师傅学记账，后来又教会了刘芳。"
    }.items():
        nodes[name]["attributes"]["summary"] = text
    for row in (HERE / "life_stories.txt").read_text("utf-8-sig").splitlines():
        if not row or row.startswith("#"):
            continue
        date, era, name, refs, summary, follow = row.split("|")
        node(name, "EVENT", date=date, era=era, summary=summary, follow=follow)
        link("林秀兰", name, "经历")
        link(name, era, "篇章")
        for ref in refs.split():
            link(name, ref, {"PERSON":"相关人物", "LOCATION":"相关地点", "OBJECT":"相关物件"}[nodes[ref]["node_type"]])
    for a,b in [("和淑琴聊茶缸","算盘珠子滚进茶缸"),("小禾带来相框","第一次全家看海"),
                ("旧同事重聚","新徒弟第一本账"),("新徒弟第一本账","一分钱的差错"),
                ("补好蓝布袖套","第一天坐柜台"),("一家人的秋饭","抄给小禾的饺子方子"),
                ("和弟弟通了长电话","河滩上的小石头"),("晨间的语音留言","信用社老照片"),
                ("女儿带来晚饭","在家不慎摔倒")]:
        link(a,b,"回望")
    assert len(set(e["edge_id"] for e in edges)) == len(edges)
    return dict(nodes=list(nodes.values()), edges=edges)


def install(data, directory):
    if __package__:
        from .companion import open_graph
    else:
        from companion import open_graph
    directory = Path(directory)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    if (directory / "enabled").exists():
        raise FileExistsError("已有图谱，跳过写入")
    graph = open_graph(directory)
    with graph.store.db() as db:
        if db.execute("SELECT COUNT(*) FROM kg_nodes").fetchone()[0]:
            raise FileExistsError("已有图谱，跳过写入")
    by_id = {n["node_id"]:n for n in data["nodes"]}
    # Keep each import below Graph.remember's 30-node and 40-edge caps.
    chunks = []
    for edge in data["edges"]:
        pair = {edge["source_id"], edge["target_id"]}
        if not chunks or len(chunks[-1][0] | pair) > 30 or len(chunks[-1][1]) >= 40:
            chunks.append((set(), []))
        ids, links = chunks[-1]
        ids.update(pair)
        links.append(dict(source=by_id[edge["source_id"]]["canonical_name"],
                          target=by_id[edge["target_id"]]["canonical_name"], relation=edge["relation_type"]))
    for ids, links in chunks:
        graph.remember(dict(nodes=[dict(type=n["node_type"], name=n["canonical_name"], aliases=n["aliases"],
                                       attributes=n["attributes"]) for n in (by_id[i] for i in ids)], edges=links))
    with graph.store.db() as db:
        assert db.execute("SELECT COUNT(*) FROM kg_nodes").fetchone()[0] == len(by_id)
        assert db.execute("SELECT COUNT(*) FROM kg_edges").fetchone()[0] == len(data["edges"])
        db.execute("DELETE FROM graph_changes")  # Never upload the fixture as a personal memory.
    (directory / "enabled").write_text("林秀兰", encoding="utf8")
    return graph


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--export", type=Path, help="导出图谱 JSON（家属端回忆档案）")
    parser.add_argument("--install-new", type=Path, help="安装到新的演示图谱目录")
    parser.add_argument("--export-cloud-state", type=Path,
                        help="写入云端 StatePath 对应的 .demo-graph.json 供家属端回忆页读取")
    args = parser.parse_args()
    data = build()
    if args.export:
        args.export.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    if args.export_cloud_state:
        target = Path(str(args.export_cloud_state) + ".demo-graph.json")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
        print("demo graph ->", target)
    if args.install_new:
        install(data, args.install_new)
    from collections import Counter
    print(Counter(n["node_type"] for n in data["nodes"]), len(data["edges"]))
