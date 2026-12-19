"""V3: frozen prefix, last-block LoRA and character span decoder."""
import json, math, os
from pathlib import Path
import torch
from torch import nn
from torch.nn import functional as F
from transformers import AutoTokenizer, Qwen2ForCausalLM, Qwen3_5ForCausalLM
from safetensors.torch import load_file,save_file

BASES={
 "q25":("Qwen/Qwen2.5-0.5B-Instruct","7ae557604adf67be50417f59c2c2f167def9a775",Qwen2ForCausalLM),
 "q35":("Qwen/Qwen3.5-0.8B","2fc06364715b967f1860aea9cf38778875588b17",Qwen3_5ForCausalLM)}
LABELS="NAV_HOME NAV_DESTINATION BUS_QUERY MSG_CONTACT CALL_CONTACT COMPANION_CHAT CLARIFY UNSUPPORTED".split()
KEYS="destination line_name station_name direction target_name content".split()
FIELDS=[[],[0],[1,2,3],[4,5],[4],[],[],[]]
DEVICE="cuda" if torch.cuda.is_available() else "cpu"

class Delta(nn.Module):
    def __init__(self,w):
        super().__init__()
        self.w=w
        self.A=nn.Linear(w.in_features,8,bias=False)
        self.B=nn.Linear(8,w.out_features,bias=False)
        nn.init.zeros_(self.B.weight)
    def forward(self,x):
        return self.w(x)+2*self.B(self.A(x))

class SpanRouter(nn.Module):
    def __init__(self,backbone):
        super().__init__()
        self.last=backbone.layers[-1].float()
        self.norm=backbone.norm.float()
        self.rotary=backbone.rotary_emb
        att=self.last.self_attn
        att.q_proj=Delta(att.q_proj)
        att.v_proj=Delta(att.v_proj)
        h=backbone.config.hidden_size
        self.char=nn.Sequential(nn.LayerNorm(2*h),nn.Linear(2*h,96),nn.GELU(),nn.Dropout(.1))
        self.context=nn.GRU(100,64,batch_first=True,bidirectional=True)
        self.probe=nn.Linear(128,12)
        self.sentence=nn.Sequential(nn.LayerNorm(h+128),nn.Dropout(.1),nn.Linear(h+128,22))

    def forward(self,b):
        mid,pre,align,features,last,length=b
        batch,width=pre.shape[:2]
        pos=torch.arange(width,device=pre.device)[None].expand(batch,-1)
        h=pre.float()
        emb=self.rotary(h,pos)
        mask=h.new_full((width,width),float("-inf")).triu(1)[None,None]
        h=self.norm(self.last(h,position_embeddings=emb,attention_mask=mask))
        idx=torch.arange(batch,device=h.device)
        a=idx[:,None]
        x=self.char(torch.cat((mid[a,align].float(),h[a,align]),-1))
        x=torch.cat([x,features],-1)
        pack=nn.utils.rnn.pack_padded_sequence(x,length.cpu(),batch_first=True,enforce_sorted=False)
        sequence,final=self.context(pack)
        context,_=nn.utils.rnn.pad_packed_sequence(sequence,batch_first=True,total_length=x.shape[1])
        sent=self.sentence(torch.cat([h[idx,last],final[0],final[1]],-1))
        logits=self.probe(context)
        padding=torch.arange(x.shape[1],device=h.device)[None]>=length[:,None]
        logits=logits.masked_fill(padding[:,:,None],-1e4)
        logits=torch.cat((sent[:,None,10:],logits),1).transpose(1,2)
        return sent[:,:8],sent[:,8:10],logits.reshape(batch,6,2,-1)

    def trainable(self):
        return {n:p.detach().cpu().contiguous().clone() for n,p in self.named_parameters() if p.requires_grad}

    def restore(self,state):
        assert set(state)=={n for n,p in self.named_parameters() if p.requires_grad}
        self.load_state_dict(state,strict=False)

def get_base(key):
    name,rev,cls=BASES[key]
    local=os.environ.get("GUARDIAN_BASE_DIR")
    src=local if local and Path(local).is_dir() else name
    kw={} if src!=name else {"revision":rev}
    tok=AutoTokenizer.from_pretrained(src,padding_side="right",**kw)
    if tok.pad_token_id is None:tok.pad_token=tok.eos_token
    full,info=cls.from_pretrained(src,dtype=torch.float16 if DEVICE=="cuda" else torch.float32,
        attn_implementation="sdpa",output_loading_info=True,**kw)
    missing=[x for x in info["missing_keys"] if not x.startswith("lm_head")]
    assert not missing,missing[:5]
    m=full.model.to(DEVICE).eval().requires_grad_(False)
    assert len(m.layers)==24
    return tok,m

@torch.no_grad()
def cache(tok,base,texts,batch_size=48):
    # Right padding, causal model. Stop before layer 24 by temporarily omitting it.
    assert all(0<len(t)<=128 and "<|" not in t for t in texts)
    enc=tok([t+"。意图：" for t in texts],return_offsets_mapping=True,add_special_tokens=False,
            padding=True,return_tensors="pt")
    n=len(texts)
    lengths=torch.tensor(list(map(len,texts)))
    c=int(lengths.max())
    align=torch.zeros(n,c,dtype=torch.long)
    features=torch.zeros(n,c,4)
    for i,(text,off) in enumerate(zip(texts,enc.offset_mapping.tolist())):
        for j,(a,b) in enumerate(off):
            for k in range(a,min(b,len(text))):
                align[i,k]=j
                features[i,k]=torch.tensor([a==k,k==b-1,text[k].isdigit(),text[k] in "，。？！、：,.:?!"])
    parts=[]
    state={}
    def grab(name):
        def hook(mod,args,out):
            state[name]=out[0] if isinstance(out,tuple) else out
        return hook
    hooks=[base.layers[i].register_forward_hook(grab(name)) for i,name in [(9,"mid"),(22,"pre")]]
    last=base.layers[-1]
    base.layers=base.layers[:-1]
    try:
        for i in range(0,n,batch_size):
            ids=enc.input_ids[i:i+batch_size].to(DEVICE)
            # No left padding, valid positions cannot attend future pads.
            base(input_ids=ids,use_cache=False)
            assert torch.isfinite(state["pre"]).all(),"nonfinite prefix"
            parts.append((state["mid"].clone(),state["pre"].clone()))
            if i and i%(10*batch_size)==0: print("cached",i,n,flush=True)
    finally:
        base.layers.append(last)
        for hook in hooks:hook.remove()
    return (torch.cat([p[0] for p in parts]),torch.cat([p[1] for p in parts]),
            align.to(DEVICE),features.to(DEVICE),(enc.attention_mask.sum(1)-1).to(DEVICE),lengths.to(DEVICE))

def decode(text,route,mode,edges):
    prob=route.softmax(-1)
    label=int(prob.argmax())
    confidence=float(prob.max())
    slots={}
    invalid=False
    for k in FIELDS[label]:
        a,b=edges[k].softmax(-1)
        start,end=int(a.argmax()),int(b.argmax())
        confidence=min(confidence,float(a[start]),float(b[end]))
        if start==end==0 and k in (2,3):continue
        if not (1<=start<=end<=len(text)):
            invalid=True
            continue
        slots[KEYS[k]]=text[start-1:end]
    if label in (3,4):
        c=float(mode[label-3].sigmoid())
        confidence=min(confidence,max(c,1-c))
        if label==3:slots["msg_type"]="text" if c>.5 else "voice"
        else:slots["call_type"]="video" if c>.5 else "audio"
    return dict(label=LABELS[label],slots=slots,score=confidence,intent_score=float(prob.max()),invalid=invalid)

def gate(text,p,threshold):
    import re
    label=p["label"]
    if label in LABELS[6:]:return label
    if p["invalid"] or p["score"]<threshold:return "CLARIFY"
    if re.search(r"^(?:请|先|麻烦|你|帮我)*(?:取消|停止|撤销|不用|不要|别|不必)",text):return "CLARIFY"
    if re.search("然后|顺便|同时|或者|还是|[，,]再(?:给|查|拨|带|开|帮|发|打)",text):return "CLARIFY"
    s=p["slots"]
    if s.get("target_name") in ("他","她","那个人","他们","我","你"):return "CLARIFY"
    if label=="MSG_CONTACT":
        body=s["content"]
        q=re.findall('[“「"]([^”」"]+)[”」"]',text)
        if q and q!=[body]:return "CLARIFY"
        if re.search("(?:不|别|没|不要|不用|不必)$",text[:text.index(body)]):return "CLARIFY"
    return label

def load_bundle(directory):
    p=Path(directory)
    meta=json.loads((p/"model.json").read_text("utf8"))
    tok,m=get_base(meta["key"])
    net=SpanRouter(m).to(DEVICE).eval()
    net.restore(load_file(str(p/"trainable.safetensors")))
    return tok,m,net,meta["threshold"]

@torch.no_grad()
def infer(bundle,texts):
    tok,m,net,t=bundle
    vals=[x.cpu() for x in net(cache(tok,m,texts))]
    result=[]
    for s,args in zip(texts,zip(*vals)):
        p=decode(s,*args)
        decision=gate(s,p,t)
        result.append(dict(intent=decision,slots=p["slots"] if decision in LABELS[:6] else {},
                           score=p["score"],requires_review=decision in LABELS[:6]))
    return result

if __name__=="__main__":
    import sys
    print(json.dumps(infer(load_bundle(sys.argv[1]),sys.argv[2:]),ensure_ascii=False,indent=2))
