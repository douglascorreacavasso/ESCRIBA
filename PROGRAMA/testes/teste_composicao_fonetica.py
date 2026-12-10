import tempfile
from pathlib import Path
import cv2,numpy as np
from escriba.composicao_fonetica import analisar_mascaras,MODOS
from escriba.referencia_fonetica import cadastrar
cv2.setNumThreads(1)
for i in range(100):
    x=10+i%10;y=15+i//10
    a=np.zeros((100,100),np.uint8);cv2.rectangle(a,(x,y+20),(x+24,y+55),1,3);cv2.circle(a,(x+12,y+12),2,1,-1)
    ms={k:a.copy() for k in MODOS};r=analisar_mascaras(ms);assert len(r['relacoes'])==1 and r['relacoes'][0]['lado']=='superior' and not r['relacoes'][0]['ambiguo']
    ms[MODOS[2]][:y+18]=0;r=analisar_mascaras(ms);assert not r['relacoes']
    assert np.array_equal(ms[MODOS[0]],a)
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp);a=np.zeros((80,80),np.uint8);cv2.line(a,(20,10),(20,65),1,3);cv2.ellipse(a,(32,30),(12,12),0,270,450,1,3)
    cv2.line(a,(20,18),(32,18),1,3);cv2.imwrite(str(p/'a.png'),255*(1-a))
    for modo in ('quenya','sindarin_tehtar'):cadastrar(p/'refs',p/'a.png','ando',modo,'fixture sintetica')
    r=analisar_mascaras({k:a for k in MODOS},p/'refs');hits=[v for c in r['componentes_estaveis'] for v in c['referencias']];assert {v['valor_referencia'] for v in hits}=={'d','nd'};assert all(v['pronuncia'] is None for v in hits)
print('OK: 100 marcas estáveis, 100 marcas ausentes em um tratamento; referência sintética com modos separados')
