"""Perfis gráficos para investigar hipóteses fonéticas. Não recupera som do traço.
As orientações são axiais (sem direção temporal); conexões não são ordem de escrita.
"""
import hashlib, math, uuid, itertools
from pathlib import Path
import cv2
import numpy as np
from .revisao_estrutural import mascaras, esqueleto
from .zoom_simbolos import ler_nativo, recorte
from .laboratorio import save


def geometria(mask):
    m=(np.asarray(mask)>0).astype(np.uint8)
    if m.ndim!=2 or not m.size or max(m.shape)>256:raise ValueError('Máscara de geometria inválida (até 256 px por dimensão)')
    s=esqueleto(m); pts=set(map(tuple,np.argwhere(s)))
    hist=[0]*4; graus={}; curvas=0; retos=0
    for y,x in sorted(pts):
        viz=[]
        for dy,dx in ((-1,0),(0,-1),(0,1),(1,0),(-1,-1),(-1,1),(1,-1),(1,1)):
            if (y+dy,x+dx) not in pts:continue
            # Não cria atalho diagonal em cantos com conexão ortogonal.
            if dy and dx and ((y+dy,x) in pts or (y,x+dx) in pts):continue
            viz.append((dy,dx))
            if (y+dy,x+dx)>(y,x):
                k=round((math.atan2(dy,dx)%math.pi)/(math.pi/4))%4;hist[k]+=1
        graus[y,x]=len(viz)
        if len(viz)==2:
            a,b=viz
            cos=(a[0]*b[0]+a[1]*b[1])/(math.hypot(*a)*math.hypot(*b))
            if cos>-.999:curvas+=1
            else:retos+=1
    j=np.zeros_like(s)
    for p,g in graus.items():
        if g>=3:j[p]=1
    _,_,st,_=cv2.connectedComponentsWithStats(m,connectivity=8)
    cc,hi=cv2.findContours(m,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    lacunas=0 if hi is None else sum(1 for i,c in enumerate(cc) if hi[0,i,3]>=0 and cv2.contourArea(c)>=2)
    return dict(pixels_esqueleto=len(pts),componentes=int(np.count_nonzero(st[1:,4]>=3)),lacunas=lacunas,
                extremidades=sum(g==1 for g in graus.values()),juncoes=int(cv2.connectedComponents(j,connectivity=8)[0]-1),
                orientacao_axial=[round(v/max(1,sum(hist)),6) for v in hist],
                mudancas_locais=curvas,retos_locais=retos,fracao_mudancas=round(curvas/max(1,curvas+retos),6),
                ordem_tracado=None,pronuncia=None)


def _reduzir(m):
    h,w=m.shape; k=min(1,128/max(h,w))
    return (cv2.resize(m.astype(np.float32),(max(1,round(w*k)),max(1,round(h*k))),interpolation=cv2.INTER_AREA)>=.35).astype(np.uint8)


def _marcas(m):
    h,w=m.shape; _,_,st,_=cv2.connectedComponentsWithStats(m,connectivity=8)
    comp=[tuple(map(int,row)) for row in st[1:] if row[4]>=3]
    if not comp:return [],None
    x,y,bw,bh,area=max(comp,key=lambda c:c[4]); marks=[]
    for X,Y,W,H,A in comp:
        if (X,Y,W,H,A)==(x,y,bw,bh,area) or A>area*.25:continue
        if X+W<=x or X>=x+bw:continue
        if Y+H<=y and y-Y-H<=bh*.7:lado='superior'
        elif Y>=y+bh and Y-y-bh<=bh*.7:lado='inferior'
        else:continue
        marks.append(dict(caixa_local=[X,Y,X+W,Y+H],lado=lado,area=A,leitura=None))
    return marks,[x,y,x+bw,y+bh]


def analisar(crop,referencias=None):
    if crop.ndim!=3 or crop.shape[2]!=3 or min(crop.shape[:2])<3 or crop.shape[0]*crop.shape[1]>500000:raise ValueError('Selecione uma inscrição entre 3 px e 0,5 MP.')
    ms=mascaras(crop)
    # A máscara de linhas reduzidas deriva do contraste relativo, logo não recebe um segundo voto.
    cons=(sum(ms[k].astype(np.uint8) for k in ('contraste_relativo','iluminacao','adaptativo'))>=2).astype(np.uint8)
    perfis={k:geometria(_reduzir(m)) for k,m in ms.items()}
    g=geometria(_reduzir(cons)); validos=[p for p in perfis.values() if p['pixels_esqueleto']>=4]
    alertas=[]
    if len(validos)<3 or g['pixels_esqueleto']<4:alertas.append('tinta_insuficiente')
    if min(crop.shape[:2])<40:alertas.append('poucos_pixels_nativos')
    if validos and any(max(p[k] for p in validos)-min(p[k] for p in validos)>t for k,t in [('componentes',2),('lacunas',1),('extremidades',4),('juncoes',4)]):alertas.append('topologia_divergente')
    marcas,base=_marcas(cons)
    from .recaptura import separar
    alt=separar(crop)
    diagnostico_linhas={'pixels_candidatos':int(alt['linhas_candidatas'].sum()),'pixels_protegidos':alt['protegidos'],'perfil_alternativo':geometria(_reduzir(alt['alternativa'])),'estado':'experimental_nao_substitui_consenso'}
    ref=[]; estado_ref='nao_cadastradas'
    if referencias is not None:
        from .referencia_fonetica import buscar_referencias
        p=Path(referencias)
        if list(p.glob('*.json')):
            estado_ref='sem_correspondencia' if g['pixels_esqueleto']>=4 else 'tinta_insuficiente'
            if g['pixels_esqueleto']>=4:
                # Inscrição inteira; não atribui valores de uma parte ao todo.
                try:ref=buscar_referencias(p,cons)
                except (ValueError,KeyError,OSError):estado_ref='referencia_invalida_ou_incompativel'
                if ref:estado_ref='candidatos_visuais'
    return dict(perfis=perfis,diagnostico_linhas=diagnostico_linhas,consenso=g,tratamentos_validos=len(validos),alertas=alertas,marcas_posicionais=marcas,base_grafica_candidata=base,
                referencias=ref,estado_referencias=estado_ref,pronuncia=None,significado=None,estado='perfil_grafico_experimental',
                aviso='Mudanças locais do esqueleto não são ondas sonoras. Pontos e marcas podem ser ruído. Sem ordem temporal, fonema ou significado inferido.')


def comparar(a,b):
    if 'tinta_insuficiente' in a['alertas'] or 'tinta_insuficiente' in b['alertas']:return {'estado':'insuficiente','distancia':None}
    x,y=a['consenso'],b['consenso'];d=sum(abs(i-j) for i,j in zip(x['orientacao_axial'],y['orientacao_axial']))/2
    t=sum(abs(x[k]-y[k])/max(1,x[k],y[k]) for k in ('componentes','lacunas','extremidades','juncoes'))/4
    c=abs(x['fracao_mudancas']-y['fracao_mudancas'])
    return dict(estado='contraste_grafico',alertas=list(dict.fromkeys(a['alertas']+b['alertas'])),distancia=round(.45*d+.4*t+.15*c,6),orientacao=round(d,6),topologia=round(t,6),mudancas=round(c,6),pronuncia=None,significado=None)


def investigar(path,itens,referencias=None):
    if not 1<=len(itens)<=50:raise ValueError('Selecione entre 1 e 50 inscrições.')
    p=Path(path);im=ler_nativo(p);sha=hashlib.sha256(p.read_bytes()).hexdigest();out=[]
    for it in itens:
        c,b=recorte(im,it['legenda'],margem=0);r=analisar(c,referencias)
        out.append(dict(id=it['id'],caixa=it['legenda'],caixa_pixel=b,**r))
    return dict(versao=1,origem_sha256=sha,inscricoes=out,contrastes_internos=[dict(a=a['id'],b=b['id'],**comparar(a,b)) for a,b in itertools.combinations(out,2)],estado='experimental',pronuncias_confirmadas=0,significados_confirmados=0)


def guardar(pasta,r):
    f=Path(pasta)/('perfil_fonetico_'+uuid.uuid4().hex+'.json');save(f,r);return f


def cruzar_rastreio(analise,rastreio,destinos,limite=12):
    """Reavalia janelas existentes, não é nova busca nem validação de leitura."""
    if not 1<=limite<=12:raise ValueError('Limite de 1 a 12 por inscrição.')
    if analise['origem_sha256']!=rastreio['origem_sha256']:raise ValueError('Rastreio de outra fotografia.')
    byid={i['id']:i for i in analise['inscricoes']};hits=[];erros=[]
    for i in rastreio['inscricoes'][:50]:
        if i['id'] not in byid:continue
        a=byid[i['id']]
        if a['caixa']!=i['caixa_origem']:raise ValueError('Caixa de origem mudou; refaça o rastreio.')
        for hit in i['ocorrencias'][:limite]:
            try:
                q=Path(destinos[hit['pagina']])
                if hashlib.sha256(q.read_bytes()).hexdigest()!=hit['sha256']:raise ValueError('Fotografia alterada')
                c,b=recorte(ler_nativo(q),hit['caixa'],margem=0);d=analisar(c)
                hits.append(dict(id=i['id'],pagina=hit['pagina'],sha256=hit['sha256'],caixa=hit['caixa'],caixa_pixel=b,alertas=d['alertas'],comparacao=comparar(a,d)))
            except (KeyError,ValueError,OSError,cv2.error) as e:erros.append(dict(id=i['id'],pagina=hit.get('pagina'),erro=str(e)))
    return dict(contraste_janelas=hits,erros=erros)
