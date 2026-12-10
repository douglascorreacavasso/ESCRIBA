import numpy as np,cv2
from escriba.raizes import partes,pares,investigar
from escriba.revisao_estrutural import descritor
cv2.setNumThreads(1)
# Compare unique, ambiguous and topologically incompatible synthetic shapes.
a=np.zeros((36,36),np.uint8);cv2.circle(a,(18,18),10,1,3)
b=np.zeros_like(a);cv2.line(b,(9,27),(25,8),1,3)
A={'perfil':descritor(a)};B={'perfil':descritor(b)}
assert len(pares([A],[A]))==1
assert not pares([A],[A,A])
assert not pares([A],[B])
assert not pares([], [A])
im=np.full((90,160,3),235,np.uint8)
for x in (30,110):cv2.circle(im,(x,40),12,(0,0,0),3)
orig=im.copy();it=[{'id':'S01','legenda':[0,0,.5,1]},{'id':'S02','legenda':[.5,0,1,1]}]
r=investigar(im,it);assert len(r['nos'])==2 and r['relacoes'];assert np.array_equal(im,orig)
assert all(n['significado'] is None and n['pronuncia'] is None for n in r['nos'])
assert all(0<=p['caixa'][0]<p['caixa'][2]<=160 for n in r['nos'] for p in n['partes'])
# Deterministic perturbation of the decision threshold and ambiguity.
for i in range(1000):
    margem=.001+(i%99)/1000
    assert len(pares([A],[A],margem=margem))==1
    assert not pares([A],[A,A],margem=margem)
print('1000 controles de identidade/ambiguidade + integração e topologia aprovados')
from escriba.raizes import cruzar_ocorrencias
from tempfile import TemporaryDirectory
from pathlib import Path
import hashlib
with TemporaryDirectory() as tmp:
    p=Path(tmp)/'im.png';cv2.imwrite(str(p),im);sha=hashlib.sha256(p.read_bytes()).hexdigest()
    rr={'inscricoes':[{'id':'S01','caixa_origem':[0,0,.5,1],'ocorrencias':[{'pagina':'p','sha256':sha,'caixa':[.5,0,1,1]},{'pagina':'p','sha256':'invalid','caixa':[.5,0,1,1]}]}]}
    r=cruzar_ocorrencias(im,rr,{'p':p});assert len(r['avaliacoes'])==1 and r['avaliacoes'][0]['pares'] and len(r['erros'])==1
print('Integração externa e verificação de hash aprovadas')
