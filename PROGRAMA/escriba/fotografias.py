"""Registro de fotografias da mesma página, sem sintetizar traços."""
import cv2
import numpy as np
from pathlib import Path
import hashlib
from .laboratorio import save

def ler(path):
    raw=Path(path).read_bytes()
    if len(raw)>40_000_000: raise ValueError("Imagem acima de 40 MB")
    im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
    if im is None: raise ValueError("Imagem inválida")
    if im.shape[0]*im.shape[1]>25_000_000: raise ValueError("Imagem acima de 25 MP")
    s=min(1,1800/max(im.shape[:2]))
    return cv2.resize(im,None,fx=s,fy=s,interpolation=cv2.INTER_AREA) if s<1 else im

def caracteristicas(im):
    gray=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    return cv2.SIFT_create(nfeatures=5000).detectAndCompute(cv2.createCLAHE(2.,(8,8)).apply(gray),None)

def alinhar(ref,src,carac_ref=None,carac_src=None):
    k0,d0=caracteristicas(ref) if carac_ref is None else carac_ref
    k,d=caracteristicas(src) if carac_src is None else carac_src
    if d is None or d0 is None or len(d0)<2: return None,{"aceito":False,"motivo":"Sem pontos suficientes"}
    m=[a for pair in cv2.BFMatcher().knnMatch(d,d0,k=2) if len(pair)==2 for a,b in [pair] if a.distance<.75*b.distance]
    if len(m)<16:return None,{"aceito":False,"pares":len(m),"motivo":"Poucas correspondências"}
    a=np.float32([k[x.queryIdx].pt for x in m]);b=np.float32([k0[x.trainIdx].pt for x in m])
    H,mask=cv2.findHomography(a,b,cv2.RANSAC,4)
    if H is None or mask is None:return None,{"aceito":False,"motivo":"Geometria inválida"}
    ok=mask.ravel().astype(bool);n=int(ok.sum()); ratio=n/len(m)
    area=cv2.contourArea(cv2.convexHull(a[ok]))/(src.shape[0]*src.shape[1]) if n>=3 else 0
    err=float(np.median(np.linalg.norm(cv2.perspectiveTransform(a[ok,None,:],H)[:,0]-b[ok],axis=1))) if n else 999.
    h,w=src.shape[:2];corners=cv2.perspectiveTransform(np.float32([[[0,0],[w-1,0],[w-1,h-1],[0,h-1]]]),H)[0]
    valid=bool(np.isfinite(corners).all() and cv2.isContourConvex(corners) and 0.005<cv2.contourArea(corners)/(ref.shape[0]*ref.shape[1])<20)
    accepted=bool(n>=16 and ratio>=.45 and area>=.025 and err<=3 and valid)
    return (H if accepted else None),dict(aceito=accepted,pares=len(m),inliers=n,proporcao=round(ratio,3),cobertura_pontos=round(area,3),erro_mediano_px=round(err,3),motivo="Geometria consistente" if accepted else "Correspondência insuficiente")

def qualidade(im):
    g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY).astype(np.float32)
    sharp=cv2.GaussianBlur(np.abs(cv2.Laplacian(g,cv2.CV_32F)),(0,0),5)
    from .qualidade_visual import reflexos
    glare=reflexos(im)>0
    return sharp*(1-.8*cv2.GaussianBlur(glare.astype(np.float32),(0,0),4))

def fundir(ref, sources):
    h,w=ref.shape[:2]; result=ref.copy(); score=qualidade(ref); provenance=np.zeros((h,w),np.uint16); reports=[]
    for idx,src in enumerate(sources,1):
        H,report=alinhar(ref,src);report["fonte"]=idx;reports.append(report)
        if H is None:continue
        warped=cv2.warpPerspective(src,H,(w,h))
        valid=cv2.warpPerspective(np.ones(src.shape[:2],np.uint8),H,(w,h),flags=cv2.INTER_NEAREST)
        valid=cv2.erode(valid,np.ones((11,11),np.uint8)).astype(bool)
        qs=qualidade(warped)
        use=valid & (qs>score*1.25+1)
        result[use]=warped[use];score[use]=qs[use];provenance[use]=idx
        report["homografia"]=H.tolist()
    for report in reports:report["pixels_selecionados"]=int((provenance==report["fonte"]).sum())
    return result,provenance,reports

def registrar(lab,livro,pagina,arquivos):
    lab.dados(livro,pagina)
    folder=lab.base/livro/pagina/"fotografias";folder.mkdir(exist_ok=True)
    ref=ler(lab.base/livro/pagina/"original.bin")
    sources=[];names=[];seen={hashlib.sha256((lab.base/livro/pagina/"original.bin").read_bytes()).hexdigest()}
    import json
    if (folder/"registro.json").exists():
        for old in json.loads((folder/"registro.json").read_text(encoding="utf8"))["fontes"]:
            sha=old["sha256"]; path=folder/(sha+".bin")
            if path.exists() and sha not in seen:
                sources.append(ler(path));names.append(old);seen.add(sha)
    if len(sources)+len(arquivos)>12: raise ValueError("Limite de 12 fotos adicionais por página")
    for f in arquivos:
        raw=Path(f).read_bytes(); sha=hashlib.sha256(raw).hexdigest()
        if sha in seen:continue
        seen.add(sha);im=ler(f); (folder/(sha+".bin")).write_bytes(raw);sources.append(im);names.append({"sha256":sha,"nome":Path(f).name})
    result,prov,reports=fundir(ref,sources)
    cv2.imwrite(str(folder/"fusao.png"),result);cv2.imwrite(str(folder/"proveniencia.png"),prov)
    save(folder/"registro.json",{"fontes":names,"relatorios":reports,"nota":"Fusão experimental em coordenadas do original; não substitui os recortes nem confirma glifos."})
    return folder/"fusao.png",reports
