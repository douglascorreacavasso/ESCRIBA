import tempfile,json
from pathlib import Path
import cv2,numpy as np
from escriba.rastreio_narrativo import preparar,extrair,buscar,rastrear,guardar_rastreio
cv2.setNumThreads(1)
rng=np.random.default_rng(101)
for i in range(1000):
    a=np.zeros((24,25),np.uint8)
    for _ in range(4):
        x,y,X,Y=rng.integers(2,22,4);cv2.line(a,(int(x),int(y)),(int(X),int(Y)),1,1)
    m=np.zeros((78,80),np.uint8);x,y=rng.integers(0,50,2);m[y:y+24,x:x+25]=a
    before=m.copy();r=buscar(m,a,(1.,));assert r['correlacao']>=.999 and r['iou_tinta']==1.,r
    assert np.array_equal(before,m)
    assert np.allclose(r['caixa'],[x/80,y/78,(x+25)/80,(y+24)/78]),r
with tempfile.TemporaryDirectory() as d:
    p=Path(d);im=np.full((800,800,3),240,np.uint8);cv2.line(im,(20,20),(45,65),(20,20,20),3);cv2.circle(im,(40,40),10,(20,20,20),2)
    dest=np.full_like(im,240);dest[60:120,80:140]=im[15:75,10:70];cv2.imwrite(str(p/'a.png'),im);cv2.imwrite(str(p/'b.png'),dest);(p/'copy.png').write_bytes((p/'a.png').read_bytes());(p/'dup.png').write_bytes((p/'b.png').read_bytes())
    it=[{'id':'S01','legenda':[.01,.015,.09,.095]}];ds=[('A',p/'copy.png'),('B',p/'b.png'),('C',p/'dup.png'),('D',p/'ausente.png')]
    r=rastrear(p/'a.png',it,ds);assert len(r['paginas'])==1 and len(r['ignorados'])==3
    assert len(r['inscricoes'][0]['ocorrencias'])==1 and r['inscricoes'][0]['significado'] is None
    assert r['inscricoes'][0]['ocorrencias'][0]['correlacao']>.85,r
    f=guardar_rastreio(p,r);assert json.loads(f.read_text())==r
    assert rastrear(p/'a.png',it,ds,cancelar=lambda:True)['estado']=='cancelado_parcial'
print('OK: 1000 inserções idênticas em posições aleatórias; duplicatas, arquivos ausentes, persistência, cancelamento e integração')

assert buscar(np.ones((40,40),np.uint8),np.ones((12,12),np.uint8),(1.,)) is None
