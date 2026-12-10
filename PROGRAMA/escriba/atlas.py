"""Atlas local, candidatos gráficos sem atribuição de leitura."""
import hashlib, json
import cv2
import numpy as np
from .segmentacao import analisar
from .laboratorio import save

REFERENCIAS = [
 {"sistema":"Tengwar","modo":"Quenya, Sindarin, português, inglês, Beleriand","fonte":"https://www.tecendil.com/tengwar-handbook/","estado":"referencia_externa_nao_importada"},
 {"sistema":"Tengwar","modo":"caligrafia","fonte":"https://at.boktypografen.se/teng_calligraphy.htm","estado":"referencia_externa_nao_importada"},
 {"sistema":"Tengwar","modo":"regras computacionais","fonte":"https://github.com/arnog/tecendil-js","estado":"referencia_externa_nao_importada"},
 {"sistema":"Quenya","modo":"curso e fonética","fonte":"https://www.eldamo.org/intro-quenya/index.html","estado":"referencia_externa_nao_importada"},
 {"sistema":"Sarati / Valmaric","modo":"comparação de sistemas","fonte":"https://glaemscrafu.jrrvf.com/english/glaemscribe.html","estado":"referencia_externa_nao_importada"}
]

def construir(mask, pagina):
    m=(mask>0).astype(np.uint8)
    d=analisar(m)
    _, labels=cv2.connectedComponents(m,connectivity=8)
    sha=hashlib.sha256(str(m.shape).encode()+m.tobytes()).hexdigest()
    for c in d["componentes"]:
        x,y,w,h=c["bbox"]
        sub=(labels[y:y+h,x:x+w]==c["id"]).astype(np.uint8)
        # geometria observável; não é frequência acústica
        contours,hier=cv2.findContours(sub,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
        c["lacunas"]=int(sum(int(v[3])>=0 for v in hier[0])) if hier is not None else 0
        c["proporcao"]=w/h
        c["densidade"]=c["area"]/(w*h)
        c["id_atlas"]=f"{pagina}:{sha}:{c['id']}"
        c["leitura"]=None
    return dict(pagina=pagina,sha_mascara=sha,**d)

def pagina_atlas(pasta):
    mask=cv2.imread(str(pasta/"tinta.png"),0)
    if mask is None: raise ValueError("Máscara indisponível")
    d=construir(255-mask,pasta.name)
    save(pasta/"atlas_visual.json",d)
    return d

def miniatura(mask, labels, c, tamanho=80):
    x,y,w,h=c["bbox"]
    sub=(labels[y:y+h,x:x+w]==c["id"]).astype(np.uint8)*255
    k=min((tamanho-8)/w,(tamanho-8)/h)
    a=cv2.resize(sub,(max(1,round(w*k)),max(1,round(h*k))),interpolation=cv2.INTER_AREA if k<1 else cv2.INTER_NEAREST)
    out=np.full((tamanho,tamanho),255,np.uint8)
    yy=(tamanho-a.shape[0])//2; xx=(tamanho-a.shape[1])//2
    out[yy:yy+a.shape[0],xx:xx+a.shape[1]]=255-a
    return out
