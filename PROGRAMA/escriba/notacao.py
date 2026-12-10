"""Notação desconhecida: geometria, não interpretação musical."""
import cv2
import numpy as np
from .laboratorio import save

def validar(bbox, shape):
    if len(bbox)!=4 or not all(np.isfinite(bbox)): raise ValueError('Região inválida')
    x,y,w,h=map(int,bbox); H,W=shape[:2]
    if x<0 or y<0 or w<8 or h<8 or x+w>W or y+h>H: raise ValueError('Região fora da imagem')
    return x,y,w,h

def linhas(mask):
    h,w=mask.shape
    horizontal=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((1,max(8,int(w*.40))),np.uint8))
    ys=np.flatnonzero(np.count_nonzero(horizontal,axis=1)>=w*.40)
    runs=np.split(ys,np.flatnonzero(np.diff(ys)>1)+1)
    return [float(np.mean(r)) for r in runs if len(r)]

def analisar(mask,bbox):
    x,y,w,h=validar(bbox,mask.shape); crop=mask[y:y+h,x:x+w].copy(); ls=linhas(crop)
    # Remoção apenas na cópia de investigação; cruzamentos podem fragmentar sinais.
    horizontal=cv2.morphologyEx(crop,cv2.MORPH_OPEN,np.ones((1,max(8,int(w*.40))),np.uint8))
    rest=cv2.subtract(crop,horizontal)
    n,_,stats,cent=cv2.connectedComponentsWithStats(rest)
    sinais=[]
    for i in range(1,n):
        a,b,c,d,area=map(int,stats[i]); cx,cy=map(float,cent[i])
        if area<3:continue
        sinais.append(dict(bbox=[x+a,y+b,c,d],x_rel=cx/w,y_rel=cy/h,distancia_linha_px=round(cy-min(ls,key=lambda z:abs(z-cy)),3) if ls else None))
    sinais.sort(key=lambda s:s['x_rel'])
    return dict(bbox=[x,y,w,h],linhas_y=[y+z for z in ls],intervalos_px=np.diff(ls).tolist(),fragmentos=sinais,estado='experimental',notas_confirmadas=0)

class Notacao:
    def __init__(self,lab,b,p):
        lab.dados(b,p); self.path=lab.base/b/p/'notacao.json'; self.im=cv2.imread(str(self.path.parent/'tinta.png'),0)
        if self.im is None:raise ValueError('Etapa tinta indisponível; importe novamente a página.')
        self.mask=255-self.im
    def estado(self):
        import json
        return json.loads(self.path.read_text(encoding='utf8')) if self.path.exists() else []
    def adicionar(self,bbox):
        r=analisar(self.mask,bbox); regs=self.estado(); regs.append(r); save(self.path,regs);return r
    def excluir(self,i):
        regs=self.estado(); regs.pop(i);save(self.path,regs)
