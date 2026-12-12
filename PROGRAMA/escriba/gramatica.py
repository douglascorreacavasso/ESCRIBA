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


def investigar_raizes(treino, reserva, cancelar=lambda:False, limite=200):
    """Subsequências internas produtivas, sem atribuição de significado.
    Recebe as mesmas unidades candidatas do motor gramatical.
    """
    if not 1<=limite<=1000:raise ValueError('Limite inválido')
    def elegiveis(rows):
        return [r for r in rows if 3<=len(r[2])<=64 and None not in r[2]]
    tr=elegiveis(treino);te=elegiveis(reserva)
    if {r[0] for r in tr}&{r[0] for r in te}:
        raise ValueError('Grupos de treino e reserva misturados')
    formas={tuple(r[2]) for r in tr}
    novos=[r for r in te if tuple(r[2]) not in formas]
    def trechos(v):
        for n in range(2,min(6,len(v)-1)+1):
            for i in range(len(v)-n+1):
                yield tuple(v[i:i+n]),(tuple(v[:i]),tuple(v[i+n:])),i
    # Primeira passagem: contar formas distintas, sem multiplicar ocorrências de uma foto.
    suporte=Counter()
    for v in sorted(formas):
        if cancelar():return dict(estado='pausado')
        suporte.update({k for k,_,_ in trechos(v)})
    potenciais={k for k,n in suporte.items() if n>=3}
    docs=defaultdict(set);contextos=defaultdict(set);exemplos=defaultdict(list)
    for p,pos,v,ids in tr:
        if cancelar():return dict(estado='pausado')
        for k,ctx,i in trechos(v):
            if k not in potenciais:continue
            docs[k].add(p);contextos[k].add(ctx)
            if len(exemplos[k])<3:
                exemplos[k].append(dict(face_candidata=p,linha=pos[0],posicao=i,simbolos=list(ids[i:i+len(k)])))
    candidatos=[k for k in potenciais if len(docs[k])>=2 and len(contextos[k])>=3]
    candidatos.sort(key=lambda k:(-len(docs[k]),-suporte[k],-len(k),k))
    retidos=set(candidatos[:limite])
    novos_contextos=defaultdict(set);novas_formas=defaultdict(set);novos_docs=defaultdict(set);evidencias=defaultdict(list)
    for p,pos,v,ids in novos:
        if cancelar():return dict(estado='pausado')
        for k,ctx,i in trechos(v):
            if k not in retidos or ctx in contextos[k]:continue
            novos_contextos[k].add(ctx);novas_formas[k].add(tuple(v));novos_docs[k].add(p)
            if len(evidencias[k])<5:
                evidencias[k].append(dict(face_candidata=p,linha=pos[0],posicao=i,simbolos=list(ids[i:i+len(k)]),contexto=[list(x) for x in ctx]))
    rows=[dict(grupos=list(k),formas_treino=suporte[k],grupos_treino=len(docs[k]),contextos_treino=len(contextos[k]),formas_novas=len(novas_formas[k]),grupos_reserva=len(novos_docs[k]),contextos_novos=len(novos_contextos[k]),exemplos_treino=exemplos[k],evidencias_reserva=evidencias[k],significado=None,confirmado=False) for k in candidatos[:limite]]
    return dict(estado='executado_exploratorio' if tr and novos else 'aguarda_evidencia',
      unidades_treino=len(tr),unidades_reserva=len(te),formas_reserva_excluidas=len(te)-len(novos),
      unidades_reserva_novas=len(novos),candidatos_elegiveis=len(candidatos),candidatos_testados=len(rows),
      candidatos_com_repeticao_nova=sum(x['formas_novas']>0 for x in rows),candidatos=rows,
      aviso='Subsequências gráficas em segmentos espaciais; não são raízes ou morfemas confirmados. Treino exige três formas distintas e dois grupos candidatos. Reserva exclui formas idênticas ao treino. Grupos ainda podem representar a mesma face. Não há seleção de parâmetros pela reserva.')
