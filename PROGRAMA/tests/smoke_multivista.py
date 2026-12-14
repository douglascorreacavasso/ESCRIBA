"""Validação sintética de recuperação com duas vistas e rejeição de desacordo."""
import sys,tempfile,json,hashlib,zipfile
from pathlib import Path
import cv2,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.multivista import consenso,executar,ARQUIVO
from escriba.livro_digital import gerar
g=np.full((100,100),255,np.uint8)
cv2.line(g,(32,25),(32,70),0,4);cv2.line(g,(32,70),(65,70),0,4)
v=np.ones_like(g,dtype=bool);b=[.1,.1,.9,.9]
x=consenso([('a',g,v),('b',g.copy(),v)],b)
assert x is not None and x[0]['fontes']==['a','b'] and x[0]['iou_vistas']==1
assert consenso([('a',g,v),('a',g,v)],b) is None
assert consenso([('a',g,v),('b',255-g,v)],b) is None
assert consenso([('a',g,v),('b',g,np.zeros_like(v))],b) is None
with tempfile.TemporaryDirectory() as td:
    p=Path(td);out=p/'_ESCRIBA_RETROATIVO';out.mkdir()
    im=np.full((120,200,3),255,np.uint8);cv2.imwrite(str(p/'a.png'),im)
    sha=hashlib.sha256((p/'a.png').read_bytes()).hexdigest()
    ref=dict(arquivo='a.png',sha256=sha)
    rr={'grupos':[dict(id='F',referencia=ref,vistas=[ref],detalhes=[])]}
    c={'linhas':[dict(id='L',face_candidata='F',captura='1:'+sha+':imagem',tokens=[None],caixas=[b])]}
    gerar(p,out,rr,c);original=(out/'LIVRO_DIGITAL.zip').read_bytes()
    r=executar(p,out,rr);assert r['alvos']==1 and r['sem_duas_vistas']==1 and r['regioes_recuperadas']==0,r
    assert (out/'LIVRO_DIGITAL.zip').read_bytes()==original
    with zipfile.ZipFile(out/ARQUIVO) as z:assert z.testzip() is None
print('Multivista: concordância, fontes distintas, rejeições e preservação do livro OK')
