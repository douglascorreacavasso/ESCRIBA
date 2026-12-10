# -*- coding: utf-8 -*-
"""2. SCANNER DE SÍMBOLOS.

  a) acha os BLOCOS desenhados: quadros (retângulos), quadradinhos (fileira de quadrados iguais),
     triângulo, sublinhados de título e desenhos (vaso, cubo); as bordas não viram símbolo;
  b) separa os pedaços de tinta (componentes), junta sinal pequeno com a letra (acento/ponto) e
     corta pedaço largo demais (letras emendadas) no ponto mais fino;
  c) separa LINHAS (pela altura), PALAVRAS (pelos espaços) e SÍMBOLOS, e guarda cada recorte com
     posição, linha, palavra e bloco (título, rótulo, quadradinho, quadro, fórmula, triângulo, texto).

Marcação de blocos que o programa não acha sozinho (fórmulas, por exemplo) vem de um arquivo
<pagina>.regioes.json (coordenadas de 0 a 1 na folha endireitada), que o doug pode corrigir na tela.
"""
import os

import cv2
import numpy as np

from .util import gravar_json, ler_json


# ---------------------------------------------------------------- formas desenhadas
def _forma(contorno):
    peri = cv2.arcLength(contorno, True)
    for eps in (0.02, 0.035, 0.05):
        ap = cv2.approxPolyDP(contorno, eps * peri, True)
        if len(ap) in (3, 4):
            return len(ap), ap
    return 0, None


def achar_formas(tinta, h_txt):
    """devolve caixas, triângulos, traços (sublinhados) e desenhos grandes."""
    fech = cv2.morphologyEx(tinta, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, rot, st, _ = cv2.connectedComponentsWithStats(fech, connectivity=8)
    caixas, tris, tracos, grandes = [], [], [], []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if w > 7 * h_txt and h < 1.6 * h_txt and w > 9 * h:
            tracos.append({'bbox': [int(x), int(y), int(w), int(h)], 'rotulo': i})
            continue
        if max(w, h) < 3.2 * h_txt:
            continue
        comp = (rot[y:y + h, x:x + w] == i).astype(np.uint8)
        cs, _ = cv2.findContours(comp, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        c = max(cs, key=cv2.contourArea)
        lados, ap = _forma(c)
        area_c = cv2.contourArea(c)
        enchido = a / float(w * h)
        reg = {'bbox': [int(x), int(y), int(w), int(h)], 'rotulo': i,
               'poligono': (ap.reshape(-1, 2) + [x, y]).tolist() if ap is not None else None}
        if lados == 4 and area_c / float(w * h) > 0.8 and enchido < 0.45:
            caixas.append(reg)
        elif lados == 3 and 0.35 < area_c / float(w * h) < 0.65 and enchido < 0.35:
            tris.append(reg)
        elif max(w, h) > 4.5 * h_txt:
            grandes.append(reg)
    return caixas, tris, tracos, grandes, rot


def classificar_caixas(caixas):
    """quadradinhos = 3 ou mais caixas parecidas na mesma altura; quadros = caixas grandes parecidas; o resto é desenho."""
    usados = set()
    quadradinhos, quadros, soltas = [], [], []
    for i, c in enumerate(caixas):
        if i in usados:
            continue
        x, y, w, h = c['bbox']
        grupo = [j for j, d in enumerate(caixas) if j not in usados
                 and abs(d['bbox'][2] - w) < 0.3 * w and abs(d['bbox'][3] - h) < 0.3 * h
                 and abs((d['bbox'][1] + d['bbox'][3] / 2) - (y + h / 2)) < 0.5 * h]
        if len(grupo) >= 2:
            for j in grupo:
                usados.add(j)
            alvo = quadradinhos if (len(grupo) >= 3 and w < 1.3 * h and h < 0.75 * max(b['bbox'][3] for b in caixas)) else quadros
            if len(grupo) >= 3 and abs(w - h) < 0.35 * max(w, h) and w < 0.6 * max(b['bbox'][2] for b in caixas):
                alvo = quadradinhos
            alvo.extend(sorted((caixas[j] for j in grupo), key=lambda b: b['bbox'][0]))
        else:
            soltas.append(c)
            usados.add(i)
    return quadradinhos, quadros, soltas


# ---------------------------------------------------------------- símbolos
def _altura_texto(mask):
    n, _, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    hs = st[1:, cv2.CC_STAT_HEIGHT]
    a = st[1:, cv2.CC_STAT_AREA]
    ok = hs[(a > 12) & (hs > 4) & (hs < mask.shape[0] * 0.05)]
    return float(np.median(ok)) if len(ok) else 20.0


def _dentro(b, caixa, folga=0.0):
    x, y, w, h = b
    cx, cy = x + w / 2, y + h / 2
    X, Y, W, H = caixa
    return X - folga * W <= cx <= X + W * (1 + folga) and Y - folga * H <= cy <= Y + H * (1 + folga)


def _apagar_borda(mask, reg, esp):
    if reg.get('poligono'):
        cv2.polylines(mask, [np.array(reg['poligono'], np.int32)], True, 0, thickness=esp)
    else:
        x, y, w, h = reg['bbox']
        cv2.rectangle(mask, (x, y), (x + w, y + h), 0, thickness=esp)


def _cortar_largo(comp, h_ref):
    """corta um pedaço largo (letras emendadas) nas colunas mais finas. Devolve lista de (x0, x1)."""
    h, w = comp.shape
    n_partes = int(round(w / (0.85 * h_ref)))
    if w < 1.5 * h_ref or n_partes < 2:
        return [(0, w)]
    perfil = comp.sum(0).astype(np.float32)
    perfil = np.convolve(perfil, np.ones(3) / 3, mode='same')
    cortes = []
    passo = w / n_partes
    for k in range(1, n_partes):
        centro = int(k * passo)
        r = int(passo * 0.35)
        a, b = max(1, centro - r), min(w - 1, centro + r)
        if b <= a:
            continue
        cortes.append(a + int(np.argmin(perfil[a:b])))
    xs = [0] + sorted(set(cortes)) + [w]
    return [(xs[i], xs[i + 1]) for i in range(len(xs) - 1) if xs[i + 1] - xs[i] >= 3]


def separar_simbolos(limpa, h_txt, area_min=None):
    if area_min is None:
        area_min = max(6, int(0.02 * h_txt * h_txt))
    n, rot, st, _ = cv2.connectedComponentsWithStats(limpa, connectivity=8)
    pecas = []
    for i in range(1, n):
        x, y, w, h, a = st[i]
        if a < area_min:
            continue
        if h > 4 * h_txt or w > 8 * h_txt:       # desenho ou mancha grande: fica de fora
            continue
        pecas.append({'bbox': [int(x), int(y), int(w), int(h)], 'area': int(a), 'rotulos': [i]})
    # junta sinal pequeno (ponto, acento) com a peça logo abaixo/acima que encobre a mesma coluna
    pecas.sort(key=lambda p: p['area'])
    grandes = [p for p in pecas if p['area'] >= 0.12 * h_txt * h_txt]
    pequenas = [p for p in pecas if p['area'] < 0.12 * h_txt * h_txt]
    sobra = []
    for p in pequenas:
        x, y, w, h = p['bbox']
        cx, cy = x + w / 2, y + h / 2
        melhor, dist = None, 1e9
        for g in grandes:
            X, Y, W, H = g['bbox']
            if X - 0.15 * W <= cx <= X + 1.15 * W:
                d = 0 if Y <= cy <= Y + H else min(abs(cy - Y), abs(cy - Y - H))
                if d < 0.6 * h_txt and d < dist:
                    melhor, dist = g, d
        if melhor is None:
            sobra.append(p)
        else:
            X, Y, W, H = melhor['bbox']
            x0, y0 = min(X, x), min(Y, y)
            x1, y1 = max(X + W, x + w), max(Y + H, y + h)
            melhor['bbox'] = [x0, y0, x1 - x0, y1 - y0]
            melhor['rotulos'] += p['rotulos']
            melhor['area'] += p['area']
            melhor['composto'] = True
    pecas = grandes + [p for p in sobra if p['area'] >= 0.05 * h_txt * h_txt]
    # corta peças largas demais
    finais = []
    for p in pecas:
        x, y, w, h = p['bbox']
        comp = np.isin(rot[y:y + h, x:x + w], p['rotulos']).astype(np.uint8)
        for (a, b) in _cortar_largo(comp, h_txt):
            sub = comp[:, a:b]
            ys = np.where(sub.any(1))[0]
            if len(ys) == 0 or sub.sum() < area_min:
                continue
            finais.append({'bbox': [x + a, y + int(ys[0]), b - a, int(ys[-1] - ys[0] + 1)], 'rotulos': p['rotulos'],
                           'composto': p.get('composto', False), 'cortado': (a, b) != (0, w)})
    return finais, rot


def linhas_e_palavras(simbolos, h_txt):
    """agrupa por linha (centro vertical) e, dentro da linha, por palavra (espaço maior que o normal)."""
    if not simbolos:
        return []
    ordem = sorted(simbolos, key=lambda s: s['bbox'][1] + s['bbox'][3] / 2)
    linhas = []
    for s in ordem:
        cy = s['bbox'][1] + s['bbox'][3] / 2
        if linhas and abs(cy - linhas[-1]['cy']) < 0.6 * h_txt:
            L = linhas[-1]
            L['itens'].append(s)
            L['cy'] = float(np.mean([t['bbox'][1] + t['bbox'][3] / 2 for t in L['itens']]))
        else:
            linhas.append({'cy': cy, 'itens': [s]})
    saida = []
    for L in linhas:
        itens = sorted(L['itens'], key=lambda s: s['bbox'][0])
        vaos = [itens[i + 1]['bbox'][0] - (itens[i]['bbox'][0] + itens[i]['bbox'][2]) for i in range(len(itens) - 1)]
        limiar = 0.45 * h_txt
        if len(vaos) >= 4:
            v = np.array(vaos, np.float32)
            # dois grupos (dentro da palavra x entre palavras): limiar no meio dos dois centros
            c1, c2 = np.percentile(v, 30), np.percentile(v, 90)
            if c2 - c1 > 0.25 * h_txt:
                limiar = max(0.3 * h_txt, (c1 + c2) / 2)
        palavras, atual = [], [itens[0]]
        for i, vao in enumerate(vaos):
            if vao > limiar:
                palavras.append(atual)
                atual = []
            atual.append(itens[i + 1])
        palavras.append(atual)
        saida.append(palavras)
    return saida


def recortar_pagina(prep, pasta, regioes=None, salvar_recortes=True):
    """roda o scanner inteiro e grava simbolos.json + recortes/. Devolve o dicionário da página."""
    tinta, limpa, cinza = prep['tinta'], prep['limpa'].copy(), prep['cinza']
    H, W = tinta.shape
    h_txt = _altura_texto(limpa)
    caixas, tris, tracos, grandes, rot_formas = achar_formas(tinta, h_txt)
    quadradinhos, quadros, soltas = classificar_caixas(caixas)
    desenhos = grandes + soltas
    esp = max(5, int(round(h_txt * 0.45)))
    for reg in quadradinhos + quadros + tris:
        _apagar_borda(limpa, reg, esp)
    for t in tracos:
        # Keep unrelated ink within the same rectangle.
        limpa[rot_formas == t['rotulo']] = 0
    for d in desenhos:                              # desenho não vira símbolo
        x, y, w, h = d['bbox']
        limpa[rot_formas == d["rotulo"]] = 0
    simb, rot = separar_simbolos(limpa, h_txt)

    regioes = regioes or []
    blocos = []
    for i, q in enumerate(quadradinhos):
        blocos.append({'id': f'quadradinho_{i + 1}', 'tipo': 'quadradinho', 'bbox': q['bbox']})
    for i, q in enumerate(quadros):
        blocos.append({'id': f'quadro_{i + 1}', 'tipo': 'quadro', 'bbox': q['bbox']})
    for i, t in enumerate(tris):
        blocos.append({'id': f'triangulo_{i + 1}', 'tipo': 'triangulo', 'bbox': t['bbox']})
    for r in regioes:
        x0, y0, x1, y1 = r['caixa']
        blocos.append({'id': r['id'], 'tipo': r['tipo'], 'bbox': [int(x0 * W), int(y0 * H), int((x1 - x0) * W), int((y1 - y0) * H)],
                       'origem': r.get('origem', 'marcacao')})

    def bloco_de(b):
        x, y, w, h = b
        cx, cy = x + w / 2, y + h / 2
        for bl in blocos:                                   # dentro de quadro/quadradinho/triângulo/região marcada
            if bl['tipo'] in ('quadradinho', 'quadro') and _dentro(b, bl['bbox']):
                return bl['id'], bl['tipo']
        for bl in blocos:
            if bl['tipo'] == 'triangulo' and _dentro(b, bl['bbox'], 0.35):
                return bl['id'], 'triangulo'
        for i, q in enumerate(quadradinhos):               # logo abaixo de um quadradinho: rótulo dele
            X, Y, Wq, Hq = q['bbox']
            if X - 0.35 * Wq <= cx <= X + 1.35 * Wq and Y + Hq <= cy <= Y + Hq + 1.25 * Hq:
                return f'rotulo_{i + 1}', 'rotulo'
        for k, t in enumerate(sorted(tracos, key=lambda t: (t['bbox'][1], t['bbox'][0]))):   # em cima de sublinhado: título
            X, Y, Wt, Ht = t['bbox']
            if X - 0.05 * Wt <= cx <= X + 1.05 * Wt and Y - 3.2 * h_txt <= cy <= Y:
                return f'titulo_{k + 1}', 'titulo'
        for bl in blocos:
            if bl.get('origem') and _dentro(b, bl['bbox']):
                return bl['id'], bl['tipo']
        return 'texto', 'texto'

    por_bloco = {}
    for s in simb:
        bid, tipo = bloco_de(s['bbox'])
        s['bloco'], s['tipo_bloco'] = bid, tipo
        por_bloco.setdefault(bid, []).append(s)
    # texto corrido: separa em parágrafos pelos vãos verticais grandes
    if 'texto' in por_bloco:
        # parágrafos = manchas de texto separadas (a página tem colunas lado a lado)
        itens = por_bloco.pop('texto')
        mapa = np.zeros((H, W), np.uint8)
        for s in itens:
            x, y, w, h = s['bbox']
            mapa[y:y + h, x:x + w] = 255
        mapa = cv2.dilate(mapa, np.ones((int(h_txt * 1.1) | 1, int(h_txt * 1.6) | 1), np.uint8))
        _, rp, stp, _ = cv2.connectedComponentsWithStats(mapa, connectivity=8)
        ordem_p = {}
        for s in itens:
            x, y, w, h = s['bbox']
            ordem_p.setdefault(int(rp[y + h // 2, x + w // 2]), []).append(s)
        chaves = sorted(ordem_p, key=lambda r: (stp[r, cv2.CC_STAT_TOP] // int(3 * h_txt), stp[r, cv2.CC_STAT_LEFT]))
        for k, r in enumerate(chaves, 1):
            for s in ordem_p[r]:
                s['bloco'] = f'texto_{k}'
            por_bloco[f'texto_{k}'] = ordem_p[r]
    if salvar_recortes:
        os.makedirs(os.path.join(pasta, 'recortes'), exist_ok=True)
    lista = []
    n = 0
    for bid in sorted(por_bloco, key=lambda b: min(s['bbox'][1] for s in por_bloco[b])):
        for li, palavras in enumerate(linhas_e_palavras(por_bloco[bid], h_txt)):
            for pi, pal in enumerate(palavras):
                for si, s in enumerate(pal):
                    n += 1
                    x, y, w, h = s['bbox']
                    sid = f's{n:05d}'
                    reg = {'id': sid, 'bloco': bid, 'tipo_bloco': s['tipo_bloco'], 'linha': li, 'palavra': pi, 'pos': si,
                           'tam_palavra': len(pal), 'bbox': [x, y, w, h], 'composto': s['composto'], 'cortado': s['cortado']}
                    if salvar_recortes:
                        m = 2
                        y0, y1, x0, x1 = max(0, y - m), min(H, y + h + m), max(0, x - m), min(W, x + w + m)
                        sel = np.isin(rot[y0:y1, x0:x1], s['rotulos'])
                        # o corte de peça larga vale só para a faixa dela
                        faixa = np.zeros_like(sel)
                        faixa[:, max(0, x - x0):max(0, x - x0) + w] = True
                        img = np.where(sel & faixa, cinza[y0:y1, x0:x1], 255).astype(np.uint8)
                        cv2.imwrite(os.path.join(pasta, 'recortes', sid + '.png'), img)
                        reg['arquivo'] = f'recortes/{sid}.png'
                    if 'reflexos' in prep:
                        gl=prep['reflexos'][y:y+h,x:x+w]
                        reg['reflexo_candidato_fracao']=round(float(np.count_nonzero(gl)/max(gl.size,1)),4)
                    lista.append(reg)
    candidatos=[]
    for categoria,regs in [('quadro',quadradinhos+quadros),('triangulo',tris),('traco_longo',tracos),('desenho_ou_glifo_grande',desenhos)]:
        for item in regs:
            x,y,w,h=item['bbox']
            candidato={'tipo':categoria,'bbox':item['bbox'],'estado':'revisar','origem':'geometria'}
            if salvar_recortes:
                os.makedirs(os.path.join(pasta,'candidatos_estruturais'),exist_ok=True)
                nome=f"candidatos_estruturais/c{len(candidatos)+1:04d}.png"
                cv2.imwrite(os.path.join(pasta,nome),255-tinta[y:y+h,x:x+w])
                candidato['arquivo']=nome
            candidatos.append(candidato)
    pag = {'candidatos_estruturais':candidatos,'altura_texto': h_txt, 'tamanho': [W, H], 'blocos': blocos,
           'tracos': [t['bbox'] for t in tracos], 'desenhos': [d['bbox'] for d in desenhos], 'simbolos': lista, 'qualidade': prep.get('qualidade',{}), 'estrutura_preservada': True}
    gravar_json(os.path.join(pasta, 'simbolos.json'), pag)
    return pag


def desenhar_caixas(prep, pag, caminho):
    img = cv2.cvtColor(prep['cinza'], cv2.COLOR_GRAY2BGR)
    cores = {'quadradinho': (0, 140, 255), 'quadro': (200, 0, 200), 'rotulo': (0, 170, 0), 'titulo': (255, 0, 0),
             'formula': (0, 0, 220), 'triangulo': (0, 200, 200), 'texto': (120, 120, 120)}
    for b in pag['blocos']:
        x, y, w, h = b['bbox']
        cv2.rectangle(img, (x, y), (x + w, y + h), cores.get(b['tipo'], (0, 0, 0)), 3)
    for s in pag['simbolos']:
        x, y, w, h = s['bbox']
        cv2.rectangle(img, (x, y), (x + w, y + h), cores.get(s['tipo_bloco'], (0, 0, 0)), 1)
    cv2.imwrite(caminho, img)
