"""Reproduce all counts with the standard library. Run after inference."""
from pathlib import Path
from collections import Counter
from math import comb, sqrt, prod, isfinite
import json, sys, hashlib, zipfile, struct, unicodedata

D=Path(__file__).resolve().parent
def read(p):return (D/p).read_text(encoding="utf8")
def data(p):return [json.loads(x) for x in read(p+".jsonl").splitlines()]
def dump(p,r):(D/p).write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding="utf8")
def norm(s):return "".join(c for c in unicodedata.normalize("NFKC",s).lower() if not c.isspace() and not unicodedata.category(c).startswith("P"))
labels="NAV_HOME NAV_DESTINATION BUS_QUERY MSG_CONTACT CALL_CONTACT COMPANION_CHAT CLARIFY UNSUPPORTED".split()
def decode(s):return [labels["ABCDEFGH".index(c)] for c in s.strip()]
train,blind,old=map(data,["train","blind","old"])
assert len({norm(r["text"]) for r in train})==len(train)
assert not {norm(r["text"]) for r in train} & {norm(r["text"]) for r in blind+old}
assert not {norm(r["text"]) for r in data("../train")} & {norm(r["text"]) for r in blind}
assert hashlib.sha256((D/"gs-v2.zip").read_bytes()).hexdigest()==read("SHA256").strip()
with zipfile.ZipFile(D/"gs-v2.zip") as z:
    assert z.testzip() is None
    for f in ["joint.py","fit.py","blind.jsonl","train.jsonl","old.jsonl"]:
        assert z.read(f).decode().splitlines()==read(f).splitlines(),f
    for f in ["adapter/adapter_config.json","adapter/adapter_model.safetensors","heads.safetensors","regression.json","blind.json","fit.json"]:
        dest=D/"artifacts"/f
        dest.parent.mkdir(exist_ok=True,parents=True)
        b=z.read(f)
        if f.endswith(".safetensors"):
            n=struct.unpack("<Q",b[:8])[0]
            info=json.loads(b[8:8+n])
            info.pop("__metadata__",None)
            assert all(t["dtype"]=="F32" for t in info.values())
            assert all(isfinite(x) for (x,) in struct.iter_unpack("<f",b[8+n:]))
            print(f,len(info),sum(prod(t["shape"]) for t in info.values()))
        dest.write_bytes(b)

def interval(k,n):
    p=k/n
    w=1.96
    return [round(100*(p+w*w/(2*n)+s*w*sqrt(p*(1-p)/n+w*w/(4*n*n)))/(1+w*w/n),1) for s in (-1,1)]

def evaluate(rows,preds):
    assert len(rows)==len(preds)
    cm=[[0]*8 for _ in labels]
    for x,y in zip(rows,preds):cm[labels.index(x["label"])][labels.index(y)]+=1
    k=sum(cm[i][i] for i in range(8))
    return dict(n=len(rows),correct=k,ci=interval(k,len(rows)),matrix=cm,
        f1=round(sum(2*cm[i][i]/(sum(cm[i])+sum(r[i] for r in cm)) for i in range(8))/8,5),
        false=sum(sum(r[:6]) for r in cm[6:]))

def compare(rows,a,b):
    w=sum(x!=r["label"]==y for r,x,y in zip(rows,a,b))
    l=sum(x==r["label"]!=y for r,x,y in zip(rows,a,b))
    return dict(win=w,loss=l,p=min(1,2*sum(comb(w+l,k) for k in range(min(w,l)+1))/2**(w+l)))

v=json.loads(read("artifacts/blind.json"))
reg=json.loads(read("artifacts/regression.json"))
results={"train":dict(Counter(x["label"] for x in train)),"fit":json.loads(read("artifacts/fit.json"))}
for split,rows,v2 in [("blind",blind,v),("old",old,reg)]:
    preds={}
    for variant in ("base","v1"):
        if split=="blind":preds[variant]=decode(read(variant+".txt"))
        else:
            prior=json.loads(read("../artifacts/"+("base" if variant=="base" else "lora")+".json"))
            assert [x["text"] for x in prior]==[x["text"] for x in rows]
            preds[variant]=[x["prediction"] for x in prior]
    preds["v2"]=[x["label"] for x in v2]
    results[split]={k:evaluate(rows,y) for k,y in preds.items()}
    results[split]["paired"]=compare(rows,preds["v1"],preds["v2"])
    dump(split+"-pairs.json",[dict(gold=r,base=a,v1=b,v2=c) for r,a,b,c in zip(rows,preds["base"],preds["v1"],v2)])
def slotstats(pairs):
    gold=Counter((i,k,x) for i,(r,p) in enumerate(pairs) for k,x in r["slots"].items())
    pred=Counter((i,k,x) for i,(r,p) in enumerate(pairs) for k,x in p["slots"].items())
    tp=sum((gold&pred).values())
    n=len(pairs)
    exact=sum(r["label"]==p["label"] and r["slots"]==p["slots"] for r,p in pairs)
    return dict(n=n,exact=exact,ci=interval(exact,n),tp=tp,gold=len(gold),pred=len(pred),
                f1=round(2*tp/(len(gold)+len(pred)),5) if gold or pred else None)
pairs=list(zip(blind,v))
results["joint"]=slotstats(pairs)
results["required"]=slotstats([(x,y) for x,y in pairs if x["slots"]])
results["classes"]=[slotstats([(x,y) for x,y in pairs if x["label"]==l]) for l in labels]
cand=[(x,y) for x,y in pairs if y["decision"]=="candidate"]
results["candidate"]=slotstats(cand)
results["false_candidate"]=sum(x["label"] in labels[6:] for x,y in cand)
sys.path.insert(0,str(D))
from dispatch import route
for name,rows,preds in [("blind",blind,v),("old",old,reg)]:
    outputs=[route(x["text"],p) for x,p in zip(rows,preds)]
    converted=[dict(label=y["intent"] or y["status"].upper(),slots=y["slots"]) for y in outputs]
    results[name]["post"]=evaluate(rows,[y["label"] for y in converted])
    candidates=[(x,y) for x,y in zip(rows,converted) if y["label"] in labels[:6]]
    if name=="blind":
        results["post_joint"]=slotstats(list(zip(rows,converted)))
        results["post_candidate"]=slotstats(candidates)
        results["post_required"]=slotstats([(x,y) for x,y in zip(rows,converted) if x["slots"]])
        results["post_classes"]=[slotstats([(x,y) for x,y in zip(rows,converted) if x["label"]==l]) for l in labels]
    dump(name+"-dispatch.json",outputs)
if (D/"prospective.json").exists():
    for k,h in json.loads(read("frozen.json")).items():
        assert hashlib.sha256((D/k).read_bytes()).hexdigest()==h,k
    assert hashlib.sha256((D/"prospective.json").read_bytes()).hexdigest()==read("CPU-SHA256").strip()
    new=data("challenge")
    assert not {norm(r["text"]) for r in new}&{norm(r["text"]) for r in train+old+blind+data("../train")}
    assert len(set(norm(r["text"]) for r in new))==80
    raw=json.loads(read("prospective.json"))
    assert [x["text"] for x in new]==[p["text"] for p in raw]
    assert all(route(x["text"],x["raw"])==x["guard"] for x in raw)
    results["fresh"]={}
    for tag in ["raw","guard"]:
        parsed=[x["raw"] if tag=="raw" else dict(label=x["guard"]["intent"] or x["guard"]["status"].upper(),slots=x["guard"]["slots"]) for x in raw]
        pp=list(zip(new,parsed))
        selected=[(x,y) for x,y in pp if y["label"] in labels[:6]]
        results["fresh"][tag]=dict(intent=evaluate(new,[y["label"] for y in parsed]),joint=slotstats(pp),
            required=slotstats([(x,y) for x,y in pp if x["slots"]]),candidate=slotstats(selected),
            classes=[slotstats([(x,y) for x,y in pp if x["label"]==l]) for l in labels])
    corrected=new.copy()
    for patch in json.loads(read("errata.json")):
        assert new[patch["index"]]["text"]==patch["text"]
        corrected[patch["index"]]=patch
    for tag in ["raw","guard"]:
        parsed=[x["raw"] if tag=="raw" else dict(label=x["guard"]["intent"] or x["guard"]["status"].upper(),slots=x["guard"]["slots"]) for x in raw]
        results["fresh"][tag]["sensitivity"]=dict(intent=evaluate(corrected,[y["label"] for y in parsed]),joint=slotstats(list(zip(corrected,parsed))))
    dump("challenge-pairs.json",[dict(gold=r,**p) for r,p in zip(new,raw)])
dump("results.json",results)
dump("../../.."+"/docs/edge-paper/results.json",results)
for s in ["old","blind"]:
    print(s,[(k,v["correct"],v["f1"],v["false"]) for k,v in results[s].items() if k!="paired"],results[s]["paired"])
print(results["joint"],results["required"],results["candidate"],results["false_candidate"])
