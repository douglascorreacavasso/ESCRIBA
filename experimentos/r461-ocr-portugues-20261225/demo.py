from pathlib import Path
import json,uuid
from adapter import Candidate,ROOT,graph_for
from oracle import audit
c=Candidate();cases=json.loads((ROOT/'evidence/prereg.json').read_text('utf8'))['cases']
p=next(x for x in cases if x['split']=='holdout')
r=c.execute(p['q'],'demo-'+uuid.uuid4().hex[:32]);proof=audit(p['q'],p['expected'],r,graph_for(p['q']['psm']))
print(json.dumps({'verified':proof['pass'],'printed_text_synthetic':proof['observed'],'cer':proof['cer'],'route':r['native']['route']['path'],'scope':'OCR de texto impresso sintético; não HTR; não modifica aplicação instalada'},ensure_ascii=False,indent=2))

