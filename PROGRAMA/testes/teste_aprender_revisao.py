"""Repeatable synthetic manuscripts, exercising native persistence and graph API."""
import hashlib,json,tempfile
from escriba.grafo_investigativo import reconstruir
from escriba.lexico_evidencial import chave,salvar,revisar
from escriba.aprender_revisao import registrar,sugerir

def sha(x):return hashlib.sha256(x.encode()).hexdigest()

def fixture(dir,book,page):
    photo,relato=sha(f"foto:{book}:{page}"),sha(f"relato:{book}:{page}")
    box=[.1,.2,.3,.4]
    k=chave(photo,box)
    e={"id":"E1","texto":"Um relato sobre uma ponte.","intervalo":[0,26]}
    l={"origem_sha256":photo,"fonte_narrativa":relato,"eventos_elegiveis":[e],
       "inscricoes":[{"id":"S01","chave":k,"caixa":box,"conceitos":[{"conceito":"ponte","evidencias":[{"evento":"E1","fonte_narrativa":relato}]}]}],
       "ocorrencias_parciais":[{"id":"S01","origem":k,"sha256":sha(f"vizinha:{book}:{page}"),"caixa":box,"mesma_regiao_da_serie":True}]}
    a={"origem":{"sha256":photo},"eventos":[e],"inscricoes":[{"id":"S01","legenda":box,"eventos":["E1"],"conceitos":["ponte"],"lacuna_possivel":False}],
        "cenarios":[{"direcao":"direta","arranjos":1},{"direcao":"inversa","arranjos":1}]}
    i=salvar(dir,l);return i,k,a

def comparar(tmp):
    hist=[]
    for book in range(4):
        for page in range(4):
            i,_,a=fixture(tmp,f"treino{book}",page)
            native=reconstruir(tmp,i,a)
            # Gabarito controlado: falta contraste da hipótese inteira, e não uma nova parte parecida.
            posterior={t["id"]:t["tipo"]=="cadastrar_controles" for t in native["fila"] if t["prioridade"]<95}
            hist.extend(registrar(native,sha(f"treino{book}"),posterior))
    rows=[]
    for book in range(5):
        name=f"holdout{book}"
        i,k,a=fixture(tmp,name,0)
        native=reconstruir(tmp,i,a)
        r=reconstruir(tmp,i,a,revisao_lab={"manuscrito":sha(name),"revisoes":hist})
        lab=r.pop("fila_lab")
        assert r==native and lab["sugestoes"][0]["tipo"]=="direcao_de_leitura"
        assert not lab["abster"]
        by={n["id"]:n for n in native["fila"]}
        compare=lambda t:t["tipo"]=="cadastrar_controles"
        rows.append(dict(manuscrito=name,nativa=compare(next(t for t in native["fila"] if t["prioridade"]<95)),
           candidato=compare(by[lab["sugestoes"][1]["tarefa"]]),heuristica_controles=True))
        # Same manuscript, different source, is excluded; native rejection never promotes a translation.
        j,_,b=fixture(tmp,name,1); other=reconstruir(tmp,j,b)
        leaked=registrar(other,sha(name),{t["id"]:True for t in other["fila"]})
        assert sugerir(native,sha(name),hist+leaked)==lab
        assert sugerir(native,sha(name),[])["abster"]
        revisar(tmp,k,"ponte","rejeitado","teste controlado")
        new=reconstruir(tmp,i,a,revisao_lab={"manuscrito":sha(name),"revisoes":hist})
        assert new["hipoteses"][0]["estado"]=="rejeitado_usuario" and new["hipoteses"][0]["significado"] is None
        assert all(h["pronuncia"] is None for h in new["hipoteses"])
    assert all(r["candidato"] for r in rows)
    return dict(treino_manuscritos=4,treino_pareceres=len(hist),holdout_manuscritos=len(rows),
         nativa_top1_nao_urgente=sum(r["nativa"] for r in rows),candidato_top1_nao_urgente=sum(r["candidato"] for r in rows),
         heuristica_controles_top1_nao_urgente=sum(r["heuristica_controles"] for r in rows),
         nativa_inalterada=True,urgencia_respeitada=True,sem_promover_rejeitado=True,linhas=rows,
         escopo="dados sintéticos e gabarito controlado; não é decifração, OCR, tradução ou ganho em manuscrito real")

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:print(json.dumps(comparar(tmp),ensure_ascii=False,indent=2))
