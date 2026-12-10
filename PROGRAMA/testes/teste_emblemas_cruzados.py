import cv2,numpy as np
from escriba.emblemas_cruzados import recortar,comparar,normalizar,distancia,mascara
cv2.setNumThreads(1)
im=np.full((120,150,3),220,np.uint8)
cv2.line(im,(25,20),(90,20),(15,15,15),5)
cv2.line(im,(25,20),(25,80),(15,15,15),5)
cv2.circle(im,(80,60),18,(15,15,15),5)
original=im.copy()
r=comparar(im,[0,0,1,1],im,[0,0,1,1])
assert r["mediana"]==0 and r["identidade"] is None and r["nome"] is None
assert np.array_equal(im,original)
for b in ([0,0,0,1],[-1,0,1,1],[0,0,2,1],[0,0,.001,.001],[float("nan"),0,1,1]):
    try: recortar(im,b)
    except ValueError: pass
    else: raise AssertionError(b)
blank=np.full_like(im,220)
assert comparar(im,[0,0,1,1],blank,[0,0,1,1])["mediana"] is None
rng=np.random.default_rng(87)
for i in range(1000):
    a=rng.integers(0,2,(96,96),dtype=np.uint8)
    assert distancia(a,a)==0
    b=np.roll(a,1,axis=0)
    assert abs(distancia(a,b)-distancia(b,a))<1e-7
print("1000 casos de identidade e simetria; controles de caixa, vazio e conservação aprovados")
