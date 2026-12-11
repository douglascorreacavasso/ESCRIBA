"""Rede de segmentacoes candidatas; custos inteiros nao sao probabilidades."""
from bisect import bisect_right
from heapq import nsmallest
import unicodedata


def texto(x):
    if type(x) is not str or not 1 <= len(x) <= 128 or x != x.strip() or x != unicodedata.normalize('NFC', x) or not x.isprintable():
        raise ValueError('Texto invalido')
    return x


def inteiro(x, a, b):
    if type(x) is not int or not a <= x <= b:
        raise ValueError('Inteiro invalido')
    return x


def analisar(unidades, candidatos, cortes=(), k=5, custo_desconhecido=100):
    """None representa lacuna; cortes impedem atravessar limites revisados.

    Candidatos: (inicio, fim exclusivo, identificador, custo). O custo e
    fornecido pelo investigador, nao aprendido nem calibrado neste motor.
    Retorna caminhos exatos de menor custo, contando todos os caminhos legais.
    """
    if type(unidades) not in (list, tuple) or not 1 <= len(unidades) <= 256:
        raise ValueError('Linha invalida')
    n = len(unidades)
    for u in unidades:
        if u is not None: texto(u)
    inteiro(k, 1, 16); inteiro(custo_desconhecido, 0, 1000000)
    if type(cortes) not in (list, tuple) or len(cortes) > n-1:
        raise ValueError('Cortes invalidos')
    cs = sorted(inteiro(c, 1, n-1) for c in cortes)
    if len(set(cs)) != len(cs): raise ValueError('Corte repetido')
    if type(candidatos) not in (list, tuple) or len(candidatos) > 4096:
        raise ValueError('Candidatos invalidos')
    adj = [[] for _ in unidades]; vistos = set()
    lacunas = [0]
    for i, u in enumerate(unidades):
        lacunas.append(lacunas[-1] + (u is None))
        adj[i].append((i+1, 'lacuna' if u is None else 'desconhecido', '', 0 if u is None else custo_desconhecido))
    for c in candidatos:
        if type(c) not in (list, tuple) or len(c) != 4: raise ValueError('Candidato invalido')
        i, j, ident, custo = c
        inteiro(i, 0, n-1); inteiro(j, i+1, n); texto(ident); inteiro(custo, 0, 1000000)
        chave = (i, j, ident)
        if chave in vistos: raise ValueError('Candidato duplicado')
        vistos.add(chave)
        ix = bisect_right(cs, i)
        if lacunas[j] != lacunas[i] or (ix < len(cs) and cs[ix] < j):
            raise ValueError('Candidato cruza lacuna ou corte')
        adj[i].append((j, 'candidato', ident, custo))
    # DAG aciclico: manter k melhores sufixos em cada vertice.
    cont = [0]*(n+1); cont[n] = 1
    melhores = [[] for _ in range(n+1)]; melhores[n] = [(0, ())]
    for i in range(n-1, -1, -1):
        cont[i] = sum(cont[j] for j, _, _, _ in adj[i])
        melhores[i] = nsmallest(k, ((custo+v, ((i,j,t,ident,custo),)+p)
            for j,t,ident,custo in adj[i] for v,p in melhores[j]))
    return dict(total=cont[0], caminhos=[dict(custo=v, segmentos=[list(s) for s in p]) for v,p in melhores[0]],
                truncado=cont[0]>k, confirmado=False,
                aviso='Custos descritivos; unidades e candidatos nao equivalem a palavras ou traducoes.')
