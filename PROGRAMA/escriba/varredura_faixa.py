"""Propostas por faixa selecionada; preserva hipóteses de máscaras independentes."""
import hashlib,math
import cv2,numpy as np
from .revisao_estrutural import mascaras

def propostas(im,regiao):
    x,y,X,Y=map(float,regiao);h,w=im.shape[:2]
    a,b,c,d=int(x*w),int(y*h),min(w,math.ceil(X*w)),min(h,math.ceil(Y*h))
    crop=im[b:d,a:c];H,W=crop.shape[:2]
    if H<12 or W<4*H or H*W>1_000_000:return []
    out=[]
    for metodo,z in mascaras(crop).items():
        if metodo=='linhas_reduzidas':continue
        _,lab,stats,_=cv2.connectedComponentsWithStats(z,connectivity=8);m=np.zeros_like(z)
        for i,(xx,yy,ww,hh,area) in enumerate(stats[1:],1):
            if area>=max(6,H*.10) and hh>=max(3,H*.045) and ww<W*.3 and ww<hh*5:m[lab==i]=1
        cols=np.flatnonzero(m.sum(0)>=2)
        if not len(cols):continue
        groups=np.split(cols,np.where(np.diff(cols)>max(3,round(H*.24))+1)[0]+1)
        for g in groups:
            l,r=int(g[0]),int(g[-1])+1
            if r-l<max(5,H*.12) or r-l>H*2.5:continue
            ys=np.flatnonzero(m[:,l:r].sum(1)>0)
            if len(ys)<H*.2:continue
            padx=max(2,round(H*.08));pady=max(2,round(H*.07))
            bb=[max(x,(a+l-padx)/w),max(y,(b+int(ys[0])-pady)/h),min(X,(a+r+padx)/w),min(Y,(b+int(ys[-1])+1+pady)/h)]
            key=hashlib.sha256((metodo+str([round(v,5) for v in bb])).encode()).hexdigest()[:16]
            out.append({'id':'a_f'+key,'caixa':bb,'tipo':'indefinido','sugestao':None,'origem':'automática','estado':'pendente','metodo':'faixa:'+metodo,'aviso':'Proposta de agrupamento, não unidade linguística.'})
    # Do not merge different segmentations or imply independent photographic evidence.
    return out[:120]
