"""Controle de qualidade para corpus desconhecido. Nunca confirma significado."""
import argparse
import json
from collections import Counter, defaultdict


def auditar(dados):
    segmentos = dados.get('segmentos', [])
    flags = Counter(f for s in segmentos for f in set(s.get('flags', [])))
    revisados = [s for s in segmentos if s.get('estado') == 'validado' and
                 s.get('glifo') and s.get('revisor') and not s.get('flags')]
    return dict(total=len(segmentos), sem_alertas=sum(not s.get('flags') for s in segmentos),
                alertas=dict(flags), revisados=len(revisados),
                manuais_provisorios=len(dados.get('unidades_manuais', [])),
                motivos_provisorios=len(dados.get('motivos_manuais', [])),
                confirmado=False)


def preparar(dados):
    """Preserva linhas completas; nunca concatena através de lacunas."""
    index = {}
    for s in dados.get('segmentos', []):
        if s['id'] in index:
            raise ValueError('Identificador de segmento duplicado')
        index[s['id']] = s
    faces = defaultdict(list)
    rejeitadas = []
    usados = set()
    for l in dados.get('linhas', []):
        ids = l.get('tokens', [])
        if not ids or len(ids) != len(set(ids)) or usados.intersection(ids):
            rejeitadas.append(l['id'])
            continue
        usados.update(ids)
        ss = [index.get(i, {}) for i in ids]
        face = l.get('face_canonica')
        if not face or not l.get('ordem_validada') or not all(
            s.get('estado') == 'validado' and s.get('glifo') and s.get('revisor')
            and not s.get('flags') and s.get('linha') == l['id']
            and s.get('face_canonica') == face for s in ss
        ):
            rejeitadas.append(l['id'])
            continue
        faces[face].append([s['glifo'] for s in ss])
    return dict(faces=dict(faces), rejeitadas=rejeitadas)


def separar(corpus):
    """Agrupa por face canônica para evitar vazamento entre fotos da mesma face."""
    faces = corpus['faces']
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
    return dict(leitura=[mapa.get(g) or '[?]' for g in glifos],
                faltantes=sum(not mapa.get(g) for g in glifos),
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
