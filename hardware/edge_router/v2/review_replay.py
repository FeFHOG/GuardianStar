"""Post hoc review only. Never substitute these numbers for prospective scores."""
from simulate import simulate, ROOT
import json

for path in ["blind","challenge"]:
    rows=json.loads((ROOT/(path+"-pairs.json")).read_text("utf8"))
    reviewed=[]
    for r in rows:
        gold=r["gold"]
        raw=r.get("raw",r.get("v2"))
        y=simulate(gold["text"],raw)
        exact=gold["label"]==(y["intent"] or y["status"].upper()) and gold["slots"]==y["slots"]
        reviewed.append(dict(text=gold["text"],output=y,exact=exact))
    (ROOT/(path+"-review.json")).write_text(json.dumps(reviewed,ensure_ascii=False,indent=2),encoding="utf8")
    candidates=[r for r in reviewed if r["output"]["queue"]]
    print(path,len(rows),sum(r["exact"] for r in reviewed),len(candidates),sum(r["exact"] for r in candidates))
    if path=="challenge":assert reviewed[67]["output"]["queue"] is None
