import numpy as np
from escriba.variantes import distancia, tema
rng=np.random.default_rng(75)
for i in range(10000):
    v=rng.random(256).astype("float32")
    a=(v,(1,0),0.)
    assert distancia(a,a)==0
    assert distancia(a,(v,(2,0),0.)) is None
class Lab:
    def paginas(self,l):return ["a","b","c","d"]
    def livro(self,l):return {"grupos":{"G":{"membros":["a/1","b/1"]},"H":{"membros":["a/2","b/2","c/2","d/2"]}}}
assert [x["grupo"] for x in tema(Lab(),"l","energia",["a","b"],["c","d"])["candidatos"]]==["G"]
try:tema(Lab(),"l","energia",["a","b"],["b","d"])
except ValueError:pass
else:raise AssertionError("Controles sobrepostos")
print("10000 casos geométricos e controles temáticos OK")
