"""Planejamento de novas fotografias e recuperação conservadora de traços.
Coordenadas normalizadas são da fotografia original, não da folha retificada.
"""
import hashlib
from pathlib import Path
import cv2
import numpy as np
from .zoom_simbolos import ler_nativo, recorte, qualidade
from .fotografias import alinhar


def separar(crop):
    """Candidatos de linha de papel: longos, finos e de baixo contraste.
    Protege tinta escura e cruzamentos. Não altera o original.
    """
    if crop.ndim!=3 or crop.shape[2]!=3 or min(crop.shape[:2])<3:raise ValueError('Recorte inválido')
    g=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
    k=max(5,min(41,(min(g.shape)//3)|1))
    fundo=cv2.morphologyEx(g,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(k,k)))
    contraste=(fundo.astype(np.float32)-g)/np.maximum(fundo,40)
    tinta=(contraste>=.12).astype(np.uint8)
    # Só linhas quase horizontais; não remove traços diagonais por suposição.
    longa=cv2.morphologyEx(tinta,cv2.MORPH_OPEN,np.ones((1,max(9,round(g.shape[1]*.7))),np.uint8))
    cruz=cv2.dilate(cv2.morphologyEx(tinta,cv2.MORPH_OPEN,np.ones((5,1),np.uint8)),np.ones((3,3),np.uint8))
    remover=(longa>0)&(contraste<.28)&(cruz==0)
    limpa=tinta.copy();limpa[remover]=0
    return {'tinta':tinta,'linhas_candidatas':remover.astype(np.uint8),'alternativa':limpa,'protegidos':int(np.count_nonzero((longa>0)&~remover))}


def _reduz(im):
    h,w=im.shape[:2];s=min(1,1800/max(h,w));a=cv2.resize(im,(max(1,round(w*s)),max(1,round(h*s))),interpolation=cv2.INTER_AREA) if s<1 else im
    return a,np.diag([a.shape[1]/w,a.shape[0]/h,1.])


def comparar_foto(original,nova,caixa):
    """Projeta região da foto original na nova foto, sem substituir recortes.
    A homografia é estimada em imagens reduzidas, medidas na resolução nativa.
    """
    p,q=Path(original),Path(nova);a,b=ler_nativo(p),ler_nativo(q);orig,coords=recorte(a,caixa,0)
    saida={'origem_sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'nova_sha256':hashlib.sha256(q.read_bytes()).hexdigest(),'caixa_origem':list(caixa),'qualidade_origem':qualidade(orig),'significado':None,'pronuncia':None}
    if saida['origem_sha256']==saida['nova_sha256']:return dict(saida,estado='duplicata_exata')
    A,Sa=_reduz(a);B,Sb=_reduz(b);H,rel=alinhar(A,B);saida['alinhamento']=rel
    if H is None:return dict(saida,estado='alinhamento_insuficiente')
    H=np.linalg.inv(Sa)@H@Sb
    try:inv=np.linalg.inv(H)
    except np.linalg.LinAlgError:return dict(saida,estado='alinhamento_insuficiente')
    x,y,X,Y=coords;poly=cv2.perspectiveTransform(np.float32([[[x,y],[X,y],[X,Y],[x,Y]]]),inv)[0]
    h,w=b.shape[:2]
    if not np.isfinite(poly).all() or not cv2.isContourConvex(poly):return dict(saida,estado='projecao_invalida')
    saida['poligono_nova_normalizado']=(poly/np.array([w,h])).tolist()
    if np.any(poly<0) or np.any(poly[:,0]>w) or np.any(poly[:,1]>h):return dict(saida,estado='regiao_fora_da_nova_foto')
    # Menor lado projetado mede amostragem real, não pixels interpolados.
    lados=np.linalg.norm(poly-np.roll(poly,-1,axis=0),axis=1)
    lo,hi=poly.min(axis=0),poly.max(axis=0);box=[float(lo[0]/w),float(lo[1]/h),float(hi[0]/w),float(hi[1]/h)]
    crop,_=recorte(b,box,0)
    return dict(saida,estado='mesma_regiao_candidata',caixa_nova=box,menor_lado_projetado_px=round(float(lados.min()),2),qualidade_nova=qualidade(crop),ganho_amostragem=round(float(lados.min()/min(orig.shape[:2])),3),aviso='Requer revisão visual; caixa envolvente inclui fundo e não prova identidade linguística.')


def planejar(perfis,nomes=None):
    """Agrupa candidatos por foto, sem confundir foto com página lógica."""
    nomes=nomes or {};out={}
    for item in perfis.get('contraste_janelas',[]):
        flags=item.get('alertas',[])
        if not any(f in flags for f in ('poucos_pixels_nativos','topologia_divergente','tinta_insuficiente')):continue
        sha=item['sha256'];reg=out.setdefault(sha,{'sha256':sha,'foto':item['pagina'],'pagina_logica':nomes.get(sha),'regioes':[]})
        reg['regioes'].append({'inscricao':item['id'],'caixa':item['caixa'],'alertas':flags,'caixa_pixel':item.get('caixa_pixel'),'estado':'candidato_nao_validado'})
    return sorted(out.values(),key=lambda r:(-len(r['regioes']),r['foto']))
