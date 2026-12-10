"""Contraste adaptativo de motivos: hipótese gráfica, nunca equivalência linguística."""
import itertools, math
from pathlib import Path
import numpy as np
from . import tracos_locais as tracos, gramatica_grafica as strict
from .lexico_evidencial import digest
from .laboratorio import save


def _gap(a,b):
    if a['closed'] or b['closed']:return None
    return min(math.dist(x,y) for x in a['extremos'] for y in b['extremos'])/max(1,min(a['length'],b['length']))


def _relation(a,b,c,d):
    u,r,k=strict.relacao(a,b);v,s,l=strict.relacao(c,d)
    shift=float(np.linalg.norm(u-v));prop=abs(r-s)
    if max(np.linalg.norm(u),np.linalg.norm(v))>1.5 or shift>.24 or prop>.65:return None
    penalty=0.;weak=False
    if k!=l:
        g,h=_gap(a,b),_gap(c,d)
        if g is None or h is None or max(g,h)>.12:return None
        penalty=.10;weak=True
    return shift+.15*prop+penalty,weak


def comparar(a,b):
    base=strict.comparar(a,b);xs={p['id']:p for p in a['parts']};ys={p['id']:p for p in b['parts']}
    candidates=[]
    for i,j in itertools.product(xs,ys):
        d=tracos.distancia(xs[i],ys[j])
        if d is not None and d<=.075:candidates.append((d,i,j))
    # Retain up to six alternatives per part; deterministic bounded beam.
    cs=[];ca={};cb={}
    for d,i,j in sorted(candidates):
        if ca.get(i,0)>=6 or cb.get(j,0)>=6:continue
        cs.append((d,i,j));ca[i]=ca.get(i,0)+1;cb[j]=cb.get(j,0)+1
    adj=[{} for _ in cs]
    for i,j in itertools.combinations(range(len(cs)),2):
        _,x,y=cs[i];_,z,w=cs[j]
        if x==z or y==w:continue
        r=_relation(xs[x],xs[z],ys[y],ys[w])
        if r is not None:adj[i][j]=r;adj[j][i]=r
    def details(g):
        x=sum(xs[cs[i][1]]['length'] for i in g)/max(1,a['total_length']);y=sum(ys[cs[i][2]]['length'] for i in g)/max(1,b['total_length'])
        er=[adj[i][j][0] for i,j in itertools.combinations(g,2)];weak=sum(adj[i][j][1] for i,j in itertools.combinations(g,2))
        shape=sum(cs[i][0] for i in g)/len(g);spatial=sum(er)/max(1,len(er))
        score=min(x,y)*max(0,1-shape/.10)*max(0,1-spatial/.40)
        return score,x,y,weak,shape,spatial
    beam=[(i,) for i in range(len(cs))];best=();bestscore=-1.;pruned=False
    for size in range(2,7):
        new=set()
        for g in beam:
            opts=set(adj[g[0]])
            for i in g[1:]:opts.intersection_update(adj[i])
            for j in opts:
                if j>g[-1]:new.add(g+(j,))
        if not new:break
        ranked=sorted(((details(g)[0],g) for g in new),key=lambda p:(-p[0],p[1]))
        if ranked[0][0]>bestscore:bestscore,best=ranked[0]
        pruned|=len(ranked)>64;beam=[g for _,g in ranked[:64]]
    score,x,y,weak,shape,spatial=details(best) if best else (0,0,0,0,0,0)
    return dict(pares=[dict(a=cs[i][1],b=cs[i][2],distancia=round(cs[i][0],6),caixa_a=xs[cs[i][1]]['box'],caixa_b=ys[cs[i][2]]['box']) for i in best],cobertura_a=round(x,6),cobertura_b=round(y,6),cobertura_minima=round(min(x,y),6),escore=round(score,6),conexoes_incerta=weak,erro_forma=round(shape,6),erro_espacial=round(spatial,6),candidatos=len(candidates),retidos=len(cs),busca_limitada=pruned or len(cs)<len(candidates),estrito=base,transferencia_semantica=False)


def investigar(itens,auditoria=None):
    r=tracos.investigar(itens,comparador=comparar,auditoria=auditoria);r['motor']='reconhecimento_adaptativo'
    for p in r['pares']:
        vs=list(p['tratamentos'].values());p['escore_mediano']=round(float(np.median([v['escore'] for v in vs])),6);p['escore_pior']=min(v['escore'] for v in vs);p['motivo_estrito_tres']=all(len(v['estrito']['pares'])>=2 for v in vs);p['motivo_adaptativo_tres']=all(len(v['pares'])>=2 for v in vs)
    r['pares'].sort(key=lambda p:(-p['escore_pior'],-p['escore_mediano'],p['origem'],p['destino']))
    for p in r['pares']:
        ctr=[q for q in r['pares'] if q is not p and q['controle_visual'] and {p['origem'],p['destino']}&{q['origem'],q['destino']}];p['controles_disponiveis']=len(ctr);p['controles_concorrentes']=sum(q['escore_pior']>=p['escore_pior'] for q in ctr);p['prioridade_revisao']=not p['controle_visual'] and p['motivo_adaptativo_tres'] and bool(ctr) and not p['controles_concorrentes']
    r['resumo'].update(estritos_tres=sum(p['motivo_estrito_tres'] for p in r['pares']),adaptativos_tres=sum(p['motivo_adaptativo_tres'] for p in r['pares']),controles_adaptativos_tres=sum(p['controle_visual'] and p['motivo_adaptativo_tres'] for p in r['pares']),prioridades_revisao=sum(p['prioridade_revisao'] for p in r['pares']),buscas_limitadas=sum(v['busca_limitada'] for p in r['pares'] for v in p['tratamentos'].values()))
    r['aviso']='Limiar relaxado experimental, não calibrado no livro. Busca limitada de motivos, conexões próximas podem representar lacuna ou diferença real. Sem rotação/reflexão ou reconstrução de tinta. Controles visuais não são negativos linguísticos; tratamentos correlacionados. Escore heurístico não é probabilidade. Nenhuma transferência semântica.'
    return r


def guardar(pasta,r):
    f=Path(pasta)/('reconhecimento_adaptativo_'+digest(r)[:24]+'.json');save(f,r);return f
