import numpy as np
from escriba.consenso_fotos import combinar,investigar
import tempfile,cv2
from pathlib import Path
rng=np.random.default_rng(872)
for _ in range(1000):
    n=int(rng.integers(1,10)); shape=(int(rng.integers(2,17)),int(rng.integers(2,17)))
    pares=[(rng.random(shape)<.4,rng.random(shape)<.7) for i in range(n)]
    r=combinar(pares)
    for y,x in np.ndindex(shape):
        v=sum(bool(a[y,x] and b[y,x]) for a,b in pares)
        c=sum(bool(b[y,x]) for a,b in pares)
        assert r["votos"][y,x]==v and r["cobertura"][y,x]==c
        assert r["estavel"][y,x]==(v>=2 and 3*v>=2*c)
        assert r["conflito"][y,x]==(0<v<c)
    assert np.array_equal(r["estavel"],combinar(pares[::-1])["estavel"])
with tempfile.TemporaryDirectory() as t:
    t=Path(t); a=np.full((600,800,3),230,np.uint8)
    for _ in range(180):
        x,y=map(int,rng.integers([10,10],[770,570]));cv2.putText(a,str(int(rng.integers(1000))),(x,y),cv2.FONT_HERSHEY_SIMPLEX,.5,(20,20,20),1)
    b=cv2.warpAffine(a,np.float32([[1,0,8],[0,1,6]]),(800,600),borderValue=(230,230,230))
    cv2.imwrite(str(t/"a.png"),a);cv2.imwrite(str(t/"a.bmp"),a);cv2.imwrite(str(t/"b.png"),b)
    r,m,_=investigar(t/"a.png",[t/"a.png",t/"a.bmp",t/"b.png"],[.2,.2,.8,.8])
    assert r["observacoes"]==2,r
    assert [x["estado"] for x in r["fontes"]]==["duplicata_exata","pixels_duplicados","observacao_candidata"]
    assert r["pixels"]["estavel"]>0 and r["significado"] is None
    assert np.all(m["votos"]<=m["cobertura"])
print("1000 controles de votação + integração de alinhamento e deduplicação aprovados")
