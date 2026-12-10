import sys, random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.cruzamento import investigar
from escriba.laboratorio import Laboratorio
from collections import Counter
class Mock:
    analise=Laboratorio.analise
    def __init__(self,docs):
        self.docs=docs
        self.gs={g:{"membros":[],"leitura":""} for g in "ABC"}
        for pg,rows in docs.items():
            for i,(g,pos) in enumerate(rows):
                if g in self.gs:self.gs[g]["membros"].append(pg+"/"+str(i))
    def livro(self,b):return {"grupos":self.gs}
    def paginas(self,b):return list(self.docs)
    def dados(self,b,p):
        return {"simbolos":[dict(id=str(i),bloco=0,linha=0,palavra=pos) for i,(g,pos) in enumerate(self.docs[p])]}
rng=random.Random(73)
for trial in range(10000):
    docs={str(j):[(rng.choice("ABC?"),rng.randrange(3)) for i in range(rng.randrange(2,18))] for j in range(3)}
    lab=Mock(docs)
    expected={}
    for pg,rows in docs.items():
        for i in range(len(rows)):
            for n in (2,3,4):
                chunk=rows[i:i+n]
                if len(chunk)==n and len(set(pos for g,pos in chunk))==1 and all(g!="?" for g,pos in chunk):
                    seq=tuple(g for g,pos in chunk)
                    expected.setdefault(seq,Counter())[pg]+=1
        a=lab.analise("",pg)
        assert "?" not in a["frequencias"]
        assert sum(a["frequencias"].values())==sum(g!="?" for g,pos in rows)
        assert all("?" not in (e["origem"],e["destino"]) for e in a["arestas"])
    exp={s:dict(c) for s,c in expected.items() if len(c)>=2}
    result=investigar(lab,"",limite=1000)
    assert {tuple(x["grupos"]):x["ocorrencias_por_pagina"] for x in result["sequencias"]}==exp
print("10.000 cenários aleatórios: fronteiras, desconhecidos e suporte documental aprovados")
