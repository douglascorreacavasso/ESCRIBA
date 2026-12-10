import cv2,numpy as np
from escriba.atlas import construir,miniatura
rng=np.random.default_rng(82)
for i in range(10000):
    m=(rng.random((24,24))<rng.uniform(.01,.5)).astype(np.uint8)
    d=construir(m,"p_teste")
    _,lab=cv2.connectedComponents(m,connectivity=8)
    assert sum(c["area"] for c in d["componentes"])==int(m.sum())
    assert len({c["id_atlas"] for c in d["componentes"]})==len(d["componentes"])
    for c in d["componentes"]:
        assert c["leitura"] is None
        x,y,w,h=c["bbox"]
        assert int((lab[y:y+h,x:x+w]==c["id"]).sum())==c["area"]
    if d["componentes"]:
        assert miniatura(m,lab,d["componentes"][0]).shape==(80,80)
print("10000 cenarios de atlas aprovados")
