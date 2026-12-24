"""Row-only geometry. No glyph identity or transcription; no full-page inference."""
import cv2, numpy as np

def propose_row(im, threshold=.18, gap_px=2):
    if im.ndim != 3 or min(im.shape[:2])<24: raise ValueError("invalid ROI")
    h,w=im.shape[:2]
    if h/w>.45: return {"status":"abstain_not_long_row","proposals":[]}
    g=im.max(axis=2).astype(np.uint8)
    k=max(11,min(51,(int(min(h,w)*.14)//2)*2+1))
    bg=cv2.morphologyEx(g,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(k,k)))
    mask=((bg.astype(np.float32)-g)/np.maximum(bg,40)>=threshold).astype(np.uint8)
    ruling=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((1,max(18,int(w*.14))),np.uint8))
    vert=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((3,1),np.uint8))
    mask[(ruling>0)&(vert==0)]=0
    n,labels,stats,_=cv2.connectedComponentsWithStats(mask,8)
    eligible=np.zeros(n,dtype=np.uint8)
    for j,(x,y,a,b,p) in enumerate(stats[1:],1):
        if p>=5 and a>=2 and b>=2 and not (a>h and b<h*.12) and a<=2*h:
            eligible[j]=1
    clean=eligible[labels]
    # Non-overlapping runs across the full row. Detached parts with overlapping x are grouped;
    # no chain-union of side-by-side bodies. Tiny blank columns may be joined, never substantial gaps.
    active=np.flatnonzero(clean.sum(axis=0)>0)
    if len(active)==0: return {"status":"abstain_no_ink","proposals":[]}
    runs=np.split(active,np.flatnonzero(np.diff(active)>gap_px+1)+1)
    out=[]
    for run in runs:
        if len(run)==0: continue
        a,b=int(run[0]),int(run[-1])+1
        yy,xx=np.where(clean[:,a:b])
        if len(yy)<max(8,h*.12):continue
        y,Y=int(yy.min()),int(yy.max())+1
        if Y-y<max(5,h*.18):continue
        risk=[]
        if a==0 or b==w or y==0 or Y==h:risk.append("touches_roi_edge")
        if b-a>h*.95:risk.append("wide_cluster_unconfirmed")
        out.append({"bbox":[a,y,b,Y],"risk":risk,"semantic_approved":False,"status":"candidate_manual_review"})
    assert all(x["bbox"][2]<=y["bbox"][0] for x,y in zip(out,out[1:]))
    return {"status":"candidate_manual_review","proposals":out}
