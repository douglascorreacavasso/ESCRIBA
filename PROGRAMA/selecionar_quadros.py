"""Agrupa enquadramentos vizinhos por ORB/homografia; mantém os demais como reserva.
Não detecta faces físicas únicas. Não exclui arquivos da seleção original."""
import argparse,json,shutil
from pathlib import Path
import cv2,numpy as np
from PIL import Image
cv2.setNumThreads(2)
orb=cv2.ORB_create(nfeatures=700,fastThreshold=12)
bf=cv2.BFMatcher(cv2.NORM_HAMMING)

def perfil(p):
    im=cv2.imread(str(p),0)
    if im is None:raise ValueError(str(p))
    h,w=im.shape;s=min(1.,640/max(h,w));im=cv2.resize(im,(round(w*s),round(h*s)),interpolation=cv2.INTER_AREA) if s<1 else im
    k,d=orb.detectAndCompute(im,None)
    return im,k,d

def semelhante(a,b):
    ga,ka,da=a;gb,kb,db=b
    if da is None or db is None or min(len(da),len(db))<30:return False
    pairs=[m for v in bf.knnMatch(da,db,k=2) if len(v)==2 for m,n in [v] if m.distance<.74*n.distance]
    if len(pairs)<24:return False
    src=np.float32([ka[m.queryIdx].pt for m in pairs]);dst=np.float32([kb[m.trainIdx].pt for m in pairs]);H,mask=cv2.findHomography(src,dst,cv2.RANSAC,3.0)
    if H is None or mask is None:return False
    good=mask.ravel()>0;n=int(good.sum())
    if n<20 or n/len(pairs)<.65:return False
    ha,wa=ga.shape;hb,wb=gb.shape
    if cv2.contourArea(cv2.convexHull(src[good]))<.13*wa*ha or cv2.contourArea(cv2.convexHull(dst[good]))<.13*wb*hb:return False
    corners=np.float32([[[0,0],[wa,0],[wa,ha],[0,ha]]]);poly=cv2.perspectiveTransform(corners,H)[0]
    if not np.isfinite(poly).all() or not cv2.isContourConvex(poly):return False
    area=abs(cv2.contourArea(poly));rect=np.float32([[0,0],[wb,0],[wb,hb],[0,hb]])
    if not .72<=area/(wb*hb)<=1.39:return False
    inter,_=cv2.intersectConvexConvex(poly,rect)
    if inter/max(1.,area,wb*hb)<.72:return False
    warp=cv2.warpPerspective(ga,H,(wb,hb));valid=cv2.warpPerspective(np.ones(ga.shape,np.uint8),H,(wb,hb))>0
    av=warp[valid].astype(np.float32);bv=gb[valid].astype(np.float32)
    if min(av.std(),bv.std())<4:return False
    corr=float(np.mean((av-av.mean())*(bv-bv.mean()))/(av.std()*bv.std()))
    return corr>=.80

def main():
    ap=argparse.ArgumentParser();ap.add_argument('pasta',type=Path);a=ap.parse_args();p=a.pasta;j=json.loads((p/'MANIFESTO.json').read_text(encoding='utf8'))
    out=p/'PRIORIDADE';out.mkdir(exist_ok=True);groups=[]
    for v in j['videos']:
        g=[];ref=None;count=0
        def flush():
            if not g:return
            best=max(g,key=lambda r:r['score']);dest=out/Path(best['arquivo']).name;shutil.copy2(p/best['arquivo'],dest)
            groups.append(dict(video=v['video'],principal=str(dest.relative_to(p)),origem=best['arquivo'],tempo=best['tempo_amostragem_s'],sha256=best['sha256'],alternativas=[x['arquivo'] for x in g if x is not best]));
        for r in v['imagens']:
            curr=perfil(p/r['arquivo'])
            if g and r['tempo_amostragem_s']-g[0]['tempo_amostragem_s']<=12 and semelhante(ref,curr):g.append(r)
            else:flush();g=[r];ref=curr
        flush();print(v['video'],sum(x['video']==v['video'] for x in groups),flush=True)
    (p/'PRIORIDADE.json').write_text(json.dumps(dict(criterio='ORB + homografia, cobertura espacial, correlação da imagem alinhada, janela de 12 segundos. Grupos de enquadramentos, não páginas únicas.',grupos=groups),ensure_ascii=False,indent=2),encoding='utf8')
    print('TOTAL',len(groups),flush=True)
if __name__=='__main__':main()
