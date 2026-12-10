import tempfile,json
import cv2,numpy as np
from escriba.revisao_estrutural import mascaras,esqueleto,descritor,comparar,perfis,avaliar,registrar_revisao,ler_revisoes,chave,dominancia_vertical
cv2.setNumThreads(1)
rng=np.random.default_rng(987)
for i in range(1000):
    m=np.zeros((32,40),np.uint8)
    for _ in range(3):
        x,y,X,Y=map(int,rng.integers(3,29,4));cv2.line(m,(x,y),(X,Y),1,int(rng.integers(1,4)))
    before=m.copy();sk=esqueleto(m);assert np.array_equal(before,m) and np.all(sk<=m) and np.array_equal(esqueleto(sk),sk)
    a=descritor(m);assert a is not None
    r=comparar(a,a);assert r['custo']==0 and r['iou']==1
    b=descritor(np.flip(m,axis=1));r1=comparar(a,b);r2=comparar(b,a)
    assert abs(r1['custo']-r2['custo'])<1e-8 and r1['custo']>=0
m=np.zeros((50,50),np.uint8);cv2.circle(m,(25,25),15,1,2)
b=m.copy(); b[7:20,23:28]=0
assert comparar(descritor(m),descritor(b))['diferencas']['lacunas']>=1
im=np.full((70,80,3),230,np.uint8);cv2.circle(im,(30,30),16,(20,20,20),3);before=im.copy()
assert len(mascaras(im))==4 and np.array_equal(im,before)
assert avaliar(perfis(im),im)['custo']==0
barra=np.full_like(im,230);cv2.rectangle(barra,(35,0),(44,69),(20,20,20),-1);assert dominancia_vertical(barra)>.5 and dominancia_vertical(im)<.5
assert avaliar(perfis(im),np.full_like(im,230))['custo'] is None
with tempfile.TemporaryDirectory() as t:
    h={'sha256':'a','caixa':[.1,.2,.3,.4]};p=registrar_revisao(t,'b','S01',h,'diferente','controle');r=json.loads(p.read_text());assert r['decisao']=='diferente' and r['significado'] is None
    assert ler_revisoes(t)[chave('b','S01',h)]['decisao']=='diferente'
    registrar_revisao(t,'b','S01',h,'incerto');assert ler_revisoes(t)[chave('b','S01',h)]['decisao']=='incerto'
    assert chave('b','S01',dict(h,caixa_origem=[.1,.1,.2,.2]))!=chave('b','S01',h)
print('OK: 1000 invariantes de afinamento e comparação; lacunas, quatro máscaras, branco e registro de revisão')
