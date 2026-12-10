"""Consenso de tinta entre fotografias. Um voto por imagem distinta;
não equivale a confirmação de glifo, fonema ou significado."""
import hashlib, math, uuid
from pathlib import Path
import cv2
import numpy as np
from .zoom_simbolos import ler_nativo,recorte
from .recaptura import _reduz
from .fotografias import alinhar,caracteristicas
from .revisao_estrutural import mascaras
from .laboratorio import save

def tinta(im):
    m=mascaras(im)
    return (sum(m[k] for k in ("contraste_relativo","iluminacao","adaptativo"))>=2)

def combinar(mascaras_validas):
    """Uma máscara e cobertura por foto. Abstém-se sem duas observações."""
    if not 1<=len(mascaras_validas)<=9:raise ValueError("Entre 1 e 9 imagens")
    shape=np.asarray(mascaras_validas[0][0]).shape
    if len(shape)!=2 or not all(shape):raise ValueError("Máscara inválida")
    votos=np.zeros(shape,np.uint8); cobertura=votos.copy()
    for m,v in mascaras_validas:
        m,v=np.asarray(m,dtype=bool),np.asarray(v,dtype=bool)
        if m.shape!=shape or v.shape!=shape:raise ValueError("Dimensões incompatíveis")
        votos+=(m&v);cobertura+=v
    estavel=(votos>=2)&(3*votos>=2*cobertura)
    conflito=(votos>0)&(votos<cobertura)
    isolado=(votos==1)
    return dict(votos=votos,cobertura=cobertura,estavel=estavel,conflito=conflito,isolado=isolado)

def investigar(original,novas,caixa):
    if len(novas)>8:raise ValueError("Até 8 fotos adicionais por análise.")
    p=Path(original); a=ler_nativo(p); crop,coords=recorte(a,caixa,0)
    h,w=crop.shape[:2]
    if min(h,w)<20 or h*w>500000:raise ValueError("Selecione região entre 20 px e 0,5 MP.")
    sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
    pix=lambda a:hashlib.sha256(str(a.shape).encode()+a.tobytes()).hexdigest()
    s0=sha(p); vistos={s0}; pixels={pix(a)}
    A,Sa=_reduz(a); car=caracteristicas(A); base=tinta(crop)
    x,y,X,Y=coords
    T=np.array([[1.,0,-x],[0,1.,-y],[0,0,1.]])
    fontes=[(base,np.ones_like(base,bool))]; rel=[]
    for f in novas:
        f=Path(f); s=sha(f); r=dict(arquivo=f.name,sha256=s)
        rel.append(r)
        if s in vistos:r["estado"]="duplicata_exata";continue
        vistos.add(s)
        b=ler_nativo(f); pb=pix(b)
        if pb in pixels:r["estado"]="pixels_duplicados";continue
        pixels.add(pb)
        B,Sb=_reduz(b); H,diag=alinhar(A,B,carac_ref=car)
        r["alinhamento"]=diag
        if H is None:r["estado"]="alinhamento_insuficiente";continue
        H=T@np.linalg.inv(Sa)@H@Sb
        try:
            poly=cv2.perspectiveTransform(np.float32([[[0,0],[w,0],[w,h],[0,h]]]),np.linalg.inv(H))[0]
        except np.linalg.LinAlgError:r["estado"]="projecao_invalida";continue
        if not np.isfinite(poly).all() or not cv2.isContourConvex(poly):
            r["estado"]="projecao_invalida";continue
        lados=np.linalg.norm(poly-np.roll(poly,-1,axis=0),axis=1)
        r["menor_lado_nativo_px"]=round(float(lados.min()),2)
        r["ganho_amostragem"]=round(float(lados.min()/min(h,w)),3)
        if lados.min()<20:r["estado"]="amostragem_insuficiente";continue
        warped=cv2.warpPerspective(b,H,(w,h),borderValue=(255,255,255))
        valid=cv2.warpPerspective(np.ones(b.shape[:2],np.uint8),H,(w,h),flags=cv2.INTER_NEAREST)
        valid=cv2.erode(valid,np.ones((5,5),np.uint8),borderType=cv2.BORDER_CONSTANT,borderValue=0)>0
        r["cobertura"]=round(float(valid.mean()),4)
        if valid.mean()<.60:r["estado"]="cobertura_insuficiente";continue
        m=tinta(warped)
        # Verificação local simétrica de tinta, com tolerância de 2 pixels.
        c=base&valid; d=m&valid
        k=np.ones((5,5),np.uint8)
        a1=np.count_nonzero(c & (cv2.dilate(d.astype(np.uint8),k)>0))/max(1,c.sum())
        a2=np.count_nonzero(d & (cv2.dilate(c.astype(np.uint8),k)>0))/max(1,d.sum())
        concord=float(min(a1,a2));r["concordancia_local"]=round(concord,4)
        if min(c.sum(),d.sum())<10 or concord<.45:
            r["estado"]="concordancia_local_insuficiente";continue
        fontes.append((m,valid));r["estado"]="observacao_candidata"
    m=combinar(fontes)
    info=dict(versao=1,origem_sha256=s0,caixa=caixa,caixa_pixel=coords,observacoes=len(fontes),fontes=rel,
        pixels={k:int(np.count_nonzero(m[k])) for k in ("estavel","conflito","isolado")},
        pixels_cobertos_por_duas=int(np.count_nonzero(m["cobertura"]>=2)),
        significado=None,pronuncia=None,estado="consenso_candidato" if len(fontes)>=2 else "sem_foto_complementar_aceita",
        aviso="Consenso em grade da foto de origem; não super-resolução. Fotos da mesma página não são evidências linguísticas independentes. Traços estáveis podem ser linhas do papel. Requer revisão.")
    return info,m,crop

def guardar(pasta,info,m):
    d=Path(pasta)/("consenso_"+uuid.uuid4().hex);d.mkdir(parents=True)
    for k in ("estavel","conflito","isolado"):
        if not cv2.imwrite(str(d/(k+".png")),255*(~m[k]).astype(np.uint8)):raise OSError("Falha ao gravar máscara")
    for k in ("votos","cobertura"):
        if not cv2.imwrite(str(d/(k+".png")),m[k]):raise OSError("Falha ao gravar contagem")
    save(d/"relatorio.json",info)
    return d
