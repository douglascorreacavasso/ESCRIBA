"""R21: project-scoped reversible paper textures and independent writing profiles."""
from pathlib import Path
from .projeto_revisao import key,digest
from .r13_project import read,write_new,now
import uuid, os, json
import numpy as np
import cv2
from PIL import Image, ImageEnhance, ImageFilter

def ink_and_ruling(image, threshold=20, separate_ruling=True):
    a=np.array(image.convert('RGB'))
    gray=cv2.cvtColor(a,cv2.COLOR_RGB2GRAY)
    window=max(3,min(63,(min(gray.shape)//12)|1))
    surface=cv2.morphologyEx(gray,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(window,window)))
    local=(surface.astype(np.int16)-gray.astype(np.int16))>=int(threshold)
    dark=gray.astype(np.int16)<(float(np.percentile(gray,75))-max(28,2*int(threshold)))
    mask=(local|dark).astype(np.uint8)*255
    ruling=np.zeros_like(mask)
    if separate_ruling:
        span=max(9,gray.shape[1]//7)
        ruling=cv2.morphologyEx(mask,cv2.MORPH_OPEN,np.ones((1,span),np.uint8))
        mask=cv2.bitwise_or(mask,ruling)
    return Image.fromarray(mask),Image.fromarray(ruling)

def extract_texture(image, mask, ruling=None, preserve_ruling=True, radius=3):
    a=np.array(image.convert('RGB'));m=np.array(mask.convert('L'))
    if a.shape[:2]!=m.shape:raise ValueError('Máscara e imagem com dimensões diferentes.')
    if ruling is not None and preserve_ruling:
        m=cv2.bitwise_and(m,cv2.bitwise_not(np.array(ruling.convert('L'))))
    m=cv2.dilate((m>0).astype(np.uint8)*255,np.ones((3,3),np.uint8))
    if np.count_nonzero(m)>m.size*.65:raise ValueError('Máscara cobre demais: confira manualmente.')
    out=cv2.inpaint(a,m,float(radius),cv2.INPAINT_TELEA) if np.any(m) else a.copy()
    return Image.fromarray(out),Image.fromarray(m)

def adjust_texture(image, brightness=1, contrast=1, saturation=1, temperature=0, noise=0):
    result=ImageEnhance.Brightness(image).enhance(float(brightness))
    result=ImageEnhance.Contrast(result).enhance(float(contrast))
    result=ImageEnhance.Color(result).enhance(float(saturation))
    a=np.array(result).astype(np.int16);a[:,:,0]+=int(temperature);a[:,:,2]-=int(temperature)
    result=Image.fromarray(np.clip(a,0,255).astype(np.uint8))
    return result.filter(ImageFilter.MedianFilter(3)) if noise else result

class R21Store:
    def __init__(self,root,namespace):
        self.namespace=namespace;self.root=Path(root)/'ESCRIBA_R21'/key(namespace)
    def profiles(self):
        return read(self.root/'profiles.json',{'namespace':self.namespace,'profiles':[],'cross_profiles':False})
    def set_profiles(self,profiles,page_ids,cross=False):
        known=set(page_ids);seen=set();ids=set()
        for p in profiles:
            if not p.get('name','').strip() or not p.get('id') or p['id'] in ids:raise ValueError('Nome e ID únicos por perfil.')
            ids.add(p['id']); assigned=p.get('pages',[])
            if not assigned or len(assigned)!=len(set(assigned)) or not set(assigned)<=known:raise ValueError('Seleção de páginas inválida.')
            if seen&set(assigned):raise ValueError('Uma página não pode pertencer a dois perfis.')
            seen.update(assigned)
        record={'namespace':self.namespace,'profiles':profiles,'cross_profiles':bool(cross),'updated':now()}
        write_new(self.root/'profiles.json',record);return record
    def save_texture(self,page,source,image,mask,ruling,params):
        if digest(source['path'])!=source['sha']:raise ValueError('Origem alterada.')
        root=self.root/'textures'/key(page)/uuid.uuid4().hex;root.mkdir(parents=True)
        paths={}
        for name,im in [('texture',image),('mask',mask),('ruling',ruling)]:
            path=root/(name+'.png');im.save(path);paths[name]={'file':path.name,'sha256':digest(path)}
        record={'namespace':self.namespace,'page':page,'source_sha256':source['sha'],'created':now(),'dimensions':list(image.size),'estimated_pixels':int(np.count_nonzero(np.asarray(mask))),'params':params,'files':paths,'human_validated':False}
        write_new(root/'receipt.json',record);return root,record
    def latest_texture(self,page,sha):
        records=[]
        for f in (self.root/'textures'/key(page)).glob('*/receipt.json'):
            try:
                r=read(f,{})
                if r.get('source_sha256')!=sha or r.get('page')!=page:continue
                p=f.parent/r['files']['texture']['file']
                if digest(p)!=r['files']['texture']['sha256']:continue
                records.append((r['created'],p,r))
            except (OSError,ValueError,KeyError):continue
        return max(records,key=lambda r:r[0]) if records else None

