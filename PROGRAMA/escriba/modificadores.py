"""Candidatos geométricos; não atribui valores fonéticos."""
import math

def associar(componentes):
    """Cada componente: id, bbox (x,y,w,h), tipo. Não modifica entradas."""
    bases=[c for c in componentes if c["tipo"]=="texto_candidato"]
    marcas=[c for c in componentes if c["tipo"]=="micro"]
    out=[]
    for m in marcas:
        x,y,w,h=m["bbox"]; cx=x+w/2
        candidatos=[]
        for b in bases:
            bx,by,bw,bh=b["bbox"]
            if min(bw,bh,w,h)<=0 or w>bw*.8 or h>bh*.6: continue
            dx=abs(cx-(bx+bw/2))/max(bw,1)
            if dx>.65: continue
            if y+h<=by: lado="superior"; dy=(by-y-h)/bh
            elif y>=by+bh: lado="inferior"; dy=(y-by-bh)/bh
            else: continue
            if dy>1:continue
            candidatos.append((dx+dy,b["id"],lado))
        candidatos.sort()
        if candidatos:
            d,b,lado=candidatos[0]
            out.append({"marca":m["id"],"base":b,"lado":lado,"distancia":d,
                        "ambiguo":len(candidatos)>1 and candidatos[1][0]-d<.2,
                        "alternativas":[{"base":i,"lado":l,"distancia":v} for v,i,l in candidatos[:5]],
                        "leitura":None})
    return out
