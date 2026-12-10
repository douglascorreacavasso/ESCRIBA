"""M7.5: variantes candidatas e pistas temáticas; nunca funde grupos automaticamente."""
import cv2
import numpy as np
from collections import Counter
from .alfabeto_global import perfil
from .laboratorio import save

def distancia(a,b):
    if a is None or b is None or a[1]!=b[1] or abs(a[2]-b[2])>.45:return None
    x=(a[0].reshape(16,16)>.35).astype("uint8")
    y=(b[0].reshape(16,16)>.35).astype("uint8")
    if not x.any() or not y.any():return None
    dx=cv2.distanceTransform(1-x,cv2.DIST_L2,3)
    dy=cv2.distanceTransform(1-y,cv2.DIST_L2,3)
    return float((dx[y>0].mean()+dy[x>0].mean())/2)

def variantes(lab,livro,limite=100):
    if not 1<=limite<=200:raise ValueError("Limite inválido")
    gs=lab.livro(livro)["grupos"]
    regs={p:{s["id"]:s for s in lab.dados(livro,p)["simbolos"]} for p in lab.paginas(livro)}
    ids=[]; ps=[]
    for g,d in gs.items():
        for m in d["membros"][:3]:
            p,_,s=m.partition("/")
            r=regs.get(p,{}).get(s)
            if r:
                pr=perfil(cv2.imread(str(lab.base/livro/p/r["arquivo"]),0))
                if pr is not None:ids.append((g,m));ps.append(pr)
    if not ps:return []
    vs=np.asarray([p[0] for p in ps]); top=np.asarray([p[1] for p in ps]); asp=np.asarray([p[2] for p in ps])
    pares={}
    for i,p in enumerate(ps):
        idx=np.flatnonzero(np.all(top==top[i],axis=1)&(np.abs(asp-asp[i])<=.45))
        idx=idx[idx>i]
        if not len(idx):continue
        ds=np.mean((vs[idx]-vs[i])**2,axis=1)
        for j in idx[np.argsort(ds)[:12]]:
            a,b=ids[i],ids[j]
            if a[0]==b[0]:continue
            if gs[a[0]].get("leitura") and gs[b[0]].get("leitura") and gs[a[0]]["leitura"]!=gs[b[0]]["leitura"]:continue
            d=distancia(p,ps[j])
            if d is None or d>.65:continue
            k=tuple(sorted((a[0],b[0])))
            if k not in pares or d<pares[k]["distancia"]:
                pares[k]={"grupos":list(k),"exemplares":[a[1],b[1]],"distancia":d,"estado":"candidato"}
        # bound retained results
        if len(pares)>limite*4:
            pares=dict(sorted(pares.items(),key=lambda x:x[1]["distancia"])[:limite*2])
    return sorted(pares.values(),key=lambda x:(x["distancia"],x["grupos"]))[:limite]

def tema(lab,livro,nome,positivas,controles):
    p=set(positivas);c=set(controles);validas=set(lab.paginas(livro))
    if not nome.strip() or len(p)<2 or len(c)<2 or p&c or not (p|c)<=validas:
        raise ValueError("Informe tema, duas páginas positivas e duas de controle distintas.")
    gs=lab.livro(livro)["grupos"]; saida=[]
    for g,d in gs.items():
        docs={m.partition("/")[0] for m in d["membros"]}
        a=len(docs&p);b=len(docs&c)
        if a<2:continue
        contraste=a/len(p)-b/len(c)
        if contraste>0:saida.append({"grupo":g,"positivas":a,"controles":b,"contraste":contraste})
    saida.sort(key=lambda x:(-x["contraste"],-x["positivas"],x["grupo"]))
    return {"tema":nome,"positivas":sorted(p),"controles":sorted(c),"candidatos":saida[:100],"nota":"Associação temática exploratória, não tradução. Controles não provam ausência do conceito."}
