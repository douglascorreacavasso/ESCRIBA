"""Bounded supervised synthetic glyph experiment, no real manuscript or HTR claim."""
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
import hashlib
LABELS=('loop','arch','cross','hook')
def glyph(label,rng,style):
    # Four invented glyph families; held-out style and random seeds independent.
    im=Image.new('L',(48,48),255);d=ImageDraw.Draw(im)
    t=np.linspace(0,1,24)
    if label==0:
        theta=t*2*np.pi;pts=np.column_stack((24+10*np.cos(theta),24+14*np.sin(theta)))
    elif label==1:pts=np.column_stack((11+26*t,34-23*np.sin(np.pi*t)))
    elif label==2:pts=np.column_stack((12+24*t,10+26*t))
    else:pts=np.column_stack((13+23*t,13+23*t*t))
    # Two independent strokes for cross and hook, no text font.
    tilt=style[0]+rng.uniform(-.12,.12);shift=rng.uniform(-3,3,2);scale=style[1]*rng.uniform(.85,1.15)
    def transform(p):
        p=(p-24)*scale; x=p[:,0]+tilt*p[:,1]+24+shift[0];y=p[:,1]+24+shift[1]
        return list(map(tuple,np.column_stack((x,y)).round().astype(int)))
    width=int(rng.integers(2,5));d.line(transform(pts),fill=0,width=width,joint='curve')
    if label==2:d.line(transform(np.column_stack((36-24*t,10+26*t))),fill=0,width=width)
    if label==3:d.arc((8,8,22,27),85,270,fill=0,width=width)
    return im.filter(ImageFilter.GaussianBlur(float(rng.uniform(0,.65))))
def feat(im):
    a=1-np.asarray(im.resize((16,16),Image.Resampling.BILINEAR),dtype=np.float32)/255
    f=a.reshape(-1);return f/max(float(np.linalg.norm(f)),1e-8)
def dataset(seed,per,style):
    rng=np.random.default_rng(seed);xs=[];ys=[];hashes=[]
    for i in range(len(LABELS)):
        for _ in range(per):
            im=glyph(i,rng,style);xs.append(feat(im));ys.append(i);hashes.append(hashlib.sha256(im.tobytes()).hexdigest())
    return np.array(xs),np.array(ys),hashes
def predict(X,W,b):return np.argmax(X@W+b,axis=1)
def experiment():
    tr,y,a=dataset(14001,60,(.00,1.0));dev,yd,b=dataset(14002,16,(.12,.97));ho,yh,c=dataset(14003,24,(-.20,1.10))
    if set(a)&set(b) or set(a)&set(c) or set(b)&set(c):raise ValueError('fixture collision')
    cent=np.vstack([tr[y==i].mean(axis=0) for i in range(4)])
    baseline=lambda X:np.argmin(((X[:,None,:]-cent[None,:,:])**2).sum(axis=2),axis=1)
    target=np.eye(4)[y];W=np.zeros((256,4));bias=np.zeros(4);best=None
    for n in range(301):
        z=tr@W+bias;z-=z.max(axis=1,keepdims=True);pr=np.exp(z);pr/=pr.sum(axis=1,keepdims=True)
        g=(pr-target)/len(tr);W-=.8*(tr.T@g+.0005*W);bias-=.8*g.sum(axis=0)
        if n in (50,100,150,200,250,300):
            score=float((predict(dev,W,bias)==yd).mean())
            if best is None or score>best[0]:best=(score,n,W.copy(),bias.copy())
    score,n,W,bias=best;pred=predict(ho,W,bias);base=baseline(ho);accuracy=float((pred==yh).mean());ba=float((base==yh).mean())
    cm=np.zeros((4,4),int)
    for t,s in zip(yh,pred):cm[t,s]+=1
    report={'scope':'invented synthetic glyph families only','train':len(y),'dev':len(yd),'holdout':len(yh),'source_hash_disjoint':True,'heldout_style':[-.20,1.10],'baseline':'nearest centroid','baseline_holdout':ba,'model':'supervised linear softmax trained from zeros by gradient descent','dev_best':score,'epochs_selected_dev':n,'holdout_accuracy':accuracy,'holdout_confusion':cm.tolist(),'gain_pp':100*(accuracy-ba),'majority_accuracy':.25,'passes_synthetic_gate':bool(accuracy>=.85 and accuracy>=ba+.03),'no_real_htr':True}
    return report,W,bias,cent
