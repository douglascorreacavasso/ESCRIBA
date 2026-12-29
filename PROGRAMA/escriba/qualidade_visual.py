"""Correções conservadoras, sem reconstrução de tinta ausente."""
import cv2
import numpy as np

def reflexos(im):
    hsv=cv2.cvtColor(im,cv2.COLOR_BGR2HSV)
    v=hsv[:,:,2]; s=hsv[:,:,1]
    bg=cv2.GaussianBlur(v,(0,0),max(2,min(im.shape[:2])/35))
    excess=v.astype(np.int16)-bg.astype(np.int16)
    # candidato, nunca usado para apagar tinta
    # Saturation or brightness alone can also be white/pink paper.
    local_peak=(v>=205)&(s<=95)&(excess>=18)
    clipped=(v>=250)&(s<=55)&(excess>=5)
    return (local_peak|clipped).astype(np.uint8)*255

def girar(im, k):
    h,w=im.shape[:2]
    matrices=[[[1,0,0],[0,1,0],[0,0,1]],[[0,1,0],[-1,0,w-1],[0,0,1]],[[-1,0,w-1],[0,-1,h-1],[0,0,1]],[[0,-1,h-1],[1,0,0],[0,0,1]]]
    return np.ascontiguousarray(np.rot90(im,k)),np.array(matrices[k],float)

def eixo(im):
    g=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    f=min(1,900/max(g.shape))
    if f<1:g=cv2.resize(g,None,fx=f,fy=f)
    edges=cv2.Canny(g,45,130)
    lines=cv2.HoughLinesP(edges,1,np.pi/180,threshold=max(15,min(g.shape)//12),minLineLength=max(12,min(g.shape)//5),maxLineGap=max(3,min(g.shape)//25))
    from .vision_adapter import hough_segments
    lines=hough_segments(lines)
    if not len(lines):return 0.,0.,0.
    d=lines[:,2:]-lines[:,:2]; w=np.hypot(d[:,0],d[:,1])
    a=(np.degrees(np.arctan2(d[:,1],d[:,0]))+90)%180-90
    horizontal=np.abs(a)<=22; vertical=np.abs(a)>=68
    ang=float(np.median(a[horizontal])) if horizontal.any() else 0.
    return float(w[horizontal].sum()),float(w[vertical].sum()),ang

def orientar(im,rotacao=None,cantos=None):
    if im.ndim!=3 or min(im.shape[:2])<8:raise ValueError("Imagem muito pequena ou inválida")
    h,v,_=eixo(im)
    # 180 graus não pode ser inferido por linhas; padrão retrato apenas como sugestão.
    # Portrait/landscape is a suggestion for full-page photos, not proof.
    # Do not let decorative vertical strokes overturn a portrait page.
    aspect=im.shape[1]/im.shape[0]
    k=(1 if aspect>1.12 else 0) if rotacao is None else int(rotacao)//90
    if rotacao is not None and rotacao not in (0,90,180,270):raise ValueError("Rotação inválida")
    out,M=girar(im,k)
    hh,vv,ang=eixo(out)
    info=dict(rotacao_ccw=k*90,orientacao_confirmada=rotacao is not None,ambigua_180=rotacao is None,angulo_fino=0.,corte="nenhum",eixo_horizontal=hh,eixo_vertical=vv,
              sugestao_por_eixo=90 if v>1.25*h and v>0 else 0,
              revisar_orientacao=rotacao is None,criterio_rotacao="manual" if rotacao is not None else "proporcao_de_pagina_retrato")
    if cantos is not None:
        from .preparo import endireitar
        pts=np.asarray(cantos,np.float32)
        if pts.shape!=(4,2) or not np.isfinite(pts).all() or not cv2.isContourConvex(pts) or cv2.contourArea(pts)<.15*im.shape[0]*im.shape[1]:raise ValueError("Cantos inválidos")
        if (pts<0).any() or (pts[:,0]>=out.shape[1]).any() or (pts[:,1]>=out.shape[0]).any():raise ValueError("Cantos fora da imagem orientada")
        out,P=endireitar(out,pts);M=P@M;info["corte"]="manual"
    elif hh>1.25*vv and .5<=abs(ang)<=15:
        H,W=out.shape[:2]; A=cv2.getRotationMatrix2D((W/2,H/2),ang,1)
        nw=int(np.ceil(abs(A[0,0])*W+abs(A[0,1])*H));nh=int(np.ceil(abs(A[1,0])*W+abs(A[1,1])*H))
        A[:,2]+=[(nw-W)/2,(nh-H)/2]
        out=cv2.warpAffine(out,A,(nw,nh),borderMode=cv2.BORDER_CONSTANT,borderValue=(255,255,255))
        M=np.vstack([A,[0,0,1]])@M;info["angulo_fino"]=ang
    return out,info,M
