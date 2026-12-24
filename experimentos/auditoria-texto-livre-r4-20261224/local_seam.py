"""R4 local seam proposals for visual row regions. Never assigns a glyph identity."""
import cv2, numpy as np

def ink_mask(im,threshold):
    h,w=im.shape[:2];g=im.max(axis=2).astype(np.uint8)
    k=max(11,min(51,(int(min(h,w)*.14)//2)*2+1))
    bg=cv2.morphologyEx(g,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(k,k)))
    mask=((bg.astype(np.float32)-g)/np.maximum(bg,40)>=threshold).astype(np.uint8)
    ruling=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((1,max(18,int(w*.14))),np.uint8))
    vert=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((3,1),np.uint8))
    mask[(ruling>0)&(vert==0)]=0
    n,labels,stats,_=cv2.connectedComponentsWithStats(mask,8)
    eligible=np.zeros(n,dtype=np.uint8)
    for j,(x,y,a,b,p) in enumerate(stats[1:],1):
        if p>=5 and a>=2 and b>=2 and not (a>h and b<h*.12) and a<=2*h:eligible[j]=1
    return eligible[labels]

def seam(mask, margin, limit):
    """Find a smooth non-vertical corridor in local ink. Bound both sides and reject heavy crossings."""
    h,w=mask.shape
    if w<2*margin+2:return None
    # Penalize both actual ink and touching adjacent ink, preferring a genuine path between strokes.
    near=cv2.dilate(mask,np.ones((1,3),np.uint8))
    energy=mask.astype(np.float32)*4+near.astype(np.float32)*.6
    # Avoid trivial cuts hugging a side: permit only interior and discourage long lateral paths.
    energy[:,:margin]=1e6;energy[:,w-margin:]=1e6
    cost=energy[0].copy();parents=np.zeros((h,w),dtype=np.int8)
    for y in range(1,h):
        left=np.concatenate(([1e6],cost[:-1]))+.12
        right=np.concatenate((cost[1:],[1e6]))+.12
        options=np.stack((left,cost,right),axis=0)
        choice=np.argmin(options,axis=0)
        parents[y]=choice.astype(np.int8)-1
        cost=energy[y]+np.min(options,axis=0)
    # modest central preference, does not force through ink
    end=int(np.argmin(cost+abs(np.arange(w)-w/2)*.015))
    path=np.empty(h,dtype=np.int32);path[-1]=end
    for y in range(h-1,0,-1):path[y-1]=path[y]+int(parents[y,path[y]])
    crossings=float(mask[np.arange(h),path].mean())
    if crossings>limit or float(cost[end])/h>1.1:return None
    return path,crossings

def propose_local(im, threshold=.23, gap_px=2, wide_ratio=1.1, cross_limit=.08):
    if im.ndim!=3 or min(im.shape[:2])<24:raise ValueError("invalid ROI")
    h,w=im.shape[:2]
    if h/w>.45:return {"status":"abstain_not_long_row","proposals":[]}
    clean=ink_mask(im,threshold)
    active=np.flatnonzero(clean.sum(axis=0)>0)
    if not len(active):return {"status":"abstain_no_ink","proposals":[]}
    runs=np.split(active,np.flatnonzero(np.diff(active)>gap_px+1)+1)
    pieces=[]
    def visit(m,offset,depth=0):
        ys,xs=np.where(m)
        if len(ys)<max(8,h*.12):return
        a,b=int(xs.min()),int(xs.max())+1;y,Y=int(ys.min()),int(ys.max())+1
        if Y-y<max(5,h*.18):return
        # Only ambiguous wide clusters are eligible; short ones stay intact.
        width=b-a;local=m[:,a:b]
        if width>max(18,h*wide_ratio) and depth<5:
            result=seam(local,max(4,int(h*.22)),cross_limit)
            if result is not None:
                path,crossings=result;col=np.arange(width)[None,:]
                left=local*(col<path[:,None]);right=local*(col>=path[:,None])
                if left.sum()>=max(8,h*.12) and right.sum()>=max(8,h*.12):
                    visit(left,offset+a,depth+1);visit(right,offset+a,depth+1);return
        box=[offset+a,y,offset+b,Y]
        risk=[]
        if box[0]==0 or box[2]==w or y==0 or Y==h:risk.append("touches_roi_edge")
        if width>h*wide_ratio:risk.append("wide_cluster_unconfirmed")
        pieces.append({"bbox":box,"risk":risk,"semantic_approved":False,"status":"candidate_manual_review","seam_depth":depth})
    for run in runs:
        if len(run):visit(clean[:,int(run[0]):int(run[-1])+1],int(run[0]))
    pieces.sort(key=lambda q:q["bbox"][0])
    return {"status":"candidate_manual_review","proposals":pieces}
