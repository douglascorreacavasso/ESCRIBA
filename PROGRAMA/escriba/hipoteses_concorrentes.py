"""Grafo de hipóteses concorrentes; não atribui traduções automaticamente."""
import hashlib
import json
from collections import defaultdict

TIPOS = {'significado': 'referencia', 'fonetica': 'referencia',
         'variante': 'visual', 'modificador': 'estrutural',
         'direcao': 'estrutural', 'sequencia': 'estrutural',
         'diagrama': 'estrutural', 'modelo': 'estrutural'}


def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False,
                                     separators=(',', ':')).encode()).hexdigest()


def texto(x):
    if not isinstance(x, str) or not x.strip() or x != x.strip():
        raise ValueError('Identificador ou texto inválido')
    return x


def indexar(registros):
    if not isinstance(registros, list):
        raise ValueError('Esperada lista de registros')
    out = {}
    for r in registros:
        if not isinstance(r, dict):
            raise ValueError('Registro inválido')
        k = texto(r.get('id'))
        if k in out:
            raise ValueError('Identificador duplicado')
        out[k] = r
    return out


def construir(d):
    """Entradas revisadas explicitamente; grupos são clusters de faces correlatas.

    Uma fonte é o hash do recorte de uma única face, não o hash do vídeo inteiro.
    A canonicidade dos grupos e a revisão são responsabilidade do produtor do corpus.
    """
    fontes, simbolos, ocorrencias, hipoteses, evidencias = (
        indexar(d[k]) for k in ('fontes', 'simbolos', 'ocorrencias', 'hipoteses', 'evidencias'))
    nos, arestas = {}, []
    def no(t, k):
        n = t + ':' + k
        nos.setdefault(n, {'id': n, 'tipo': t, 'chave': k})
        return n
    def ligar(t, a, b):
        arestas.append({'tipo': t, 'origem': a, 'destino': b})
    faces, grupos, hashes = {}, {}, {}
    def fixar(tab, k, v):
        if k in tab and tab[k] != v:
            raise ValueError('Identidade ou partição conflitante')
        tab[k] = v
    for k, f in fontes.items():
        face, grupo, sha = (texto(f.get(c)) for c in ('face', 'grupo', 'sha256'))
        p = f.get('particao')
        if p not in ('treino', 'validacao', 'provisorio') or len(sha) != 64 or any(c not in '0123456789abcdef' for c in sha):
            raise ValueError('Fonte inválida')
        fixar(faces, face, (grupo, p)); fixar(grupos, grupo, p); fixar(hashes, sha, face)
        ligar('pertence', no('fonte', k), no('face', face))
        ligar('correlacao', no('face', face), no('grupo', grupo))
    for k in simbolos:
        no('simbolo', k)
    for k, o in ocorrencias.items():
        s, f = o.get('simbolo'), o.get('fonte')
        if s not in simbolos or f not in fontes:
            raise ValueError('Ocorrência órfã')
        texto(o.get('regiao'))
        ligar('ocorrencia_de', no('ocorrencia', k), no('simbolo', s))
        ligar('localizada_em', no('ocorrencia', k), no('fonte', f))
    alternativas, votos, origens = defaultdict(list), defaultdict(set), defaultdict(set)
    chaves = set()
    for k, h in hipoteses.items():
        s, t, c = h.get('simbolo'), h.get('tipo'), texto(h.get('candidato'))
        if s not in simbolos or t not in TIPOS:
            raise ValueError('Hipótese inválida')
        chave = (s, t, c)
        if chave in chaves:
            raise ValueError('Hipótese semântica ou estrutural duplicada')
        chaves.add(chave); alternativas[s, t].append(k)
        ligar('hipotese_de', no('hipotese', k), no('simbolo', s))
    inelegiveis = []
    origens_treino = {texto(e.get('origem')) for e in evidencias.values()
                      if e.get('ocorrencia') in ocorrencias
                      and fontes[ocorrencias[e['ocorrencia']]['fonte']]['particao'] != 'validacao'}
    for k, e in evidencias.items():
        h, o = e.get('hipotese'), e.get('ocorrencia')
        sinal, classe = e.get('sinal'), e.get('classe')
        origem = texto(e.get('origem'))
        if h not in hipoteses or o not in ocorrencias or sinal not in ('favor', 'contra') or classe not in ('visual', 'estrutural', 'referencia'):
            raise ValueError('Evidência inválida')
        if ocorrencias[o]['simbolo'] != hipoteses[h]['simbolo']:
            raise ValueError('Evidência de outro símbolo')
        f = fontes[ocorrencias[o]['fonte']]; p = f['particao']
        ligar(sinal, no('evidencia', k), no('hipotese', h))
        ligar('derivada_de', no('evidencia', k), no('ocorrencia', o))
        ligar('referencia', no('evidencia', k), no('origem', origem))
        if p == 'provisorio' or (p == 'validacao' and origem in origens_treino) or any(r.get('revisado') is not True for r in (f, ocorrencias[o], e)) or classe != TIPOS[hipoteses[h]['tipo']]:
            inelegiveis.append(k); continue
        votos[h, p, f['grupo']].add(sinal)
        origens[h, p, origem].add(sinal)
    def resumir(tab, h, p):
        out = {'favor': 0, 'contra': 0, 'conflito': 0}
        for (hh, pp, _), sinais in tab.items():
            if (hh, pp) == (h, p):
                out['conflito' if len(sinais) > 1 else next(iter(sinais))] += 1
        return out
    resultados = []
    for k, h in sorted(hipoteses.items()):
        outros = sorted(set(alternativas[h['simbolo'], h['tipo']]) - {k})
        resultados.append({'id': k, 'simbolo': h['simbolo'], 'tipo': h['tipo'], 'candidato': h['candidato'], 'alternativas': outros, 'confirmado': False,
                           'particoes': {p: {'grupos': resumir(votos, k, p), 'origens': resumir(origens, k, p)}
                                         for p in ('treino', 'validacao')}})
    return {'versao': 1, 'entrada_sha256': digest(d), 'registros': json.loads(json.dumps(d, ensure_ascii=False)), 'nos': sorted(nos.values(), key=lambda n: n['id']),
            'arestas': sorted({digest(a): a for a in arestas}.values(), key=digest),
            'resultados': resultados, 'inelegiveis': sorted(inelegiveis), 'traducao_confirmada': False,
            'aviso': 'Contagens descritivas, não probabilidades; origens e grupos não são somáveis. Validação não deve orientar a seleção de hipóteses.'}
