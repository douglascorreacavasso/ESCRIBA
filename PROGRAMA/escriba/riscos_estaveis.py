"""Detector de riscos isolados e pares em duas máscaras; não classifica glifos."""
import cv2
import numpy as np
import math


def riscos(mask):
    b=np.asarray(mask)
    if b.ndim!=2 or not b.size or b.dtype.kind not in 'buif' or not np.isfinite(b).all() or np.any(b<0): raise ValueError('Máscara 2D inválida')
    n,lab,st,cent=cv2.connectedComponentsWithStats((b>0).astype(np.uint8),connectivity=8)
    out=[]
    for i,(x,y,w,h,area) in enumerate(st[1:],1):
        if not(7<=area<=250 and 4<=w<=35 and 4<=h<=35): continue
        yy,xx=np.where(lab[y:y+h,x:x+w]==i)
        v,e=np.linalg.eigh(np.cov(np.column_stack((xx,yy)).T))
        a=math.degrees(math.atan2(e[1,-1],e[0,-1]))%180
        if v[-1]/max(.2,v[0])<7 or not (32<=a<=72 or 108<=a<=148): continue
        out.append(dict(caixa=[int(x),int(y),int(x+w),int(y+h)],centro=cent[i].tolist(),angulo=float(a),comprimento=float(math.sqrt(12*v[-1])),id=i,area=int(area)))
    return out,lab


def iou(a,b):
    x,y,X,Y=a;u,v,U,V=b
    i=max(0,min(X,U)-max(x,u))*max(0,min(Y,V)-max(y,v))
    return i/((X-x)*(Y-y)+(U-u)*(V-v)-i)


def parear(rs,lab):
    rs=sorted(rs,key=lambda s:s['centro'][0]); poss=[]
    for i,s in enumerate(rs):
        for t in rs[i+1:]:
            dx,dy=np.array(t['centro'])-s['centro']; L=(s['comprimento']+t['comprimento'])/2
            if dx>50: break
            da=abs(s['angulo']-t['angulo']); ratio=s['comprimento']/t['comprimento']
            if not(.20*L<=dx<=1.30*L and abs(dy)<=.42*L and da<=12 and .67<=ratio<=1.5):continue
            a,b,A,B=s['caixa'];u,v,U,V=t['caixa'];box=[min(a,u),min(b,v),max(A,U),max(B,V)]
            x,y,X,Y=box; r=lab[y:Y,x:X]
            if np.count_nonzero((r>0)&(r!=s['id'])&(r!=t['id']))>.25*(s['area']+t['area']):continue
            cost=da/12+abs(dy)/L+abs(math.log(ratio))
            poss.append((cost,s['id'],t['id'],box))
    # Um traço não pode integrar dois pares na mesma execução.
    used=set(); out=[]
    for _,a,b,box in sorted(poss):
        if a in used or b in used:continue
        used.update((a,b));out.append(dict(ids=[a,b],caixa=box))
    return out


def estaveis(m1,m2,limiar=.55):
    if np.shape(m1)!=np.shape(m2) or not np.isfinite(limiar) or not 0<limiar<=1:
        raise ValueError('Máscaras desalinhadas ou limiar inválido')
    r1,l1=riscos(m1);r2,l2=riscos(m2)
    p1=parear(r1,l1);p2=parear(r2,l2)
    # Correspondência recíproca por sobreposição e orientação.
    cand=[]
    for a in r1:
        for b in r2:
            if abs(a['angulo']-b['angulo'])<=12:
                v=iou(a['caixa'],b['caixa'])
                if v>=limiar:cand.append((v,a['id'],b['id']))
    f={};rev={}
    for v,a,b in sorted(cand,reverse=True):
        if a not in f:f[a]=b
        if b not in rev:rev[b]=a
    m={a:b for a,b in f.items() if rev[b]==a}
    p2ids={frozenset(p['ids']) for p in p2}
    pairs=[p for p in p1 if all(i in m for i in p['ids']) and frozenset(m[i] for i in p['ids']) in p2ids]
    usados={i for p in p1 for i in p['ids']};usados2={i for p in p2 for i in p['ids']}
    singles=[r for r in r1 if r['id'] in m and r['id'] not in usados and m[r['id']] not in usados2]
    return dict(riscos_1=len(r1),riscos_2=len(r2),pares_1=len(p1),pares_2=len(p2),riscos_estaveis=len(m),pares_estaveis=pairs,isolados_estaveis=singles,validado=False)
