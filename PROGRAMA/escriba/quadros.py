"""Quadros e correspondências visuais em coordenadas da fotografia de referência."""
import cv2, numpy as np
from .laboratorio import save
from .fotografias import ler
import json

# Anotação aproximada da primeira fotografia fornecida, não reconhecimento automático.
PERFIL=[(f'E{i+1}','elemento',b) for i,b in enumerate([
(.064,.55,.076,.051),(.165,.545,.076,.052),(.262,.544,.086,.051),(.376,.544,.082,.05),
(.487,.542,.078,.05),(.597,.54,.082,.05),(.712,.539,.082,.05),(.822,.541,.08,.05)])]+[
(f'R{i+1}','receita',b) for i,b in enumerate([(.025,.712,.22,.133),(.265,.715,.217,.139),(.509,.717,.244,.144),(.778,.72,.22,.143)])]

def detectar(im):
    g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    mask=cv2.Canny(cv2.GaussianBlur(g,(5,5),0),35,110)
    mask=cv2.morphologyEx(mask,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))
    H,W=g.shape; out=[]
    for c in cv2.findContours(mask,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)[0]:
        a=cv2.contourArea(c); q=cv2.approxPolyDP(c,.035*cv2.arcLength(c,True),True)
        if not .0015*W*H<a<.12*W*H or len(q)!=4 or not cv2.isContourConvex(q):continue
        x,y,w,h=cv2.boundingRect(q)
        if not .55<w/h<2.0 or a/(w*h)<.65:continue
        out.append((x,y,w,h))
    keep=[]
    for b in sorted(out,key=lambda b:b[2]*b[3],reverse=True):
        x,y,w,h=b
        if any(max(0,min(x+w,X+U)-max(x,X))*max(0,min(y+h,Y+V)-max(y,Y))>.65*min(w*h,U*V) for X,Y,U,V in keep):continue
        keep.append(b)
    return sorted(keep,key=lambda b:(b[1],b[0]))

def interno(im,b):
    x,y,w,h=b; m=max(2,round(min(w,h)*.12))
    return im[y+m:y+h-m,x+m:x+w-m]

def tinta(im):
    g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    return cv2.adaptiveThreshold(g,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,21,7)

def comparar(el,rec):
    a=tinta(el); b=tinta(rec)
    if min(a.shape)<5 or min(b.shape)<5:return None
    # Remove margens vazias; mantém componentes internos.
    pts=cv2.findNonZero(a)
    if pts is None:return None
    x,y,w,h=cv2.boundingRect(pts);a=a[y:y+h,x:x+w]
    best=None
    for s in (.25,.35,.5,.65,.8,1.):
        W,H=max(5,round(w*s)),max(5,round(h*s))
        if W>b.shape[1] or H>b.shape[0]:continue
        t=cv2.resize(a,(W,H),interpolation=cv2.INTER_AREA)
        if t.std()<1:continue
        v=cv2.matchTemplate(b,t,cv2.TM_CCOEFF_NORMED)
        _,score,_,loc=cv2.minMaxLoc(v)
        if best is None or score>best['score']:best={'score':round(float(score),4),'bbox':[int(loc[0]),int(loc[1]),W,H]}
    return best

class Quadros:
    def __init__(self,lab,livro,pagina):
        lab.dados(livro,pagina)
        self.folder=lab.base/livro/pagina;self.path=self.folder/'quadros_ref.json'
        self.im=ler(self.folder/'original.bin');self.H,self.W=self.im.shape[:2]
    def estado(self):
        return json.loads(self.path.read_text(encoding='utf8')) if self.path.exists() else []
    def perfil(self):
        if self.estado():raise ValueError('Já há regiões; não serão sobrescritas.')
        save(self.path,[{'id':i,'tipo':t,'bbox':[round(v*d) for v,d in zip(b,(self.W,self.H,self.W,self.H))],'origem':'anotação aproximada do usuário'} for i,t,b in PERFIL])
    def adicionar(self,t,b):
        x,y,w,h=map(int,b)
        if t not in ('elemento','receita') or min(x,y)<0 or min(w,h)<15 or x+w>self.W or y+h>self.H:raise ValueError('Região inválida')
        e=self.estado(); i=1
        while any(r['id']==t[0].upper()+str(i) for r in e):i+=1
        e.append({'id':t[0].upper()+str(i),'tipo':t,'bbox':[x,y,w,h],'origem':'manual'});save(self.path,e)
    def excluir(self,i):
        save(self.path,[r for r in self.estado() if r['id']!=i])
    def matriz(self,usar_fusao=False):
        im=self.im
        if usar_fusao:
            im=cv2.imread(str(self.folder/'fotografias'/'fusao.png'))
            if im is None or im.shape!=self.im.shape:raise ValueError('Fusão ausente ou incompatível')
        e=self.estado();out=[]
        for a in e:
            if a['tipo']!='elemento':continue
            for b in e:
                if b['tipo']!='receita':continue
                m=comparar(interno(im,a['bbox']),interno(im,b['bbox']))
                out.append({'elemento':a['id'],'receita':b['id'],'resultado':m,'estado':'experimental'})
        save(self.folder/'comparacao_quadros.json',{'fonte':'fusao' if usar_fusao else 'original','resultados':out,'nota':'Semelhança visual não demonstra presença do elemento.'})
        return out
