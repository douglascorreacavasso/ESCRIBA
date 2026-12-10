"""Relações espaciais candidatas; não atribui nomes nem fonemas."""
from bisect import bisect_left, bisect_right

def investigar(atlas, limite=50):
    if not 1<=limite<=500: raise ValueError("Limite inválido")
    cs=atlas["componentes"]
    textos=[c for c in cs if c["tipo"]=="texto_candidato"]
    # aceitar nomes reais das categorias do segmentador
    if not textos: textos=[c for c in cs if c["tipo"]=="texto"]
    if not textos: return []
    alturas=sorted(c["bbox"][3] for c in textos)
    med=alturas[len(alturas)//2]
    textos.sort(key=lambda t:t["bbox"][1])
    ys=[t["bbox"][1] for t in textos]
    out=[]
    for c in cs:
        x,y,w,h=c["bbox"]
        if h<2.5*med or w<1.5*med: continue
        viz=[]
        for t in textos[bisect_left(ys,y+h):bisect_right(ys,y+h+4*med)]:
            if t["id"]==c["id"]: continue
            a,b,u,v=t["bbox"]
            gap=b-y-h
            if not 0<=gap<=4*med: continue
            if not x-med<=a+u/2<=x+w+med: continue
            viz.append((gap,a,t))
        if not viz: continue
        viz.sort(key=lambda z:(z[0],z[1],z[2]["id"]))
        first=viz[0][0]
        linha=sorted((z[2] for z in viz if z[0]<=first+med),key=lambda t:(t["bbox"][0],t["id"]))
        out.append({"id_atlas":c["id_atlas"],"bbox":c["bbox"],"texto_abaixo":[{"id_atlas":t["id_atlas"],"bbox":t["bbox"]} for t in linha[:40]],"distancia_relativa":first/med,"classe":"emblema_ou_titulo_candidato","nome":None,"pronuncia":None})
    return sorted(out,key=lambda a:(-len(a["texto_abaixo"]),a["distancia_relativa"],a["id_atlas"]))[:limite]

def palavras(lab,livro):
    from .gramatica import analisar
    return {"estrutura":analisar(lab,livro),"estado":"hipoteses_sem_leitura_confirmada"}
