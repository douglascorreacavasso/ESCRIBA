"""Inspeção não generativa de recortes na resolução nativa. Não altera a fonte."""
import math
from pathlib import Path
import cv2
import numpy as np

MODOS=('Original','Cinza','Contraste local','Iluminação compensada','Nitidez moderada')

def ler_nativo(path):
    p=Path(path)
    if p.stat().st_size>40_000_000: raise ValueError('Imagem acima de 40 MB')
    im=cv2.imdecode(np.frombuffer(p.read_bytes(),np.uint8),cv2.IMREAD_COLOR)
    if im is None or im.shape[0]*im.shape[1]>25_000_000: raise ValueError('Imagem inválida ou acima de 25 MP')
    return im

def recorte(im,caixa,margem=.08):
    if len(caixa)!=4 or not 0<=margem<=.5: raise ValueError('Região ou margem inválida')
    x,y,X,Y=map(float,caixa);h,w=im.shape[:2]
    if not all(map(math.isfinite,(x,y,X,Y))) or not 0<=x<X<=1 or not 0<=y<Y<=1:raise ValueError('Região inválida')
    dx=(X-x)*margem;dy=(Y-y)*margem
    a,b,c,d=max(0,math.floor((x-dx)*w)),max(0,math.floor((y-dy)*h)),min(w,math.ceil((X+dx)*w)),min(h,math.ceil((Y+dy)*h))
    if (c-a)*(d-b)>2_000_000:raise ValueError('Selecione uma região menor (até 2 MP)')
    return im[b:d,a:c].copy(),[a,b,c,d]

def variantes(crop):
    if crop.size==0:raise ValueError('Recorte vazio')
    g=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
    # Filtro leve, sem limiarização obrigatória nem remoção de microtraços.
    suave=cv2.bilateralFilter(g,5,18,18)
    clahe=cv2.createCLAHE(clipLimit=2.,tileGridSize=(max(1,min(8,g.shape[1]//16)),max(1,min(8,g.shape[0]//16))))
    local=clahe.apply(suave)
    sigma=max(2.,min(18.,min(g.shape)/7))
    fundo=cv2.GaussianBlur(g.astype(np.float32),(0,0),sigma)
    comp=np.clip(200.*g.astype(np.float32)/np.maximum(fundo,20),0,255).astype(np.uint8)
    sharp=cv2.addWeighted(local,1.35,cv2.GaussianBlur(local,(0,0),.85),-.35,0)
    return dict(zip(MODOS,(crop.copy(),g,local,comp,sharp)))

def ampliar(im,fator=4,pixels=False):
    if fator not in (1,2,3,4,6,8):raise ValueError('Zoom inválido')
    h,w=im.shape[:2]
    if h*w*fator*fator>12_000_000:raise ValueError('Zoom excede 12 MP; diminua a região ou o fator')
    return cv2.resize(im,(w*fator,h*fator),interpolation=cv2.INTER_NEAREST if pixels else cv2.INTER_CUBIC)

def qualidade(crop):
    g=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
    return {'largura_nativa':g.shape[1],'altura_nativa':g.shape[0], 'contraste_p05_p95':round(float(np.percentile(g,95)-np.percentile(g,5)),2),'variancia_laplaciano':round(float(cv2.Laplacian(g,cv2.CV_32F).var()),2),'aviso':'Indicadores relativos; nitidez pode incluir ruído. Zoom não recupera informação ausente.'}
