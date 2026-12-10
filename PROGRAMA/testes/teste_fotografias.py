import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from escriba.fotografias import alinhar,fundir,registrar
from escriba.laboratorio import Laboratorio
rng=np.random.default_rng(42)
ref=np.full((700,500,3),220,np.uint8)
for _ in range(300):
    x,y=rng.integers([25,25],[475,675]);cv2.circle(ref,(int(x),int(y)),int(rng.integers(2,9)),(20,30,40),-1)
H=cv2.getRotationMatrix2D((250,350),12,.9); other=cv2.warpAffine(ref,H,(500,700),borderValue=(220,220,220))
blank=np.full_like(ref,200)
h,r=alinhar(ref,other);assert h is not None and r['aceito']
assert alinhar(ref,blank)[0] is None
crop=ref[100:600,100:400]
result,prov,reports=fundir(ref,[other,crop,blank])
assert result.shape==ref.shape and prov.shape==ref.shape[:2]
assert reports[0]['aceito'] and reports[1]['aceito'] and not reports[2]['aceito']
with tempfile.TemporaryDirectory() as d:
    p=Path(d);a=p/'a.png';b=p/'b.png';c=p/'c.png'
    cv2.imwrite(str(a),ref);cv2.imwrite(str(b),other);cv2.imwrite(str(c),crop)
    lab=Laboratorio(p/'data');book=lab.novo('Teste');page=lab.importar(book,a)
    path,r=registrar(lab,book,page,[b]);assert path.exists() and len(r)==1
    path,r=registrar(lab,book,page,[b,c]);assert len(r)==2
    assert len(lab.paginas(book))==1
print('Fotografias: alinhamento, recorte, rejeição sem pontos, persistência e deduplicação aprovados')
