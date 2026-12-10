"""Comparação exploratória de corpora locais, sem identificação automática."""
import hashlib, json, math, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from datetime import datetime, timezone
from .laboratorio import save
from .investigacao import entropia, teste_sequencias

def texto_linhas(texto):
    return [[c for c in unicodedata.normalize('NFC', l).casefold() if unicodedata.category(c)[0] in 'LM'] for l in texto.splitlines() if l.strip()]

def perfil(linhas):
    c=Counter(x for l in linhas for x in l); n=sum(c.values())
    if n<100: raise ValueError('Amostra insuficiente: mínimo de 100 unidades.')
    ranks=sorted(c.values(),reverse=True)
    buckets=[sum(ranks[a:b])/n for a,b in [(0,1),(1,3),(3,7),(7,15),(15,31),(31,63),(63,len(ranks))]]
    pares=Counter((a,b) for l in linhas for a,b in zip(l,l[1:]))
    return dict(unidades=n,tipos=len(c),entropia=entropia(c),faixas=buckets,
                repeticao=sum(v for (a,b),v in pares.items() if a==b)/max(1,sum(pares.values())))

class Biblioteca:
    def __init__(self,pasta):
        self.pasta=Path(pasta);self.pasta.mkdir(parents=True,exist_ok=True)
    def importar(self,arquivo,idioma,escrita,fonte,licenca):
        if not all(s.strip() for s in (idioma,escrita,fonte,licenca)):raise ValueError('Preencha todos os metadados.')
        f=Path(arquivo)
        if f.stat().st_size>2_000_000:raise ValueError('Limite de 2 MB por corpus.')
        raw=f.read_bytes(); sha=hashlib.sha256(raw).hexdigest()
        dados=dict(idioma=idioma,escrita=escrita,fonte=fonte,licenca=licenca,sha256=sha,
          data=datetime.now(timezone.utc).isoformat(),perfil=perfil(texto_linhas(raw.decode('utf-8-sig'))))
        chave=hashlib.sha256(json.dumps([sha,idioma,escrita,fonte,licenca]).encode()).hexdigest()
        save(self.pasta/(chave+'.json'),dados)
        return dados
    def listar(self):
        return [json.loads(p.read_text(encoding='utf8')) for p in sorted(self.pasta.glob('*.json'))]
    def comparar(self,linhas):
        q=perfil(linhas); out=[]
        for p in self.listar():
            v=p['perfil']
            d=sum(abs(a-b) for a,b in zip(q['faixas'],v['faixas']))/2
            out.append(dict(idioma=p['idioma'],escrita=p['escrita'],fonte=p['fonte'],
              distancia=d,unidades=v['unidades'],diferenca_repeticao=abs(q['repeticao']-v['repeticao'])))
        return sorted(out,key=lambda x:x['distancia'])

def linhas_pagina(lab,b,p):
    lookup={m:k for k,g in lab.livro(b)['grupos'].items() for m in g['membros']}
    linhas=defaultdict(list)
    for s in lab.dados(b,p)['simbolos']:
        k=lookup.get(p+'/'+s['id'])
        if k:linhas[(s['bloco'],s['linha'])].append((s['bbox'][0],k))
    return [[k for _,k in sorted(l)] for l in linhas.values()]
