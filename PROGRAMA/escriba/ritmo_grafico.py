"""Medição de ritmo gráfico sem pressupor direção de leitura ou valor textual."""
import cv2
import numpy as np


def perfil_periodico(imagem, faixa, lags=range(18,40), raio=13):
    """faixa = x inicial, x final, y inicial, y final. Todos em pixels.
    O intervalo dominante mede contraste, inclusive linhas do papel.
    """
    g=cv2.cvtColor(imagem,cv2.COLOR_BGR2GRAY) if imagem.ndim==3 else imagem
    if g.ndim!=2 or not g.size: raise ValueError('Imagem inválida')
    x0,x1,y0,y1=map(int,faixa); h,w=g.shape
    lags=list(lags)
    if not (0<=y0<y1<=h and raio<=min(x0,x1) and max(x0,x1)+raio<w and raio>=0 and lags and min(lags)>0 and max(lags)<(y1-y0)//2):
        raise ValueError('Faixa ou intervalo inválido')
    c=cv2.subtract(cv2.GaussianBlur(g,(0,0),4),g)
    yy=np.arange(y0,y1); xx=np.rint(x0+(x1-x0)*(yy-y0)/(y1-y0)).astype(int)
    sig=c[yy[:,None],xx[:,None]+np.arange(-raio,raio+1)].mean(axis=1)
    sig=sig-sig.mean(); vals={}
    for l in lags:
        a,b=sig[:-l],sig[l:]
        if a.std()>1e-9 and b.std()>1e-9: vals[l]=float(np.corrcoef(a,b)[0,1])
    if not vals:return dict(intervalo=None,correlacao=None,validado=False)
    k=max(vals,key=vals.get)
    return dict(intervalo=int(k),correlacao=vals[k],validado=False)
