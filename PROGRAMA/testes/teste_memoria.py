import sys,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.laboratorio import Laboratorio,save
from escriba.memoria import Memoria
with tempfile.TemporaryDirectory() as d:
    l=Laboratorio(Path(d)); b=l.novo("Livro"); b2=l.novo("Outro")
    data=l.livro(b)
    data["grupos"]={"G1":{"centro":[],"membros":["p_1/a","p_2/a"],"leitura":""},"G2":{"centro":[],"membros":["p_1/b","p_2/b"],"leitura":""}}
    save(l.base/b/"livro.json",data)
    for pg in ("p_1","p_2"):
        path=l.base/b/pg;path.mkdir()
        save(path/"simbolos.json",{"simbolos":[{"id":x,"bloco":1,"linha":1,"palavra":1} for x in ("a","b")]})
    m=Memoria(l,b);r=m.sincronizar();assert len(r["paginas_revisadas"])==2 and r["nos"]==4 and r["arestas"]==5
    assert not m.sincronizar()["paginas_revisadas"]
    l.corrigir(b,"G1","A");assert len(m.sincronizar()["paginas_revisadas"])==2
    assert m.historico("p_1")[0]["dados"]["transcricao"]=="□□"
    assert m.historico("p_1")[1]["dados"]["transcricao"]=="A□"
    l.desfazer(b);assert len(m.sincronizar()["paginas_revisadas"])==2
    assert len(m.historico("p_1"))==3
    a=m.pista("G1","água",.6,1,"pista");c=m.pista("G1","água",.2,-1,"controle")
    assert m.hipoteses()[0]["estado"]=="contraditoria"
    m.revogar(c);assert m.hipoteses()[0]["contra"]==0
    assert Memoria(l,b).hipoteses()[0]["favor"]==.6
    assert not Memoria(l,b2).hipoteses()
print("M6: revisão, idempotência, contradição, revogação e isolamento aprovados")
