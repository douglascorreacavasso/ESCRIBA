import cv2,numpy as np
from escriba.comparacao_atlas import perfil,comparar
rng=np.random.default_rng(83)
for i in range(10000):
    m=np.zeros((40,40),np.uint8)
    x,y=map(int,rng.integers(10,30,2))
    cv2.line(m,(3,3),(x,y),1,2)
    a=perfil(m)
    assert comparar(a,a)==0
    b=perfil(np.pad(m,((3,7),(5,2))))
    assert comparar(a,b)==0
    if i%100==0:
        ring=np.zeros_like(m);cv2.circle(ring,(20,20),10,1,2)
        assert comparar(a,perfil(ring)) is None
print("10000 casos: identidade, translação, incompatibilidade topológica amostrada")
