"""Audit connected ink components crossing a proposed crop; no gliph identity."""
import cv2
import numpy as np


def analisar_mascara(mascara, caixa, margem=16):
    b = np.asarray(mascara, dtype=bool)
    if b.ndim != 2 or margem < 0:
        raise ValueError('Mascara 2D e margem nao negativa exigidas')
    h, w = b.shape
    x, y, X, Y = map(int, caixa)
    if not (0 <= x < X <= w and 0 <= y < Y <= h):
        raise ValueError('Caixa fora da imagem')
    a, c, A, C = max(0,x-margem), max(0,y-margem), min(w,X+margem), min(h,Y+margem)
    rec = b[c:C,a:A].astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(rec, connectivity=8)
    core = lab[y-c:Y-c,x-a:X-a]
    cont = []
    ret = np.zeros_like(rec)
    for i in np.unique(core):
        if not i:
            continue
        bx, by, bw, bh, total = map(int,stats[i])
        dentro = int(np.count_nonzero(core==i))
        if total < 4:
            continue
        fora = total-dentro
        borda = bx==0 or by==0 or bx+bw==A-a or by+bh==C-c
        cont.append(dict(caixa=[a+bx,c+by,a+bx+bw,c+by+bh], dentro=dentro, fora=fora,
                         toca_contexto=bool(borda)))
        ret[lab==i]=1
    return dict(contexto=[a,c,A,C], componentes=cont, mascara=ret,
                pixels_dentro=sum(k['dentro'] for k in cont),
                pixels_fora=sum(k['fora'] for k in cont),
                cruzam=sum(k['fora']>0 for k in cont),
                abertos=sum(k['toca_contexto'] for k in cont), validado=False)


def mascaras_pagina(imagem):
    g = cv2.cvtColor(imagem, cv2.COLOR_BGR2GRAY) if imagem.ndim==3 else imagem
    contraste = cv2.subtract(cv2.GaussianBlur(g,(0,0),7),g)
    return [(contraste>=t) for t in (12,18,24)]
