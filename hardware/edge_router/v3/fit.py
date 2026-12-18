from network import *
import random,time,sys,hashlib,shutil,transformers

def read(name):return [json.loads(x) for x in Path(name+".jsonl").read_text("utf8").splitlines()]
def dump(path,x):path.write_text(json.dumps(x,ensure_ascii=False),encoding="utf8")
def select(b,i):return tuple(t[i] for t in b)
def targets(rows):
    labels=torch.tensor([LABELS.index(x["label"]) for x in rows])
    pos=torch.full((len(rows),6,2),-100,dtype=torch.long)
    modes=torch.zeros(len(rows),2)
    for i,r in enumerate(rows):
        for k in FIELDS[labels[i].item()]:
            s=r["slots"].get(KEYS[k])
            if s is None:pos[i,k]=0;continue
            a=r["text"].rindex(s) if k==5 else r["text"].index(s)
            pos[i,k,0]=a+1
            pos[i,k,1]=a+len(s)
        modes[i,0]=int(r["slots"].get("msg_type")=="text")
        modes[i,1]=int(r["slots"].get("call_type")=="video")
    return labels.to(DEVICE),pos.to(DEVICE),modes.to(DEVICE)

@torch.no_grad()
def predictions(net,features,rows,start):
    net.eval()
    ret=[]
    for j in range(0,len(rows),64):
        texts=rows[j:j+64]
        b=select(features,slice(start+j,start+j+len(texts)))
        y=[x.cpu() for x in net(b)]
        ret.extend(decode(row["text"],*p) for row,p in zip(texts,zip(*y)))
    return ret

def score(rows,ps):
    assert len(rows)==len(ps)
    return (sum(r["label"]==p["label"] for r,p in zip(rows,ps)),
            sum(r["label"]==p["label"] and p["slots"]==r["slots"] for r,p in zip(rows,ps)))

def utility(dev,preds,t):
    total=0
    for x,p in zip(dev,preds):
        y=gate(x["text"],p,t)
        if y in LABELS[:6]:
            total+=1 if y==x["label"] and p["slots"]==x["slots"] else -3
    return total

def train_one(key):
    out=Path("runs")/key
    out.mkdir(exist_ok=True,parents=True)
    random.seed(42);torch.manual_seed(42)
    train,dev,test=map(read,("train","dev","test"))
    rows=train+dev+test
    print("START",key,len(train),len(dev),len(test),torch.cuda.get_device_name())
    tok,base=get_base(key)
    print("loaded",key,base.config.hidden_size)
    start=time.monotonic()
    feat=cache(tok,base,[r["text"] for r in rows])
    cached=time.monotonic()-start
    torch.manual_seed(42)
    net=SpanRouter(base).to(DEVICE)
    low=[v for k,v in net.named_parameters() if v.requires_grad and k.startswith("last.")]
    heads=[v for k,v in net.named_parameters() if v.requires_grad and not k.startswith("last.")]
    opt=torch.optim.AdamW([{"params":low,"lr":.0006},{"params":heads,"lr":.002}])
    label,pos,modes=targets(train)
    hist=[]
    best=-1
    for epoch in range(8):
        if epoch==5:
            for g in opt.param_groups:g["lr"]*=.35
        net.train()
        losses=[]
        for i in torch.randperm(len(train),device=DEVICE).split(48):
            y=label[i]
            a,t,e=net(select(feat,i))
            L1=F.cross_entropy(a,y)
            L2=F.cross_entropy(e.flatten(0,2),pos[i].flatten(),ignore_index=-100,reduction="sum")/(pos[i]!=-100).sum().clamp_min(1)
            mask=torch.stack([y==3,y==4],1)
            L3=(F.binary_cross_entropy_with_logits(t,modes[i],reduction="none")*mask).sum()/mask.sum().clamp_min(1)
            loss=L1+L2+.35*L3
            opt.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(low+heads,1.,error_if_nonfinite=True)
            opt.step()
            losses.append([v.item() for v in (L1,L2,L3)])
        pred=predictions(net,feat,dev,len(train))
        intent,joint=score(dev,pred)
        hist.append(dict(loss=torch.tensor(losses).mean(0).tolist(),dev_intent=intent,dev_joint=joint))
        print(key,"epoch",epoch+1,intent,joint,round(time.monotonic()-start,2),flush=True)
        if joint>best:
            best=joint;selected=epoch+1
            save_file(net.trainable(),str(out/"trainable.safetensors"))
    net.restore(load_file(str(out/"trainable.safetensors")))
    d=predictions(net,feat,dev,len(train))
    scores={t:utility(dev,d,t) for t in [0,.3,.45,.6,.7,.8,.9,.95]}
    threshold=max(scores,key=lambda t:(scores[t],t))
    meta=dict(key=key,base=BASES[key][0],revision=BASES[key][1],history=hist,epoch=selected,
        threshold=threshold,dev_utility=scores,device=torch.cuda.get_device_name(),cached_s=cached,
        elapsed_s=time.monotonic()-start,torch=torch.__version__,transformers=transformers.__version__,
        lora=sum(p.numel() for p in low),head=sum(p.numel() for p in heads))
    dump(out/"model.json",meta)
    dump(out/"dev.json",d)
    p=predictions(net,feat,test,len(train)+len(dev))
    for x,r in zip(test,p):r["guard"]=gate(x["text"],r,threshold)
    dump(out/"test.json",p)
    print("RESULT",key,score(test,p),"best",selected,"threshold",threshold)
    print("PACK",shutil.make_archive(key,"zip",out))

if __name__=="__main__":train_one(sys.argv[1])
