"""Adaptive open-script geometry candidate. Proposes graphic regions only, never reads a sign."""
import cv2,numpy as np,math
def propose(im,threshold=.18,gap_ratio=.13,join_vertical=.23):
    if im.ndim!=3 or len(im.shape)!=3 or min(im.shape[:2])<24:raise ValueError('bad image')
    h,w=im.shape[:2];g=im.max(axis=2).astype(np.uint8)
    k=max(11,min(51,(int(min(h,w)*.14)//2)*2+1))
    bg=cv2.morphologyEx(g,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(k,k)))
    darkness=(bg.astype(np.float32)-g)/np.maximum(bg,40)
    raw=(darkness>=threshold).astype(np.uint8)
    # Remove long, near-horizontal ruling without sacrificing columns of tall intersecting ink.
    horiz=cv2.morphologyEx(raw,cv2.MORPH_OPEN,np.ones((1,max(18,int(w*.14))),np.uint8))
    vertical=cv2.morphologyEx(raw,cv2.MORPH_OPEN,np.ones((3,1),np.uint8))
    raw[(horiz>0)&(vertical==0)]=0
    # Detect dense radial / large geometric outlines; abstain entire ambiguous region.
    ll=cv2.HoughLinesP((raw*255),1,np.pi/180,30,minLineLength=max(20,int(min(h,w)*.20)),maxLineGap=10)
    angles=[]
    if ll is not None:
        for x,y,X,Y in ll[:,0]:
            angle=math.degrees(math.atan2(int(Y-y),int(X-x)))%180
            if 15<angle<165:angles.append(angle)
    n,labels,st,cent=cv2.connectedComponentsWithStats(raw,8)
    large=sum(1 for x,y,a,b,p in st[1:] if a>.35*w and b>.56*h)
    if large or (h/w>.3 and len(angles)>=8 and max(angles)-min(angles)>65):
        return {'status':'abstain_diagram_or_complex','proposals':[],'line_count':0,'mask_nontext':True}
    sizes=[int(b) for x,y,a,b,p in st[1:] if p>=8 and a>=2 and b>=5 and b<.9*h and a<.6*w]
    if not sizes:return {'status':'abstain_no_ink','proposals':[],'line_count':0,'mask_nontext':False}
    scale=max(12,float(np.percentile(sizes,80)))
    boxes=[]
    for x,y,a,b,p in st[1:]:
        if p<max(3,scale*.07) or b<2 or a<2:continue
        if a>3*scale and b<.12*scale:continue
        if b>3.5*scale or a>5*scale:continue
        boxes.append({'box':[int(x),int(y),int(x+a),int(y+b)],'area':int(p),'parts':1})
    # Merge detached parts adaptively. More than one potential main body remains ambiguous.
    def merge(a,b):
        A=a['box'];B=b['box'];gx=max(0,max(A[0],B[0])-min(A[2],B[2]));gy=max(0,max(A[1],B[1])-min(A[3],B[3]))
        hx=min(A[2],B[2])-max(A[0],B[0]);hy=min(A[3],B[3])-max(A[1],B[1])
        wa=A[2]-A[0];wb=B[2]-B[0];ha=A[3]-A[1];hb=B[3]-B[1]
        unionw=max(A[2],B[2])-min(A[0],B[0]);unionh=max(A[3],B[3])-min(A[1],B[1])
        if unionw>1.65*scale or unionh>1.7*scale:return None
        near_detached=(hx>0 and gy<=scale*join_vertical and (min(ha,hb)<.6*scale or min(a['area'],b['area'])<max(a['area'],b['area'])*.30))
        near_side=(hy>min(ha,hb)*.25 and gx<=scale*gap_ratio and (min(ha,hb)<.7*scale or min(wa,wb)<.28*scale))
        if near_detached or near_side:return (gy+gx)/scale
        return None
    for _ in range(len(boxes)):
        best=None
        for i,a in enumerate(boxes):
            for j in range(i+1,len(boxes)):
                d=merge(a,boxes[j])
                if d is not None and (best is None or d<best[0]):best=(d,i,j)
        if best is None:break
        _,i,j=best;a=boxes[i];b=boxes.pop(j);A=a['box'];B=b['box']
        a['box']=[min(A[0],B[0]),min(A[1],B[1]),max(A[2],B[2]),max(A[3],B[3])]
        a['area']+=b['area'];a['parts']+=b['parts']
    kept=[a for a in boxes if a['box'][3]-a['box'][1]>=.35*scale and a['area']>=max(8,scale*.5)]
    # Group rows by vertically overlapping boxes and center alignment, without merging their content.
    lines=[]
    for q in sorted(kept,key=lambda a:(a['box'][1]+a['box'][3])/2):
        cy=(q['box'][1]+q['box'][3])/2
        best=min(range(len(lines)),key=lambda i:abs(lines[i]['cy']-cy),default=None)
        if best is None or abs(lines[best]['cy']-cy)>.65*scale:lines.append({'cy':cy,'boxes':[q]})
        else:
            t=lines[best];t['boxes'].append(q);t['cy']=float(np.median([(x['box'][1]+x['box'][3])/2 for x in t['boxes']]))
    output=[]
    for i,line in enumerate(lines):
        for q in sorted(line['boxes'],key=lambda a:a['box'][0]):
            x,y,X,Y=q['box']
            # reflection and edge risk are explicit uncertainty, never auto-approve.
            roi=im[y:Y,x:X];bright=((roi.min(axis=2)>225)&(roi.max(axis=2)-roi.min(axis=2)<20)).mean()
            risk=[]
            if bright>.08:risk.append('specular_reflection')
            if x<=1 or y<=1 or X>=w-1 or Y>=h-1:risk.append('touches_roi_edge')
            if q['parts']>3:risk.append('compound_unconfirmed')
            output.append({'bbox':q['box'],'line':i,'parts':q['parts'],'risk':risk,'semantic_approved':False,'status':'candidate_manual_review'})
    return {'status':'candidate_manual_review','proposals':output,'line_count':len(lines),'scale':scale,'mask_nontext':False}
