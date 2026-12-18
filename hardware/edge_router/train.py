import json, random, time, hashlib, shutil
from pathlib import Path
import torch, transformers, peft
from peft import LoraConfig, get_peft_model
from router import LABELS, BASE, REV, load, scores

assert torch.cuda.is_available(), "请选择 GPU，再运行"
torch.manual_seed(42)
random.seed(42)
out = Path("guardian-router")
out.mkdir(exist_ok=True)
def data(name):
    rows = [json.loads(line) for line in Path(name+".jsonl").read_text(encoding="utf8").splitlines()]
    assert set(x["label"] for x in rows)==set(LABELS)
    return rows
train, test = data("train"), data("test")
assert len(set(x["text"] for x in train+test)) == len(train)+len(test)
report = dict(model=BASE, revision=REV, gpu=torch.cuda.get_device_name(), train=len(train), test=len(test),
              torch=torch.__version__, transformers=transformers.__version__, peft=peft.__version__,
              data_sha256={k:hashlib.sha256(Path(k).read_bytes()).hexdigest() for k in ["train.jsonl","test.jsonl"]})
print(report, flush=True)
tok, model = load()
def batches(rows, size=24):
    for i in range(0,len(rows),size):
        batch=rows[i:i+size]
        yield [x["text"] for x in batch], torch.tensor([LABELS.index(x["label"]) for x in batch],device="cuda")

@torch.inference_mode()
def evaluate(name):
    model.eval()
    probs = torch.cat([scores(model,tok,x).softmax(-1).cpu() for x,y in batches(test)])
    cm = torch.zeros(8,8,dtype=torch.long)
    results=[]
    for row, p in zip(test, probs):
        a,b=LABELS.index(row["label"]),int(p.argmax())
        cm[a,b]+=1
        results.append(dict(**row, prediction=LABELS[b], prob=p.tolist()))
    acc=cm.trace().item()/len(test)
    macro=(2*cm.diag()/(cm.sum(0)+cm.sum(1)).clamp_min(1)).mean().item()
    report[name]=dict(acc=acc, macro_f1=macro, confusion=cm.tolist(), false_dispatch=int(cm[6:,:6].sum()))
    (out/(name+".json")).write_text(json.dumps(results,ensure_ascii=False,indent=1))
    print(name, report[name], flush=True)
    return probs.argmax(1)

evaluate("base")
model=get_peft_model(model, LoraConfig(task_type="CAUSAL_LM", r=8, lora_alpha=16,
                    target_modules=["q_proj","v_proj"], lora_dropout=0.05, revision=REV))
model.print_trainable_parameters()
opt=torch.optim.AdamW([p for p in model.parameters() if p.requires_grad],lr=0.00025)
scaler=torch.amp.GradScaler("cuda",enabled=model.get_input_embeddings().weight.dtype==torch.float16)
start=time.monotonic()
for epoch in range(4):
    model.train()
    random.shuffle(train)
    losses=[]
    for x,y in batches(train,16):
        opt.zero_grad(set_to_none=True)
        loss=torch.nn.functional.cross_entropy(scores(model,tok,x), y)
        scaler.scale(loss).backward()
        scaler.unscale_(opt)
        torch.nn.utils.clip_grad_norm_(model.parameters(),1.0)
        scaler.step(opt)
        scaler.update()
        losses.append(loss.item())
    print("epoch",epoch+1,"loss",round(sum(losses)/len(losses),5),flush=True)
report["train_seconds"]=time.monotonic()-start
model.save_pretrained(out/"adapter", save_embedding_layers=False)
pred=evaluate("lora")
del model,opt
torch.cuda.empty_cache()
tok,model=load(str(out/"adapter"))
assert torch.equal(pred,evaluate("reload"))
report["labels"]=LABELS
(out/"report.json").write_text(json.dumps(report,ensure_ascii=False,indent=2))
for file in ("train.py","router.py","train.jsonl","test.jsonl"):
    shutil.copy(file,out)
shutil.make_archive("GuardianStar-0.5B-LoRA","zip",out)
print("DONE",hashlib.sha256(Path("GuardianStar-0.5B-LoRA.zip").read_bytes()).hexdigest())
