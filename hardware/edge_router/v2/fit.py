from joint import *
import time, random, hashlib, shutil, itertools
from safetensors.torch import save_file

def data(name):
    return [json.loads(x) for x in Path(name+".jsonl").read_text("utf8").splitlines()]

def targets(rows):
    y=torch.tensor([LABELS.index(r["label"]) for r in rows])
    z=torch.full((len(y),max(len(r["text"]) for r in rows)),-100,dtype=torch.long)
    types=torch.zeros(len(rows),2)
    for i,r in enumerate(rows):
        t=r["text"]
        z[i,:len(t)]=0
        for key,value in r["slots"].items():
            if key not in KEYS: continue
            start=t.rindex(value) if key=="content" else t.index(value)
            end=start+len(value)
            assert not z[i,start:end].any(),r
            z[i,start:end]=KEYS.index(key)+1
        types[i,0]=r["slots"].get("msg_type")=="text"
        types[i,1]=r["slots"].get("call_type")=="video"
    return y.cuda(),z.cuda(),types.cuda()

def batches(xs,bs=32):
    for i in range(0,len(xs),bs):yield xs[i:i+bs]

def evaluate(bundle,rows):
    return [pred for b in batches(rows) for pred in predict(bundle,[r["text"] for r in b])]

def save(name,obj):
    (out/name).write_text(json.dumps(obj,ensure_ascii=False))

if __name__=="__main__":
    assert DEVICE=="cuda"
    random.seed(42)
    torch.manual_seed(42)
    train=data("train")
    old=data("old")
    blind=data("blind")
    out=Path("joint-out")
    out.mkdir(exist_ok=True)
    print("GPU",torch.cuda.get_device_name(),len(train),len(old),len(blind))
    for batch in batches(train):targets(batch)
    tok,model,heads=setup()
    params=[x for x in model.parameters() if x.requires_grad]
    print("params",sum(p.numel() for p in params),sum(p.numel() for p in heads.parameters()))
    opt=torch.optim.AdamW([{"params":params,"lr":.00018},{"params":heads.parameters(),"lr":.002}])
    scaler=torch.amp.GradScaler("cuda",init_scale=2048)
    log=[]
    start=time.monotonic()
    weights=torch.tensor([.28,1,1,1.4,1.4,1,1],device=DEVICE)
    for epoch in range(6):
        model.train()
        heads.train()
        losses=[]
        random.shuffle(train)
        if epoch==4:
            for group in opt.param_groups:group["lr"]*=.4
        for b in batches(train):
            opt.zero_grad(set_to_none=True)
            y,z,types=targets(b)
            inputs=encode(tok,[r["text"] for r in b])
            r,t,m=heads(model,inputs)
            route=nn.functional.cross_entropy(r,y)
            token=nn.functional.cross_entropy(t.transpose(1,2),z,weight=weights)
            valid=torch.stack([y==3,y==4],dim=1)
            mode=(nn.functional.binary_cross_entropy_with_logits(m,types,reduction="none")*valid).sum()/valid.sum().clamp_min(1)
            loss=route+1.4*token+.25*mode
            scaler.scale(loss).backward()
            scaler.unscale_(opt)
            torch.nn.utils.clip_grad_norm_(itertools.chain(params,heads.parameters()),1.)
            scaler.step(opt)
            scaler.update()
            losses.append([x.item() for x in [route,token,mode]])
        log.append(torch.tensor(losses).mean(0).tolist())
        print("epoch",epoch+1,log[-1],round(time.monotonic()-start,1))
    seconds=time.monotonic()-start
    model.eval()
    heads.eval()
    model.save_pretrained(out/"adapter",save_embedding_layers=False)
    save_file(heads.state_dict(),str(out/"heads.safetensors"))
    predictions=evaluate((tok,model,heads),old+blind)
    save("fit.json",dict(seconds=seconds,loss=log,torch=torch.__version__,gpu=torch.cuda.get_device_name()))
    del model,heads,opt,params
    torch.cuda.empty_cache()
    bundle=setup(out)
    reload=evaluate(bundle,old+blind)
    for a,b in zip(predictions,reload):
        assert all(a[k]==b[k] for k in ["label","slots","decision"])
    for name,rows,preds in [("regression",old,reload[:len(old)]),("blind",blind,reload[len(old):])]:
        save(name+".json",preds)
        print(name,"n",len(rows),"intent",sum(p["label"]==r["label"] for p,r in zip(preds,rows)),
              "exact",sum(p["label"]==r["label"] and p["slots"]==r.get("slots") for p,r in zip(preds,rows)))
    for name in ["joint.py","fit.py","blind.jsonl","old.jsonl","train.jsonl"]:
        shutil.copy(name,out)
    zipname=shutil.make_archive("gs-v2","zip",out)
    print("VERIFIED",hashlib.sha256(Path(zipname).read_bytes()).hexdigest())
