"""Ajusta limites propostos em faixas alinhadas. Não determina glifos ou leitura."""
import numpy as np


def _mascara(mascara):
    a=np.asarray(mascara)
    if a.ndim!=2 or min(a.shape)<2 or a.dtype.kind not in 'buif' or not np.isfinite(a).all() or np.any(a<0):
        raise ValueError('Máscara inválida')
    return a>0


def _limites(limites,h,minimo=1):
    l=list(limites)
    if len(l)<2 or any(not isinstance(v,(int,np.integer)) or isinstance(v,(bool,np.bool_)) for v in l) or l[0]!=0 or l[-1]!=h or any(b-a<minimo for a,b in zip(l,l[1:])):
        raise ValueError('Limites inválidos')
    return l


def custo_corte(mascara):
    b=_mascara(mascara)
    if b.ndim!=2 or min(b.shape)<2:
        raise ValueError('Máscara inválida')
    cima,baixo=b[:-1],b[1:]
    viz=baixo.copy()
    viz[:,1:] |= baixo[:,:-1]
    viz[:,:-1] |= baixo[:,1:]
    return np.r_[0,np.count_nonzero(cima & viz,axis=1),0]


def ajustar(mascaras, limites, deslocamento=8, minimo=12, penalidade=.15):
    m=[_mascara(x) for x in mascaras]
    if not m or any(x.shape!=m[0].shape for x in m):
        raise ValueError('Máscaras incompatíveis')
    if m[0].ndim!=2: raise ValueError('Faixa 2D exigida')
    h,w=m[0].shape
    if any(not isinstance(v,(int,np.integer)) or isinstance(v,(bool,np.bool_)) for v in (minimo,deslocamento)) or minimo<1 or deslocamento<0 or not np.isfinite(penalidade) or penalidade<0:
        raise ValueError('Parâmetros inválidos')
    l=_limites(limites,h,minimo)
    custo=np.mean([custo_corte(x) for x in m],axis=0)
    estados={0:(0.,[0])}
    for i,p in enumerate(l[1:],1):
        novos={}
        opcoes=[h] if i==len(l)-1 else range(max(1,p-deslocamento),min(h-1,p+deslocamento)+1)
        for q in opcoes:
            cand=[(v+custo[q]+penalidade*abs(q-p),path+[q]) for a,(v,path) in estados.items() if q-a>=minimo]
            if cand: novos[q]=min(cand,key=lambda v:(v[0],v[1]))
        estados=novos
    if h not in estados: raise ValueError('Partição inviável')
    return estados[h][1]


def avaliar(mascara, limites):
    mascara=_mascara(mascara)
    limites=_limites(limites,mascara.shape[0])
    c=custo_corte(mascara)
    return dict(cortes=len(limites)-2, cortes_com_tinta=int(sum(c[q]>0 for q in limites[1:-1])),
                contatos=int(sum(c[q] for q in limites[1:-1])),
                janelas_vazias=int(sum(not np.any(mascara[a:b]) for a,b in zip(limites,limites[1:]))))
