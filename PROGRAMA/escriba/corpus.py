"""Controle documental: sugestões geométricas não são identidade confirmada."""
from pathlib import Path
import hashlib
from collections import Counter
from .fotografias import ler, alinhar, registrar, caracteristicas
from .laboratorio import save

def candidatos(lab, livro, arquivo):
    raw=Path(arquivo).read_bytes()
    sha=hashlib.sha256(raw).hexdigest()
    paginas=lab.paginas(livro)
    exato="p_"+sha
    if exato in paginas:
        return [{"pagina":exato,"exato":True,"inliers":0}]
    resultados=[]
    for pagina in paginas:
        pasta=lab.base/livro/pagina
        if (pasta/"fotografias"/(sha+".bin")).exists():
            resultados.append({"pagina":pagina,"exato":True,"inliers":0})
    if resultados:return resultados
    src=ler(arquivo); carac_src=caracteristicas(src)
    for pagina in paginas:
        pasta=lab.base/livro/pagina
        H,rel=alinhar(ler(pasta/"original.bin"),src,carac_src=carac_src)
        if H is not None:
            resultados.append(dict(rel,pagina=pagina,exato=False))
    return sorted(resultados,key=lambda x:(x["exato"],x["inliers"]),reverse=True)

def importar_verificado(lab,livro,arquivo,pagina=None,rotacao=None):
    if pagina is None:
        return lab.importar(livro,arquivo,rotacao=rotacao)
    lab.dados(livro,pagina)
    sha=hashlib.sha256(Path(arquivo).read_bytes()).hexdigest()
    if pagina!="p_"+sha:
        registrar(lab,livro,pagina,[arquivo])
    return pagina

def resumo(lab,livro):
    freq=Counter(); pares=Counter(); paginas=lab.paginas(livro); excluidas=0
    for p in paginas:
        a=lab.analise(livro,p)
        excluidas+=len(lab.dados(livro,p)["simbolos"])-sum(a["frequencias"].values())
        freq.update(a["frequencias"])
        for e in a["arestas"]:pares[(e["origem"],e["destino"])]+=e["contagem"]
    return {"paginas":len(paginas),"nao_agrupados":excluidas,"frequencias":dict(freq),
            "pares":[{"origem":a,"destino":b,"contagem":n} for (a,b),n in pares.items()],
            "nota":"Uma sequência por página cadastrada; fotos complementares não contam. Duplicatas antigas exigem revisão."}

def sugestoes_antigas(lab,livro):
    paginas=lab.paginas(livro); out=[]
    for i,p in enumerate(paginas):
        src=ler(lab.base/livro/p/"original.bin")
        for ref in paginas[:i]:
            H,rel=alinhar(ler(lab.base/livro/ref/"original.bin"),src)
            if H is not None:out.append(dict(rel,pagina=p,referencia=ref))
    return out
