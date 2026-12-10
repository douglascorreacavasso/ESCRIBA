"""Decifração experimental monoalfabética; nunca confirma tradução."""
import math, random, hashlib, json
from collections import Counter
from .lingua import texto_linhas
from .laboratorio import save

def decifrar(linhas, corpus, pistas=None, passos=3000, semente=42):
    if not 100<=passos<=20000: raise ValueError("Passos fora do limite.")
    linhas=[list(l) for l in linhas if l]
    if sum(map(len,linhas))>12000: raise ValueError("Selecione até 12 mil glifos.")
    if len(corpus)>2000000: raise ValueError("Corpus muito grande.")
    ref=texto_linhas(corpus)
    freq=Counter(c for l in ref for c in l)
    alvo=Counter(c for l in linhas for c in l)
    if sum(freq.values())<500 or sum(alvo.values())<100 or len(linhas)<5:
        raise ValueError("Amostra insuficiente: 500 caracteres de referência, 100 glifos e 5 linhas.")
    if not 2<=len(alvo)<=64 or len(alvo)>len(freq):
        raise ValueError("Modelo monoalfabético incompatível com o inventário de símbolos.")
    pistas=dict(pistas or {})
    if any(k not in alvo or v not in freq for k,v in pistas.items()) or len(set(pistas.values()))!=len(pistas):
        raise ValueError("Pistas incompatíveis ou não bijetivas.")
    # hold out every fifth line; fit on other lines only
    treino=[l for i,l in enumerate(linhas) if i%5!=4]
    teste=[l for i,l in enumerate(linhas) if i%5==4]
    def grams(ls):
        return Counter(tuple(l[i:i+3]) for l in ls for i in range(len(l)-2))
    ct,cv=grams(treino),grams(teste)
    if sum(cv.values())<20 or sum(ct.values())<50: raise ValueError("Poucos trigramas para validação.")
    if len(ct)*passos>12000000: raise ValueError("Reduza o número de glifos ou passos; orçamento de busca excedido.")
    cr=grams(ref)
    total=sum(cr.values()); denom=total+0.1*len(freq)**3
    log={k:math.log((v+.1)/denom) for k,v in cr.items()}
    piso=math.log(.1/denom)
    def score(c,m):
        return sum(v*log.get(tuple(m[x] for x in k),piso) for k,v in c.items())/max(1,sum(c.values()))
    rng=random.Random(semente)
    livres=[k for k,_ in alvo.most_common() if k not in pistas]
    letras=[k for k,_ in freq.most_common() if k not in pistas.values()]
    m=dict(pistas);m.update(zip(livres,letras))
    atual=score(ct,m);best=m.copy();melhor=atual
    for i in range(passos):
        if not livres:break
        a=rng.choice(livres); b=rng.choice(letras)
        old=m[a]; outro=next((k for k in livres if m[k]==b),None)
        m[a]=b
        if outro is not None and outro!=a:m[outro]=old
        novo=score(ct,m);temp=.25*(.008/.25)**(i/max(1,passos-1))
        if novo>=atual or rng.random()<math.exp(min(0,(novo-atual)/temp)):
            atual=novo
            if novo>melhor:melhor=novo;best=m.copy()
        else:
            m[a]=old
            if outro is not None and outro!=a:m[outro]=b
    obs=score(cv,best);flat=[x for l in teste for x in l];null=[]
    for _ in range(199):
        a=flat[:];rng.shuffle(a);pos=0;ls=[]
        for l in teste:ls.append(a[pos:pos+len(l)]);pos+=len(l)
        null.append(score(grams(ls),best))
    p=(1+sum(v>=obs for v in null))/200
    return dict(mapa=best,pistas=pistas,treino=melhor,validacao=obs,controle=sum(null)/len(null),
        p=p,permutacoes=199,linhas_validacao=len(teste),passos=passos,semente=semente,
        corpus_sha256=hashlib.sha256(corpus.encode()).hexdigest(),
        transcricao_experimental=["".join(best[x] for x in l) for l in linhas],
        estado="hipótese experimental" if p<.01 else "evidência insuficiente",
        confirmado=False,aviso="Substituição monoalfabética apenas. Controle condicional ao mapa; não comprova idioma ou tradução.")

def registrar(lab,b,p,resultado):
    lab.dados(b,p)
    pasta=lab.base/b/p/'decifracao';pasta.mkdir(exist_ok=True)
    import uuid
    path=pasta/(uuid.uuid4().hex+'.json');save(path,resultado);return path
