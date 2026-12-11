"""Descritor de regiões de tinta. Janelas não equivalem a glifos validados."""
import cv2
import numpy as np


def perfil(contraste, limiar=15):
    c=np.asarray(contraste)
    if c.ndim!=2 or min(c.shape)<8 or c.dtype.kind not in 'buif' or not np.isfinite(c).all() or np.any((c<0)|(c>255)) or not 1<=limiar<=255:
        raise ValueError('Janela ou limiar inválido')
    b=(c>=limiar).astype(np.uint8)
    n,l,s,_=cv2.connectedComponentsWithStats(b,connectivity=8)
    for i in range(1,n):
        if s[i,cv2.CC_STAT_AREA]<3: b[l==i]=0
    # Preserva posição e orientação na janela; não recorta cada zona isoladamente.
    a=cv2.resize(b.astype(np.float32),(24,24),interpolation=cv2.INTER_AREA)
    return dict(zonas=[a[:6],a[6:18],a[18:]], tinta=int(b.sum()),
                borda=bool(b[0].any() or b[-1].any() or b[:,0].any() or b[:,-1].any()),
                mascara=b, validado=False)


def similaridade(a,b):
    a,b=np.asarray(a),np.asarray(b)
    if a.shape!=b.shape or a.ndim!=2 or not a.size or any(x.dtype.kind not in 'buif' or not np.isfinite(x).all() or np.any((x<0)|(x>1)) for x in (a,b)):
        raise ValueError('Descritores incompatíveis')
    u=np.maximum(a,b).sum()
    return float(np.minimum(a,b).sum()/u) if u>1e-6 else None


def comparar(a,b):
    if len(a['zonas'])!=3 or len(b['zonas'])!=3: raise ValueError('Três zonas exigidas')
    return [similaridade(x,y) for x,y in zip(a['zonas'],b['zonas'])]


def candidato_modificador(a,b,central=.60,periferico=.35):
    if not 0<=central<=1 or not 0<=periferico<=1: raise ValueError('Limiares inválidos')
    s=comparar(a,b)
    if s[1] is None or s[1]<central: return []
    return [nome for i,nome in ((0,'superior'),(2,'inferior')) if s[i] is not None and s[i]<=periferico]
