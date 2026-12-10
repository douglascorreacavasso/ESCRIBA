import random
from escriba.nomes import investigar
r=random.Random(85)
for i in range(10000):
    h=r.randint(5,20); x=r.randint(20,200); y=r.randint(10,100)
    def c(i,b,t):return dict(id=i,id_atlas=str(i),bbox=b,tipo=t)
    a=c(0,[x,y,4*h,5*h],"estrutura")
    good=c(1,[x+h,y+5*h+h,h,h],"texto_candidato")
    above=c(2,[x,y-h,h,h],"texto_candidato")
    far=c(3,[x+20*h,y+5*h,h,h],"texto_candidato")
    cs=[a,good,above,far];r.shuffle(cs)
    out=investigar(dict(componentes=cs))
    assert len(out)==1 and out[0]["id_atlas"]=="0"
    assert [t["id_atlas"] for t in out[0]["texto_abaixo"]]==["1"]
    assert out[0]["nome"] is None and out[0]["pronuncia"] is None
print("10000 casos espaciais aprovados")
