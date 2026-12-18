"""Re-score the three fixed outputs with the Python standard library."""
import json, math, hashlib, zipfile
from pathlib import Path
from collections import Counter

if __name__ == "__main__":
    blob=Path("v3.zip").read_bytes()
    assert hashlib.sha256(blob).hexdigest()==Path("SHA256").read_text().strip()
    with zipfile.ZipFile("v3.zip") as z:
        assert z.testzip() is None
        preds=[json.loads(z.read(f)) for f in ["v2-test.json","q25/test.json","q35/test.json"]]
    rows=[json.loads(l) for l in Path("test.jsonl").read_text("utf8").splitlines()]
    assert all(len(p)==len(rows)==160 for p in preds)
    scores={}
    hits=[]
    for key,ps in zip(["V2","q25","q35"],preds):
        ok=[p['label']==r['label'] for r,p in zip(rows,ps)]
        joint=[a and r["slots"]==p["slots"] for a,r,p in zip(ok,rows,ps)]
        hits.append(joint)
        cand=[p.get('decision')=='candidate' if key=='V2' else p['guard'] not in ('CLARIFY','UNSUPPORTED') for p in ps]
        errors=[i+1 for i,(c,j) in enumerate(zip(cand,joint)) if c and not j]
        scores[key]=dict(intent=sum(ok),joint=sum(joint),candidate=sum(cand),bad=errors,
            by_class={label:[sum(x for r,x in zip(rows,v) if r['label']==label) for v in (ok,joint)] for label in dict.fromkeys(r['label'] for r in rows)})
    for i,j in [(1,2),(1,0)]:
        a,b=hits[i],hits[j]
        x=sum(m and not n for m,n in zip(a,b))
        y=sum(n and not m for m,n in zip(a,b))
        p=min(1,2*sum(math.comb(x+y,k) for k in range(min(x,y)+1))/2**(x+y))
        scores[str((i,j))]=dict(first_only=x,second_only=y,p=p)
    out=json.dumps(scores,ensure_ascii=False,indent=2)
    Path("report.json").write_text(out,encoding="utf8")
    print(json.dumps(scores))
