"""Post-hoc diagnostics only. Never updates model, gate, or test.jsonl."""
import json, zipfile
from pathlib import Path
gold=[json.loads(x) for x in Path('test.jsonl').read_text(encoding='utf8').splitlines()]
assert gold[59]['text']=='六路公交现在过了莲花桥站吗？方向是去广场。'
gold[59]['slots']['direction']='广场'
with zipfile.ZipFile('v3.zip') as z:
    for key in ['v2-test','q25/test','q35/test']:
        ps=json.loads(z.read(key+'.json'))
        joint=[x['label']==p['label'] and x['slots']==p['slots'] for x,p in zip(gold,ps,strict=True)]
        ids=[i for i,p in enumerate(ps) if (p['decision']=='candidate' if key=='v2-test' else p['guard'] not in ('CLARIFY','UNSUPPORTED'))]
        print(key,'corrected',sum(joint),'candidate',len(ids),'wrong',[i+1 for i in ids if not joint[i]])
        if key!='v2-test':
            rank=sorted(ids,key=lambda i:-ps[i]['score'])
            for k in (60,80,89):
                print('top',k,'original correct',sum(joint[i] and i!=59 for i in rank[:k]),'corrected',sum(joint[i] for i in rank[:k]))
