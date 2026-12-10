import tempfile,hashlib
from pathlib import Path
import numpy as np,cv2
from escriba.exemplares import Biblioteca,assinatura
from escriba.comparacao_atlas import comparar
cv2.setNumThreads(1)
def sha(x):return hashlib.sha256(str(x).encode()).hexdigest()
def figura(dx=0,dy=0,esp=3):
    m=np.zeros((80,80),np.uint8)
    cv2.line(m,(20+dx,20+dy),(20+dx,60+dy),1,esp)
    cv2.ellipse(m,(33+dx,32+dy),(13,12),0,0,360,1,esp)
    return m
caixa=[.1,.1,.2,.2]
rng=np.random.default_rng(87)
for _ in range(1000):
    x,y=map(int,rng.integers(-9,10,2)); e=int(rng.integers(1,5))
    a=figura(0,0,e); b=figura(x,y,e)
    pa,ha=assinatura(a);pb,hb=assinatura(b)
    assert comparar(pa,pb)==0
with tempfile.TemporaryDirectory() as d:
    b=Biblioteca(d); ids=[]
    for i in range(3):
        v=b.cadastrar(figura(i,0),sha(i),str(i),caixa)
        ids.append(v)
    assert b.buscar(figura())["resultados"]==[]
    for v in ids:b.revisar(v,"F1","semelhante")
    r=b.buscar(figura(5,0),"9",sha(9))["resultados"][0]
    assert r["paginas_adicionais"]==3 and r["estado"]=="candidato_multiplas_paginas"
    assert r["significado"] is None and r["pronuncia"] is None
    assert b.buscar(figura(5,0),"0",sha(0))["resultados"][0]["paginas_adicionais"]==2
    assert b.cadastrar(figura(),sha(0),"0",caixa)==ids[0]
    try:b.cadastrar(figura(),sha(0),"X",caixa);assert False
    except ValueError:pass
    v=b.cadastrar(figura(5,0),sha(4),"4",caixa)
    b.revisar(v,"F1","diferente")
    assert b.buscar(figura(5,0),"9",sha(9))["resultados"][0]["estado"]=="contradicao_grafica"
    b.revisar(v,"F1","incerto")
    assert b.buscar(figura(5,0),"9",sha(9))["resultados"][0]["estado"]=="candidato_multiplas_paginas"
    for f in ("F2","F3"):b.revisar(ids[0],f,"semelhante")
    assert all(x["estado"]=="familias_ambiguas" for x in b.buscar(figura(5,0),"9",sha(9))["resultados"])
    assert Biblioteca(d).buscar(figura(5,0))["resultados"]
    try:b.cadastrar(figura(),sha(6),"6",caixa,"consenso",{});assert False
    except ValueError:pass
    b.cadastrar(figura(),sha(6),"6",caixa,"consenso",{"observacoes":2,"estado":"consenso_candidato","origem_sha256":sha(6),"caixa":caixa})
    try:b.buscar(np.ones((10,10)));assert False
    except ValueError:pass
print("1000 invariâncias de translação; integração SQLite, revisão, ambiguidade, duplicidade e consenso aprovadas")
