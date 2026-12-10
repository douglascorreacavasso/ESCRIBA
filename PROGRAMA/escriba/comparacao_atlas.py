"""Comparação visual local, sem inferência de fonemas."""
import cv2
import numpy as np

def perfil(mask):
    m=(np.asarray(mask)>0).astype("uint8")
    if m.ndim!=2 or not m.any(): raise ValueError("Máscara vazia ou inválida")
    x,y,w,h=cv2.boundingRect(m)
    m=m[y:y+h,x:x+w]
    _,hie=cv2.findContours(m,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    holes=int(sum(v[3]>=0 for v in hie[0])) if hie is not None else 0
    n=cv2.connectedComponents(m,connectivity=8)[0]-1
    k=48/max(w,h)
    a=cv2.resize(m.astype("float32"),(max(1,round(w*k)),max(1,round(h*k))),interpolation=cv2.INTER_AREA if k<1 else cv2.INTER_NEAREST)
    canvas=np.zeros((64,64),np.uint8)
    yy=(64-a.shape[0])//2;xx=(64-a.shape[1])//2
    canvas[yy:yy+a.shape[0],xx:xx+a.shape[1]]=(a>=.35)
    if not canvas.any(): raise ValueError("Traço não preservado na normalização")
    return {"mask":canvas,"holes":holes,"parts":n,"aspect":float(np.log(w/h))}

def comparar(a,b):
    if a["holes"]!=b["holes"] or a["parts"]!=b["parts"] or abs(a["aspect"]-b["aspect"])>.6:
        return None
    x=a["mask"];y=b["mask"]
    dx=cv2.distanceTransform(1-x,cv2.DIST_L2,5)
    best=None
    for angle in (0,-8,8):
        z=cv2.warpAffine(y,cv2.getRotationMatrix2D((31.5,31.5),angle,1),(64,64),flags=cv2.INTER_NEAREST)
        if not z.any():continue
        dz=cv2.distanceTransform(1-z,cv2.DIST_L2,5)
        d=float((dx[z>0].mean()+dz[x>0].mean())/2)
        if best is None or d<best:best=d
    return best

def buscar(mask, componentes, labels, alvo, limite=12):
    if not 1<=limite<=50:raise ValueError("Limite inválido")
    def extrair(c):
        x,y,w,h=c["bbox"]
        return perfil(labels[y:y+h,x:x+w]==c["id"])
    a=extrair(alvo); resultados=[]
    for c in componentes:
        if c["id"]==alvo["id"] or c["tipo"]!=alvo["tipo"]:continue
        if c["lacunas"]!=alvo["lacunas"]:continue
        if abs(np.log(c["proporcao"]/alvo["proporcao"]))>.6:continue
        try:d=comparar(a,extrair(c))
        except ValueError:continue
        if d is not None and d<=2.5:resultados.append((d,c))
    return sorted(resultados,key=lambda t:(t[0],t[1]["id"]))[:limite]
