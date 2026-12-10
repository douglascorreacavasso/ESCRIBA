# -*- coding: utf-8 -*-
"""1. TRATAMENTO DA IMAGEM.

Passos (cada um gera uma imagem que a tela mostra, para o doug ver o antes e o depois):
  a) acha a folha (maior região azul/clara) e endireita (perspectiva para retângulo);
  b) aumenta 2x (a foto do WhatsApp é pequena: as letras do texto têm ~9 px);
  c) tira o fundo azul e o brilho do plástico: estima o fundo local (fechamento morfológico)
     e mede o CONTRASTE de cada ponto contra o fundo dele, não o brilho absoluto;
  d) aumenta a nitidez (máscara de desfoque) e separa a tinta (limiar adaptativo duplo);
  e) apaga as linhas do caderno: tira só os trechos horizontais longos e FINOS; onde um traço
     vertical cruza a linha, o ponto fica (para não cortar símbolo).
"""
import cv2
import numpy as np

ESCALA = 2


def _ordenar_quadrilatero(p):
    p = np.array(p, dtype=np.float32).reshape(-1, 2)
    s = p.sum(1)
    d = np.diff(p, axis=1).ravel()
    return np.array([p[np.argmin(s)], p[np.argmin(d)], p[np.argmax(s)], p[np.argmax(d)]], dtype=np.float32)


def _cortar_vaos(m, v):
    """O vão entre duas folhas é o ponto MAIS ESCURO perto da borda (a sombra vai escurecendo até ele).
    Faixa por faixa (a borda pode ser torta), na borda direita (últimos 18%) corta no mínimo do brilho;
    na esquerda (primeiros 8%) só se houver um mínimo bem marcado. Em cima e embaixo corta onde quase não há papel."""
    m = m.copy()
    H, W = m.shape
    vf = v.astype(np.float32)
    nf = 16
    mediana = float(np.median(vf))
    for i in range(nf):
        y0, y1 = int(H * i / nf), int(H * (i + 1) / nf)
        col = np.convolve(vf[y0:y1].mean(0), np.ones(9) / 9, mode='same')
        a = int(W * 0.82)
        xd = a + int(np.argmin(col[a:W - 4]))
        if col[xd] < 0.8 * mediana:
            m[y0:y1, xd:] = 0
        b = int(W * 0.08)
        xe = 4 + int(np.argmin(col[4:b]))
        if col[xe] < 0.7 * mediana:
            m[y0:y1, :xe + 1] = 0
    f = (m > 0).astype(np.float32)
    lin = np.convolve(f[:, int(W * 0.2):int(W * 0.8)].mean(1), np.ones(9) / 9, mode='same')
    for y in range(int(H * 0.75), H):
        if lin[y] < 0.15:
            m[y:, :] = 0
            break
    for y in range(int(H * 0.25), -1, -1):
        if lin[y] < 0.15:
            m[:y + 1, :] = 0
            break
    return m


def achar_folha(bgr):
    """devolve os 4 cantos da folha (cima-esq, cima-dir, baixo-dir, baixo-esq) ou None."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s, v = cv2.split(hsv)
    # papel: claro (V alto). O vão entre as folhas e a sombra do topo também são azuis, mas escuros (V < 140).
    claro = v >= 112                                        # perto da lombada o papel fica na sombra
    azul = (h >= 85) & (h <= 125) & (s >= 45) & claro
    brilho = (s < 45) & (v > 185)
    m = (azul | brilho).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    m = _cortar_vaos(m, v)                                   # separa a folha vizinha pelo vão escuro
    m = cv2.erode(m, np.ones((9, 9), np.uint8))              # quebra pontes finas (lençol)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((31, 31), np.uint8))
    n, rot, st, _ = cv2.connectedComponentsWithStats(m)
    if n < 2:
        return None
    maior = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    if st[maior, cv2.CC_STAT_AREA] < 0.15 * m.size:
        return None
    m = cv2.dilate((rot == maior).astype(np.uint8) * 255, np.ones((9, 9), np.uint8))
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    c = max(cs, key=cv2.contourArea)
    casco = cv2.convexHull(c)
    for eps in (0.01, 0.02, 0.03, 0.05, 0.08):
        ap = cv2.approxPolyDP(casco, eps * cv2.arcLength(casco, True), True)
        if len(ap) == 4:
            return _ordenar_quadrilatero(ap)
    return _ordenar_quadrilatero(cv2.boxPoints(cv2.minAreaRect(c)))


def endireitar(bgr, cantos):
    if cantos is None:
        return bgr.copy(), np.eye(3, dtype=np.float32)
    tl, tr, br, bl = cantos
    larg = int(max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl)))
    alt = int(max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr)))
    dst = np.array([[0, 0], [larg - 1, 0], [larg - 1, alt - 1], [0, alt - 1]], dtype=np.float32)
    M = cv2.getPerspectiveTransform(cantos, dst)
    return cv2.warpPerspective(bgr, M, (larg, alt), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE), M


def contraste_tinta(bgr, tam_fundo=None):
    """0..1: quanto cada ponto é mais escuro que o fundo em volta (o azul e o brilho somem)."""
    v = bgr.max(axis=2).astype(np.float32)
    # a tinta é escura nos três canais; o azul do papel tem B alto. Usar o máximo dos canais
    # deixa papel azul e brilho claros, e a tinta escura.
    if tam_fundo is None:
        tam_fundo = max(15, int(round(bgr.shape[1] / 60)) | 1)
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (tam_fundo, tam_fundo))
    fundo = cv2.morphologyEx(v, cv2.MORPH_CLOSE, k)
    fundo = cv2.medianBlur(fundo.astype(np.uint8), tam_fundo | 1).astype(np.float32)
    fundo = np.maximum(fundo, v)
    c = (fundo - v) / np.maximum(fundo, 40.0)
    return np.clip(c, 0, 1), fundo


def nitidez(img, forca=1.0, raio=2.0):
    borr = cv2.GaussianBlur(img, (0, 0), raio)
    return np.clip(img * (1 + forca) - borr * forca, 0, None)


def separar_tinta(c, limiar=None):
    """limiar duplo com histerese: ponto forte é tinta; ponto médio só se encostar num forte."""
    c8 = np.clip(c * 255 / max(1e-6, np.percentile(c, 99.7)), 0, 255).astype(np.uint8)
    if limiar is None:
        otsu, _ = cv2.threshold(c8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        # o Otsu sozinho pega as linhas do caderno junto (testado na página de alquimia: 77 pega, ~120 separa)
        forte_l = int(np.clip(otsu * 1.55, 90, 150))
    else:
        forte_l = int(limiar)
    fraco_l = int(forte_l * 0.8)
    forte = (c8 >= forte_l).astype(np.uint8)
    fraco = (c8 >= fraco_l).astype(np.uint8)
    n, rot = cv2.connectedComponents(fraco, connectivity=8)
    tem_forte = np.zeros(n, bool)
    tem_forte[np.unique(rot[forte > 0])] = True
    tem_forte[0] = False
    return (tem_forte[rot]).astype(np.uint8) * 255, c8


def tirar_linhas(mask, comprimento=None, espessura_max=3):
    """apaga trechos horizontais longos e finos (linhas do caderno, sublinhados, bordas de quadro)."""
    if comprimento is None:
        comprimento = max(41, mask.shape[1] // 18)
    horiz = cv2.morphologyEx(mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (comprimento, 1)))
    # linha "grossa" (tinta de verdade, como sublinhado de título) também é traço de desenho, não símbolo
    vert = cv2.morphologyEx(mask, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, espessura_max + 4)))
    tirar = (horiz > 0) & (vert == 0)
    limpa = mask.copy()
    limpa[tirar] = 0
    # emenda os traços cortados ao meio por uma linha (fechamento vertical pequeno)
    emenda = cv2.morphologyEx(limpa, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (1, espessura_max + 2)))
    limpa = np.where((emenda > 0) & (mask > 0), 255, limpa).astype(np.uint8)
    return limpa, (tirar.astype(np.uint8) * 255)


def preparar_legado(bgr, achar=True, escala=ESCALA):
    etapas = {'original': bgr}
    cantos = achar_folha(bgr) if achar else None
    folha, M = endireitar(bgr, cantos)
    if escala != 1:
        folha = cv2.resize(folha, None, fx=escala, fy=escala, interpolation=cv2.INTER_CUBIC)
    etapas['folha'] = folha
    c, fundo = contraste_tinta(folha)
    etapas['sem_fundo'] = (255 - np.clip(c * 255 * 2.2, 0, 255)).astype(np.uint8)
    cn = nitidez(c, 0.8, 1.5)
    tinta, c8 = separar_tinta(cn)
    etapas['tinta'] = 255 - tinta
    limpa, linhas = tirar_linhas(tinta)
    etapas['sem_linhas'] = 255 - limpa
    cinza = (255 - np.clip(cn * 255 / max(1e-6, np.percentile(cn, 99.7)), 0, 255)).astype(np.uint8)
    return {'etapas': etapas, 'cantos': None if cantos is None else cantos.tolist(), 'M': M.tolist(), 'escala': escala,
            'tinta': tinta, 'limpa': limpa, 'linhas': linhas, 'cinza': cinza, 'folha': folha}


def preparar(bgr, achar=False, escala=ESCALA, rotacao=None, cantos=None, preservar_linhas=True):
    """M7.1: sem corte automático destrutivo; orientação revisável e máscara de incerteza."""
    from .qualidade_visual import orientar, reflexos
    original = bgr
    folha, info, M = orientar(bgr, rotacao=rotacao, cantos=cantos)
    if escala != 1:
        folha = cv2.resize(folha, None, fx=escala, fy=escala, interpolation=cv2.INTER_CUBIC)
    M = np.diag([escala,escala,1.]) @ M
    etapas = {'original': original, 'folha': folha}
    glare = reflexos(folha)
    c, fundo = contraste_tinta(folha)
    etapas['sem_fundo'] = (255 - np.clip(c * 255 * 2.2, 0, 255)).astype(np.uint8)
    cn = nitidez(c, 0.8, 1.5)
    tinta, _ = separar_tinta(cn)
    limpa, linhas = tirar_linhas(tinta)
    etapas['tinta'] = 255-tinta
    etapas['sem_linhas'] = 255-limpa
    etapas['reflexos_candidatos'] = glare
    cinza = (255 - np.clip(cn * 255 / max(1e-6, np.percentile(cn, 99.7)), 0, 255)).astype(np.uint8)
    info['fracao_reflexo'] = float(np.count_nonzero(glare)/glare.size)
    info['mascara_original_preservada'] = True
    info['segmentacao_textual_remove_linhas'] = True
    return dict(etapas=etapas,cantos=None if cantos is None else np.asarray(cantos).tolist(),M=M.tolist(),escala=escala,
                tinta=tinta,limpa=limpa,linhas=linhas,cinza=cinza,folha=folha,qualidade=info,reflexos=glare)
