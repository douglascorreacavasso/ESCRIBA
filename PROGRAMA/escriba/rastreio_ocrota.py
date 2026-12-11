"""Busca visual de símbolos por escala, com reordenação pelo OCROTA instalado.
Não é OCR linguístico; as correspondências são apenas candidatas.
"""
import cv2
import numpy as np


def tinta_visual(im):
    g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    # Subtrai iluminação de baixa frequência, sem completar traços ausentes.
    fundo=cv2.morphologyEx(g,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(17,17)))
    c=cv2.subtract(fundo,g)
    return np.clip(c.astype(np.float32)*3,0,255).astype(np.uint8)


def buscar(modelo, pagina, escalas=(.75,1.,1.25), limite=3):
    from ocrota.comparar_visual import assinatura, semelhanca
    if modelo.ndim!=3 or pagina.ndim!=3 or modelo.shape[2]!=3 or pagina.shape[2]!=3:
        raise ValueError('Imagens BGR exigidas')
    if min(modelo.shape[:2])<8 or not 1<=limite<=20:
        raise ValueError('Modelo pequeno ou limite inválido')
    if len(escalas)>12 or any(not np.isfinite(s) or not .25<=s<=3 for s in escalas):
        raise ValueError('Escalas inválidas')
    # Comparação sem rotação ou espelhamento: podem carregar significado.
    m=tinta_visual(modelo)
    p=tinta_visual(pagina)
    if m.std()<2:
        raise ValueError('Modelo praticamente uniforme')
    a=assinatura(cv2.cvtColor(255-m,cv2.COLOR_GRAY2BGR))
    candidatos=[]
    for s in escalas:
        w,h=max(8,round(m.shape[1]*s)),max(8,round(m.shape[0]*s))
        if w>p.shape[1] or h>p.shape[0]: continue
        t=cv2.resize(m,(w,h),interpolation=cv2.INTER_AREA if s<1 else cv2.INTER_LINEAR)
        r=cv2.matchTemplate(p,t,cv2.TM_CCOEFF_NORMED)
        for _ in range(limite):
            _,v,_,(x,y)=cv2.minMaxLoc(r)
            if not np.isfinite(v) or v<=0: break
            crop=cv2.cvtColor(255-p[y:y+h,x:x+w],cv2.COLOR_GRAY2BGR)
            o=semelhanca(None,[crop],assinaturas_video=[a])/100.
            candidatos.append(dict(caixa=[x,y,x+w,y+h],escala=float(s),correlacao=round(float(v),5),ocrota=round(o,5),nota=round(.7*float(v)+.3*o,5),confirmado=False))
            r[max(0,y-h//2):y+h//2+1,max(0,x-w//2):x+w//2+1]=-1
    candidatos.sort(key=lambda c:-c['nota'])
    out=[]
    for c in candidatos:
        x,y,X,Y=c['caixa']; area=(X-x)*(Y-y)
        repetido=False
        for d in out:
            a,b,A,B=d['caixa']; inter=max(0,min(X,A)-max(x,a))*max(0,min(Y,B)-max(y,b))
            if inter/(area+(A-a)*(B-b)-inter)>.4:
                repetido=True; break
        if not repetido: out.append(c)
        if len(out)>=limite: break
    return out
