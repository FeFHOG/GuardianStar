import json,sys,zipfile,hashlib
from pathlib import Path
p=Path("gs-v2.zip")
assert hashlib.sha256(p.read_bytes()).hexdigest()=="cbe4377a8c220880d5fe5075acb015a1a6dc1679fc17bbd04f5d990b0ee05657"
with zipfile.ZipFile(p) as z:
    for f in ["joint.py","adapter/adapter_model.safetensors","adapter/adapter_config.json","heads.safetensors"]:
        z.extract(f,"frozen-v2")
sys.path.insert(0,"frozen-v2")
from joint import setup,predict
bundle=setup("frozen-v2")
rows=[json.loads(x) for x in Path("test.jsonl").read_text("utf8").splitlines()]
out=[]
for j in range(0,len(rows),32):
    out+=predict(bundle,[x["text"] for x in rows[j:j+32]])
Path("v2-test.json").write_text(json.dumps(out,ensure_ascii=False))
print("V2-OK",len(out))
