"""Descritores gráficos; não inferem pronúncia a partir da forma."""
import cv2
import numpy as np
import json, time, uuid
from .laboratorio import save

def descrever(img):
    if img is None or img.ndim != 2 or not img.size: raise ValueError("Recorte inválido")
    if max(img.shape)>256:
        f=256/max(img.shape); img=cv2.resize(img,(max(1,round(img.shape[1]*f)),max(1,round(img.shape[0]*f))),interpolation=cv2.INTER_AREA)
    _,ink=cv2.threshold(img,0,255,cv2.THRESH_BINARY_INV|cv2.THRESH_OTSU)
    pts=cv2.findNonZero(ink)
    if pts is None: return None
    x,y,w,h=cv2.boundingRect(pts); ink=ink[y:y+h,x:x+w]
    n,labels,stats,cent=cv2.connectedComponentsWithStats(ink)
    parts=[]
    for i in range(1,n):
        a,b,c,d,area=map(int,stats[i])
        if area<2: continue
        piece=(labels[b:b+d,a:a+c]==i).astype(np.uint8)*255
        f=14/max(c,d); r=cv2.resize(piece,(max(1,round(c*f)),max(1,round(d*f))),interpolation=cv2.INTER_AREA)
        canvas=np.zeros((16,16),np.uint8); yy=(16-r.shape[0])//2; xx=(16-r.shape[1])//2
        canvas[yy:yy+r.shape[0],xx:xx+r.shape[1]]=r
        parts.append(dict(bbox=[a/w,b/h,c/w,d/h],area=area/(w*h),centro=[float(cent[i][0]/w),float(cent[i][1]/h)],vetor=(cv2.resize(canvas,(8,8),interpolation=cv2.INTER_AREA)/255).flatten().round(4).tolist()))
    # skeleton morphological approximation, not actual pen stroke order
    norm=cv2.resize(ink,(48,48),interpolation=cv2.INTER_NEAREST)
    sk=np.zeros_like(norm); work=norm.copy(); kernel=cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3))
    for _ in range(48):
        er=cv2.erode(work,kernel,borderType=cv2.BORDER_CONSTANT,borderValue=0)
        opened=cv2.dilate(er,kernel)
        sk=cv2.bitwise_or(sk,cv2.subtract(work,opened)); work=er
        if not cv2.countNonZero(work): break
    s=(sk>0).astype(np.uint8)
    neighbors=cv2.filter2D(s,cv2.CV_16S,np.ones((3,3),np.uint8),borderType=cv2.BORDER_CONSTANT)-s
    contours,hier=cv2.findContours(ink,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    holes=sum(int(v[3]>=0) for v in hier[0]) if hier is not None else 0
    return dict(proporcao=w/h,densidade=float(np.mean(ink>0)),lacunas=holes,componentes=parts,
                pontas_aproximadas=int(np.sum((s>0)&(neighbors==1))),ramificacoes_aproximadas=int(np.sum((s>0)&(neighbors>=3))))

def analisar_pagina(lab,b,p,limite=2000):
    dados=lab.dados(b,p); pasta=lab.base/b/p
    grupos=[]; vetores=[]; registros=[]; total=0; nao_classificados=0
    for glyph in dados['simbolos'][:limite]:
        d=descrever(cv2.imread(str(pasta/glyph['arquivo']),0))
        if d is None: continue
        for comp in d['componentes']:
            v=np.array(comp.pop('vetor'),dtype=np.float32)
            dist=np.mean((np.asarray(vetores)-v)**2,axis=1) if vetores else []
            if len(dist) and min(dist)<.025: idx=int(np.argmin(dist))
            elif len(vetores)<512:
                idx=len(vetores);vetores.append(v);grupos.append(dict(id=f'C{idx+1:04}',ocorrencias=0))
            else: comp['familia']=None; nao_classificados+=1; continue
            comp['familia']=grupos[idx]['id'];grupos[idx]['ocorrencias']+=1;total+=1
        registros.append(dict(glifo=glyph['id'],**d))
    result=dict(versao=1,glifos=registros,familias=grupos,total_componentes_classificados=total,componentes_nao_classificados=nao_classificados,amostra_limitada=len(dados['simbolos'])>limite,observacao='Famílias visuais candidatas; componentes conectados não equivalem necessariamente a radicais ou fonemas.')
    save(pasta/'morfologia.json',result);return result

def pista_fonetica(lab,b,grupo,som,peso):
    if grupo not in lab.livro(b)['grupos']: raise ValueError('Grupo inexistente')
    if not som.strip() or len(som)>120 or peso not in (.2,.6,.9): raise ValueError('Pista inválida')
    path=lab.base/b/'pistas_foneticas.json'
    items=json.loads(path.read_text(encoding='utf8')) if path.exists() else []
    item=dict(id=uuid.uuid4().hex,grupo=grupo,som=som.strip(),peso=peso,estado='experimental',fonte='usuario',hora=time.time())
    items.append(item);save(path,items);return item
