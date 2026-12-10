from escriba.modificadores import associar
from escriba.referencia_fonetica import NOMES, MODOS, leitura
import random
r=random.Random(86)
for i in range(10000):
    x,y=r.randrange(1000),r.randrange(1000)
    k=r.randrange(1,9)
    lado=r.choice(["superior","inferior"])
    b={"id":1,"tipo":"texto_candidato","bbox":[x,y,20*k,30*k]}
    m={"id":2,"tipo":"micro","bbox":[x+8*k,y-6*k if lado=="superior" else y+34*k,4*k,3*k]}
    ruido={"id":3,"tipo":"micro","bbox":[x+100*k,y,4*k,3*k]}
    res=associar([b,m,ruido])
    assert len(res)==1 and res[0]["base"]==1 and res[0]["marca"]==2
    assert res[0]["lado"]==lado and res[0]["leitura"] is None
for n in NOMES:
    for m in MODOS: assert leitura(n,m)
print("OK: 10000 cenarios de posicao/escala; catalogo",len(NOMES),len(MODOS))
