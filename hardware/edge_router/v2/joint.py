"""GuardianStar joint router. Candidate decisions only, never publishes."""
from pathlib import Path
import sys, json
import torch
from torch import nn
from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import PeftModel, get_peft_model, LoraConfig
from safetensors.torch import load_file

BASE="Qwen/Qwen2.5-0.5B-Instruct"
REV="7ae557604adf67be50417f59c2c2f167def9a775"
LABELS="NAV_HOME NAV_DESTINATION BUS_QUERY MSG_CONTACT CALL_CONTACT COMPANION_CHAT CLARIFY UNSUPPORTED".split()
KEYS="destination line_name station_name direction target_name content".split()
FIELDS=[[],[0],[1,2,3],[4,5],[4],[],[],[]]
DEVICE="cuda" if torch.cuda.is_available() else "cpu"


class Heads(nn.Module):
    def __init__(self):
        super().__init__()
        self.route=nn.Sequential(nn.LayerNorm(896),nn.Dropout(.1),nn.Linear(896,8))
        self.project=nn.Sequential(nn.LayerNorm(1792),nn.Linear(1792,64),nn.GELU(),nn.Dropout(.1))
        self.gru=nn.GRU(68,48,bidirectional=True,batch_first=True)
        self.tags=nn.Linear(96,7)
        self.mode=nn.Sequential(nn.LayerNorm(896),nn.Linear(896,2))

    def forward(self,model,batch):
        ids,mask,align,features,lengths=batch
        hidden=model.get_base_model().model(input_ids=ids,attention_mask=mask,
                                            output_hidden_states=True,use_cache=False).hidden_states
        i=torch.arange(len(ids),device=ids.device)
        end=hidden[-1][i,mask.sum(1)-1].float()
        char=torch.cat([h[i[:,None],align] for h in (hidden[10],hidden[-1])],-1).float()
        x=torch.cat([self.project(char),features],-1)
        packed=nn.utils.rnn.pack_padded_sequence(x,lengths,batch_first=True,enforce_sorted=False)
        states,_=self.gru(packed)
        outputs,_=nn.utils.rnn.pad_packed_sequence(states,batch_first=True)
        return self.route(end),self.tags(outputs),self.mode(end)


def encode(tok,texts):
    # Map original Unicode characters to the last subtoken covering each one.
    assert all(0<len(x)<=128 for x in texts)
    b=tok([x+"。意图：" for x in texts],padding=True,return_offsets_mapping=True,return_tensors="pt")
    width=max(map(len,texts))
    align=torch.zeros(len(texts),width,dtype=torch.long)
    features=torch.zeros(len(texts),width,4)
    for i,(text,offsets) in enumerate(zip(texts,b.offset_mapping.tolist())):
        for j,(a,z) in enumerate(offsets):
            for k in range(a,min(z,len(text))):
                align[i,k]=j
                features[i,k]=torch.tensor([k==a,k+1==z,text[k].isdigit(),text[k] in "，。！？：,.:?!、"])
    return (b.input_ids.to(DEVICE),b.attention_mask.to(DEVICE),align.to(DEVICE),
            features.to(DEVICE),[len(x) for x in texts])


def setup(path=None,base=None):
    tok=AutoTokenizer.from_pretrained(BASE,revision=REV,padding_side="right")
    if base is None:
        base=AutoModelForCausalLM.from_pretrained(BASE,revision=REV,
            dtype=torch.float16 if DEVICE=="cuda" else torch.float32).to(DEVICE)
    heads=Heads().to(DEVICE)
    if path:
        model=PeftModel.from_pretrained(base,str(Path(path)/"adapter"))
        heads.load_state_dict(load_file(str(Path(path)/"heads.safetensors")))
    else:
        model=get_peft_model(base,LoraConfig(task_type="CAUSAL_LM",r=8,lora_alpha=16,lora_dropout=.05,
            target_modules=["q_proj","v_proj"],layers_to_transform=list(range(12,24)),revision=REV))
    return tok,model.eval(),heads.eval()


def decode(text,probs,tags,mode):
    label=max(range(8),key=probs.__getitem__)
    slots={}
    invalid=False
    for k in FIELDS[label]:
        loc=[i for i,t in enumerate(tags[:len(text)]) if t==k+1]
        if not loc:
            if k not in (2,3): invalid=True
            continue
        if loc[-1]-loc[0]+1!=len(loc):
            invalid=True
            continue
        slots[KEYS[k]]=text[loc[0]:loc[-1]+1]
    if label==3: slots["msg_type"]="text" if mode[0]>0 else "voice"
    if label==4: slots["call_type"]="video" if mode[1]>0 else "audio"
    decision="clarify" if invalid or label==6 or (label<6 and max(probs)<.85) else (
             "unsupported" if label==7 else "candidate")
    return dict(label=LABELS[label],slots=slots,score=max(probs),decision=decision)


@torch.inference_mode()
def predict(bundle,texts):
    tok,model,heads=bundle
    r,t,m=heads(model,encode(tok,texts))
    return [decode(*args) for args in zip(texts,r.softmax(-1).tolist(),t.argmax(-1).tolist(),m.tolist())]


if __name__=="__main__":
    bundle=setup(sys.argv[1])
    for text in sys.argv[2:]:
        if not text.strip() or len(text)>128 or "<|" in text:
            print('{"decision":"clarify"}')
        else:
            print(json.dumps(predict(bundle,[text])[0],ensure_ascii=False))
