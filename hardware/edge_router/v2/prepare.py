"""Combine versioned data without using held-out sentences as training examples."""
import re, json, unicodedata, collections, pathlib, tomllib
P=pathlib.Path(__file__).resolve().parent
def read(stem):
    return [json.loads(line) for line in (P/(stem+".jsonl")).read_text("utf8").splitlines()]
def norm(s):
    return "".join(c for c in unicodedata.normalize("NFKC",s).lower() if not c.isspace() and not unicodedata.category(c).startswith("P"))
schema=tomllib.loads((P/"../../voice/applications.toml").read_text("utf8"))
def audit(row):
    t,l,s=row["text"],row["label"],row["slots"]
    assert l in {*schema,"CLARIFY","UNSUPPORTED"} and 0<len(t)<=128
    fields=schema.get(l,{}).get("slots",{})
    assert s.keys()<=fields.keys(),row
    for k,v in fields.items():
        if v.get("required") or "default" in v: assert k in s,row
        if k in s:
            assert s[k] and s[k] in v.get("values",t),row
def annotate(row):
    l,t=row["label"],row["text"]
    s={}
    if l=="BUS_QUERY":
        m=re.search(r"(?:[0-9一二三四五六七八九十零]+路|快线五号)",t)
        if not m:return None
        s["line_name"]=m[0]
        if t.startswith("到城南"):s["direction"]="城南"
        if t.startswith("开往东站"):s["direction"]="东站"
    if l=="NAV_DESTINATION":
        s["destination"]=re.sub("，请带路$|的路线$|，怎么走$","",re.sub("^(带我去|帮我导航到|我想去|规划去|我要到|请把目的地设成)","",t))
    if l in ("CALL_CONTACT","MSG_CONTACT"):
        m=re.search("邻居王阿姨|外甥小张|我家小子|我家姑娘|刘大姐|女儿|儿子|老伴|张医生|孙女|小王|妹妹|李师傅|陈老师|小芳|老孟|阿明|小何|春花|外孙|爱人|小李|阿福|老李|小孙|闺女|老陈|阿珍|大姐",t)
        if not m:return None
        s["target_name"]=m[0]
        if l=="CALL_CONTACT":
            s["call_type"]="video" if "视频" in t else "audio"
        else:
            s["msg_type"]="text" if re.search("文字|短信",t) else "voice"
            s["content"]=re.sub(r"^(说一下，|说一声|捎句话：|发个消息，说|留言说|发条语音，说|带个话|捎个信儿说|讲|说|：|，)","",t[m.end():])
    return dict(**row,slots=s)

blind,old=read("blind"),read("../test")
for x in blind:audit(x)
excluded={norm(x["text"]) for x in blind+old}
assert not {norm(x["text"]) for x in read("../train")} & {norm(x["text"]) for x in blind}
merged={}
for item in read("diverse")+read("slot_train")+read("hard_train")+[annotate(x) for x in read("../train")]:
    if not item:continue
    audit(item)
    if item["slots"].get("direction","?") in item["slots"].get("station_name",""):continue
    key=norm(item["text"])
    if key not in excluded:merged.setdefault(key,item)
print(len(merged),collections.Counter(x["label"] for x in merged.values()))
(P/"train.jsonl").write_text("".join(json.dumps(x,ensure_ascii=False)+"\n" for x in merged.values()),encoding="utf8")
