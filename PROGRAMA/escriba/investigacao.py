"""M2/M3: estrutura revisável, pistas e evidência estatística local."""
import math, random, uuid, time
from collections import Counter, defaultdict
from .laboratorio import save
import json
import numpy as np

class Investigacao:
    def __init__(self, lab, livro, pagina):
        self.lab,self.livro,self.pagina=lab,livro,pagina
        self.dados=lab.dados(livro,pagina)
        self.path=lab.base/livro/pagina/'investigacao.json'
    def estado(self):
        if self.path.exists(): return json.loads(self.path.read_text(encoding='utf8'))
        tipos={'quadradinho':'elemento','quadro':'receita','triangulo':'diagrama'}
        regs=[dict(b,tipo=tipos.get(b['tipo'],b['tipo']),origem='detecção candidata') for b in self.dados['blocos']]
        for i,b in enumerate(self.dados.get('desenhos',[])): regs.append(dict(id=f'desenho_{i}',tipo='diagrama',bbox=b,origem='detecção candidata'))
        return {'regioes':regs,'pistas':[],'relacoes':{},'historico':[]}
    def gravar(self,e): save(self.path,e)
    def pista(self,texto,peso,regiao='pagina'):
        if not texto.strip() or not 0<=peso<=1: raise ValueError('Pista inválida')
        e=self.estado()
        if regiao!='pagina' and regiao not in {r['id'] for r in e['regioes']}: raise ValueError('Região inexistente')
        e['pistas'].append(dict(id=uuid.uuid4().hex,texto=texto,peso=peso,regiao=regiao,confirmado=False,hora=time.time()))
        self.gravar(e)
    def regiao(self,tipo,bbox):
        if tipo not in ('elemento','receita','titulo','formula','texto','diagrama','anotacao'): raise ValueError('Tipo inválido')
        x,y,w,h=map(int,bbox); W,H=self.dados['tamanho']
        if min(x,y)<0 or min(w,h)<=0 or x+w>W or y+h>H: raise ValueError('Caixa fora da página')
        e=self.estado(); ident='manual_'+uuid.uuid4().hex[:10]
        e['regioes'].append(dict(id=ident,tipo=tipo,bbox=[x,y,w,h],origem='manual'));self.gravar(e);return ident
    def excluir(self,ident):
        e=self.estado(); e['regioes']=[r for r in e['regioes'] if r['id']!=ident]
        e['pistas']=[p for p in e['pistas'] if p['regiao']!=ident]
        e['relacoes']={k:v for k,v in e['relacoes'].items() if ident not in k.split('|')}
        self.gravar(e)
    def relacionar(self,a,b,estado):
        e=self.estado(); tipos={r['id']:r['tipo'] for r in e['regioes']}
        if tipos.get(a)!='elemento' or tipos.get(b)!='receita' or estado not in ('desconhecido','possível','confirmado','refutado'): raise ValueError('Relação inválida')
        k=a+'|'+b;e['historico'].append(dict(relacao=k,anterior=e['relacoes'].get(k,'desconhecido'),novo=estado,hora=time.time()));e['relacoes'][k]=estado;self.gravar(e)
    def simbolos(self,r):
        x,y,w,h=r['bbox']
        return [s for s in self.dados['simbolos'] if x<=s['bbox'][0]+s['bbox'][2]/2<x+w and y<=s['bbox'][1]+s['bbox'][3]/2<y+h]
    def matriz(self):
        e=self.estado();els=[r for r in e['regioes'] if r['tipo']=='elemento'];recs=[r for r in e['regioes'] if r['tipo']=='receita']
        out=[]
        for a in els:
            A=np.array([s['descritor'] for s in self.simbolos(a)])
            for b in recs:
                B=np.array([s['descritor'] for s in self.simbolos(b)])
                score=None
                if A.size and B.size:
                    # menor distância de cada glifo de referência ao conteúdo da receita
                    mins=[]
                    for d in A:
                        mins.append(float(np.min(np.mean((B-d)**2,axis=1))))
                    score=round(float(np.mean(mins)),5)
                out.append(dict(elemento=a['id'],receita=b['id'],distancia=score,estado=e['relacoes'].get(a['id']+'|'+b['id'],'desconhecido')))
        return out
    def candidatos(self):
        """Classificação comparativa das distâncias, sem promover relações a fatos."""
        rows=self.matriz()
        for r in rows:
            compar=[x['distancia'] for x in rows if x['receita']==r['receita'] and x['distancia'] is not None]
            d=r['distancia']
            r['posicao_relativa']=None if d is None else 1+sum(x<d for x in compar)
            r['comparacoes']=len(compar)
        return sorted(rows,key=lambda r:(r['receita'],r['distancia'] is None,r['distancia'] or 0))
    def estatistica(self,n=99):
        lookup={m:k for k,g in self.lab.livro(self.livro)['grupos'].items() for m in g['membros']}
        linhas=defaultdict(list)
        for s in self.dados['simbolos']:
            k=lookup.get(self.pagina+'/'+s['id'])
            if k: linhas[(s['bloco'],s['linha'])].append(k)
        seq=list(linhas.values())
        return teste_sequencias(seq,n)

def entropia(c):
    t=sum(c.values())
    return -sum(v/t*math.log2(v/t) for v in c.values()) if t else 0.
def condicional(seq):
    pares=Counter((a,b) for l in seq for a,b in zip(l,l[1:]))
    origens=Counter()
    for (a,b),v in pares.items(): origens[a]+=v
    return max(0.,entropia(pares)-entropia(origens))
def teste_sequencias(seq,n=99):
    if not 1<=n<=999: raise ValueError('Controle fora do intervalo')
    flat=[x for l in seq for x in l]; pairs=sum(max(0,len(l)-1) for l in seq)
    if pairs<30: return {'estado':'dados insuficientes','pares':pairs}
    h=condicional(seq); rng=random.Random(42); null=[]
    for _ in range(n):
        a=flat[:];rng.shuffle(a);pos=0;ls=[]
        for l in seq:ls.append(a[pos:pos+len(l)]);pos+=len(l)
        null.append(condicional(ls))
    p=(1+sum(x<=h+1e-9 for x in null))/(n+1)
    return dict(estado='dependência sequencial detectada' if p<=.05 else 'dependência não demonstrada',pares=pairs,glifos=len(flat),tipos=len(set(flat)),entropia=round(entropia(Counter(flat)),4),condicional=round(h,4),controle=round(sum(null)/n,4),p=p,permutacoes=n,nota='Não identifica idioma nem demonstra tradução.')
