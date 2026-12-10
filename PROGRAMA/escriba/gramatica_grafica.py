"""Motivos espaciais compostos, sem inferir ordem de escrita ou valor fonético."""
import itertools, math
from pathlib import Path
import numpy as np
from . import tracos_locais as tracos
from .lexico_evidencial import digest
from .laboratorio import save


def relacao(a,b):
    delta=(np.asarray(b['centro'])-np.asarray(a['centro']))/(a['length']+b['length'])
    conexao=None if a['closed'] or b['closed'] else len(set(a['extremos']) & set(b['extremos']))
    return delta,math.log(a['length']/b['length']),conexao


def coerencia(a,b,c,d):
    u,r,k=relacao(a,b);v,s,l=relacao(c,d)
    if max(np.linalg.norm(u),np.linalg.norm(v))>1.25 or k!=l:return None
    erro=float(np.linalg.norm(u-v));prop=abs(r-s)
    if erro>.16 or prop>.50:return None
    return erro+.15*prop,k


def comparar(a,b):
    xs={p['id']:p for p in a['parts']};ys={p['id']:p for p in b['parts']};allc=[]
    for i,j in itertools.product(xs,ys):
        d=tracos.distancia(xs[i],ys[j])
        if d is not None and d<=.055:allc.append((d,i,j))
    cs=[];ca={};cb={}
    for d,i,j in sorted(allc):
        if ca.get(i,0)>=3 or cb.get(j,0)>=3:continue
        ca[i]=ca.get(i,0)+1;cb[j]=cb.get(j,0)+1;cs.append((d,i,j))
    adj={i:{} for i in range(len(cs))}
    for i,j in itertools.combinations(adj,2):
        _,x,y=cs[i];_,z,w=cs[j]
        if x==z or y==w:continue
        rel=coerencia(xs[x],xs[z],ys[y],ys[w])
        if rel is not None:adj[i][j]=rel;adj[j][i]=rel
    def cobertura(g):
        return (sum(xs[cs[i][1]]['length'] for i in g)/max(1,a['total_length']),sum(ys[cs[i][2]]['length'] for i in g)/max(1,b['total_length']))
    def key(g):return (len(g),sum(bool(adj[i][j][1]) for i,j in itertools.combinations(g,2)),min(cobertura(g)),-sum(cs[i][0] for i in g))
    best=[];bk=(0,0,0,0)
    for i in adj:
        for j in adj[i]:
            if j<=i:continue
            g=[i,j];opts=set(adj[i])&set(adj[j])
            while opts and len(g)<6:
                k=max(sorted(opts),key=lambda n:key(g+[n]));g.append(k);opts &= set(adj[k])
            if key(g)>bk:best=g;bk=key(g)
    x,y=cobertura(best)
    pairs=[dict(a=cs[i][1],b=cs[i][2],distancia=round(cs[i][0],6),caixa_a=xs[cs[i][1]]['box'],caixa_b=ys[cs[i][2]]['box']) for i in best]
    rels=[dict(a=[cs[i][1],cs[j][1]],b=[cs[i][2],cs[j][2]],erro=round(adj[i][j][0],6),extremos_comuns=adj[i][j][1]) for i,j in itertools.combinations(best,2)]
    return dict(pares=pairs,relacoes=rels,cobertura_a=round(x,6),cobertura_b=round(y,6),cobertura_minima=round(min(x,y),6),candidatos=len(allc),candidatos_retidos=len(cs),relacoes_compativeis=sum(len(v) for v in adj.values())//2,limite_grupo=6,conexoes=sum(bool(r['extremos_comuns']) for r in rels))


def investigar(itens):
    r=tracos.investigar(itens,comparador=comparar)
    r['motor']='gramatica_grafica';r['aviso']='Motivos experimentais: curvas, deslocamento relativo, proporção e extremidades comuns. Busca gulosa limitada a seis curvas e três candidatos por parte. Tratamentos da mesma foto não são independentes. Controles visuais não são negativos linguísticos. Sem tradução, ordem de desenho ou fonética confirmada.'
    for p in r['pares']:
        vals=list(p['tratamentos'].values());p['curvas_minimas']=min(len(v['pares']) for v in vals);p['conexoes_minimas']=min(v['conexoes'] for v in vals)
    def k(p):return (p['curvas_minimas'],p['conexoes_minimas'],p['cobertura_pior'],p['cobertura_mediana'])
    r['pares'].sort(key=lambda p:tuple(-v for v in k(p))+(p['origem'],p['destino']))
    for p in r['pares']:
        outros=[q for q in r['pares'] if q['controle_visual'] and q is not p and {p['origem'],p['destino']} & {q['origem'],q['destino']}]
        p['controles_concorrentes']=sum(k(q)>=k(p) for q in outros);p['controles_disponiveis']=len(outros)
        p['prioridade_revisao']=not p['controle_visual'] and p['curvas_minimas']>=3 and bool(outros) and not p['controles_concorrentes']
    r['resumo'].update(controles_com_motivos=sum(p['controle_visual'] and p['curvas_minimas']>=2 for p in r['pares']),demais_com_motivos=sum(not p['controle_visual'] and p['curvas_minimas']>=2 for p in r['pares']),prioridades_revisao=sum(p['prioridade_revisao'] for p in r['pares']))
    return r


def guardar(pasta,r):
    f=Path(pasta)/('gramatica_grafica_'+digest(r)[:24]+'.json');save(f,r);return f
