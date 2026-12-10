import numpy as np
from escriba.notacao import analisar,validar
rng=np.random.default_rng(77)
for i in range(10000):
    h,w=64,100; a=np.zeros((h,w),np.uint8); n=int(rng.integers(1,6)); ys=list(range(5,5+n*10,10))
    for y in ys:a[y,5:95]=255
    x=int(rng.integers(10,90));a[1:4,x:x+2]=255
    before=a.copy(); r=analisar(a,[0,0,w,h]);assert r['linhas_y']==ys and len(r['fragmentos'])==1 and np.array_equal(a,before) and r['notas_confirmadas']==0
    try:validar([-1,0,w,h],a.shape);raise AssertionError('aceitou caixa inválida')
    except ValueError:pass
print('10000 casos sintéticos aprovados')
