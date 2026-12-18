"""Prospective CPU replay of the frozen joint model and fixed dispatch rules."""
from pathlib import Path
import json, torch, hashlib, time
from joint import setup,predict
from dispatch import route
torch.set_num_threads(2)
bundle=setup("artifacts")
rows=list(map(json.loads,Path("challenge.jsonl").read_text("utf8").splitlines()))
start=time.monotonic()
out=[]
for i in range(0,len(rows),8):
    batch=rows[i:i+8]
    preds=predict(bundle,[x["text"] for x in batch])
    for r,p in zip(batch,preds):
        out.append({"text":r["text"],"raw":p,"guard":route(r["text"],p)})
    print("batch",len(out),round(time.monotonic()-start,1))
Path("prospective.json").write_text(json.dumps(out,ensure_ascii=False))
print("CPU-DONE",len(out),hashlib.sha256(Path("prospective.json").read_bytes()).hexdigest())
