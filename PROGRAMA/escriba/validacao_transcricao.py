"""Controle de qualidade para corpus desconhecido. Nunca confirma significado."""
import argparse
import json
from collections import Counter, defaultdict


def texto(v):
    return isinstance(v, str) and bool(v.strip())


def revisado(s):
    return (s.get('estado') == 'validado' and texto(s.get('glifo'))
            and texto(s.get('revisor')) and s.get('flags', []) == [])


def auditar(dados):
    segmentos = dados.get('segmentos', [])
    flags = Counter(f for s in segmentos for f in set(s.get('flags', [])))
    return dict(total=len(segmentos), sem_alertas=sum(not s.get('flags') for s in segmentos),
                alertas=dict(flags), revisados=sum(revisado(s) for s in segmentos),
                manuais_provisorios=len(dados.get('unidades_manuais', [])),
                motivos_provisorios=len(dados.get('motivos_manuais', [])), confirmado=False)


def preparar(dados):
    """Preserva linhas completas e rejeita identificadores ambíguos."""
    index = {}
    for s in dados.get('segmentos', []):
        i = s.get('id')
        if not texto(i) or i in index:
            raise ValueError('Identificador de segmento inválido ou duplicado')
        index[i] = s
    linhas = dados.get('linhas', [])
    ids_linhas = [l.get('id') for l in linhas]
    if any(not texto(i) for i in ids_linhas) or len(set(ids_linhas)) != len(ids_linhas):
        raise ValueError('Identificador de linha inválido ou duplicado')
    faces = defaultdict(list)
    rejeitadas = []
    usados = set()
    for l in linhas:
        ids = l.get('tokens', [])
        if (not isinstance(ids, list) or not ids or any(not texto(i) for i in ids)
                or len(ids) != len(set(ids)) or usados.intersection(ids)):
            rejeitadas.append(l['id'])
            continue
        ss = [index.get(i, {}) for i in ids]
        face = l.get('face_canonica')
        if not texto(face) or l.get('ordem_validada') is not True or not all(
            revisado(s) and s.get('linha') == l['id'] and s.get('face_canonica') == face for s in ss
        ):
            rejeitadas.append(l['id'])
            continue
        usados.update(ids)
        faces[face].append([s['glifo'] for s in ss])
    return dict(faces=dict(faces), rejeitadas=rejeitadas)


def separar(corpus):
    """Agrupa por face canônica para evitar vazamento entre fotos da mesma face."""
    faces = corpus['faces']
    if not isinstance(faces, dict) or any(not texto(f) or not isinstance(ls,list) or not ls
            or any(not isinstance(l,list) or not l or any(not texto(g) for g in l) for l in ls)
            for f,ls in faces.items()):
        raise ValueError('Corpus canônico inválido')
    chaves = sorted(faces)
    if len(chaves) < 3:
        raise ValueError('Necessárias ao menos três faces canônicas revisadas')
    teste = set(chaves[::5])
    treino = [l for f in chaves if f not in teste for l in faces[f]]
    validacao = [l for f in chaves if f in teste for l in faces[f]]
    if sum(map(len, treino)) < 100 or sum(map(len, validacao)) < 30:
        raise ValueError('Corpus revisado insuficiente para treino e validação')
    return dict(treino=treino, validacao=validacao,
                faces_treino=[f for f in chaves if f not in teste],
                faces_validacao=sorted(teste), confirmado=False)


def renderizar(glifos, mapa):
    """Exibe hipótese de leitura sem preencher lacunas ou afirmar tradução."""
    leituras = [mapa.get(g) for g in glifos]
    return dict(leitura=[v if texto(v) else '[?]' for v in leituras],
                faltantes=sum(not texto(v) for v in leituras),
                estado='leitura experimental', confirmado=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('json_privado')
    args = parser.parse_args()
    with open(args.json_privado, encoding='utf8') as f:
        dados = json.load(f)
    a = auditar(dados)
    c = preparar(dados)
    a['linhas_elegiveis'] = sum(map(len, c['faces'].values()))
    a['linhas_rejeitadas'] = len(c['rejeitadas'])
    try:
        separar(c)
        a['decifracao'] = 'elegivel para teste experimental'
    except ValueError as e:
        a['decifracao'] = str(e)
    print(json.dumps(a, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
