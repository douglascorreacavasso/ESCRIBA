import sys, random
from pathlib import Path
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.gramatica import analisar
class Mock:
    def __init__(self,docs): self.docs=docs
    def paginas(self,b):return list(self.docs)
    def livro(self,b):
        g=defaultdict(lambda:{'membros':[]})
        for p,ws in self.docs.items():
            for j,w in enumerate(ws):
                for i,x in enumerate(w):
                    if x!='?':g[x]['membros'].append(f'{p}/{j}-{i}')
        return {'grupos':g}
    def dados(self,b,p):return {'simbolos':[dict(id=f'{j}-{i}',bloco=0,linha=0,palavra=j) for j,w in enumerate(self.docs[p]) for i,x in enumerate(w)]}
r=random.Random(76)
for _ in range(10000):
    docs={str(p):[tuple(r.choice('ABC?') for _ in range(r.randint(1,5))) for _ in range(r.randint(1,6))] for p in range(3)}
    expected=defaultdict(Counter)
    for p,ws in docs.items():
        for w in ws:
            if '?' not in w:expected[w][p]+=1
    a=analisar(Mock(docs),'',limite=1000); b=analisar(Mock(docs),'','inversa',limite=1000)
    assert a['completas']==sum(sum(c.values()) for c in expected.values())
    assert {tuple(x['grupos']):x['ocorrencias'] for x in a['palavras_recorrentes']}=={w:dict(c) for w,c in expected.items() if len(c)>=2}
    assert {(x['tipo'],tuple(x['grupos']),x['bases_distintas'],x['paginas']) for x in a['afixos_candidatos']}=={('sufixo' if x['tipo']=='prefixo' else 'prefixo',tuple(reversed(x['grupos'])),x['bases_distintas'],x['paginas']) for x in b['afixos_candidatos']}
print('10000 cenários: palavras completas, suporte documental e simetria de afixos aprovados')
