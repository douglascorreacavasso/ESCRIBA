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


def investigar_corpus(corpus, cancelar=lambda:False, progresso=lambda s:None):
    """Aprende motivos no treino e mede segmentações concorrentes na reserva.

    Nenhum significado é atribuído. O controle permuta apenas trechos sem lacunas.
    """
    import hashlib, json, random
    from collections import Counter, defaultdict
    def chave(v):
        return hashlib.sha256(json.dumps(v,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
    linhas=corpus['linhas']
    faces=sorted({l['face_candidata'] for l in linhas},key=chave)
    if len(faces)<3:
        return dict(estado='aguarda_evidencia',motivo='Menos de tres grupos candidatos para treino e reserva')
    reserva=set(faces[::5])
    treino=[l for l in linhas if l['face_candidata'] not in reserva and 1<=len(l['tokens'])<=256]
    teste=[l for l in linhas if l['face_candidata'] in reserva and 1<=len(l['tokens'])<=256]
    vistos={tuple(l['tokens']) for l in treino}
    # Uma linha visual exatamente igual não conta como evidência independente.
    duplicadas=sum(tuple(l['tokens']) in vistos for l in teste)
    teste=[l for l in teste if tuple(l['tokens']) not in vistos]
    grupos=defaultdict(set);freq=Counter()
    for l in treino:
        if cancelar():return dict(estado='pausado')
        s=l['tokens']
        for n in range(2,5):
            for i in range(len(s)-n+1):
                k=tuple(s[i:i+n])
                if None not in k:
                    grupos[k].add(l['face_candidata']);freq[k]+=1
    rank=sorted((k for k,g in grupos.items() if len(g)>=2),key=lambda k:(-len(grupos[k]),-freq[k],-len(k),k))
    dic={k:'M'+chave(k)[:20] for k in rank[:3000]}
    if not dic or not teste:
        return dict(estado='aguarda_evidencia',motivo='Sem motivos recorrentes no treino ou linhas reservadas não duplicadas',motivos_elegiveis=len(rank),linhas_treino=len(treino),linhas_reserva=len(teste),duplicadas_excluidas=duplicadas)
    # Custos fixados antes da avaliação, não ajustados na reserva.
    # 100 por unidade desconhecida; um motivo de n unidades custa 50*(n+1).
    def analisar_linha(s,detalhes=False):
        cs=[]
        for i in range(len(s)):
            if s[i] is None:continue
            for n in range(2,5):
                k=tuple(s[i:i+n])
                if len(k)==n and k in dic:cs.append((i,i+n,dic[k],50*(n+1)))
        r=analisar(s,cs,k=3 if detalhes else 1)
        melhor=r['caminhos'][0]
        cobertos=sum(b-a for a,b,t,_,_ in melhor['segmentos'] if t=='candidato')
        return cobertos,r
    # Orçamento fixo e amostragem determinística; não seleciona as melhores linhas.
    teste.sort(key=lambda l:chave([l['face_candidata'],l['id']]))
    total_teste=len(teste);teste=teste[:256]
    total=sum(t is not None for l in teste for t in l['tokens'])
    if total<30:
        return dict(estado='aguarda_evidencia',motivo='Menos de 30 unidades conhecidas na reserva',unidades_reserva=total)
    evidencias=[];obs=0
    for i,l in enumerate(teste):
        if cancelar():return dict(estado='pausado')
        n,r=analisar_linha(l['tokens'],True);obs+=n
        evidencias.append(dict(linha=l['id'],captura=l.get('captura'),face_candidata=l['face_candidata'],tokens_cobertos=n,caminhos=r['caminhos'],total_caminhos=r['total'],truncado=r['truncado']))
        if i%32==0:progresso(f'Segmentação concorrente: {i+1}/{len(teste)} linhas reservadas')
    rng=random.Random(42);controle=[]
    for rodada in range(19):
        if cancelar():return dict(estado='pausado')
        soma=0
        for l in teste:
            if cancelar():return dict(estado='pausado')
            s=l['tokens'][:];i=0
            while i<len(s):
                if s[i] is None:i+=1;continue
                j=i+1
                while j<len(s) and s[j] is not None:j+=1
                z=s[i:j];rng.shuffle(z);s[i:j]=z;i=j
            soma+=analisar_linha(s)[0]
        controle.append(soma/total)
        progresso(f'Segmentação concorrente: controle {rodada+1}/19')
    return dict(estado='executado_exploratorio',motivos_elegiveis=len(rank),motivos_retidos=len(dic),
      motivos=[dict(id=dic[k],seq=list(k),grupos_treino=len(grupos[k]),ocorrencias_treino=freq[k]) for k in rank[:3000]],
      grupos_treino=sorted(set(faces)-reserva),grupos_reserva=sorted(reserva),
      linhas_treino=len(treino),linhas_reserva_disponiveis=total_teste,linhas_reserva_testadas=len(teste),
      linhas_duplicadas_excluidas=duplicadas,linhas_longas_excluidas=sum(len(l['tokens'])>256 for l in linhas),
      unidades_reserva=total,cobertura=obs/total,controle_media=sum(controle)/len(controle),
      p_exploratorio=(1+sum(v>=obs/total for v in controle))/(1+len(controle)),permutacoes=len(controle),
      evidencias=evidencias,confirmado=False,
      aviso='Motivos de 2 a 4 unidades aprendidos no treino; tres melhores caminhos na reserva. Custos fixos, nao probabilidades. Grupos candidatos podem representar a mesma face. Permutacoes nao demonstram palavras, idioma ou morfemas.')
