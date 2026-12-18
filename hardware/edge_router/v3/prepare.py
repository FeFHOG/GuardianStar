import json,unicodedata,random,tomllib,re
from collections import Counter,defaultdict
from pathlib import Path
def norm(t):return "".join(c for c in unicodedata.normalize("NFKC",t).lower() if not c.isspace() and not unicodedata.category(c).startswith("P"))
def data(n):return [json.loads(s) for s in Path(n+".jsonl").read_text("utf8").splitlines() if s.strip()]
def write(n,a):Path(n+".jsonl").write_text("".join(json.dumps(r,ensure_ascii=False)+"\n" for r in a),encoding="utf8")
schema=tomllib.loads(Path("../../voice/applications.toml").read_text("utf8"))
def check(x):
    y,s,t=x['label'],x['slots'],x['text']
    assert y in {*schema,"CLARIFY","UNSUPPORTED"} and len(t)<=128
    fields=schema.get(y,{}).get('slots',{})
    assert s.keys()<=fields.keys()
    for k,spec in fields.items():
        if spec.get('required') or 'default' in spec:assert k in s
        if k in s:assert s[k] and s[k] in spec.get("values",t)
    assert "<|" not in t
def template(x):
    t=x["text"]
    for k,v in sorted(x["slots"].items(),key=lambda p:-len(p[1])):
        if not k.endswith("_type"):t=t.replace(v,"FIELD"+k)
    return norm(t)
if __name__=="__main__":
    test=data("test")
    assert len({norm(x["text"]) for x in test})==len(test)==160
    legacy={norm(x["text"]) for x in data("../v2/train")+data("../v2/blind")+data("../v2/challenge")+data("../v2/old")}
    print("cross-v2",[(i,x['label']) for i,x in enumerate(test) if norm(x["text"]) in legacy])
    for i,x in enumerate(test):
        try:check(x)
        except Exception:print("test",i,x["label"]);raise
    blocked={norm(x['text']) for x in test+data("../v2/blind")+data("../v2/challenge")+data("../v2/old")}
    held={template(x) for x in test if x["slots"]}
    keep={}
    for x in data("messages")+data("extra")+data("../v2/train"):
        try:check(x)
        except Exception:print("train error",x);raise
        k=norm(x['text'])
        if k in blocked or template(x) in held:continue
        if k in keep and keep[k]["label"]!=x["label"]:print("conflict",x);continue
        keep.setdefault(k,x)
    rng=random.Random(42)
    by=defaultdict(lambda:defaultdict(list))
    for x in keep.values():by[x["label"]][template(x)].append(x)
    train=[];dev=[]
    for lab,groups in by.items():
        keys=sorted(groups)
        rng.shuffle(keys)
        goal=round(.1*sum(map(len,groups.values())))
        n=0
        for k in keys:
            if n<goal:dev+=groups[k];n+=len(groups[k])
            else:train+=groups[k]
    for n,items in [("train",train),("dev",dev),("test",test)]:
        print(n,len(items),Counter(x['label'] for x in items))
        if n!="test":rng.shuffle(items);write(n,items)
