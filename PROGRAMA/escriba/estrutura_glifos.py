"""Descritores estáticos de esqueletos. Não inferem ordem ou movimento da pena."""
import cv2,numpy as np

def afinar(mask):
    # Zhang-Suen, duas subiterações, sem dependência opencv-contrib.
    z=np.pad((mask>0).astype(np.uint8),1)
    for _ in range(max(z.shape)*2):
        mudou=False
        for fase in (0,1):
            p=z[1:-1,1:-1]
            v=[z[:-2,1:-1],z[:-2,2:],z[1:-1,2:],z[2:,2:],
               z[2:,1:-1],z[2:,:-2],z[1:-1,:-2],z[:-2,:-2]]
            n=sum(v);t=sum((a==0)&(b==1) for a,b in zip(v,v[1:]+v[:1]))
            a,b,c,d=v[0],v[2],v[4],v[6]
            ok=(a*b*c==0)&(b*c*d==0) if fase==0 else (a*b*d==0)&(a*c*d==0)
            rem=(p==1)&(n>=2)&(n<=6)&(t==1)&ok
            if rem.any():p[rem]=0;mudou=True
        if not mudou:break
    return z[1:-1,1:-1].copy()

def estruturar(mask):
    s=afinar(mask)
    if int(s.sum())<5:return None
    z=np.pad(s,1);p=z[1:-1,1:-1]
    v=[z[:-2,1:-1],z[:-2,2:],z[1:-1,2:],z[2:,2:],
       z[2:,1:-1],z[2:,:-2],z[1:-1,:-2],z[:-2,:-2]]
    # Número de transições ao redor do pixel, menos sensível a vizinhos diagonais.
    t=sum((a==0)&(b==1) for a,b in zip(v,v[1:]+v[:1]))
    ends=int(((p==1)&(t==1)).sum())
    jun=((p==1)&(t>=3)).astype(np.uint8)
    junctions=int(cv2.connectedComponents(jun,connectivity=8)[0]-1)
    # Histograma de adjacências em quatro orientações sem contar a aresta duas vezes.
    hist=np.array([int((p*u).sum()) for u in (v[2],v[3],v[4],v[5])],np.float64)
    hist/=max(1,hist.sum())
    return dict(esqueleto=s,dist=cv2.distanceTransform(1-s,cv2.DIST_L2,5)/max(s.shape),
        orientacoes=hist,extremidades=ends,ramificacoes=junctions,pixels=int(s.sum()))

def descrever(q):
    if q is None:return None
    return dict(extremidades=q['extremidades'],ramificacoes=q['ramificacoes'],pixels=q['pixels'],
        orientacoes=[round(float(x),6) for x in q['orientacoes']])

def distancia(a,b):
    if a is None or b is None:return None
    x=a['esqueleto']>0;y=b['esqueleto']>0
    d=(float(b['dist'][x].mean())+float(a['dist'][y].mean()))/2
    o=float(np.abs(a['orientacoes']-b['orientacoes']).sum()/2)
    return dict(distancia_esqueleto=round(d,6),distancia_orientacoes=round(o,6),
        diferenca_extremidades=abs(a['extremidades']-b['extremidades']),
        diferenca_ramificacoes=abs(a['ramificacoes']-b['ramificacoes']))

def elegivel(d):
    return d is not None and d['distancia_esqueleto']<=.025 and d['distancia_orientacoes']<=.20 and d['diferenca_extremidades']<=1 and d['diferenca_ramificacoes']<=1
