"""Hipóteses de isolamento central; nunca altera o original ou a máscara base."""
from pathlib import Path
import hashlib,itertools
import cv2,numpy as np
from .revisao_estrutural import mascaras,descritor,comparar,esqueleto
from .zoom_simbolos import ler_nativo,recorte
from .recorrencias import MODOS,LIMITE,_validar
from .lexico_evidencial import chave,digest
from .laboratorio import save


def separar(mask):
    m=(mask>0).astype(np.uint8);h,w=m.shape
    if min(h,w)<40 or h*w>500000:raise ValueError('Região fora dos limites')
    # Componentes inteiramente periféricos, compridos e em contato com a margem.
    # Não cortar componentes conectados ao centro; não suprimir marcas pequenas.
    n,l,st,_=cv2.connectedComponentsWithStats(m,8)
    core=l[int(.18*h):int(.82*h),int(.18*w):int(.82*w)]
    inner=set(np.unique(core));ids=[]
    for i,(x,y,ww,hh,a) in enumerate(st[1:],1):
        edge=x<=.04*w or y<=.04*h or x+ww>=.96*w or y+hh>=.96*h
        if i not in inner and edge and (ww>=.25*w or hh>=.25*h) and a>=8:ids.append(i)
    removed=np.isin(l,ids).astype(np.uint8);out=m-removed
    # Se pouco restar, abstém-se: o emblema pode ser a própria moldura.
    if out.sum()<max(10,.45*m.sum()):out=m.copy();removed[:]=0;ids=[]
    return out,removed,dict(componentes_perifericos=len(ids),pixels_removidos=int(removed.sum()),pixels_originais=int(m.sum()),fracao_removida=round(float(removed.sum()/max(1,m.sum())),6))


def apertar(m):
    ys,xs=np.nonzero(m)
    if not len(xs):return m
    return m[ys.min():ys.max()+1,xs.min():xs.max()+1]


def perfil(m):
    # Esqueleto no espaço nativo limitado a 192 px, antes da normalização final.
    z=apertar(m);h,w=z.shape;scale=min(1,192/max(h,w))
    if scale<1:z=(cv2.resize(z.astype(np.float32),(max(1,round(w*scale)),max(1,round(h*scale))),interpolation=cv2.INTER_AREA)>=.30).astype(np.uint8)
    s=esqueleto(z)
    # Dilatação de largura comum para reduzir influência da espessura na métrica.
    return descritor(cv2.dilate(s,np.ones((3,3),np.uint8)))


def preparar(crop):
    a={};info={};masks={}
    for k,m in mascaras(crop).items():
        if k not in MODOS:continue
        z,r,inf=separar(m);a[k]={'base':descritor(m),'central':descritor(z),'traco':perfil(z),'traco_base':perfil(m)};info[k]=inf;masks[k]=(m,z,r)
    return a,info,masks


def contraste(a,b):
    result={}
    for modo in ('base','central','traco_base','traco'):
        v={k:comparar(a[k][modo],b[k][modo])['custo'] for k in MODOS if a[k][modo] is not None and b[k][modo] is not None}
        result[modo]={'tratamentos':v,'distancia':round(float(np.median(list(v.values()))),6) if len(v)==3 else None,'amplitude':round(max(v.values())-min(v.values()),6) if len(v)==3 else None}
    # Distâncias de representações diferentes não são probabilidades comparáveis.
    return result


def investigar(itens):
    if not 2<=len(itens)<=LIMITE:raise ValueError('Selecione 2 a 64 regiões')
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
            ps[k],ns[k]['isolamento'],_=preparar(c)
        except (ValueError,OSError,cv2.error) as e:errors.append(dict(id=k,erro=str(e)))
    pares=[]
    for x,y in itertools.combinations(sorted(ps),2):
        if ns[x]['pagina']==ns[y]['pagina'] or ns[x]['sha256']==ns[y]['sha256']:continue
        pares.append(dict(origem=x,destino=y,controle_visual='controle_visual' in (ns[x]['tipo'],ns[y]['tipo']),representacoes=contraste(ps[x],ps[y]),transferencia_semantica=False))
    for modo in ('base','central','traco_base','traco'):
        ranked=sorted([p for p in pares if p['representacoes'][modo]['distancia'] is not None],key=lambda p:p['representacoes'][modo]['distancia'])
        for i,p in enumerate(ranked,1):p['representacoes'][modo]['posicao']=i
    return dict(versao=1,regioes=list(ns.values()),pares=pares,erros=errors,resumo=dict(regioes=len(ns),comparacoes=len(pares),regioes_com_remocao=sum(any(x['pixels_removidos'] for x in r.get('isolamento',{}).values()) for r in ns.values()),significados_confirmados=0,pronuncias_confirmadas=0),aviso='Hipótese periférica conservadora; molduras conectadas ao centro permanecem. Traços longos periféricos podem ser escrita. Sem limiar linguístico. Quatro representações da mesma foto, não evidências independentes.')


def guardar(pasta,r):
    f=Path(pasta)/('isolamento_central_'+digest(r)[:24]+'.json');save(f,r);return f
