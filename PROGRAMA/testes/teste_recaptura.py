import cv2,numpy as np,tempfile
from pathlib import Path
from escriba.recaptura import separar,comparar_foto,planejar
cv2.setNumThreads(1)
rng=np.random.default_rng(871)
for i in range(1000):
    h,w=map(int,rng.integers(35,110,2));im=np.full((h,w,3),240,np.uint8);y=h//2
    im[y,:]=int(rng.integers(180,207));im[5:h-5,w//2]=20;before=im.copy()
    r=separar(im);assert np.array_equal(im,before)
    assert not np.any(r['alternativa']>r['tinta']);assert not np.any(r['linhas_candidatas']&r['alternativa'])
    assert r['alternativa'][y,w//2]==1 and r['linhas_candidatas'][y,w//2]==0
# Known synthetic crop transformation and incompatible image.
with tempfile.TemporaryDirectory() as t:
    p=Path(t)/'a.png';q=Path(t)/'b.png';z=Path(t)/'z.png'
    a=np.full((600,800,3),235,np.uint8)
    for i in range(220):
        x,y=map(int,rng.integers([10,10],[780,580]));cv2.putText(a,str(i),(x,y),cv2.FONT_HERSHEY_SIMPLEX,.4,(30,30,30),1)
    b=cv2.resize(a[90:510,100:700],None,fx=2,fy=2);cv2.imwrite(str(p),a);cv2.imwrite(str(q),b);cv2.imwrite(str(z),np.full_like(a,235))
    box=[.35,.35,.55,.55];r=comparar_foto(p,q,box);assert r['estado']=='mesma_regiao_candidata',r
    assert abs(r['ganho_amostragem']-2)<.1,r
    assert comparar_foto(p,p,box)['estado']=='duplicata_exata'
    assert comparar_foto(p,z,box)['estado']=='alinhamento_insuficiente'
    assert comparar_foto(p,q,[0,0,.08,.08])['estado']=='regiao_fora_da_nova_foto'
    assert r['significado'] is None
r=planejar({'contraste_janelas':[{'id':'a','sha256':'s','pagina':'f','caixa':[0,0,.1,.1],'alertas':['topologia_divergente']},{'id':'b','sha256':'s','pagina':'f','caixa':[0,0,.1,.1],'alertas':[]}]},{'s':'21'})
assert len(r)==1 and len(r[0]['regioes'])==1 and r[0]['pagina_logica']=='21'
print('1000 conservações de máscara; projeção, ampliação nativa, duplicata, foto incompatível, região ausente e plano aprovados')
