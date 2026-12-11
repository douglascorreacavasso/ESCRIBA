"""Grafo concorrente com limites explícitos e validação de proveniência."""
import hashlib
import json
import math
import unicodedata
from collections import defaultdict

TIPOS = {'significado': 'referencia', 'fonetica': 'referencia',
         'variante': 'visual', 'modificador': 'estrutural',
         'direcao': 'estrutural', 'sequencia': 'estrutural',
         'diagrama': 'estrutural', 'modelo': 'estrutural'}
CAMPOS = ('fontes', 'simbolos', 'ocorrencias', 'hipoteses', 'evidencias')
MAX_REGISTROS = 20000
MAX_ALTERNATIVAS = 64


def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False, separators=(',', ':')).encode()).hexdigest()


def texto(x):
    if (not isinstance(x, str) or not x or len(x) > 1024 or x != x.strip()
            or x != unicodedata.normalize('NFC', x)
            or any(unicodedata.category(c).startswith('C') for c in x)):
        raise ValueError('Identificador ou texto inválido')
    return x


def validar_json(d):
    """Limites antes de serializar, inclusive objetos cíclicos ou não JSON."""
    pilha = [(d, 0)]; total = 0; caracteres = 0
    while pilha:
        v, nivel = pilha.pop(); total += 1
        if nivel > 16 or total > 500000:
            raise ValueError('Estrutura excede orçamento')
        if type(v) is dict:
            if len(v) > 50000: raise ValueError('Objeto excessivo')
            for k, x in v.items():
                if type(k) is not str: raise ValueError('Chave JSON inválida')
                pilha.extend(((k, nivel+1), (x, nivel+1)))
        elif type(v) is list:
            if len(v) > 50000: raise ValueError('Lista excessiva')
            pilha.extend((x, nivel+1) for x in v)
        elif type(v) is str:
            caracteres += len(v)
            if caracteres > 2000000 or any(0xD800 <= ord(c) <= 0xDFFF for c in v):
                raise ValueError('Texto excede orçamento ou contém surrogate')
        elif type(v) is float:
            if not math.isfinite(v): raise ValueError('Número não finito')
        elif type(v) is int:
            if v.bit_length() > 256: raise ValueError('Inteiro excessivo')
        elif v is not None and type(v) is not bool:
            raise ValueError('Valor não JSON')


def indexar(registros):
    if not isinstance(registros, list): raise ValueError('Esperada lista de registros')
    out = {}
    for r in registros:
        if not isinstance(r, dict): raise ValueError('Registro inválido')
        k = texto(r.get('id'))
        if k in out: raise ValueError('Identificador duplicado')
        out[k] = r
    return out


def construir(d):
    """Grupos e origens devem ser canônicos e revisados externamente."""
    if type(d) is not dict or any(type(d.get(k)) is not list for k in CAMPOS):
        raise ValueError('Corpus inválido')
    if sum(len(d[k]) for k in CAMPOS) > MAX_REGISTROS:
        raise ValueError('Corpus excede orçamento')
    validar_json(d)
    fontes, simbolos, ocorrencias, hipoteses, evidencias = (indexar(d[k]) for k in CAMPOS)
    nos, arestas = {}, []
    def no(t, k):
        n = t + ':' + k
        nos.setdefault(n, {'id': n, 'tipo': t, 'chave': k})
        return n
    def ligar(t, a, b):
        arestas.append({'tipo': t, 'origem': a, 'destino': b})
    faces, grupos, hashes, regioes = {}, {}, {}, {}
    def fixar(tab, k, v):
        if k in tab and tab[k] != v: raise ValueError('Identidade ou partição conflitante')
        tab[k] = v
    for k, f in fontes.items():
        face, grupo, sha = (texto(f.get(c)) for c in ('face', 'grupo', 'sha256'))
        p = f.get('particao')
        if p not in ('treino', 'validacao', 'provisorio') or len(sha) != 64 or any(c not in '0123456789abcdef' for c in sha):
            raise ValueError('Fonte inválida')
        fixar(faces, face, (grupo, p)); fixar(grupos, grupo, p); fixar(hashes, sha, face)
        ligar('pertence', no('fonte', k), no('face', face))
        ligar('correlacao', no('face', face), no('grupo', grupo))
    for k in simbolos: no('simbolo', k)
    for k, o in ocorrencias.items():
        s, f, r = (texto(o.get(c)) for c in ('simbolo', 'fonte', 'regiao'))
        if s not in simbolos or f not in fontes: raise ValueError('Ocorrência órfã')
        if o.get('revisado') is True and fontes[f].get('revisado') is True:
            fixar(regioes, (fontes[f]['sha256'], r), s)
        ligar('ocorrencia_de', no('ocorrencia', k), no('simbolo', s))
        ligar('localizada_em', no('ocorrencia', k), no('fonte', f))
    alternativas, votos, origens = defaultdict(list), defaultdict(set), defaultdict(set)
    chaves = set()
    for k, h in hipoteses.items():
        s, t, c = (texto(h.get(x)) for x in ('simbolo', 'tipo', 'candidato'))
        if s not in simbolos or t not in TIPOS: raise ValueError('Hipótese inválida')
        chave = (s, t, c.casefold() if t == 'significado' else c)
        if chave in chaves: raise ValueError('Hipótese duplicada')
        chaves.add(chave); alternativas[s, t].append(k)
        if len(alternativas[s, t]) > MAX_ALTERNATIVAS: raise ValueError('Alternativas excedem orçamento')
        ligar('hipotese_de', no('hipotese', k), no('simbolo', s))
    preparados = []
    origens_treino = set()
    for k, e in evidencias.items():
        h, o, sinal, classe, origem = (texto(e.get(c)) for c in ('hipotese', 'ocorrencia', 'sinal', 'classe', 'origem'))
        if h not in hipoteses or o not in ocorrencias or sinal not in ('favor', 'contra') or classe not in ('visual', 'estrutural', 'referencia'):
            raise ValueError('Evidência inválida')
        if ocorrencias[o]['simbolo'] != hipoteses[h]['simbolo']: raise ValueError('Evidência de outro símbolo')
        f = fontes[ocorrencias[o]['fonte']]; p = f['particao']
        preparados.append((k, e, h, o, sinal, classe, origem, f, p))
        if p != 'validacao': origens_treino.add(origem)
    inelegiveis, motivos = [], {}
    for k, e, h, o, sinal, classe, origem, f, p in preparados:
        ligar(sinal, no('evidencia', k), no('hipotese', h))
        ligar('derivada_de', no('evidencia', k), no('ocorrencia', o))
        ligar('referencia', no('evidencia', k), no('origem', origem))
        razoes = []
        if p == 'provisorio': razoes.append('particao_provisoria')
        if p == 'validacao' and origem in origens_treino: razoes.append('origem_ja_vista')
        if any(r.get('revisado') is not True for r in (f, ocorrencias[o], e)): razoes.append('sem_revisao')
        if classe != TIPOS[hipoteses[h]['tipo']]: razoes.append('classe_incompativel')
        if razoes:
            inelegiveis.append(k); motivos[k] = razoes; continue
        votos[h, p, f['grupo']].add(sinal)
        origens[h, p, origem].add(sinal)
    def agregar(tab):
        out = defaultdict(lambda: {'favor': 0, 'contra': 0, 'conflito': 0})
        for (h, p, _), sinais in tab.items():
            out[h, p]['conflito' if len(sinais) > 1 else next(iter(sinais))] += 1
        return out
    vg, vo = agregar(votos), agregar(origens)
    resultados = []
    for k, h in sorted(hipoteses.items()):
        outros = sorted(set(alternativas[h['simbolo'], h['tipo']]) - {k})
        resultados.append({'id': k, 'simbolo': h['simbolo'], 'tipo': h['tipo'], 'candidato': h['candidato'], 'alternativas': outros, 'confirmado': False,
                           'particoes': {p: {'grupos': vg[k, p], 'origens': vo[k, p]} for p in ('treino', 'validacao')}})
    return {'versao': 2, 'entrada_sha256': digest(d), 'registros': json.loads(json.dumps(d, ensure_ascii=False)), 'nos': sorted(nos.values(), key=lambda n: n['id']),
            'arestas': sorted({digest(a): a for a in arestas}.values(), key=digest),
            'resultados': resultados, 'inelegiveis': sorted(inelegiveis), 'motivos_inelegibilidade': motivos, 'traducao_confirmada': False,
            'aviso': 'Contagens descritivas, não probabilidades; origens e grupos não são somáveis. Validação não deve orientar a seleção de hipóteses.'}
