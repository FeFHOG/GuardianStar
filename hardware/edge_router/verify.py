"""Offline integrity and score audit. No torch or GPU required."""
from pathlib import Path
import json, zipfile, hashlib, struct, math, sys
from collections import Counter

root=Path(__file__).resolve().parent
raw=(root/"GuardianStar-0.5B-LoRA.zip").read_bytes()
digest=hashlib.sha256(raw).hexdigest()
expected=(sys.argv[1] if len(sys.argv)>1 else (root/"SHA256").read_text().strip())
assert digest == expected
with zipfile.ZipFile(root/"GuardianStar-0.5B-LoRA.zip") as z:
    assert z.testzip() is None
    report=json.loads(z.read("report.json"))
    for file in ("train.jsonl","test.jsonl","router.py","train.py"):
        assert z.read(file)==(root/file).read_bytes()
    labels=report["labels"]
    test=[json.loads(x) for x in z.read("test.jsonl").splitlines()]
    predicted=[]
    for tag in ["base","lora","reload"]:
        rows=json.loads(z.read(tag+".json"))
        assert len(rows)==len(test)
        cm=[[0]*8 for _ in range(8)]
        predicted.append([x["prediction"] for x in rows])
        for ref,row in zip(test,rows):
            assert ref==dict(text=row["text"],label=row["label"])
            p=row["prob"]
            assert len(p)==8 and abs(sum(p)-1)<1e-5 and min(p)>=0
            assert labels[p.index(max(p))]==row["prediction"]
            cm[labels.index(row["label"])][labels.index(row["prediction"])]+=1
        assert cm==report[tag]["confusion"]
        acc=sum(cm[i][i] for i in range(8))/len(rows)
        f1=sum(2*cm[i][i]/(sum(cm[i])+sum(r[i] for r in cm)) for i in range(8))/8
        errors=sum(sum(r[:6]) for r in cm[6:])
        assert abs(acc-report[tag]["acc"])<1e-6 and abs(f1-report[tag]["macro_f1"])<1e-6
        assert errors==report[tag]["false_dispatch"]
        print(tag, acc, f1, errors)
    assert predicted[1]==predicted[2]
    weights=z.read("adapter/adapter_model.safetensors")
    length=struct.unpack("<Q", weights[:8])[0]
    hdr=json.loads(weights[8:8+length])
    hdr.pop("__metadata__",None)
    assert len(hdr)==96 and sum(math.prod(v["shape"]) for v in hdr.values())==540672
    assert all(v["dtype"]=="F32" for v in hdr.values())
    assert all(math.isfinite(x) for (x,) in struct.iter_unpack("<f",weights[8+length:]))
    print(len(weights),"bytes",len(hdr),"tensors", report["train_seconds"],"seconds")
    for x in rows:
        if x["label"]!=x["prediction"]:
            print(x["text"],x["label"],x["prediction"],round(max(x["prob"]),4))
    for f in ["adapter/adapter_model.safetensors","adapter/adapter_config.json","report.json","base.json","lora.json","reload.json"]:
        target=root/"artifacts"/f
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(z.read(f))
