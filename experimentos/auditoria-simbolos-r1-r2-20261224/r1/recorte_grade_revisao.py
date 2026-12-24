"""Modo grade de glifos isolados explicitamente selecionada (candidato; nunca aprende/transcreve sozinho)."""
import cv2,numpy as np, math
def propose(im, rows, cols, threshold=.21, join=.14, min_frac=.04):
    if im.ndim!=3 or im.dtype!=np.uint8 or min(im.shape[:2])<20 or not isinstance(rows,int) or not isinstance(cols,int) or not 1<=rows<=40 or not 1<=cols<=40 or rows*cols>400:raise ValueError('invalid')
    H,W=im.shape[:2]
    if H/rows<16 or W/cols<16:raise ValueError('cell too small')
    g=im.max(axis=2).astype(np.uint8)
    bg=cv2.morphologyEx(g,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(21,21)))
    c=(bg.astype(np.float32)-g)/np.maximum(bg,40)
    m=(c>=threshold).astype(np.uint8)
    long=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((1,max(13,int(W/cols*.65))),np.uint8))
    vertical=cv2.morphologyEx(m,cv2.MORPH_OPEN,np.ones((3,1),np.uint8));m[(long>0)&(vertical==0)]=0
    n,la,st,cent=cv2.connectedComponentsWithStats(m,connectivity=8)
    out=[];cw=W/cols;ch=H/rows
    for row in range(rows):
      for col in range(cols):
       cx=(col+.5)*cw;cy=(row+.5)*ch
       # Principal components assigned by centroid to exactly one cell; softer boundary permits disconnected strokes.
       selected=[]
       for i in range(1,n):
        x,y,w,h,a=st[i];ux,uy=cent[i]
        if int(min(cols-1,ux/cw))!=col or int(min(rows-1,uy/ch))!=row:continue
        if a<3 or (h<=2 and w>.4*cw) or (w>.95*cw and h<.15*ch):continue
        distance=((ux-cx)/cw)**2+((uy-cy)/ch)**2
        if distance>.45 or w>1.2*cw or h>1.35*ch:continue
        selected.append((i,int(x),int(y),int(w),int(h),int(a),float(distance)))
       if not selected:
        out.append({'row':row,'column':col,'status':'abstain_empty','bbox':None});continue
       # anchor plus nearby visible pieces; do not assume detached marks are letters.
       anchor=max(selected,key=lambda p:p[5]/(1+5*p[-1]))
       a,ax,ay,aw,ah,aa,_=anchor
       keep=[]
       for t in selected:
        i,x,y,w,h,pix,d=t
        gx=max(0,max(ax,x)-min(ax+aw,x+w));gy=max(0,max(ay,y)-min(ay+ah,y+h))
        if gx<=cw*join and gy<=ch*join and pix>=max(3,aa*min_frac):keep.append(t)
       x0=min(t[1] for t in keep);y0=min(t[2] for t in keep);x1=max(t[1]+t[3] for t in keep);y1=max(t[2]+t[4] for t in keep)
       risk=[]
       if x0<=0 or y0<=0 or x1>=W or y1>=H:risk.append('touches_image_edge')
       if x1-x0>cw*.96 or y1-y0>ch*1.18:risk.append('crosses_cell_nominal')
       if len(keep)>5:risk.append('many_components')
       out.append({'row':row,'column':col,'status':'candidate_manual_review','bbox':[x0,y0,x1,y1],'parts':len(keep),'risk':risk,'semantic_approved':False})
    return out

