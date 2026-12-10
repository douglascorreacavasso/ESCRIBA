"""Busca multiescala de inscrições inteiras, sem atribuição semântica automática."""
import hashlib, math, uuid
from pathlib import Path
import cv2
import numpy as np
from .fotografias import ler
from .zoom_simbolos import ler_nativo,recorte,qualidade
from .laboratorio import save

ESCALAS=(.32,.48,.65,.85,1.,1.25)

def preparar(im, lado=1100):
    h,w=im.shape[:2]; s=min(1.,lado/max(h,w))
    a=cv2.resize(im,(round(w*s),round(h*s)),interpolation=cv2.INTER_AREA) if s<1 else im
    g=a.max(axis=2).astype(np.uint8)
    fundo=cv2.morphologyEx(g,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(25,25)))
    m=((fundo.astype(np.float32)-g)/np.maximum(fundo,40)>=.15).astype(np.uint8)
    # Só remove linhas extensas na máscara de busca; preserva o original.
    linhas=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((1,max(45,m.shape[1]//5)),np.uint8))
    m[linhas>0]=0
    return m

def extrair(m, caixa):
    a,b,c,d=map(float,caixa); h,w=m.shape
    if not 0<=a<c<=1 or not 0<=b<d<=1:raise ValueError('Caixa inválida')
    x,y,X,Y=round(a*w),round(b*h),round(c*w),round(d*h)
    z=m[y:Y,x:X].copy()
    if min(z.shape)<5:raise ValueError('Região pequena')
    n,lab,st,_=cv2.connectedComponentsWithStats(z,connectivity=8)
    keep=st[:,4]>=3;keep[0]=False;z=keep[lab].astype(np.uint8)
    if z.sum()<15:raise ValueError('Pouca tinta')
    xx,yy,ww,hh=cv2.boundingRect(z);z=z[yy:yy+hh,xx:xx+ww].copy()
    return z,[(x+xx)/w,(y+yy)/h,(x+xx+ww)/w,(y+yy+hh)/h]

def excluir_estruturas(m):
    """Filtra componentes muito maiores que escrita comum; não altera fonte."""
    n,lab,st,_=cv2.connectedComponentsWithStats(m,connectivity=8)
    h,w=m.shape
    keep=(st[:,4]>=3)&(st[:,2]<=max(30,w*.09))&(st[:,3]<=max(35,h*.075))
    keep[0]=False
    return keep[lab].astype(np.uint8)

def buscar(m, ref, escalas=ESCALAS):
    """Melhor janela de cada escala; pontuação exploratória, não probabilidade."""
    H,W=m.shape; candidatos=[]; fm=m.astype(np.float32)
    for s in escalas:
        w,h=round(ref.shape[1]*s),round(ref.shape[0]*s)
        if min(w,h)<12 or w>W or h>H:continue
        t=cv2.resize(ref.astype(np.float32),(w,h),interpolation=cv2.INTER_AREA if s<1 else cv2.INTER_LINEAR)
        t=(t>=.35).astype(np.float32)
        if t.sum()<10 or t.sum()>=t.size:continue
        r=cv2.matchTemplate(fm,t,cv2.TM_CCOEFF_NORMED)
        r=np.nan_to_num(r,nan=0.,posinf=0.,neginf=0.)
        _,score,_,(x,y)=cv2.minMaxLoc(r)
        if score<=0:continue
        a=m[y:y+h,x:x+w];inter=int(np.count_nonzero((a>0)&(t>0)))
        union=int(np.count_nonzero((a>0)|(t>0)))
        candidatos.append(dict(caixa=[x/W,y/H,(x+w)/W,(y+h)/H],escala=s,correlacao=round(float(score),6),iou_tinta=round(inter/union,6) if union else 0))
    return max(candidatos,key=lambda c:(c['correlacao'],c['iou_tinta'])) if candidatos else None

def rastrear(origem, itens, destinos, progresso=None, cancelar=None, estrutural=True, pasta_revisoes=None):
    origem=Path(origem); sha=hashlib.sha256(origem.read_bytes()).hexdigest(); m=preparar(ler(origem))
    refs=[]; erros=[]; perfis_ref={}
    if estrutural:
        from .revisao_estrutural import perfis,reclassificar,ler_revisoes,chave
        revisoes=ler_revisoes(pasta_revisoes) if pasta_revisoes is not None else {}
        nativo=ler_nativo(origem)
    for it in itens:
        try:
            a,c=extrair(m,it['legenda'])
            if estrutural:perfis_ref[it['id']]=perfis(recorte(nativo,c,margem=0)[0])
            refs.append((it['id'],a,c))
        except ValueError as e:erros.append({'id':it['id'],'erro':str(e)})
    resultados={i:{'id':i,'caixa_origem':c,'ocorrencias':[],'significado':None,'pronuncia':None} for i,a,c in refs}
    vistos={sha}; paginas=[]; ignorados=[]; status='concluido'; destinos=list(destinos)
    for j,(pid,path) in enumerate(destinos):
        if cancelar and cancelar():status='cancelado_parcial';break
        p=Path(path)
        try:
            digest=hashlib.sha256(p.read_bytes()).hexdigest()
            if digest in vistos:ignorados.append({'pagina':pid,'motivo':'mesmo_sha256'});continue
            im=ler_nativo(p);mask=excluir_estruturas(preparar(im));vistos.add(digest)
            for i,a,c in refs:
                hit=buscar(mask,a)
                if hit:
                    crop,box=recorte(im,hit['caixa'],margem=0)
                    q=qualidade(crop);flags=[]
                    if min(crop.shape[:2])<40:flags.append('poucos_pixels_nativos')
                    if q['contraste_p05_p95']<20:flags.append('contraste_baixo')
                    if min(hit['caixa'][:2])<.02 or max(hit['caixa'][2:])>.98:flags.append('proximo_da_borda')
                    hit=dict(hit,pagina=pid,sha256=digest,estado='candidato_grafico_nao_validado',qualidade_nativa=q,alertas=flags)
                    if estrutural:hit=reclassificar(perfis_ref[i],im,dict(hit,caixa_origem=c))
                    if estrutural:
                        rev=revisoes.get(chave(sha,i,hit))
                        if rev:hit['revisao_usuario']=rev['decisao']
                    resultados[i]['ocorrencias'].append(hit)
            paginas.append({'pagina':pid,'sha256':digest})
        except (OSError,ValueError,cv2.error) as e:ignorados.append({'pagina':pid,'motivo':str(e)})
        finally:
            if progresso:progresso(j+1,len(destinos))
    for r in resultados.values():
        r['ocorrencias'].sort(key=lambda x:(-x['correlacao'],-x['iou_tinta'],x['pagina']))
        if estrutural:
            for n,x in enumerate(r['ocorrencias'],1):x['posicao_correlacao']=n
            def ordem(x):
                custo=x['revisao_estrutural'].get('custo')
                return (x.get('revisao_usuario')=='diferente', custo is None, 'possivel_barra_vertical' in x['alertas'], 'poucos_pixels_nativos' in x['alertas'], custo if custo is not None else float('inf'),-x['correlacao'],x['pagina'])
            r['ocorrencias'].sort(key=ordem)
    return dict(versao=2 if estrutural else 1,origem_sha256=sha,estado=status,escalas=list(ESCALAS),paginas=paginas,ignorados=ignorados,erros_origem=erros,inscricoes=list(resultados.values()),aviso='Uma janela por foto e inscrição, sem limiar calibrado; componentes grandes excluídos por heurística e janelas menores que 12 px não pesquisadas; fotos diferentes podem ser da mesma página. Busca de forma inteira, não tradução. Correlação de Pearson centrada não é probabilidade. Nenhuma ocorrência aceita automaticamente. Quando ativa, a revisão estrutural reordena as mesmas janelas com quatro máscaras nativas, mediana de custos e prioridade de resolução; não amplia a cobertura da busca inicial.')

def guardar_rastreio(pasta,r):
    p=Path(pasta)/('rastreio_narrativo_'+uuid.uuid4().hex+'.json');save(p,r);return p
