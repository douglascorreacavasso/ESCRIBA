import numpy as np,cv2,tempfile
from pathlib import Path
from escriba.zoom_simbolos import ler_nativo,recorte,variantes,ampliar,qualidade,MODOS
cv2.setNumThreads(1);rng=np.random.default_rng(42)
for i in range(1000):
    h,w=map(int,rng.integers(30,140,2));im=rng.integers(0,256,(h,w,3),dtype=np.uint8);before=im.copy()
    x,y=rng.uniform(0,.4,2);X,Y=rng.uniform(.6,1,2);c,b=recorte(im,[x,y,X,Y]);a=variantes(c);assert tuple(a)==MODOS and np.array_equal(a['Original'],c)
    assert np.array_equal(im,before);assert np.array_equal(c,im[b[1]:b[3],b[0]:b[2]])
    for v in a.values():assert v.shape[:2]==c.shape[:2] and v.dtype==np.uint8
    k=int(rng.choice([1,2,3,4,6,8]));v=ampliar(c,k,True);assert np.array_equal(v[::k,::k],c)
    assert qualidade(c)['largura_nativa']==c.shape[1]
for b in [[0,0,2,1],[.5,0,.2,1],[0,0,float('nan'),1]]:
    try:recorte(im,b);assert False
    except ValueError:pass
try:ampliar(np.zeros((1000,1000),np.uint8),8);assert False
except ValueError:pass
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'original.bin';p.write_bytes(cv2.imencode('.png',im)[1].tobytes());assert np.array_equal(ler_nativo(p),im)
print('OK: 1000 recortes aleatórios, variantes, conservação, zoom pixel a pixel, limites e leitura nativa')
