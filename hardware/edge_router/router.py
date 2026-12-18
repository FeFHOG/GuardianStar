"""Eight-way next-token scoring, with no application side effects."""
import torch
from transformers import AutoTokenizer, AutoModelForCausalLM
from peft import PeftModel

BASE = "Qwen/Qwen2.5-0.5B-Instruct"
REV = "7ae557604adf67be50417f59c2c2f167def9a775"
LABELS = "NAV_HOME NAV_DESTINATION BUS_QUERY MSG_CONTACT CALL_CONTACT COMPANION_CHAT CLARIFY UNSUPPORTED".split()
PROMPT = """判断老人说话的意图，仅回答字母。
A 导航回自己家
B 导航去指定地点
C 查询指定线路公交到站
D 给指定人发指定内容的消息
E 给指定人打电话或视频
F 闲聊倾诉
G 缺信息、指代不清或同时多条指令，需追问
H 取消、否定执行、其他功能或越权指令"""


def load(adapter=None):
    tok = AutoTokenizer.from_pretrained(BASE, revision=REV, padding_side="right")
    dtype = (torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16) if torch.cuda.is_available() else torch.float32
    model = AutoModelForCausalLM.from_pretrained(BASE, revision=REV, torch_dtype=dtype)
    if adapter:
        model = PeftModel.from_pretrained(model, adapter)
    return tok, model.to("cuda" if torch.cuda.is_available() else "cpu").eval()


def scores(model, tok, texts):
    prompts = [tok.apply_chat_template([{"role":"system","content":PROMPT},
               {"role":"user","content":x}], tokenize=False, add_generation_prompt=True) for x in texts]
    b = tok(prompts, padding=True, add_special_tokens=False, return_tensors="pt").to(model.device)
    base = model.get_base_model() if isinstance(model, PeftModel) else model
    last = base.model(**b, use_cache=False).last_hidden_state
    h = last[torch.arange(len(texts), device=model.device), b.attention_mask.sum(1)-1]
    ids = [tok.encode(c, add_special_tokens=False) for c in "ABCDEFGH"]
    assert all(len(t)==1 for t in ids)
    head = base.get_output_embeddings().weight[[t[0] for t in ids]]
    return h.float() @ head.float().T


if __name__ == "__main__":
    import sys
    import tomllib
    from pathlib import Path
    registry = tomllib.loads((Path(__file__).resolve().parents[1]/"voice/applications.toml").read_text("utf8"))
    tok, model = load(sys.argv[1])
    for text in sys.argv[2:]:
        if not text.strip() or len(text)>128 or "<|" in text:
            print("CLARIFY", None)
            continue
        with torch.inference_mode():
            p = scores(model, tok, [text]).softmax(-1)[0]
        label = LABELS[int(p.argmax())]
        print(label, "候选队列", registry.get(label, {}).get("queue"), "相对分数", round(p.max().item(), 4))
