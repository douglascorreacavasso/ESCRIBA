import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.semantica import classificar,Semantica
from escriba.laboratorio import Laboratorio
import cv2,numpy as np
els=['E'+str(i) for i in range(1,9)]
a=classificar(els,{})
assert a['total']==247 and a['empates_no_topo']==247 and a['estado']=='sem discriminação'
p=lambda e,s:dict(elemento=e,estado=s,peso=1)
a=classificar(els,{},[p('E1','confirmado'),p('E2','refutado')])
assert a['total']==63 and all('E1' in c['elementos'] and 'E2' not in c['elementos'] for c in a['candidatos'])
assert classificar(els,{},[p('E1','confirmado'),p('E1','refutado')])['estado']=='contradição explícita'
assert classificar(els,{e:1 if e in els[:3] else -1 for e in els})['candidatos'][0]['elementos']==els[:3]
with tempfile.TemporaryDirectory() as t:
    f=Path(t)/'p.png';im=np.full((800,600,3),230,np.uint8)
    for x in (40,160,280):cv2.rectangle(im,(x,200),(x+75,275),(0,0,0),3);cv2.circle(im,(x+35,235),10,(0,0,0),2)
    cv2.imwrite(str(f),im);lab=Laboratorio(Path(t)/'dados');l=lab.novo('teste');pg=lab.importar(l,f)
    m=Semantica(lab,l,pg)
    for x,tipo in [(40,'elemento'),(160,'elemento'),(280,'receita')]:m.q.adicionar(tipo,[x,200,75,75])
    m.pista('E1','R1','favorável',.6);assert len(Semantica(lab,l,pg).estado()['pistas'])==1
    assert m.analisar()['resultados']['R1']['total']==1
    m.desfazer();assert not m.estado()['pistas']
print('Semântica: OK')
