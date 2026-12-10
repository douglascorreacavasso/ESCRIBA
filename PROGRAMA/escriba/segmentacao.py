"""Segmentação alternativa não destrutiva. Resultados são candidatos, não caracteres."""
import cv2
import numpy as np

def analisar(mask, h_ref=None):
    if mask.ndim != 2 or not mask.size: raise ValueError("Máscara inválida")
    m=(mask>0).astype(np.uint8)
    n,lab,st,_=cv2.connectedComponentsWithStats(m,8)
    h,w=m.shape
    valid=st[1:][(st[1:,4]>=6)&(st[1:,3]>=4)&(st[1:,3]<max(5,h*.05))]
    ref=float(h_ref or (np.median(valid[:,3]) if len(valid) else 20))
    if not np.isfinite(ref) or ref<=0: raise ValueError("Escala inválida")
    out=[]
    for i,(x,y,bw,bh,a) in enumerate(st[1:],1):
        x,y,bw,bh,a=map(int,(x,y,bw,bh,a))
        tipo="estrutura" if bh>4*ref or bw>8*ref else "micro" if a<max(6,.02*ref**2) else "texto_candidato"
        sub=lab[y:y+bh,x:x+bw]==i
        perfil=sub.sum(0)
        acumulado=np.cumsum(perfil)
        cortes=[]
        if tipo=="texto_candidato" and bw>1.5*ref:
            # Apenas vales estreitos e bem sustentados por tinta nos dois lados.
            for k in range(2,bw-2):
                if perfil[k]<=max(1,.10*bh) and perfil[k]<perfil[k-1] and perfil[k]<=perfil[k+1]:
                    if acumulado[k-1]>=max(6,.12*a) and a-acumulado[k-1]>=max(6,.12*a):
                        cortes.append(k)
        out.append(dict(id=i,bbox=[x,y,bw,bh],area=a,tipo=tipo,cortes_candidatos=cortes,estado="revisar"))
    return dict(altura_referencia=ref,componentes=out,pixels_tinta=int(m.sum()),
                pixels_catalogados=sum(c["area"] for c in out), tamanho=[w,h])

def visualizar(mask, dados):
    img=cv2.cvtColor(255-(mask>0).astype(np.uint8)*255,cv2.COLOR_GRAY2BGR)
    for c in dados["componentes"]:
        x,y,w,h=c["bbox"]
        cor={"estrutura":(180,80,150),"micro":(120,120,120),"texto_candidato":(60,140,50)}[c["tipo"]]
        cv2.rectangle(img,(x,y),(x+w-1,y+h-1),cor,1)
        for k in c["cortes_candidatos"]: cv2.line(img,(x+k,y),(x+k,y+h-1),(0,120,240),1)
    return img
