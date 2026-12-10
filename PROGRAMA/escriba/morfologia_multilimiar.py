"""Comparação visual conservadora; não atribui fonemas ou significados."""
import cv2
import numpy as np


def mascaras(imagem):
    g = cv2.cvtColor(imagem, cv2.COLOR_BGR2GRAY) if imagem.ndim == 3 else imagem
    if min(g.shape) < 9:
        raise ValueError('Recorte demasiado pequeno')
    fundo = cv2.GaussianBlur(g, (0, 0), max(3, min(g.shape)/7))
    contraste = cv2.subtract(fundo, g)
    saida = []
    for limiar in (12, 18, 24):
        b = (contraste >= limiar).astype(np.uint8)
        n, lab, stats, _ = cv2.connectedComponentsWithStats(b, 8)
        for i in range(1, n):
            if stats[i, cv2.CC_STAT_AREA] < 4:
                b[lab == i] = 0
        saida.append(b)
    return saida


def normalizar(b, tamanho=64):
    ys, xs = np.where(b)
    if not len(xs):
        return None
    a = b[ys.min():ys.max()+1, xs.min():xs.max()+1]
    h, w = a.shape
    s = (tamanho-8)/max(h,w)
    nw, nh = max(1,round(w*s)), max(1,round(h*s))
    a = cv2.resize(a.astype(np.float32), (nw,nh), interpolation=cv2.INTER_AREA) >= .35
    out = np.zeros((tamanho,tamanho), dtype=bool)
    y,x = (tamanho-nh)//2,(tamanho-nw)//2
    out[y:y+nh,x:x+nw] = a
    return out


def iou(a,b):
    if a is None or b is None:
        return 0.0
    u = np.count_nonzero(a|b)
    return float(np.count_nonzero(a&b)/u) if u else 0.0


def perfil(imagem):
    m = mascaras(imagem)
    # Normalização independente; estabilidade não é qualidade de segmentação.
    ns = [normalizar(b) for b in m]
    return dict(mascaras=ns, estabilidade=min(iou(ns[0],ns[1]),iou(ns[1],ns[2])),
                toque_borda=any(bool(b[0,:].any() or b[-1,:].any() or b[:,0].any() or b[:,-1].any()) for b in m))


def comparar(a,b):
    scores = [iou(x,y) for x,y in zip(a['mascaras'],b['mascaras'])]
    # Sem giro ou espelhamento: orientação pode ser significativa.
    return dict(iou_mediana=float(np.median(scores)), iou_minimo=min(scores),
                estabilidade_minima=min(a['estabilidade'],b['estabilidade']),
                borda=a['toque_borda'] or b['toque_borda'], confirmado=False)
