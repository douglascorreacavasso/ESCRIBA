"""R5: multiscale ink continuity + weighted component graph; proposes visual boxes only."""
import cv2,numpy as np
from local_seam import ink_mask,seam

def components(mask):
    n,l,s,_=cv2.connectedComponentsWithStats(mask.astype(np.uint8),8)
    return l,s

def part_stats(m,offset=0):
    ys,xs=np.where(m)
    if not len(xs):return None
    return {"box":[int(xs.min())+offset,int(ys.min()),int(xs.max())+offset+1,int(ys.max())+1],"area":int(len(xs))}

def disconnect_cost(labels,path):
    """Amount of minority ink severed within continuous strong components; 0 if no essential split."""
    h,w=labels.shape;cols=np.arange(w)[None,:];cut=cols<path[:,None]
    costs=[]
    for v in np.unique(labels):
        if v==0:continue
        obj=labels==v;n=int(obj.sum())
        if n<8:continue
        a=int(np.count_nonzero(obj&cut));b=n-a
        if min(a,b)>=4:costs.append(min(a,b)/n)
    return max(costs,default=0.)

def propose_graph(im, threshold=.18, margin=.10, continuity=.15):
    if im.ndim!=3 or min(im.shape[:2])<24:raise ValueError("invalid ROI")
    h,w=im.shape[:2]
    if h/w>.45:return {"status":"abstain_not_long_row","proposals":[]}
    # Fine/weak and strict/strong masks, different contrast levels and stable spatial support.
    weak=ink_mask(im,max(.07,threshold-.04))
    strict=ink_mask(im,min(.5,threshold+.04))
    main=ink_mask(im,threshold)
    # Main includes only support in weak/strict neighborhood so isolated weak-only pixels do not dominate.
    support=main & cv2.dilate(strict,np.ones((3,3),np.uint8))
    if not support.any():return {"status":"abstain_no_ink","proposals":[]}
    active=np.flatnonzero(main.sum(axis=0)>0)
    if not len(active):return {"status":"abstain_no_ink","proposals":[]}
    runs=np.split(active,np.flatnonzero(np.diff(active)>3)+1)
    nodes=[]
    def visit(m,off,depth=0):
        p=part_stats(m,off)
        if p is None or p["area"]<max(8,h*.10):return
        x,y,X,Y=p["box"];a=x-off;b=X-off;w0=X-x;h0=Y-y
        if h0<max(4,h*.13):return
        local=m[:,a:b]
        # Use relative height for narrow connected cursive, but don't arbitrarily cut isolated short marks.
        if w0>max(18,h*.75) and depth<5:
            edge=max(4,int(h*.19));s0=seam(local,edge,.10)
            strictlocal=strict[:,x:X]*local
            weaklocal=weak[:,x:X]*cv2.dilate(local,np.ones((3,3),np.uint8))
            s1=seam(strictlocal,edge,.12)
            s2=seam(weaklocal,edge,.08)
            if s0 and s1 and s2:
                path=s0[0];avg=max(float(np.mean(abs(path-s1[0]))),float(np.mean(abs(path-s2[0]))))
                labels,_=components(strictlocal)
                penalty=disconnect_cost(labels,path)
                if avg<=max(3,h*margin) and penalty<=continuity:
                    cc=np.arange(w0)[None,:]
                    left=local*(cc<path[:,None]);right=local*(cc>=path[:,None])
                    if left.sum()>=max(8,h*.1) and right.sum()>=max(8,h*.1):
                        visit(left,x,depth+1);visit(right,x,depth+1);return
        p["depth"]=depth;nodes.append(p)
    for run in runs:
        if len(run):visit(main[:,int(run[0]):int(run[-1])+1],int(run[0]))
    # Weighted graph can reunite detached vertically aligned satellites, never two major neighboring bodies.
    def edge(a,b):
        A,B=a["box"],b["box"]
        xa=max(A[0],B[0]);xb=min(A[2],B[2]);hy=max(0,max(A[1],B[1])-min(A[3],B[3]))
        wa,wb=A[2]-A[0],B[2]-B[0];ha,hb=A[3]-A[1],B[3]-B[1]
        if xb-xa<max(1,min(wa,wb)*.3) or hy>max(2,h*.12):return None
        frac=min(a["area"],b["area"])/max(a["area"],b["area"])
        if frac>.30 or min(ha,hb)>.45*h:return None
        if max(A[2],B[2])-min(A[0],B[0])>max(wa,wb)*1.25:return None
        return hy+frac*h*.1
    for _ in range(len(nodes)):
        candidates=[(v,i,j) for i,a in enumerate(nodes) for j,b in enumerate(nodes) if j>i for v in [edge(a,b)] if v is not None]
        if not candidates:break
        _,i,j=min(candidates);a=nodes[i];b=nodes.pop(j);A,B=a["box"],b["box"]
        a["box"]=[min(A[0],B[0]),min(A[1],B[1]),max(A[2],B[2]),max(A[3],B[3])]
        a["area"]+=b["area"]
    out=[]
    for p in sorted(nodes,key=lambda p:p["box"][0]):
        x,y,X,Y=p["box"]
        risk=[]
        if x==0 or X==w or y==0 or Y==h:risk.append("touches_roi_edge")
        if X-x>h*.85:risk.append("wide_cluster_unconfirmed")
        out.append({"bbox":p["box"],"risk":risk,"semantic_approved":False,"status":"candidate_manual_review"})
    return {"status":"candidate_manual_review","proposals":out}
