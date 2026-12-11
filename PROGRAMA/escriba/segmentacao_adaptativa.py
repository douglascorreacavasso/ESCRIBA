"""Ajusta limites propostos em faixas alinhadas. Não determina glifos ou leitura."""
import numpy as np


def custo_corte(mascara):
    b=np.asarray(mascara,dtype=bool)
    if b.ndim!=2 or min(b.shape)<2:
        raise ValueError('Máscara inválida')
    cima,baixo=b[:-1],b[1:]
    viz=baixo.copy()
    viz[:,1:] |= baixo[:,:-1]
    viz[:,:-1] |= baixo[:,1:]
    return np.r_[0,np.count_nonzero(cima & viz,axis=1),0]


def ajustar(mascaras, limites, deslocamento=8, minimo=12, penalidade=.15):
    m=[np.asarray(x,dtype=bool) for x in mascaras]
    if not m or any(x.shape!=m[0].shape for x in m):
        raise ValueError('Máscaras incompatíveis')
    if m[0].ndim!=2: raise ValueError('Faixa 2D exigida')
    h,w=m[0].shape
    l=list(limites)
    if len(l)<2 or l[0]!=0 or l[-1]!=h or any(b-a<minimo for a,b in zip(l,l[1:])) or minimo<1 or deslocamento<0 or penalidade<0:
        raise ValueError('Limites inválidos')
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
    c=custo_corte(mascara)
    return dict(cortes=len(limites)-2, cortes_com_tinta=int(sum(c[q]>0 for q in limites[1:-1])),
                contatos=int(sum(c[q] for q in limites[1:-1])),
                janelas_vazias=int(sum(not np.any(mascara[a:b]) for a,b in zip(limites,limites[1:]))))
