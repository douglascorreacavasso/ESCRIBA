"""Componentes espaciais estáveis; hipóteses de composição, nunca transcrição."""
from pathlib import Path
import hashlib,itertools
import cv2
import numpy as np
from .recorrencias import MODOS,_validar
from .revisao_estrutural import mascaras
from .comparacao_atlas import perfil,comparar
from .zoom_simbolos import ler_nativo,recorte
from .lexico_evidencial import chave,digest
from .laboratorio import save


def componentes(m):
    m=(np.asarray(m)>0).astype('uint8')
    if m.ndim!=2 or not m.size or m.size>500000:raise ValueError('Máscara inválida')
    n,l,s,_=cv2.connectedComponentsWithStats(m,connectivity=8)
    ids=sorted((i for i in range(1,n) if s[i,4]>=3),key=lambda i:(-s[i,4],i))
    out=[]
    for i in ids[:128]:
        x,y,w,h,a=map(int,s[i]);out.append(dict(id=i,caixa=[x,y,x+w,y+h],area=a))
    return l,out,len(ids)>128


def _match(a,b):
    la,aa,_=a;lb,bb,_=b;out={};rev={}
    for x in aa:
        i=x['id'];x0,y0,x1,y1=x['caixa'];u=la[y0:y1,x0:x1]==i
        ids,counts=np.unique(lb[y0:y1,x0:x1][u],return_counts=True)
        hits=dict(zip(map(int,ids),map(int,counts)))
        for y in bb:
            j=y['id'];n=hits.get(j,0)
            if not n:continue
            v=n/(x['area']+y['area']-n)
            if v<.5:continue
            if i not in out or v>out[i][1]:out[i]=(j,v)
            if j not in rev or v>rev[j][1]:rev[j]=(i,v)
    return {i:(j,v) for i,(j,v) in out.items() if rev[j][0]==i}


def _rel(base,mark):
    x,y,X,Y=base['caixa'];a,b,A,B=mark['caixa'];w=X-x;h=Y-y
    if mark['area']>base['area']*.25 or A-a>w*.8 or B-b>h*.6:return None
    dx=((a+A-x-X)/2)/w
    if abs(dx)>.65 or A<=x or a>=X:return None
    if B<=y:lado='superior';gap=(y-B)/h
    elif b>=Y:lado='inferior';gap=(b-Y)/h
    else:return None
    if gap>.8:return None
    return dict(lado=lado,dx=round(dx,4),intervalo=round(gap,4),proporcao=round(mark['area']/base['area'],4))


def analisar_mascaras(ms,referencias=None):
    if any(k not in ms for k in MODOS) or len({ms[k].shape for k in MODOS})!=1:raise ValueError('Três máscaras alinhadas necessárias')
    cs={k:componentes(ms[k]) for k in MODOS};l,aa,_=cs[MODOS[0]]
    matches={k:_match(cs[MODOS[0]],cs[k]) for k in MODOS[1:]};stable=[]
    for a in aa:
        i=a['id'];apoio={k:matches[k][i] for k in MODOS[1:] if i in matches[k]}
        if len(apoio)!=2:continue
        caixas={MODOS[0]:a['caixa']};m=(l==i)
        for k,(j,_) in apoio.items():
            caixas[k]=next(c['caixa'] for c in cs[k][1] if c['id']==j)
            m=m & (cs[k][0]==j)
        if m.sum()<3:continue
        stable.append(dict(a,caixas=caixas,iou_min=round(min(v[1] for v in apoio.values()),4)))
    relations=[]
    for m in stable:
        cand=[]
        for b in stable:
            if b['id']==m['id']:continue
            r=_rel(b,m)
            if r is None:continue
            # Requer geometria compatível em cada tratamento, não votos independentes.
            rs=[]
            for k in MODOS[1:]:
                bb=next(c for c in cs[k][1] if c['id']==matches[k][b['id']][0]);mm=next(c for c in cs[k][1] if c['id']==matches[k][m['id']][0]);rs.append(_rel(bb,mm))
            if any(v is None or v['lado']!=r['lado'] for v in rs):continue
            cand.append(dict(base=b['id'],marca=m['id'],**r))
        cand.sort(key=lambda r:abs(r['dx'])+r['intervalo'])
        if cand:
            relations.append(dict(cand[0],alternativas=cand[1:],ambiguo=len(cand)>1,leitura=None))
    refdir=Path(referencias) if referencias else None
    refs=[];erros=[];total=0
    if refdir:
        from .referencia_fonetica import leitura
        import json
        files=sorted(refdir.glob('*.json'));total=len(files)
        if total>500:raise ValueError('Até 500 referências locais por análise')
        for f in files:
            try:
                if f.stat().st_size>20000 or f.with_suffix('.png').stat().st_size>10_000_000:raise ValueError('Referência excessiva')
                r=json.loads(f.read_text(encoding='utf8'));img=cv2.imread(str(f.with_suffix('.png')),0)
                if r['id']!=f.stem or r['valor']!=leitura(r['nome'],r['modo']) or not r['fonte_imagem'].strip() or img is None or img.size>4_000_000:raise ValueError('Metadados ou imagem inválidos')
                refs.append((r,perfil(img)))
            except (ValueError,KeyError,OSError,TypeError) as e:erros.append(dict(arquivo=f.name,erro=str(e)))
    bases={r['base'] for r in relations};bases.update(c['id'] for c in stable if c['area']>=max(12,max((z['area'] for z in stable),default=0)*.15))
    for c in stable:
        c['referencias']=[]
        if c['id'] not in bases or not refs:continue
        # Evita reduzir uma interseção fragmentada a glifo inteiro: exige concordância nos três.
        ps=[]
        try:
            for k in MODOS:
                j=c['id'] if k==MODOS[0] else matches[k][c['id']][0];ps.append(perfil(cs[k][0]==j))
        except ValueError:continue
        for r,p in refs:
            ds=[comparar(v,p) for v in ps]
            if all(d is not None and d<=1.25 for d in ds):c['referencias'].append(dict(nome=r['nome'],modo=r['modo'],valor_referencia=r['valor'],fonte=r['fonte_imagem'],distancias=ds,estado='hipotese_visual',pronuncia=None))
        c['referencias']=sorted(c['referencias'],key=lambda x:max(x['distancias']))[:12]
    return dict(componentes_por_tratamento={k:len(cs[k][1]) for k in MODOS},limites={k:cs[k][2] for k in MODOS},componentes_estaveis=stable,relacoes=relations,referencias_validas=len(refs),referencias_total=total,erros_referencias=erros,pronuncia=None,significado=None)


def investigar(itens,referencias=None):
    if not 1<=len(itens)<=64:raise ValueError('Selecione de 1 a 64 regiões')
    out=[];seen={};erros=[]
    for r,p in itens:
        _validar(r);k=chave(r['sha256'],r['caixa']);p=Path(p)
        if k in seen:
            if seen[k]!=(r['pagina'],r['tipo']):raise ValueError('Metadados contraditórios')
            continue
        seen[k]=(r['pagina'],r['tipo'])
        try:
            if p.stat().st_size>40_000_000 or hashlib.sha256(p.read_bytes()).hexdigest()!=r['sha256']:raise ValueError('Fotografia alterada')
            c,_=recorte(ler_nativo(p),r['caixa'],0)
            if c.shape[0]*c.shape[1]>500000:raise ValueError('Recorte acima de 0,5 MP')
            out.append(dict(r,id=k,**analisar_mascaras(mascaras(c),referencias)))
        except (ValueError,OSError) as e:erros.append(dict(id=k,erro=str(e)))
    return dict(versao=1,motor='composicao_fonetica',regioes=out,erros=erros,resumo=dict(regioes=len(out),componentes_estaveis=sum(len(r['componentes_estaveis']) for r in out),relacoes=sum(len(r['relacoes']) for r in out),ambiguas=sum(v['ambiguo'] for r in out for v in r['relacoes']),referencias_candidatas=sum(len(c['referencias']) for r in out for c in r['componentes_estaveis']),pronuncias_confirmadas=0,significados_confirmados=0),aviso='Estabilidade entre tratamentos da mesma foto não é evidência independente; componentes conectados podem conter várias letras. Marca posicional não prova função fonética. Referências locais não autenticadas automaticamente.')


def guardar(pasta,r):
    f=Path(pasta)/('composicao_fonetica_'+digest(r)[:24]+'.json');save(f,r);return f
