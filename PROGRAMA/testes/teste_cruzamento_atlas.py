import numpy as np,cv2
from escriba.cruzamento_atlas import resumo_tema,preparar,busca
rng=np.random.default_rng(84)
for i in range(10000):
    a=set(range(10));b=set(range(10,20));h=set(np.flatnonzero(rng.random(20)<rng.random()))
    r=resumo_tema(a,b,h)
    assert r["alvo"]==len(a&h) and r["controle"]==len(b&h)
    assert abs(r["contraste"]-(len(a&h)-len(b&h))/10)<1e-12
    assert r["hipotese"] is None
m=np.zeros((80,80),np.uint8);cv2.line(m,(10,10),(25,35),255,2)
n=np.zeros_like(m);cv2.line(n,(30,20),(45,45),255,2)
a=preparar(m,"a");b=preparar(n,"b");c=preparar(n,"c")
r=busca(a[0]["componentes"][0],a,[a,b,c])
assert len(r)==1 and r[0]["pagina"]=="b" and r[0]["quantidade"]==1
assert r[0]["candidatos"][0]["distancia"]==0
try:resumo_tema([1],[1],[])
except ValueError:pass
else:raise AssertionError("sobreposicao")
print("10000 controles tematicos e teste de busca/deduplicacao aprovados")
