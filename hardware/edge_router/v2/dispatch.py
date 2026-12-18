"""Conservative postprocessor. Never initiates calls or publishes events."""
import re
import json
import math
import tomllib
from pathlib import Path
from functools import lru_cache

ROOT=Path(__file__).resolve().parent
CANCEL=re.compile(r"^(?:(?:麻烦|请|那就|我|你|帮我|暂时|先|现在|还是|算了)[，, ]*)*(?:取消|撤销|停止|别|不用|不要|不必|不想|不需要|无需|不打算|不再)")
MULTI=re.compile(r"(?:然后|顺便|同时|接着|并且|[，,；;。]再|还是|或者|另外|还要|再帮我).{0,10}(?:拨|打给|打个?电话|发|通知|联系|查|导航|找.{0,2}路|带我|送我|回家|告诉)")
SUFFIX=re.compile(r"[，,]\s*((?:用)?(?:文字|语音|短信)发(?:过去|给.{1,6})?|发(?:个|条|段)?(?:语音|文字|短信))(?:吧|就行)?$")
@lru_cache
def schema():
    return tomllib.loads((ROOT.parents[1]/"voice/applications.toml").read_text("utf8"))

def message(t,s):
    # Explicit separators define a verbatim body, including any inner punctuation.
    t=t.rstrip("。！？!? ")
    suffix=SUFFIX.search(t)
    stem=t[:suffix.start()] if suffix else t
    name=s.get("target_name","")
    prefix=stem.split("：",1)[0].split(":",1)[0]
    if not name:
        who=re.fullmatch(r"(?:请|麻烦|帮我|替我)*(?:发(?:段|条|个)?(?:语音|文字|短信|消息)给|给)([^，,：:]{1,10})",prefix)
        if who and prefix!=stem:name=who[1]
    if not name or name not in stem:return
    s["target_name"]=name
    pos=stem.index(name)+len(name)
    after=stem[pos:]
    sep=re.match(r"(?:发(?:个|条|段)?(?:消息|短信|语音|文字|文字消息)|留(?:个)?(?:言|语音)|捎句话|说一声)?[，,:：]\s*(?:(?:就)?说|告诉[他她])?",after)
    if sep:
        s["content"]=after[sep.end():].strip()
    elif suffix and after.startswith("说"):
        s["content"]=after[1:].strip()
    header=stem[:pos]+(sep[0] if sep else after.split("说",1)[0][:6] if after.startswith("发") else "")
    instruction=header+(suffix[1] if suffix else "")
    if re.search("文字|短信|文本",instruction):
        s["msg_type"]="text"
    elif "语音" in instruction:s["msg_type"]="voice"

def route(text,pred):
    def hold(reason,status="clarify"):
        return dict(status=status,intent=None,slots={},queue=None,reason=reason)
    text=text.strip()
    if not text or len(text)>128 or "<|" in text:return hold("input")
    l=pred.get("label")
    if CANCEL.search(text):return hold("cancel","unsupported")
    if MULTI.search(text):return hold("multiple")
    if l=="UNSUPPORTED":return hold("unsupported","unsupported")
    if l not in schema():return hold("unresolved")
    score=pred.get("score",0)
    if not isinstance(score,(float,int)) or not math.isfinite(score) or not .85<=score<=1:return hold("score")
    s=dict(pred.get("slots",{}))
    fields=schema()[l].get("slots",{})
    if not s.keys()<=fields.keys() or any(not isinstance(x,str) for x in s.values()):return hold("unknown slot")
    if l=="MSG_CONTACT":message(text,s)
    if l=="CALL_CONTACT" and s.get("target_name","").endswith("的"):
        s["target_name"]=s["target_name"][:-1]
    if l=="BUS_QUERY":
        if "station_name" in s:
            s["station_name"]=re.sub(r"^(?:我)?(?:现在)?在","",s["station_name"])
            if s["station_name"] in ("站","车站","公交站"):return hold("station")
        if not re.search("[0-9零一二三四五六七八九十百两]",s.get("line_name","")):return hold("line")
    if s.get("target_name") in ("他","她","它","那个人","他们","她们","人家","我","你"):return hold("reference")
    for k,field in fields.items():
        if k not in s and "default" in field:s[k]=field["default"]
        if field.get("required") and k not in s:return hold("missing "+k)
        if k in s and (not s[k].strip() or s[k] not in field.get("values",text)):return hold("invalid "+k)
    return dict(status="candidate",intent=l,slots=s,queue=schema()[l]["queue"],
                confirmation_required=l in ("MSG_CONTACT","CALL_CONTACT"))

if __name__=="__main__":
    import sys
    from joint import setup,predict
    bundle=setup(ROOT/"artifacts")
    for x in sys.argv[1:]:
        pred=predict(bundle,[x])[0] if x.strip() and len(x)<=128 and "<|" not in x else {}
        print(json.dumps(route(x,pred),ensure_ascii=False))
