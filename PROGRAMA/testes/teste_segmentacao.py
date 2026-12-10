import sys, pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import numpy as np, cv2
from escriba.segmentacao import analisar
rng=np.random.default_rng(81)
for i in range(10000):
    m=np.zeros((48,80),np.uint8)
    for _ in range(int(rng.integers(1,8))):
        x,y=rng.integers(0,70),rng.integers(0,40)
        cv2.rectangle(m,(int(x),int(y)),(int(x+5),int(y+5)),255,-1)
    original=m.copy()
    d=analisar(m,10)
    assert d['pixels_catalogados']==np.count_nonzero(m)
    assert np.array_equal(m,original)
    for c in d['componentes']:
        x,y,w,h=c['bbox'];assert 0<=x<x+w<=80 and 0<=y<y+h<=48
        assert all(0<k<w for k in c['cortes_candidatos'])
m=np.zeros((80,100),np.uint8);m[20:40,10:45]=255
assert not analisar(m,20)['componentes'][0]['cortes_candidatos']
print('10000 casos de conservação e limites + teste de barra contínua: OK')
