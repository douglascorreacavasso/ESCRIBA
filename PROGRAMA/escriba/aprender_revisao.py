"""Learns review-task utility, never the meaning of symbols or a transcription."""
import re
from collections import defaultdict

TYPES={"completar_relato","direcao_de_leitura","revisar_modelo","alinhar_narrativa","cadastrar_controles","revisar_inscricao_inteira"}
HEX=re.compile(r"[a-f0-9]{64}\Z")
MAX_REVIEW=2500

def origem(g):
    ids={e["destino"] for e in g["arestas"] if e["tipo"]=="contextualiza"}
    photos={n["sha256"] for n in g["nos"] if n["tipo"]=="fotografia" and n["id"] in ids}
    if len(photos)!=1:raise ValueError("O grafo precisa identificar uma fotografia de origem")
    return next(iter(photos))

def registrar(g, manuscrito, tarefas):
    """Build a minimal label record from an actual graph and explicit reviewer flags."""
    if not isinstance(manuscrito,str) or not HEX.fullmatch(manuscrito):raise ValueError("Use ID de manuscrito com 64 hexadecimais")
    if not isinstance(tarefas,dict):raise ValueError("Revisões inválidas")
    catalog={r["id"]:r["tipo"] for r in g["fila"]}
    reviews=[]
    for task,utile in tarefas.items():
        if task not in catalog or catalog[task] not in TYPES or type(utile) is not bool:
            raise ValueError("Tarefa ou parecer inválido")
        reviews.append(dict(manuscrito=manuscrito,foto=origem(g),tarefa=task,tipo=catalog[task],util=utile))
    return reviews

def sugerir(g, manuscrito, revisoes):
    if not isinstance(manuscrito,str) or not HEX.fullmatch(manuscrito) or not isinstance(revisoes,list) or len(revisoes)>MAX_REVIEW:
        raise ValueError("Manuscrito inválido ou limite de revisões excedido")
    current=origem(g)
    groups=defaultdict(list);seen=set()
    for r in revisoes:
        if not isinstance(r,dict) or r.get("tipo") not in TYPES or type(r.get("util")) is not bool or any(
             not isinstance(r.get(k),str) or not HEX.fullmatch(r[k]) for k in ("foto","manuscrito","tarefa")):
            raise ValueError("Revisão histórica inválida")
        key=(r["foto"],r["tarefa"])
        if key in seen:raise ValueError("Revisão duplicada")
        seen.add(key)
        if r["manuscrito"]!=manuscrito and r["foto"]!=current:groups[r["tipo"]].append(r)
    out=[]
    for index,t in enumerate(g["fila"]):
        hist=groups[t["tipo"]];p=t["prioridade"]
        ms=len({h["manuscrito"] for h in hist});n=len(hist);utile=sum(h["util"] for h in hist)
        active=ms>=2 and n>=4 and p<95
        # Training observes useful/not useful per task type. Beta(2,2)
        # shrinkage keeps small samples close to zero adjustment.
        posterior=(utile+2)/(n+4)
        delta=round(32*(posterior-.5),2) if active else 0.0
        out.append(dict(tarefa=t["id"],tipo=t["tipo"],prioridade_nativa=p,ordem_nativa=index,
                        prioridade_consultiva=round(p+delta,2),revisoes=n,manuscritos=ms,
                        revisoes_uteis=utile,amostra_suficiente=active))
    out.sort(key=lambda x:(x["prioridade_nativa"]<95,
                          x["ordem_nativa"] if x["prioridade_nativa"]>=95 else -x["prioridade_consultiva"],
                          x["ordem_nativa"]))
    return dict(schema="escriba-fila-revisao/1",sugestoes=out,
                abster=not any(x["amostra_suficiente"] for x in out),
                aviso="Desempate consultivo de revisão; não confirma tradução, leitura, pronúncia ou conteúdo oculto.")
