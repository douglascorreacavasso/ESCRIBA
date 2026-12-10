"""Reclassificação conservadora de janelas na resolução nativa; sem tradução automática."""
import hashlib, json, math, uuid, time
from pathlib import Path
import cv2
import numpy as np
from .zoom_simbolos import recorte, variantes, qualidade
from .laboratorio import save


def mascaras(crop):
    """Três hipóteses de tinta. Não apaga linhas do original; a quarta máscara
    reduz apenas linhas horizontais longas e finas, mantendo cruzamentos."""
    v=variantes(crop)
    g=crop.max(axis=2).astype(np.uint8)
    k=max(5,min(31,(min(g.shape)//3)|1))
    fundo=cv2.morphologyEx(g,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(k,k)))
    a=((fundo.astype(np.float32)-g)/np.maximum(fundo,40)>=.15).astype(np.uint8)
    b=(v['Iluminação compensada']<168).astype(np.uint8)
    local=v['Contraste local']; block=max(3,min(31,(min(g.shape)//2)|1))
    c=cv2.adaptiveThreshold(local,1,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,block,9)
    # Remove só pixels sustentados por uma linha longa, não junções verticais.
    linha=cv2.morphologyEx(a,cv2.MORPH_OPEN,np.ones((1,max(7,int(a.shape[1]*.75))),np.uint8))
    vert=cv2.morphologyEx(a,cv2.MORPH_OPEN,np.ones((3,1),np.uint8))
    d=a.copy();d[(linha>0)&(vert==0)]=0
    return {'contraste_relativo':a,'iluminacao':b,'adaptativo':c,'linhas_reduzidas':d}


def normalizar(m, lado=64):
    if m.ndim!=2 or not m.size:raise ValueError('Máscara inválida')
    h,w=m.shape; escala=(lado-8)/max(h,w)
    W,H=max(1,round(w*escala)),max(1,round(h*escala))
    a=cv2.resize((m>0).astype(np.float32),(W,H),interpolation=cv2.INTER_AREA if escala<1 else cv2.INTER_LINEAR)
    z=np.zeros((lado,lado),np.uint8); y,x=(lado-H)//2,(lado-W)//2;z[y:y+H,x:x+W]=(a>=.35)
    return z


def esqueleto(m):
    """Afinamento Zhang-Suen, preservando conectividade em condições usuais."""
    a=np.pad((m>0).astype(np.uint8),1)
    for _ in range(max(a.shape)):
        mudou=False
        for etapa in (0,1):
            p=a[1:-1,1:-1]; n=[a[:-2,1:-1],a[:-2,2:],a[1:-1,2:],a[2:,2:],a[2:,1:-1],a[2:,:-2],a[1:-1,:-2],a[:-2,:-2]]
            soma=sum(n); trans=sum(((n[i]==0)&(n[(i+1)%8]==1)).astype(np.uint8) for i in range(8))
            c=(p==1)&(soma>=2)&(soma<=6)&(trans==1)
            if etapa==0:c&=(n[0]*n[2]*n[4]==0)&(n[2]*n[4]*n[6]==0)
            else:c&=(n[0]*n[2]*n[6]==0)&(n[0]*n[4]*n[6]==0)
            if c.any():p[c]=0;mudou=True
        if not mudou:break
    return a[1:-1,1:-1].copy()


def descritor(m):
    z=normalizar(m); dens=float(z.mean())
    if dens<.003 or dens>.65:return None
    s=esqueleto(z)
    if s.sum()<4:return None
    dist=cv2.distanceTransform(1-s,cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
    viz=cv2.filter2D(s,cv2.CV_16S,np.ones((3,3),np.int16))-s
    _,_,st,_=cv2.connectedComponentsWithStats(z,connectivity=8)
    comp=int(np.count_nonzero(st[1:,4]>=4))
    contours,h=cv2.findContours(z,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    lac=0 if h is None else sum(1 for i,c in enumerate(contours) if h[0,i,3]>=0 and cv2.contourArea(c)>=3)
    # Contagem de regiões de junção, não de pixels individuais.
    j=((viz>=3)&(s>0)).astype(np.uint8)
    jun=cv2.connectedComponents(j,connectivity=8)[0]-1
    return dict(mask=z,skel=s,dist=dist,dens=dens,componentes=comp,lacunas=lac,extremos=int(((viz==1)&(s>0)).sum()),juncoes=int(jun))


def comparar(a,b):
    """Distância simétrica dos esqueletos + divergência de estrutura e tinta.
    Pontuação heurística, não probabilidade nem identificação."""
    if a is None or b is None:return None
    da=float(a['dist'][b['skel']>0].mean());db=float(b['dist'][a['skel']>0].mean())
    cham=(da+db)/2
    union=np.count_nonzero(a['mask']|b['mask']); iou=np.count_nonzero(a['mask']&b['mask'])/max(1,union)
    dif={k:abs(a[k]-b[k]) for k in ('componentes','lacunas','extremos','juncoes')}
    top=sum(min(1,dif[k]/max(1,a[k],b[k]))*w for k,w in [('componentes',.12),('lacunas',.20),('extremos',.08),('juncoes',.08)])
    custo=cham/8 + .35*(1-iou)+top+.25*abs(a['dens']-b['dens'])
    return dict(custo=float(custo),chamfer=cham,iou=float(iou),diferencas=dif)


def perfis(crop):return {k:descritor(v) for k,v in mascaras(crop).items()}


def avaliar(ref,crop):
    dest=perfis(crop); detalhes={}
    for k,a in ref.items():
        r=comparar(a,dest[k])
        if r is not None:detalhes[k]=r
    vals=[v['custo'] for v in detalhes.values()]
    if len(vals)<2:return {'estado':'insuficiente','custo':None,'detalhes':detalhes}
    return {'estado':'experimental','custo':round(float(np.median(vals)),6),'dispersao':round(float(max(vals)-min(vals)),6),'detalhes':detalhes}


def dominancia_vertical(crop):
    valores=[]
    for m in mascaras(crop).values():
        if not m.any():continue
        v=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((max(5,int(m.shape[0]*.75)),1),np.uint8))
        valores.append(float(v.sum()/m.sum()))
    return float(np.median(valores)) if valores else 0.


def reclassificar(ref,im,hit):
    crop,_=recorte(im,hit['caixa'],margem=0)
    q=qualidade(crop); r=avaliar(ref,crop)
    flags=list(hit.get('alertas',[]))
    if min(crop.shape[:2])<40 and 'poucos_pixels_nativos' not in flags:flags.append('poucos_pixels_nativos')
    if r['estado']=='insuficiente':flags.append('mascaras_insuficientes')
    if r.get('dispersao',0)>.35:flags.append('tratamentos_divergentes')
    r['dominancia_vertical']=round(dominancia_vertical(crop),6)
    if r['dominancia_vertical']>.5:flags.append('possivel_barra_vertical')
    return dict(hit,alertas=flags,qualidade_nativa=q,revisao_estrutural=r,estado='candidato_grafico_nao_validado')


def chave(origem,id_,hit):
    return hashlib.sha256(json.dumps([origem,id_,hit['sha256'],[round(float(v),7) for v in hit.get('caixa_origem',[])],[round(float(v),7) for v in hit['caixa']]],separators=(',',':')).encode()).hexdigest()


def registrar_revisao(pasta,origem,id_,hit,decisao,nota=''):
    if decisao not in ('semelhante','diferente','incerto'):raise ValueError('Decisão inválida')
    p=Path(pasta)/'revisoes_graficas';p.mkdir(exist_ok=True)
    r=dict(chave=chave(origem,id_,hit),origem_sha256=origem,id=id_,destino_sha256=hit['sha256'],caixa=hit['caixa'],caixa_origem=hit.get('caixa_origem'),decisao=decisao,nota=nota,tempo_ns=time.time_ns(),significado=None,pronuncia=None)
    f=p/(uuid.uuid4().hex+'.json');save(f,r);return f


def ler_revisoes(pasta):
    """Última decisão por par exato de recortes; não generaliza para outros símbolos."""
    dados={}
    for p in (Path(pasta)/'revisoes_graficas').glob('*.json'):
        try:
            r=json.loads(p.read_text(encoding='utf8'))
            if r['decisao'] not in ('semelhante','diferente','incerto'):continue
            k=r['chave']; t=int(r['tempo_ns'])
            if k not in dados or t>dados[k]['tempo_ns']:dados[k]=r
        except (OSError,ValueError,KeyError,TypeError):continue
    return dados
