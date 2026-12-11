"""Substituição experimental com validação por faces, sem ajuste no conjunto reservado."""
import hashlib
import math
import random
import unicodedata
from collections import Counter


def texto(v):
    return isinstance(v, str) and bool(v.strip())


def particionar(faces, reservadas):
    if not isinstance(faces, dict) or len(faces)<3 or any(not texto(f) or not isinstance(ls,list) or not ls or any(not isinstance(l,list) or not l or any(not texto(g) for g in l) for l in ls) for f,ls in faces.items()):
        raise ValueError('Faces canônicas inválidas ou insuficientes')
    if not isinstance(reservadas,(list,tuple)) or not reservadas or any(not texto(f) for f in reservadas) or len(set(reservadas))!=len(reservadas) or not set(reservadas)<set(faces):
        raise ValueError('Faces reservadas inválidas')
    tr=[l[:] for f in sorted(faces) if f not in reservadas for l in faces[f]]
    ts=[l[:] for f in sorted(reservadas) for l in faces[f]]
    vistas={tuple(l) for l in tr}
    # Excluir duplicatas exatas entre partições, sem apagar a fonte.
    limpas=[l for l in ts if tuple(l) not in vistas]
    return tr,limpas,len(ts)-len(limpas)


def grams(linhas, vocab=None):
    return Counter(tuple(l[i:i+3]) for l in linhas for i in range(len(l)-2) if vocab is None or all(g in vocab for g in l[i:i+3]))


def decifrar(faces, reservadas, corpus, pistas=None, passos=3000, semente=42):
    if type(passos) is not int or not 100<=passos<=20000 or type(semente) is not int or not isinstance(corpus,str) or len(corpus)>2000000:
        raise ValueError('Parâmetros inválidos')
    tr,ts,duplicadas=particionar(faces,reservadas)
    if sum(map(len,tr+ts))>12000 or sum(map(len,tr))<100 or sum(map(len,ts))<30:
        raise ValueError('Corpus insuficiente ou grande demais')
    ref=[[c for c in unicodedata.normalize('NFC',l).casefold() if unicodedata.category(c)[0] in 'LM'] for l in corpus.splitlines()]
    freq=Counter(c for l in ref for c in l); alvo=Counter(c for l in tr for c in l)
    if sum(freq.values())<500 or not 2<=len(alvo)<=min(64,len(freq)):
        raise ValueError('Inventário incompatível com substituição monoalfabética')
    if pistas is not None and not isinstance(pistas,dict): raise ValueError('Pistas inválidas')
    pistas=dict(pistas or {})
    if any(k not in alvo or not texto(v) or v not in freq for k,v in pistas.items()) or len(set(pistas.values()))!=len(pistas):
        raise ValueError('Pistas inválidas ou externas ao treino')
    ct=grams(tr); cv=grams(ts,alvo); nt=sum(ct.values()); nv=sum(cv.values()); totalv=sum(max(0,len(l)-2) for l in ts)
    if nt<50 or nv<20 or nv/totalv<.8 or len(ct)*passos>12000000:
        raise ValueError('Trigramas insuficientes, cobertura baixa ou orçamento excedido')
    cr=grams(ref); denom=sum(cr.values())+.1*len(freq)**3
    log={k:math.log((v+.1)/denom) for k,v in cr.items()}; piso=math.log(.1/denom)
    def score(c,m): return sum(v*log.get(tuple(m[x] for x in k),piso) for k,v in c.items())/max(1,sum(c.values()))
    rng=random.Random(semente); livres=[k for k,_ in alvo.most_common() if k not in pistas]; letras=[k for k,_ in freq.most_common() if k not in pistas.values()]
    m=dict(pistas); m.update(zip(livres,letras)); atual=score(ct,m); best=m.copy(); melhor=atual
    for i in range(passos):
        if not livres: break
        a=rng.choice(livres); b=rng.choice(letras); old=m[a]; outro=next((k for k in livres if m[k]==b),None)
        m[a]=b
        if outro is not None and outro!=a: m[outro]=old
        novo=score(ct,m); temp=.25*(.008/.25)**(i/max(1,passos-1))
        if novo>=atual or rng.random()<math.exp(min(0,(novo-atual)/temp)):
            atual=novo
            if novo>melhor: melhor=novo; best=m.copy()
        else:
            m[a]=old
            if outro is not None and outro!=a: m[outro]=b
    obs=score(cv,best); null=[]
    # Permutar somente posições conhecidas, dentro de cada linha. Lacunas fixas.
    for _ in range(199):
        ls=[]
        for l in ts:
            a=l[:]; ix=[i for i,g in enumerate(a) if g in alvo]; v=[a[i] for i in ix]; rng.shuffle(v)
            for i,g in zip(ix,v): a[i]=g
            ls.append(a)
        null.append(score(grams(ls,alvo),best))
    p=(1+sum(v>=obs for v in null))/200
    return dict(mapa=best,treino=melhor,validacao=obs,controle=sum(null)/len(null),p=p,permutacoes=199,faces_treino=sorted(set(faces)-set(reservadas)),faces_validacao=sorted(reservadas),linhas_duplicadas_excluidas=duplicadas,cobertura_trigramas=nv/totalv,glifos_desconhecidos=sum(g not in alvo for l in ts for g in l),leitura_validacao=[[best.get(g,'[?]') for g in l] for l in ts],corpus_sha256=hashlib.sha256(corpus.encode()).hexdigest(),semente=semente,passos=passos,confirmado=False,aviso='Controle condicional ao mapa. Não identifica idioma ou tradução; faces canônicas dependem de revisão humana.')
