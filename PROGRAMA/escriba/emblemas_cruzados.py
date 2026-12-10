"""Comparação de regiões compostas, independente do alfabeto.
Coordenadas normalizadas na fotografia, não na folha retificada.
Não atribui identidade, significado ou som.
"""
import hashlib
from pathlib import Path
import cv2
import numpy as np

LIMIARES=(.18,.25,.32)

def recortar(im, caixa):
    if im.ndim!=3 or im.shape[2]!=3 or len(caixa)!=4: raise ValueError("Imagem ou caixa inválida")
    a,b,c,d=map(float,caixa)
    if not (0<=a<c<=1 and 0<=b<d<=1): raise ValueError("Caixa fora da imagem")
    h,w=im.shape[:2]
    x,y,X,Y=round(a*w),round(b*h),round(c*w),round(d*h)
    if min(X-x,Y-y)<12: raise ValueError("Região muito pequena")
    return im[y:Y,x:X].copy()

def mascara(im, limiar):
    # O fechamento local estima o fundo e preserva traços grossos.
    v=im.max(axis=2).astype(np.uint8)
    k=min(101,max(15,round(min(v.shape)/4)|1))
    fundo=cv2.morphologyEx(v,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(k,k)))
    contraste=(fundo.astype(np.float32)-v)/np.maximum(fundo,40)
    m=(contraste>=limiar).astype(np.uint8)
    n,lab,st,_=cv2.connectedComponentsWithStats(m,connectivity=8)
    keep=st[:,4]>=max(4,round(m.size*.00015))
    keep[0]=False
    return keep[lab].astype(np.uint8)

def normalizar(m):
    if not m.any(): raise ValueError("Sem tinta suficiente")
    x,y,w,h=cv2.boundingRect(m)
    a=m[y:y+h,x:x+w]
    k=76/max(w,h)
    a=cv2.resize(a.astype(np.float32),(max(1,round(w*k)),max(1,round(h*k))),interpolation=cv2.INTER_AREA if k<1 else cv2.INTER_NEAREST)
    a=(a>=.35).astype(np.uint8)
    z=np.zeros((96,96),np.uint8)
    y=(96-a.shape[0])//2;x=(96-a.shape[1])//2
    z[y:y+a.shape[0],x:x+a.shape[1]]=a
    if not z.any():raise ValueError("Sem tinta normalizada")
    return z

def distancia(a,b):
    dx=cv2.distanceTransform(1-a,cv2.DIST_L2,5)
    dy=cv2.distanceTransform(1-b,cv2.DIST_L2,5)
    return float((dx[b>0].mean()+dy[a>0].mean())/2)

def comparar(im_a,caixa_a,im_b,caixa_b):
    a=recortar(im_a,caixa_a);b=recortar(im_b,caixa_b)
    medidas=[]
    for t in LIMIARES:
        ma=mascara(a,t);mb=mascara(b,t)
        try:
            x=normalizar(ma);y=normalizar(mb)
        except ValueError:
            medidas.append({"limiar":t,"distancia":None});continue
        op=[]
        for ang in (-8,0,8):
            z=cv2.warpAffine(y,cv2.getRotationMatrix2D((47.5,47.5),ang,1),(96,96),flags=cv2.INTER_NEAREST)
            if z.any():op.append((distancia(x,z),ang))
        d,ang=min(op)
        medidas.append({"limiar":t,"distancia":round(d,4),"rotacao_b":ang,
                        "componentes_a":cv2.connectedComponents(ma,connectivity=8)[0]-1,
                        "componentes_b":cv2.connectedComponents(mb,connectivity=8)[0]-1})
    valid=[x["distancia"] for x in medidas if x["distancia"] is not None]
    return {"medidas":medidas,"mediana":float(np.median(valid)) if valid else None,
            "caixa_a":list(caixa_a),"caixa_b":list(caixa_b),"estado":"comparacao_exploratoria_sem_limiar_validado",
            "identidade":None,"nome":None,"pronuncia":None,"significado":None}

def comparar_arquivos(a,caixa_a,b,caixa_b):
    from .fotografias import ler
    pa,pb=Path(a),Path(b)
    out=comparar(ler(pa),caixa_a,ler(pb),caixa_b)
    out["origens"]=[{"arquivo":p.name,"sha256":hashlib.sha256(p.read_bytes()).hexdigest()} for p in (pa,pb)]
    return out
