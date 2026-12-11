"""Validação e núcleo de revisão de tinta, sem dependência gráfica."""
import copy
import hashlib
import cv2
import numpy as np


def inteiro(v):
    return isinstance(v, (int, np.integer)) and not isinstance(v, (bool, np.bool_))


def mascara(v):
    a = np.asarray(v)
    if a.ndim != 2 or not a.size or a.dtype.kind not in 'buif' or not np.isfinite(a).all() or np.any(a < 0):
        raise ValueError('Máscara inválida')
    return a > 0


def sequencia(v, tipos):
    return isinstance(v, tipos) and not (isinstance(v, np.ndarray) and v.ndim == 0)


def pontos_validos(pontos, shape, quantidade=None):
    if not sequencia(pontos, (list, tuple, np.ndarray)) or not len(pontos) or (quantidade is not None and len(pontos) != quantidade):
        raise ValueError('Quantidade de pontos inválida')
    h, w = shape
    out = []
    for p in pontos:
        if not sequencia(p, (list, tuple, np.ndarray)) or len(p) != 2 or not all(inteiro(v) for v in p):
            raise ValueError('Coordenadas inteiras exigidas')
        x, y = map(int, p)
        if not (0 <= x < w and 0 <= y < h):
            raise ValueError('Ponto fora da folha')
        out.append([x, y])
    return out


def ids_validos(ids):
    if not sequencia(ids, (list, tuple, set, np.ndarray)) or not len(ids) or any(not inteiro(i) or i <= 0 for i in ids):
        raise ValueError('Identificadores inteiros positivos exigidos')
    return sorted(set(map(int, ids)))


def operacoes_validas(d, shape, sha):
    if not isinstance(d, dict) or type(d.get('versao')) is not int or d['versao'] != 1 or d.get('sha256') != sha or d.get('shape') != list(shape):
        raise ValueError('Revisão incompatível com a máscara original')
    ops = d.get('operacoes')
    if not isinstance(ops, list) or any(not isinstance(op, dict) for op in ops):
        raise ValueError('Histórico inválido')
    return copy.deepcopy(ops)


class EditorMascara:
    def __init__(self, mask):
        self.base = mascara(mask).astype(np.uint8)
        self.atual = self.base.copy()
        self.historico = []
        self.pos = 0

    def _aplicar(self, op):
        pts = np.asarray(op['pontos'], dtype=np.int32)
        raio = op['raio']
        valor = int(op['ferramenta'] == 'lapis')
        for a, b in zip(pts[:-1], pts[1:]):
            cv2.line(self.atual, tuple(a), tuple(b), valor, 2*raio+1)
        for p in (pts[0], pts[-1]):
            cv2.circle(self.atual, tuple(p), raio, valor, -1)

    def traco(self, ferramenta, pontos, raio):
        if ferramenta not in ('lapis', 'borracha') or not inteiro(raio) or not 1 <= raio <= 100:
            raise ValueError('Pincel inválido')
        pts = pontos_validos(pontos, self.base.shape)
        op = dict(ferramenta=ferramenta, pontos=pts, raio=int(raio))
        self._aplicar(op)
        self.historico = self.historico[:self.pos] + [op]
        self.pos += 1

    def _reconstruir(self):
        self.atual = self.base.copy()
        for op in self.historico[:self.pos]:
            self._aplicar(op)

    def desfazer(self):
        if self.pos:
            self.pos -= 1
            self._reconstruir()

    def refazer(self):
        if self.pos < len(self.historico):
            self.pos += 1
            self._reconstruir()

    def dados(self):
        return dict(versao=1, shape=list(self.base.shape),
                    sha256=hashlib.sha256(self.base.tobytes()).hexdigest(),
                    operacoes=copy.deepcopy(self.historico[:self.pos]), estado='correcao_visual',
                    traducao_confirmada=False)

    def carregar(self, d):
        ops = operacoes_validas(d, self.base.shape, self.dados()['sha256'])
        novo = EditorMascara(self.base)
        for op in ops:
            if not {'ferramenta', 'pontos', 'raio'} <= op.keys():
                raise ValueError('Operação de pincel incompleta')
            novo.traco(op['ferramenta'], op['pontos'], op['raio'])
        self.atual, self.historico, self.pos = novo.atual, novo.historico, novo.pos


def conferir_revisao(base, revisada, dados):
    ed = EditorMascara(base)
    ed.carregar(dados)
    a = mascara(revisada)
    if a.shape != ed.base.shape or not np.array_equal(ed.atual, a):
        raise ValueError('PNG revisado diverge do histórico de correções')


def aprovacao_valida(d):
    return (isinstance(d, dict) and type(d.get('versao')) is int and d['versao'] == 1
            and d.get('aprovado') is True and d.get('escopo') == 'pagina_inteira')
