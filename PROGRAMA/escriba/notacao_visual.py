"""Propostas de notação gráfica; nunca atribui valor matemático ou linguístico confirmado."""
import cv2,numpy as np, hashlib
from .mesa_traducao import caixa,iou

def detectar(im,regiao=(0,0,1,1)):
    x,y,X,Y=caixa(regiao);H,W=im.shape[:2];a,b,c,d=int(x*W),int(y*H),int(np.ceil(X*W)),int(np.ceil(Y*H));g=cv2.cvtColor(im[b:d,a:c],cv2.COLOR_BGR2GRAY)
    if min(g.shape)<15:return []
    s=min(1,1700/max(g.shape));g=cv2.resize(g,None,fx=s,fy=s,interpolation=cv2.INTER_AREA) if s<1 else g
    h,w=g.shape;out=[]
    def add(kind,bb,metodo):
        l,t,r,q=bb; box=[max(x,(a+l/s)/W),max(y,(b+t/s)/H),min(X,(a+r/s)/W),min(Y,(b+q/s)/H)]
        if box[0]>=box[2] or box[1]>=box[3]:return
        for v in out:
            if v['funcao_candidata']==kind and iou(v['caixa'],box)>.64:
                if metodo not in v['tratamentos']:v['tratamentos'].append(metodo)
                return
        out.append({'id':'a_n'+hashlib.sha256(str((kind,box)).encode()).hexdigest()[:16],'caixa':box,'tipo':'indefinido','origem':'automática','estado':'pendente','sugestao':None,'metodo':'notação visual','funcao_candidata':kind,'tratamentos':[metodo],'aviso':'Hipótese de forma; não é tradução nem operação confirmada.'})
    for k in (31,61,101):
        k=min(k,min(h,w)//2*2-1)
        if k<3:continue
        z=cv2.adaptiveThreshold(g,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,k,10)
        for close in (1,3):
            mask=z if close==1 else cv2.morphologyEx(z,cv2.MORPH_CLOSE,np.ones((close,close),np.uint8))
            cs,_=cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
            for cnt in cs:
                l,t,ww,hh=cv2.boundingRect(cnt)
                if min(ww,hh)<max(18,min(h,w)*.025) or ww>w*.8 or hh>h*.8 or not .55<ww/hh<1.8:continue
                if l==0 or t==0 or l+ww==w or t+hh==h:continue
                if cv2.contourArea(cnt)<.54*ww*hh:continue
                p=cv2.approxPolyDP(cnt,.035*cv2.arcLength(cnt,True),True)
                if len(p)==4 and cv2.isContourConvex(p):add('moldura quadrangular',(l,t,l+ww,t+hh),f'{k}/{close}')
        _,_,stats,_=cv2.connectedComponentsWithStats(z,8)
        bars=[(int(l),int(t),int(ww),int(hh)) for l,t,ww,hh,area in stats[1:] if 5<=ww<=min(100,w*.2) and 1<=hh<=ww*.55 and ww>=1.8*hh and area>=.42*ww*hh]
        bars.sort(key=lambda v:v[1]);bars=bars[:3000]
        for i,(l,t,ww,hh) in enumerate(bars):
            for L,T,WW,HH in bars[i+1:]:
                gap=T-t-hh
                if gap>ww*.95:break
                if gap<1 or not .6<=WW/ww<=1.65:continue
                overlap=min(l+ww,L+WW)-max(l,L)
                if overlap<.70*min(ww,WW) or abs(l+ww/2-L-WW/2)>max(2,.22*ww):continue
                if gap<.08*ww:continue
                add('duas barras paralelas (=?)',(min(l,L),t,max(l+ww,L+WW),T+HH),f'{k}')
    return sorted(out,key=lambda r:(-len(r['tratamentos']),r['caixa'][1],r['caixa'][0]))[:300]
