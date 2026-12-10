"""Partes espaciais de um esqueleto, não ordem temporal nem fonemas."""
import hashlib,itertools
from pathlib import Path
import cv2,numpy as np
from .revisao_estrutural import esqueleto,mascaras
from .isolamento_central import apertar
from .recorrencias import MODOS,_validar
from .zoom_simbolos import ler_nativo,recorte
from .lexico_evidencial import chave,digest
from .laboratorio import save


def caminhos(s):
    # Não criar atalhos diagonais quando há conexão ortogonal intermediária.
    pts=set(map(tuple,np.argwhere(s>0))); adj={p:[] for p in pts}
    for y,x in sorted(pts):
        for dy,dx in ((0,1),(1,0),(1,1),(1,-1)):
            q=(y+dy,x+dx)
            if q not in pts:continue
            if dy and dx and ((y+dy,x) in pts or (y,x+dx) in pts):continue
            adj[y,x].append(q);adj[q].append((y,x))
    used=set();paths=[]
    def edge(a,b):return tuple(sorted((a,b)))
    def walk(a,b):
        p=[a,b];used.add(edge(a,b))
        while len(adj[b])==2:
            c=next(q for q in adj[b] if q!=a)
            e=edge(b,c)
            if e in used:break
            used.add(e);p.append(c);a,b=b,c
        return p
    for a in sorted(adj):
        if len(adj[a])==2:continue
        for b in sorted(adj[a]):
            if edge(a,b) not in used:paths.append(walk(a,b))
    for a in sorted(adj):
        for b in sorted(adj[a]):
            if edge(a,b) not in used:paths.append(walk(a,b))
    return paths, len(used),sum(not v for v in adj.values())


def assinatura(path):
    p=np.asarray(path,dtype=np.float64)[:,::-1];d=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))];length=float(d[-1]);closed=path[0]==path[-1]
    if length<8:return None
    t=np.linspace(0,length,24,endpoint=not closed);v=np.stack([np.interp(t,d,p[:,i]) for i in (0,1)],axis=1)
    # Sem invariância à rotação/reflexão: a orientação pode distinguir sinais.
    v=(v-v.mean(axis=0))/length
    chord=float(np.linalg.norm(p[-1]-p[0])/length)
    # Uma linha quase reta é pouco informativa; conservar no inventário.
    return dict(v=v,centro=p.mean(axis=0),extremos=[tuple(path[0]),tuple(path[-1])],length=length,closed=closed,curved=closed or chord<.90,chord=chord,box=[int(p[:,0].min()),int(p[:,1].min()),int(p[:,0].max()),int(p[:,1].max())])


def preparar(m):
    raw=(m>0).astype(np.uint8);ys,xs=np.nonzero(raw);offset=[int(xs.min()),int(ys.min())] if len(xs) else [0,0]
    z=apertar(raw);h,w=z.shape;scale=min(1,160/max(h,w))
    if scale<1:z=(cv2.resize(z.astype(np.float32),(max(1,round(w*scale)),max(1,round(h*scale))),interpolation=cv2.INTER_AREA)>=.35).astype(np.uint8)
    s=esqueleto(z);paths,edges,dots=caminhos(s);parts=[]
    for i,p in enumerate(paths):
        a=assinatura(p)
        if a is not None:parts.append(dict(a,id=i))
    informative=sorted((p for p in parts if p['curved']),key=lambda x:(-x['length'],x['id']))
    return dict(parts=informative[:24],total_paths=len(paths),edges=edges,dots=dots,eligible=len(parts),curved=len(informative),truncated=len(informative)>24,shape=list(s.shape),origem_xy=offset,dimensao_antes=[h,w],retas=len(parts)-len(informative),ciclos=sum(p['closed'] for p in parts),total_length=sum(p['length'] for p in parts))


def distancia(a,b):
    if a['closed']!=b['closed']:return None
    ratio=min(a['length'],b['length'])/max(a['length'],b['length'])
    if ratio<.45:return None
    x,y=a['v'],b['v'];vs=[y,y[::-1]]
    if a['closed']:vs=[np.roll(v,k,axis=0) for v in vs for k in range(len(v))]
    return float(min(np.sqrt(np.mean(np.sum((x-v)**2,axis=1))) for v in vs)+.04*(1-ratio))


def comparar(a,b):
    candidates=[]
    for x,y in itertools.product(a['parts'],b['parts']):
        d=distancia(x,y)
        if d is not None and d<=.055:candidates.append((d,x['id'],y['id'],x,y))
    # Atribuição gulosa e exclusiva; não é alinhamento linguístico.
    ax=set();by=set();matches=[];la=lb=0.
    for d,i,j,x,y in sorted(candidates,key=lambda x:x[:3]):
        if i in ax or j in by:continue
        ax.add(i);by.add(j);la+=x['length'];lb+=y['length'];matches.append(dict(a=i,b=j,distancia=round(d,6),caixa_a=x['box'],caixa_b=y['box']))
    ca=la/max(1,a['total_length']);cb=lb/max(1,b['total_length'])
    return dict(pares=matches,cobertura_a=round(ca,6),cobertura_b=round(cb,6),cobertura_minima=round(min(ca,cb),6),candidatos=len(candidates))


def investigar(itens, comparador=None, auditoria=None):
    if not 2<=len(itens)<=32:raise ValueError('Selecione 2 a 32 regiões para decomposição.')
    if comparador is None:comparador=comparar
    ns={};ps={};errors=[];pg={}
    for r,p in itens:
        _validar(r);k=chave(r['sha256'],r['caixa']);p=Path(p)
        if r['sha256'] in pg and pg[r['sha256']]!=r['pagina']:raise ValueError('Foto com páginas contraditórias')
        pg[r['sha256']]=r['pagina']
        if k in ns:
            if ns[k]['tipo']!=r['tipo']:raise ValueError('Região com tipos contraditórios')
            continue
        ns[k]=dict(r,id=k,significado=None,pronuncia=None)
        try:
            if p.stat().st_size>40_000_000 or hashlib.sha256(p.read_bytes()).hexdigest()!=r['sha256']:raise ValueError('Origem alterada')
            c,_=recorte(ler_nativo(p),r['caixa'],0)
            if min(c.shape[:2])<40 or c.shape[0]*c.shape[1]>500000:raise ValueError('Região fora dos limites')
            ps[k]={m:preparar(z) for m,z in mascaras(c).items() if m in MODOS}
            ns[k]['tracos']={m:{f:v for f,v in a.items() if f!='parts'} for m,a in ps[k].items()}
        except (ValueError,OSError,cv2.error) as e:errors.append(dict(id=k,erro=str(e)))
    pairs=[]
    for x,y in itertools.combinations(sorted(ps),2):
        if ns[x]['pagina']==ns[y]['pagina'] or ns[x]['sha256']==ns[y]['sha256']:continue
        v={m:comparador(ps[x][m],ps[y][m]) for m in MODOS};scores=[a['cobertura_minima'] for a in v.values()]
        pairs.append(dict(origem=x,destino=y,controle_visual='controle_visual' in (ns[x]['tipo'],ns[y]['tipo']),tratamentos=v,cobertura_mediana=round(float(np.median(scores)),6),cobertura_pior=min(scores),tratamentos_com_pares=sum(bool(a['pares']) for a in v.values()),transferencia_semantica=False))
    pairs.sort(key=lambda r:(-r['cobertura_pior'],-r['cobertura_mediana'],r['origem'],r['destino']))
    resultado=dict(versao=1,regioes=list(ns.values()),pares=pairs,erros=errors,resumo=dict(regioes=len(ns),comparacoes=len(pairs),pares_com_correspondencia_em_tres_tratamentos=sum(r['tratamentos_com_pares']==3 for r in pairs),significados_confirmados=0,pronuncias_confirmadas=0),aviso='Segmentos espaciais de esqueleto, não sequência de escrita. Coordenadas no recorte apertado e redimensionado de cada tratamento. Limiar experimental; linhas retas e segmentos curtos não concorrem, cobertura relativa aos segmentos de comprimento >=8. Três tratamentos de uma foto não são evidências independentes. Nenhuma tradução.')

    if auditoria is not None:auditoria(resultado,ns,ps)
    return resultado


def guardar(pasta,r):
    f=Path(pasta)/('tracos_locais_'+digest(r)[:24]+'.json');save(f,r);return f
