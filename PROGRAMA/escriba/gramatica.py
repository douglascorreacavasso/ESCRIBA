"""Análise distribucional local. Não deduz sons ou significados por frequência."""
from collections import Counter, defaultdict
from pathlib import Path
import json, math


def palavras(lab, livro, pagina=None):
    lookup = {}
    for g, data in lab.livro(livro)['grupos'].items():
        for k in data['membros']:
            if k in lookup and lookup[k] != g:
                raise ValueError('Grupos conflitantes: '+k)
            lookup[k] = g
    for p in ([pagina] if pagina is not None else lab.paginas(livro)):
        key = None; buf = []; ids = []
        for s in lab.dados(livro,p)['simbolos']:
            pos = tuple(s[k] for k in ('bloco','linha','palavra'))
            if key is not None and pos != key:
                yield p,key,tuple(buf),tuple(ids)
                buf=[]; ids=[]
            key=pos; buf.append(lookup.get(p+'/'+s['id'])); ids.append(s['id'])
        if buf: yield p,key,tuple(buf),tuple(ids)


def analisar(lab, livro, direcao='registrada', suporte=2, limite=100):
    return analisar_unidades(palavras(lab,livro),direcao,suporte,limite)

def analisar_unidades(unidades,direcao='registrada',suporte=2,limite=100):
    """Motor compartilhado: aceita unidades de livros revisados ou corpus provisório."""
    if direcao not in ('registrada','inversa') or suporte<2 or not 1<=limite<=1000:
        raise ValueError('Parâmetros inválidos')
    docs=defaultdict(Counter); exemplos=defaultdict(list); posicoes=defaultdict(Counter)
    total=incompletas=0
    for p,pos,seq,ids in unidades:
        total+=1
        if None in seq:
            incompletas+=1; continue
        if direcao=='inversa': seq=seq[::-1]; ids=ids[::-1]
        docs[seq][p]+=1
        if len(exemplos[seq])<5: exemplos[seq].append(dict(pagina=p,simbolos=list(ids)))
        if len(seq)>1:
            posicoes[seq[0]]['inicio']+=1; posicoes[seq[-1]]['fim']+=1
            for g in seq[1:-1]: posicoes[g]['interior']+=1
        else: posicoes[seq[0]]['isolado']+=1
    afixos=defaultdict(lambda: {'bases':set(),'paginas':set(),'contagem':0})
    for seq,c in docs.items():
        for n in range(1,min(3,len(seq)-1)+1):
            for lado,af,base in [('prefixo',seq[:n],seq[n:]),('sufixo',seq[-n:],seq[:-n])]:
                a=afixos[lado,af]; a['bases'].add(base); a['paginas'].update(c); a['contagem']+=sum(c.values())
    # Exigir bases distintas e suporte documental; não basta repetir a mesma palavra.
    candidatos=[dict(tipo=l,grupos=list(a),bases_distintas=len(v['bases']),paginas=len(v['paginas']),contagem=v['contagem']) for (l,a),v in afixos.items() if len(v['bases'])>=2 and len(v['paginas'])>=suporte]
    candidatos.sort(key=lambda a:(-a['paginas'],-a['bases_distintas'],-a['contagem'],a['tipo'],a['grupos']))
    recorrentes=[dict(grupos=list(s),paginas=len(c),contagem=sum(c.values()),ocorrencias=dict(c),exemplos=exemplos[s]) for s,c in docs.items() if len(c)>=suporte]
    recorrentes.sort(key=lambda a:(-a['paginas'],-a['contagem'],a['grupos']))
    return dict(direcao=direcao,total_palavras_candidatas=total,incompletas=incompletas,completas=total-incompletas,tipos_distintos=len(docs),palavras_recorrentes=recorrentes[:limite],afixos_candidatos=candidatos[:limite],posicoes={g:dict(c) for g,c in sorted(posicoes.items())},nota='Limites de palavra provisórios. Afixos são padrões posicionais, não morfemas demonstrados. Inverter a leitura é um cenário alternativo, não uma identificação da direção.')


def fonetica(lab,livro):
    path=lab.base/livro/'pistas_foneticas.json'
    items=json.loads(path.read_text(encoding='utf8')) if path.exists() else []
    grupos=lab.livro(livro)['grupos']; out=defaultdict(list); obsoletas=[]
    for p in items:
        if p['grupo'] not in grupos: obsoletas.append(p); continue
        out[p['grupo']].append(p)
    return dict(grupos=[dict(grupo=g,pistas=ps,alternativas_distintas=len({p['som'].strip().casefold() for p in ps}),estado='alternativas' if len({p['som'].strip().casefold() for p in ps})>1 else 'experimental') for g,ps in sorted(out.items())],obsoletas=obsoletas,nota='Pistas humanas não são pronúncias confirmadas. Sons, vogais e consoantes não podem ser determinados por frequência isolada.')
