from router import load,scores,LABELS
import json,torch
from pathlib import Path
rows=[json.loads(x) for x in Path("blind.jsonl").read_text("utf8").splitlines()]
for name,path in [("base",None),("v1","adapter")]:
    tok,model=load(path)
    with torch.inference_mode():
        probs=torch.cat([scores(model,tok,[x["text"] for x in rows[i:i+24]]).softmax(-1).cpu() for i in range(0,len(rows),24)])
    pred=[LABELS[i] for i in probs.argmax(-1).tolist()]
    print(name,sum(x["label"]==p for x,p in zip(rows,pred)), "".join("ABCDEFGH"[LABELS.index(x)] for x in pred))
    del model
