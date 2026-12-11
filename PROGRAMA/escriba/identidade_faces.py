"""Inventário de faces: duplicatas exatas, sugestões visuais e ordem revisada."""
from collections import defaultdict
from .hipoteses_concorrentes import texto, validar_json


def inventariar(registros, limiar=5):
    if type(registros) is not list or len(registros) > 1000 or type(limiar) is not int or not 0 <= limiar <= 16:
        raise ValueError('Inventário ou limiar inválido')
    validar_json(registros)
    ids, hashes, faces, ordens = set(), defaultdict(list), {}, {}
    for r in registros:
        if type(r) is not dict: raise ValueError('Registro inválido')
        k, sha = texto(r.get('id')), texto(r.get('sha256'))
        if k in ids or len(sha) != 64 or any(c not in '0123456789abcdef' for c in sha):
            raise ValueError('ID duplicado ou hash inválido')
        ids.add(k); hashes[sha].append(r)
        face, ordem, dh = r.get('face'), r.get('ordem'), r.get('dhash')
        if dh is not None and (type(dh) is not str or len(dh) != 16 or any(c not in '0123456789abcdef' for c in dh)):
            raise ValueError('Hash perceptual inválido')
        if face is not None: texto(face)
        if ordem is not None and (type(ordem) is not int or not 1 <= ordem <= 200): raise ValueError('Ordem inválida')
        if r.get('revisado') is True:
            if face is None: raise ValueError('Revisão sem identidade')
            if face in faces and ordem is not None and faces[face] is not None and faces[face] != ordem:
                raise ValueError('Ordens conflitantes')
            if ordem is not None and ordem in ordens and ordens[ordem] != face: raise ValueError('Ordem duplicada')
            if ordem is not None: ordens[ordem] = face
            faces[face] = ordem if ordem is not None else faces.get(face)
    grupos, pendentes, candidatos = [], [], []
    for sha, rs in sorted(hashes.items()):
        fs = {r['face'] for r in rs if r.get('revisado') is True}
        if len(fs) > 1: raise ValueError('Mesma imagem com faces incompatíveis')
        face = next(iter(fs), None)
        grupos.append({'sha256': sha, 'registros': sorted(r['id'] for r in rs), 'face_revisada': face})
        if face is None: pendentes.extend(r['id'] for r in rs)
        # Um hash perceptual divergente no mesmo arquivo não é usado como pista.
        ds = {r['dhash'] for r in rs if r.get('dhash') is not None}
        if len(ds) == 1: candidatos.append((sha, int(next(iter(ds)), 16), face))
    sugestoes = []
    # Comparar hashes distintos; sem fusão automática ou propagação de revisão.
    for i, (a, x, f) in enumerate(candidatos):
        for b, y, g in candidatos[i+1:]:
            if f is not None and g is not None and f == g: continue
            dist = (x ^ y).bit_count()
            if dist <= limiar:
                if len(sugestoes) >= 10000: raise ValueError('Sugestões excedem orçamento; reduza limiar ou lote')
                sugestoes.append({'origem': a, 'destino': b, 'distancia': dist, 'conflito_revisado': f is not None and g is not None and f != g})
    return {'grupos_exatos': grupos, 'faces_revisadas': len(faces), 'ordem_revisada': sorted(ordens.items()),
            'pendentes': sorted(pendentes), 'sugestoes': sorted(sugestoes, key=lambda s:(s['distancia'], s['origem'], s['destino'])),
            'aviso': 'Hashes perceptuais sugerem revisão; não estabelecem identidade nem ordem cronológica da escrita.'}
