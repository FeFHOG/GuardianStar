"""Final review layer. No network or broker actions after model loading."""
from dispatch import ROOT,route
import json
import re

def simulate(text,pred):
    result=route(text,pred)
    if result["status"]!="candidate":
        return result
    if result["intent"]=="MSG_CONTACT":
        body=result["slots"]["content"]
        quoted=re.findall(r'[“「"]([^”」"]+)[”」"]',text)
        left=text.index(body)
        right=left+len(body)
        # Abstain on incomplete quotes, mid-phrase clipping or an omitted negation.
        if ((quoted and (len(quoted)!=1 or body!=quoted[0]))
            or re.search(r"(?:不|没|别|勿|无需|不用|不要|不必|千万别)$",text[:left])
            or (right<len(text) and text[right] not in '，,。！？!?；;”」" ')):
            return dict(status="clarify",intent=None,slots={},queue=None,reason="review message boundary")
    return result

if __name__=="__main__":
    import sys
    from joint import setup,predict
    bundle=setup(ROOT/"artifacts")
    for text in sys.argv[1:]:
        raw=predict(bundle,[text])[0] if text.strip() and len(text)<=128 and "<|" not in text else {}
        print(json.dumps(simulate(text,raw),ensure_ascii=False))
