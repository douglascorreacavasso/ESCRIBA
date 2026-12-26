"""Local digit exemplar classifier. Learns only OCR region confirmed/corrected by user.
No fabricated accuracy or network claim. Predictions are labels to review, never seals.
"""
from pathlib import Path
import hashlib,json,uuid,os
import numpy as np
from PIL import Image,ImageOps

def _atomic(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_suffix('.'+uuid.uuid4().hex+'.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False),encoding='utf8');os.replace(tmp,path)
def _otsu(g):
    hist=np.bincount(g.ravel(),minlength=256).astype(float);p=hist/max(1,hist.sum());w=np.cumsum(p);u=np.cumsum(np.arange(256)*p);total=u[-1]
    between=(total*w-u)**2/np.maximum(w*(1-w),1e-12)
    return int(np.argmax(between))
def _glyph(mask):
    ys,xs=np.where(mask)
    if len(xs)<4:return None
    a=mask[ys.min():ys.max()+1,xs.min():xs.max()+1]
    if min(a.shape)<1:return None
    img=Image.fromarray((a*255).astype('uint8'));img.thumbnail((20,28),Image.Resampling.LANCZOS)
    # Upscale to a normalized 28px height as needed, preserving aspect ratio.
    ratio=min(20/img.width,28/img.height);img=img.resize((max(1,round(img.width*ratio)),max(1,round(img.height*ratio))),Image.Resampling.LANCZOS)
    z=Image.new('L',(24,32));z.paste(img,((24-img.width)//2,(32-img.height)//2));arr=np.asarray(z)>96
    return np.packbits(arr.ravel()).tobytes().hex()
def _distance(a,b):return (int(a,16)^int(b,16)).bit_count()/(24*32)
def _segments(image):
    g=np.asarray(ImageOps.grayscale(image).convert('L'),dtype=np.uint8)
    if min(g.shape)<5 or g.max()-int(g.min())<30:return []
    thr=_otsu(g);m=g<=thr
    if m.mean()<=.005 or m.mean()>.55:return []
    # Crop loose top/bottom before projecting; suppress isolated speckle.
    rows=np.where(m.sum(1)>=2)[0]
    if not len(rows):return []
    m=m[rows.min():rows.max()+1];cols=np.flatnonzero(m.sum(0)>=max(1,int(m.shape[0]*.025)))
    groups=[]
    for x in cols:
        if groups and x<=groups[-1][1]+2:groups[-1][1]=int(x)
        else:groups.append([int(x),int(x)])
    feats=[]
    for a,b in groups:
        patch=m[:,a:b+1]
        if patch.sum()<max(4,m.shape[0]*.16):continue
        v=_glyph(patch)
        if v:feats.append(v)
    return feats if 1<=len(feats)<=3 else []

class FeedbackDigitModel:
    def __init__(self,folder):self.path=Path(folder)/'digit_exemplars.json';self.examples=json.loads(self.path.read_text()) if self.path.exists() else []
    def learn(self,im,number,evidence_id):
        label=str(number);features=_segments(im)
        if not label.isdigit() or len(features)!=len(label) or not evidence_id:return {'learned':0,'reason':'recorte e quantidade de dígitos não conferem'}
        known={(x['feature'],x['label'],x['evidence']) for x in self.examples};added=0
        for f,l in zip(features,label):
            key=(f,l,evidence_id)
            if key not in known:self.examples.append({'feature':f,'label':l,'evidence':evidence_id});added+=1
        if added:_atomic(self.path,self.examples)
        return {'learned':added,'method':'exemplares locais de dígitos segmentados','total_examples':len(self.examples),'network_trained':False}
    def predict(self,im):
        features=_segments(im);pred=[];evidence=[]
        if not features:return None
        for f in features:
            by={}
            for x in self.examples:
                d=_distance(f,x['feature']);old=by.get(x['label'])
                if old is None or d<old[0]:by[x['label']]=(d,x['evidence'])
            if not by:return None
            v=sorted((d,l,i) for l,(d,i) in by.items());d,l,i=v[0]
            if len(v)==1 and d>.005:return None
            if d>.10 or (len(v)>1 and v[1][0]-d<.018):return None
            pred.append(l);evidence.append({'label':l,'distance_hamming':d,'example':i})
        number=int(''.join(pred));return {'value':number,'method':'exemplares locais — hipótese','evidence':evidence}
