"""R21 media-to-face workbench. Evidence first: candidates are never inventory seals.
Optional OpenCV or FFmpeg; optional Tesseract. No remote services, no source writes.
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import hashlib, json, io, os, math, subprocess, shutil, threading, uuid, time, queue, re
from datetime import datetime, timezone
from PIL import Image, ImageOps, ImageFilter, ImageDraw, ImageTk
import numpy as np
try:
    from .r21_mining_feedback import FeedbackDigitModel
except ImportError:
    from r21_mining_feedback import FeedbackDigitModel
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

MEDIA={'.mp4','.m4v','.avi','.mov','.mkv','.webm','.wmv','.mpeg','.mpg'}
PHOTOS={'.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff'}

def utc(): return datetime.now(timezone.utc).isoformat()
def sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()
def _hex(s): return hashlib.sha256(str(s).encode('utf8')).hexdigest()
def _atomic_json(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name('.'+path.name+'.'+uuid.uuid4().hex+'.tmp')
    with open(temp,'x',encoding='utf8') as f:
        json.dump(obj,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
    os.replace(temp,path)
def _hash_image(im):
    im=im.convert('RGB');return hashlib.sha256(str(im.size).encode()+im.tobytes()).hexdigest()
def _dhash(im):
    v=np.asarray(ImageOps.grayscale(im).resize((17,16),Image.Resampling.LANCZOS),dtype=np.int16)
    bits=(v[:,1:]>v[:,:-1]).ravel();return np.packbits(bits).tobytes().hex()
def _distance(a,b): return (int(a,16)^int(b,16)).bit_count()
def _gray(im):return np.asarray(ImageOps.grayscale(im),dtype=np.float32)

def sharpness(im):
    z=_gray(im.resize((max(24,min(512,im.width)),max(24,min(512,im.height)))))
    if min(z.shape)<3:return 0.
    q=-4*z[1:-1,1:-1]+z[:-2,1:-1]+z[2:,1:-1]+z[1:-1,:-2]+z[1:-1,2:]
    return float(np.var(q))

def faces_from_frame(image):
    """Return candidates with source rectangles and method; never assert actual pagination.
    Native CV contour-based quadrilateral detection if installed. Else no fabricated crop.
    A whole-frame candidate remains for operator review. Preserve both sides of spreads.
    """
    src=image.convert('RGB');w,h=src.size;out=[]
    if min(w,h)<32:return [{'box':[0,0,w,h],'method':'enquadramento manual necessário','image':src}]
    try:
        import cv2
        scale=min(1.,1200/max(w,h));tmp=np.asarray(src.resize((round(w*scale),round(h*scale))))
        gray=cv2.cvtColor(tmp,cv2.COLOR_RGB2GRAY);blur=cv2.GaussianBlur(gray,(5,5),0)
        edge=cv2.Canny(blur,40,130);edge=cv2.morphologyEx(edge,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
        contours=cv2.findContours(edge,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)[-2];rects=[]
        for c in sorted(contours,key=cv2.contourArea,reverse=True)[:80]:
            area=cv2.contourArea(c)/(tmp.shape[0]*tmp.shape[1]);
            if not .12<=area<=.96:continue
            p=cv2.approxPolyDP(c,.022*cv2.arcLength(c,True),True)
            if len(p)!=4 or not cv2.isContourConvex(p):continue
            x,y,ww,hh=cv2.boundingRect(p)
            if not .45<=ww/max(1,hh)<=1.7 or min(ww,hh)<80:continue
            box=[max(0,round(x/scale)),max(0,round(y/scale)),min(w,round((x+ww)/scale)),min(h,round((y+hh)/scale))]
            if any(_iou(box,b)>.3 for b in rects):continue
            rects.append(box)
            if len(rects)>=2:break
        if not rects:
            try:
                from .preparo import achar_folha
                q=achar_folha(cv2.cvtColor(tmp,cv2.COLOR_RGB2BGR))
                if q is not None:
                    x,y,ww,hh=cv2.boundingRect(q.astype(np.float32))
                    if .12<=ww*hh/(tmp.shape[0]*tmp.shape[1])<=.96 and .45<=ww/max(1,hh)<=1.7:
                        rects.append([max(0,round(x/scale)),max(0,round(y/scale)),min(w,round((x+ww)/scale)),min(h,round((y+hh)/scale))])
            except (ImportError,ValueError,cv2.error):pass
        # Only perspective candidates. A spread must have independent visible regions to count separately.
        for b in sorted(rects,key=lambda r:r[0]):
            crop=src.crop(b);out.append({'box':b,'method':'contorno de página (candidato)','image':crop})
    except ImportError: pass
    if not out:out=[{'box':[0,0,w,h],'method':'imagem integral — revisar enquadramento','image':src}]
    return out

def _iou(a,b):
    x=max(0,min(a[2],b[2])-max(a[0],b[0]));y=max(0,min(a[3],b[3])-max(a[1],b[1]));v=x*y
    return v/max(1,(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-v)

NUMBER_CORNERS=[('superior esquerdo',(0,0,.29,.17)),('superior direito',(.71,0,1,.17)),('inferior esquerdo',(0,.83,.29,1)),('inferior direito',(.71,.83,1,1))]
def crop_normalized(im,b):
    return im.crop(tuple(round(c*(im.width if i%2==0 else im.height)) for i,c in enumerate(b)))
def learned_suggestion(im,model,max_faces=200):
    evidence=[]
    for name,b in NUMBER_CORNERS:
        guess=model.predict(crop_normalized(im,b))
        if guess and 1<=guess['value']<=max_faces:evidence.append({'corner':name,'number':guess['value'],'box':list(b),'model_evidence':guess['evidence']})
    values={x['number'] for x in evidence}
    return {'value':next(iter(values)) if len(values)==1 else None,'method':'exemplares locais de dígitos (hipótese)','evidence':evidence}
def suggest_number(im,max_faces=200):
    """OCR restricted to plausible corners; suggestions are not confirmed labels.
    Exact number only if two corners don't contradict; no confidence synthesized.
    """
    exe=shutil.which('tesseract')
    if not exe:return {'value':None,'method':'OCR local indisponível','evidence':[]}
    w,h=im.size;found=[]
    for name,b in NUMBER_CORNERS:
        crop=im.crop(tuple(round(c*(w if i%2==0 else h)) for i,c in enumerate(b)))
        crop=ImageOps.autocontrast(ImageOps.grayscale(crop));crop.thumbnail((700,700));buf=io.BytesIO();crop.save(buf,format='PNG')
        try:
            q=subprocess.run([exe,'stdin','stdout','--psm','7','-c','tessedit_char_whitelist=0123456789'],input=buf.getvalue(),capture_output=True,timeout=8,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            s=q.stdout.decode('utf8','ignore').strip()
            if q.returncode==0 and re.fullmatch(r'[0-9]{1,3}',s) and 1<=int(s)<=max_faces:found.append({'corner':name,'number':int(s),'box':list(b)})
        except (OSError,subprocess.TimeoutExpired):continue
    values={i['number'] for i in found};return {'value':next(iter(values)) if len(values)==1 else None,'method':'OCR de cantos (hipótese)' if found else 'sem número OCR legível','evidence':found}

class VideoReader:
    """Bounded local per-frame reader. Seekable. Decode only selected sample times."""
    def __init__(self,path):
        self.path=Path(path);self.cap=None;self._cv=None;self.ffmpeg=shutil.which('ffmpeg')
        try:
            import cv2
            cv2.setNumThreads(1);self._cv=cv2;cap=cv2.VideoCapture(str(path))
            if cap.isOpened():
                fps=float(cap.get(cv2.CAP_PROP_FPS));frames=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                if fps>0 and frames>0:self.cap=cap;self.fps=fps;self.frames=frames;self.duration=frames/fps;return
            cap.release()
        except ImportError:pass
        ffprobe=shutil.which('ffprobe');self.ffmpeg=shutil.which('ffmpeg')
        if not ffprobe or not self.ffmpeg:raise RuntimeError('Leitura de vídeo indisponível: OpenCV ou FFmpeg/ffprobe necessários.')
        p=subprocess.run([ffprobe,'-v','error','-select_streams','v:0','-show_entries','stream=avg_frame_rate,duration,nb_frames:format=duration','-of','json',str(path)],capture_output=True,timeout=15,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0));d=json.loads(p.stdout);s=d['streams'][0]
        n,k=s.get('avg_frame_rate','0/1').split('/');self.fps=float(n)/float(k);self.duration=float(s.get('duration') or d['format']['duration']);self.frames=int(self.duration*self.fps)
        if self.duration<=0 or self.fps<=0:raise ValueError('Duração ou taxa de vídeo inválida.')
    def get(self,seconds):
        seconds=max(0.,min(float(seconds),max(0.,self.duration-1/self.fps)))
        if self.cap is not None:
            self.cap.set(self._cv.CAP_PROP_POS_MSEC,seconds*1000);ok,z=self.cap.read()
            if ok:return Image.fromarray(self._cv.cvtColor(z,self._cv.COLOR_BGR2RGB))
            if not self.ffmpeg:raise RuntimeError('Fotograma ilegível; FFmpeg indisponível.')
        p=subprocess.run([self.ffmpeg,'-v','error','-threads','1','-ss',f'{seconds:.6f}','-i',str(self.path),'-frames:v','1','-f','image2pipe','-vcodec','png','-threads','1','-'],capture_output=True,timeout=25,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        with Image.open(io.BytesIO(p.stdout)) as im:return im.convert('RGB')
    def close(self):
        if self.cap is not None:self.cap.release();self.cap=None

class MiningStore:
    """Project-scoped atomic journal, exact provenance and 1..N inventory.
    Current state references immutable per-event receipts; no generated source pages.
    """
    def __init__(self,root):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.state_path=self.root/'mining-state.json';self.lock=threading.RLock()
        if self.state_path.exists():
            self.state=json.loads(self.state_path.read_text(encoding='utf8'))
            if self.state.get('schema')!=1:raise ValueError('Versão de mineração desconhecida.')
        else:
            self.state={'schema':1,'session':uuid.uuid4().hex,'expected_leaves':100,'expected_faces':200,'sources':{},'candidates':{},'feedback':[],'checkpoint':{},'updated':utc()};self.save()
    def save(self):
        self.state['updated']=utc();_atomic_json(self.state_path,self.state)
    def book_config(self):
        z=dict(self.state.get('book_config') or {'kind':'paginado','leaves':self.state['expected_leaves'],'width_mm':None,'height_mm':None,'numbering':'faces'})
        z.setdefault('title','');z.setdefault('special_surfaces',[]);return z
    @staticmethod
    def extra_surfaces():
        return [{'id':k,'name':name,'note':'','capture_status':'nao_verificada'} for k,name in [('capa-frente','Capa anterior (externa)'),('capa-frente-interna','Contracapa interna anterior'),('folha-inicial-frente','Folha inicial sem número — frente'),('folha-inicial-verso','Folha inicial sem número — verso'),('folha-final-frente','Folha final sem número — frente'),('folha-final-verso','Folha final sem número — verso'),('capa-final-interna','Capa posterior (interna)'),('capa-final-externa','Capa posterior (externa)'),('lombada','Lombada')]]
    def set_special_surfaces(self,enabled=True):
        with self.lock:
            config=self.book_config();old=config['special_surfaces']
            if not enabled and (any(r.get('special_surface_id') for r in self.state['candidates'].values()) or any(x.get('id','').startswith('extra-') for x in old)):raise ValueError('Há superfícies já vinculadas. Preserve o cadastro.')
            config['special_surfaces']=(old or self.extra_surfaces()) if enabled else []
            self.state['book_config']=config;self.save();return config
    def add_special_page(self):
        """One additional unnumbered face; never changes the numbered inventory."""
        with self.lock:
            config=self.book_config();surfaces=list(config['special_surfaces'])
            n=1
            ids={x['id'] for x in surfaces}
            while f'extra-{n:04d}' in ids:n+=1
            surface={'id':f'extra-{n:04d}','name':f'Página extra {n:02d}','note':'','capture_status':'nao_verificada'}
            surfaces.append(surface);config['special_surfaces']=surfaces
            _atomic_json(self.root/'surface-feedback'/(uuid.uuid4().hex+'.json'),{'surface':surface,'at':utc(),'kind':'additional_unnumbered_page'})
            self.state['book_config']=config;self.save();return surface
    def attach_special_photo(self,surface_id,path):
        p=Path(path).resolve(strict=True)
        if p.suffix.lower() not in PHOTOS:raise ValueError('Escolha uma fotografia.')
        with Image.open(p) as f:im=ImageOps.exif_transpose(f).convert('RGB')
        if surface_id not in {x['id'] for x in self.book_config()['special_surfaces']}:raise ValueError('Superfície não cadastrada.')
        sid=self.source(p);cid,_=self.add(sid,0.,im,[0,0,im.width,im.height],'foto_extra_manual')
        self.review_special(cid,surface_id);return cid
    def save_surface_note(self,surface_id,note):
        with self.lock:
            config=self.book_config();surface=next((x for x in config['special_surfaces'] if x['id']==surface_id),None)
            if surface is None:raise ValueError('Selecione uma superfície especial.')
            old=surface['note'];surface['note']=str(note).strip()[:1000]
            _atomic_json(self.root/'surface-feedback'/(uuid.uuid4().hex+'.json'),{'surface':surface_id,'old':old,'note':surface['note'],'at':utc(),'kind':'author_description_not_capture_confirmation'})
            self.state['book_config']=config;self.save()
    def review_special(self,cid,surface_id):
        with self.lock:
            config=self.book_config()
            if surface_id not in {x['id'] for x in config['special_surfaces']}:raise ValueError('Superfície não cadastrada.')
            r=self.state['candidates'][cid];self.verify_source(r['source'])
            if sha256(self.root/r['image'])!=r['image_sha256']:raise ValueError('Recorte alterado.')
            if r.get('status') in ('discard','illegible') or r.get('capture_quality')=='recapturar':raise ValueError('Escolha uma captura utilizável.')
            if r.get('special_surface_id') not in (None,surface_id):raise ValueError('Esta imagem já está vinculada a outra superfície.')
            if r.get('number') is not None:raise ValueError('Remova a identificação numérica antes de vincular a superfície.')
            event={'id':uuid.uuid4().hex,'candidate':cid,'source_sha256':r['source'],'crop_sha256':r['image_sha256'],'surface':surface_id,'old':r.get('special_surface_id'),'at':utc(),'kind':'special_surface_manual_identification'}
            _atomic_json(self.root/'surface-feedback'/(event['id']+'.json'),event)
            r.update(status='special',special_surface_id=surface_id,number=None,leaf=None,side=None);self.save();return event
    def record_annotation(self,cid,kind,points):
        from .r23_annotations import normalize
        points,box=normalize(kind,points)
        with self.lock:
            r=self.state['candidates'][cid];self.verify_source(r['source'])
            if sha256(self.root/r['image'])!=r['image_sha256']:raise ValueError('Recorte alterado.')
            event={'id':uuid.uuid4().hex,'candidate':cid,'kind':kind,'points':points,'box':box,'source_sha256':r['source'],'crop_sha256':r['image_sha256'],'seconds':r['seconds'],'at':utc(),'scope':'author_annotation_exemplar_not_confirmed_identity'}
            _atomic_json(self.root/'annotation-feedback'/(event['id']+'.json'),event);r.setdefault('annotations',[]).append(event)
            if kind=='numeral':r['manual_digit_box']=box
            self.save();return event
    def read_marked_numeral(self,cid,box):
        # Only the region the user marked, never the rest of the page.
        with self.lock:
            r=self.state['candidates'][cid];self.verify_source(r['source']);p=self.root/r['image']
            if sha256(p)!=r['image_sha256']:raise ValueError('Recorte alterado.')
            with Image.open(p) as im:crop=crop_normalized(im.convert('RGB'),box)
        limit=self.state['expected_leaves'] if self.book_config()['numbering']=='folios' else self.state['expected_faces']
        guesses=[];exe=shutil.which('tesseract')
        if exe:
            buf=io.BytesIO();ImageOps.autocontrast(ImageOps.grayscale(crop)).save(buf,format='PNG')
            try:
                out=subprocess.run([exe,'stdin','stdout','--psm','7','-c','tessedit_char_whitelist=0123456789'],input=buf.getvalue(),capture_output=True,timeout=5,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
                v=out.stdout.decode('utf8','ignore').strip()
                if out.returncode==0 and re.fullmatch(r'[0-9]{1,4}',v) and 1<=int(v)<=limit:guesses.append(int(v))
            except (OSError,subprocess.TimeoutExpired):pass
        learned=FeedbackDigitModel(self.root/('ml-folios' if self.book_config()['numbering']=='folios' else 'ml')).predict(crop)
        if learned and 1<=learned['value']<=limit:guesses.append(learned['value'])
        return next(iter(set(guesses))) if len(set(guesses))==1 else None
    def configure_book(self,kind,leaves,width_mm,height_mm,numbering,title=None):
        if numbering not in ('faces','folios') or isinstance(leaves,bool) or not isinstance(leaves,int) or not 1<=leaves<=10000:raise ValueError('Informe a quantidade de folhas e o tipo de numeração.')
        if not all(isinstance(x,(int,float)) and not isinstance(x,bool) and math.isfinite(x) and 1<=x<=2000 for x in (width_mm,height_mm)):raise ValueError('Dimensões inválidas.')
        with self.lock:
            if leaves!=self.state['expected_leaves'] and (self.state['feedback'] or any(r.get('number') for r in self.state['candidates'].values())):raise ValueError('Há revisões registradas; não altere a quantidade de folhas sem uma migração.')
            if any(r.get('range') and r['range']['last_leaf']>leaves for r in self.state['sources'].values()):raise ValueError('Há um intervalo registrado fora do tamanho proposto.')
            old=self.book_config()
            config={**old,'kind':str(kind).strip(),'leaves':leaves,'width_mm':float(width_mm),'height_mm':float(height_mm),'numbering':numbering,'title':str(title).strip()[:160] if title is not None else old.get('title','')}
            event={'at':utc(),'old':old,'new':config,'kind':'book_config'}
            _atomic_json(self.root/'book-config-events'/(uuid.uuid4().hex+'.json'),event)
            if old['numbering']!=numbering:
                for r in self.state['candidates'].values():
                    if r.get('status') in ('confirmed','additional') and r.get('number') is not None:
                        r['identity_needs_review']=True
            self.state.update(book_config=config,expected_leaves=leaves,expected_faces=2*leaves);self.save();return config
    def face_id(self,leaf,side):
        if isinstance(leaf,bool) or not isinstance(leaf,int) or not 1<=leaf<=self.state['expected_leaves'] or side not in ('frente','verso'):raise ValueError('Informe uma folha válida e escolha Frente ou Verso.')
        return 2*leaf-1+(side=='verso')
    def face_label(self,number):
        if not isinstance(number,int) or not 1<=number<=self.state['expected_faces']:return 'Sem identificação'
        return f'Folha {(number+1)//2:02d} · '+('Frente' if number%2 else 'Verso') if self.book_config()['numbering']=='folios' else f'Face {number:02d}'
    def format_candidate(self,r):
        if r.get('special_surface_id'):return 'Superfície: '+next((x['name'] for x in self.book_config()['special_surfaces'] if x['id']==r['special_surface_id']),r['special_surface_id'])
        if r.get('identity_needs_review'):return f"Identificação antiga {r.get('number')} — revisar"
        if r.get('number'):return self.face_label(r['number'])
        n=r.get('ocr',{}).get('value')
        return ('Numeral '+str(n)+'?') if n else 'A identificar'
    def short_candidate(self,r):
        if r.get('identity_needs_review'):return 'Rever identidade'
        if r.get('number') and self.book_config()['numbering']=='folios':return f"F{r['leaf']:02d} • {r['side']}"
        if r.get('number'):return f"Face {r['number']:02d}"
        n=r.get('ocr',{}).get('value')
        return f"OCR {n}?" if n else 'A identificar'
    def source_range_hint(self,source_id):
        name=Path(self.state['sources'][source_id]['name']).stem
        m=re.fullmatch(r'(?i)\s*(?:(?:p[aá]ginas?|folhas?)\s+)?(\d{1,4})\s*(?:a|até|[-–])\s*(\d{1,4})\s*',name)
        if m:
            lo,hi=map(int,m.groups())
            if 1<=lo<=hi<=self.state['expected_leaves']:return (lo,hi)
        return None
    def set_source_range(self,sid,first_leaf,last_leaf,first_side,last_side,expected_visible,visibility_confirmed):
        lo=self.face_id(first_leaf,first_side);hi=self.face_id(last_leaf,last_side)
        if hi<lo or isinstance(expected_visible,bool) or not isinstance(expected_visible,int) or not 0<=expected_visible<=hi-lo+1:raise ValueError('Intervalo ou quantidade de faces inválidos.')
        if visibility_confirmed and expected_visible<1:raise ValueError('Informe quantas faces você verificou que estão visíveis.')
        with self.lock:
            row=self.state['sources'][sid];new={'first_leaf':first_leaf,'last_leaf':last_leaf,'first_side':first_side,'last_side':last_side,'first':lo,'last':hi,'expected_visible_faces':expected_visible,'visibility_confirmed':bool(visibility_confirmed)}
            _atomic_json(self.root/'source-range-events'/(uuid.uuid4().hex+'.json'),{'source':sid,'old':row.get('range'),'new':new,'at':utc()})
            row['range']=new;self.save();return new
    def source_report(self,sid):
        with self.lock:
            rows=[r for r in self.state['candidates'].values() if r['source']==sid]
            valid=set(self.accounting()['confirmed_numbers'])
            conf={r['number'] for r in rows if r['status'] in ('confirmed','additional') and not r.get('identity_needs_review') and r['number'] in valid}
            rng=self.state['sources'][sid].get('range')
            within=conf & set(range(rng['first'],rng['last']+1)) if rng else conf
            out={'candidates':len(rows),'confirmed':len(within),'pending':sum(r['status'] in ('pending','duplicate') or r.get('identity_needs_review',False) for r in rows),'out_of_range':len(conf-within),'range':rng,'eligible_unique_images':len({r['pixel_sha256'] for r in rows if r['status'] not in ('discard','illegible','special') and r.get('capture_quality')!='recapturar'})}
            if rng:
                out['unconfirmed_in_range']=sorted(set(range(rng['first'],rng['last']+1))-within)
                out['missing_count']=max(0,rng['expected_visible_faces']-len(within))
                out['needs_reanalysis']=bool(rng['visibility_confirmed'] and out['missing_count']);out['automatic_retry_justified']=bool(out['needs_reanalysis'] and out['eligible_unique_images']<rng['expected_visible_faces'])
            return out
    def quality_review(self,cid,quality):
        if quality not in ('nitida','recapturar','incerta'):raise ValueError('Qualidade inválida.')
        with self.lock:
            r=self.state['candidates'][cid];self.verify_source(r['source'])
            if sha256(self.root/r['image'])!=r['image_sha256']:raise ValueError('Recorte alterado.')
            e={'id':uuid.uuid4().hex,'source':r['source'],'candidate':cid,'crop_sha256':r['image_sha256'],'old':r.get('capture_quality'),'quality':quality,'at':utc(),'scope':'qualidade da captura, não identidade da face'}
            _atomic_json(self.root/'quality-feedback'/(e['id']+'.json'),e);r['capture_quality']=quality;self.save();return e
    def review_face(self,cid,action,leaf=None,side=None,digit_box=None):
        number=self.face_id(leaf,side) if action in ('confirm','correct') else None
        return self.review(cid,action,number,digit_box=digit_box or self.state['candidates'][cid].get('manual_digit_box'),printed_number=leaf if side=='frente' else None,explicit_folio=True)
    def source(self,path,allow_native_capture=False):
        p=Path(path).resolve(strict=True)
        if p.suffix.lower() not in MEDIA|PHOTOS and not (allow_native_capture and p.suffix.lower()=='.bin'):raise ValueError('Formato de mídia não suportado.')
        if not p.is_file():raise ValueError('Escolha um arquivo.')
        st=p.stat();s=sha256(p)
        with self.lock:
            saved=self.state['sources'].get(s)
            if not saved:self.state['sources'][s]={'path':str(p),'name':p.name,'sha256':s,'size':st.st_size,'mtime_ns':st.st_mtime_ns,'kind':'video' if p.suffix.lower() in MEDIA else 'photo','added':utc()};self.save()
        return s
    def verify_source(self,source_id):
        row=self.state['sources'][source_id];p=Path(row['path']);st=p.stat()
        if st.st_size!=row['size'] or st.st_mtime_ns!=row['mtime_ns']:
            if sha256(p)!=row['sha256']:raise ValueError('Fonte mudou; não reutilizar as evidências.')
        return p
    def add(self,source_id,timecode,im,box,method,number=None,detect_number=False):
        image=im.convert('RGB');pixel_hash=_hash_image(image);finger=_dhash(image);identity=_hex(json.dumps([source_id,round(float(timecode),6),box,pixel_hash]))[:32]
        with self.lock:
            if identity in self.state['candidates']:return identity,False
            rows=self.state['candidates'];exact=None;similar=[]
            for key,row in rows.items():
                if row['pixel_sha256']==pixel_hash:exact=key;break
                if _distance(row['dhash'],finger)<=9:similar.append(key)
            # Evidence grouping only: exact duplicates can be reviewed independently if context differs.
            # No candidate is counted as a unique page before a human number is recorded.
            if exact:stored=rows[exact]['image']
            else:
                stored=f'frames/{identity}.png';dst=self.root/stored;dst.parent.mkdir(parents=True,exist_ok=True);image.save(dst,format='PNG')
            ocr=number if number is not None else (suggest_number(image,self.state['expected_leaves'] if self.book_config()['numbering']=='folios' else self.state['expected_faces']) if detect_number and not exact else {'value':None,'method':'numeração a conferir','evidence':[]})
            if detect_number and not exact:
                learned=learned_suggestion(image,FeedbackDigitModel(self.root/('ml-folios' if self.book_config()['numbering']=='folios' else 'ml')),self.state['expected_leaves'] if self.book_config()['numbering']=='folios' else self.state['expected_faces'])
                if ocr['value'] is None and learned['value'] is not None:ocr=learned
                elif learned['value'] is not None and learned['value']!=ocr['value']:
                    ocr={'value':None,'method':'OCR e exemplares divergentes — revisar','evidence':ocr['evidence']+learned['evidence']}
            rec={'id':identity,'source':source_id,'seconds':float(timecode),'box':list(box),'method':method,'image':stored,'image_sha256':sha256(self.root/stored),'pixel_sha256':pixel_hash,'dhash':finger,'sharpness':sharpness(image),'exact_duplicate_of':exact,'similar_candidates':similar[:12],'status':'duplicate' if exact else 'pending','ocr':ocr,'ocr_numbering':self.book_config()['numbering'],'number':None,'leaf':None,'side':None,'created':utc()}
            rows[identity]=rec;self.save();return identity,True
    def import_reconciled(self,base,max_new=100,include_details=False,progress=lambda *_:None,stop=lambda:False):
        """Reuse the native reconciliation index by SHA, without copying its capture files.
        Every indexed group and detail remains a candidate, even if native labels exist.
        This method neither updates nor overwrites the old index.
        """
        from pathlib import PureWindowsPath
        base=Path(base).resolve();index=base/'_ESCRIBA_RETROATIVO'/'RECONCILIACAO_FACES.json'
        digest=sha256(index);data=json.loads(index.read_text(encoding='utf8'))
        refs=[(g.get('id'),g['referencia'],g.get('rotulos_candidatos',[]),'referência') for g in data['grupos']]
        if include_details:refs.extend(('DET_'+v['sha256'][:16],v,[],'detalhe sem referência') for v in data.get('detalhes_sem_referencia',[]))
        imported=0;skipped=0;errors=[]
        for i,(gid,ref,labels,kind) in enumerate(refs,1):
            if imported>=max_new or stop():break
            try:
                name=PureWindowsPath(ref['arquivo'])
                if name.is_absolute() or name.drive or '..' in name.parts:raise ValueError('Caminho inválido.')
                path=base.joinpath(*name.parts).resolve(strict=True)
                if not path.is_relative_to(base):raise ValueError('Captura fora do acervo.')
                expected=ref['sha256']
                ident=_hex(json.dumps(['native-reconciliation',expected,gid]))[:32]
                if ident in self.state['candidates']:
                    skipped+=1;continue
                if sha256(path)!=expected:raise ValueError('SHA diferente do índice.')
                sid=self.source(path,allow_native_capture=True)
                with Image.open(path) as f:im=ImageOps.exif_transpose(f).convert('RGB')
                numbers={int(str(x)) for x in labels if str(x).isdigit() and 1<=int(str(x))<=self.state['expected_faces']}
                suggestion={'value':next(iter(numbers)) if len(numbers)==1 else None,'method':'rótulo candidato do índice nativo (não confirmação)','evidence':list(labels)}
                with self.lock:
                    pixel_hash=_hash_image(im);finger=_dhash(im);exact=next((k for k,v in self.state['candidates'].items() if v['pixel_sha256']==pixel_hash),None)
                    self.state['candidates'][ident]={'id':ident,'source':sid,'seconds':0.,'box':[0,0,*im.size],'method':'índice nativo — '+kind,'image':str(path),'image_sha256':expected,'pixel_sha256':pixel_hash,'dhash':finger,'sharpness':sharpness(im),'exact_duplicate_of':exact,'similar_candidates':[],'status':'duplicate' if exact else 'pending','ocr':suggestion,'number':None,'leaf':None,'side':None,'created':utc(),'native_index_sha256':digest,'native_group_id':gid}
                    self.save()
                imported+=1;progress(i,len(refs),0.)
            except (ValueError,OSError,KeyError,TypeError) as e:errors.append({'group':gid,'reason':str(e)})
        receipt={'at':utc(),'index_sha256':digest,'total_native_groups':len(data['grupos']),'native_confirmed_reported':data.get('faces_confirmadas',0),'imported_candidates':imported,'already_indexed':skipped,'errors':errors,'scope':'candidate references only; no confirmed physical faces','native_conflicts':len(data.get('conflitos',[]))}
        _atomic_json(self.root/'imports'/(uuid.uuid4().hex+'.json'),receipt)
        return receipt

    def review(self,candidate_id,action,number=None,operator='operador local',digit_box=None,printed_number=None,explicit_folio=False):
        if self.book_config()['numbering']=='folios' and action in ('confirm','correct') and not explicit_folio:raise ValueError('Selecione folha e lado explicitamente.')
        if action not in {'confirm','correct','discard','illegible','pending'}:raise ValueError('Ação desconhecida.')
        with self.lock:
            rec=self.state['candidates'][candidate_id];source=self.verify_source(rec['source'])
            
            if sha256(self.root/rec['image'])!=rec['image_sha256']:raise ValueError('Recorte alterado; validação inválida.')
            if action in {'confirm','correct'}:
                if number is None and action=='confirm' and self.book_config()['numbering']!='folios':number=rec['ocr']['value']
                if isinstance(number,bool) or not isinstance(number,int) or not 1<=number<=self.state['expected_faces']:raise ValueError('Confirme um número entre 1 e 200.')
            else:number=None
            old={'status':rec['status'],'number':rec['number'],'special_surface_id':rec.get('special_surface_id')};rec.pop('special_surface_id',None);status='confirmed' if action in {'confirm','correct'} else ('pending' if action=='pending' else action)
            rec.update(status=status,number=number,leaf=(number+1)//2 if number else None,side=('frente' if number%2 else 'verso') if number else None,identity_needs_review=False)
            event={'id':uuid.uuid4().hex,'session':self.state['session'],'source_sha256':rec['source'],'crop_sha256':rec['image_sha256'],'candidate':candidate_id,'seconds':rec['seconds'],'old':old,'action':action,'label':number,'leaf':rec['leaf'],'side':rec['side'],'printed_number':printed_number if explicit_folio else number,'operator':operator,'at':utc(),'ml_training':'example_recorded_not_model_trained'}
            _atomic_json(self.root/'feedback'/f"{event['id']}.json",event);self.state['feedback'].append(event);self.save()
            # Learn only from a specifically selected digit crop or a single OCR region.
            if action in {'confirm','correct'} and (not explicit_folio or printed_number is not None):
                if digit_box is None and not explicit_folio:
                    boxes=[x['box'] for x in rec['ocr'].get('evidence',[]) if isinstance(x,dict) and len(x.get('box',[]))==4]
                    if len(boxes)==1:digit_box=boxes[0]
                if isinstance(digit_box,(list,tuple)) and len(digit_box)==4 and all(isinstance(v,(int,float)) and 0<=v<=1 for v in digit_box) and digit_box[0]<digit_box[2] and digit_box[1]<digit_box[3]:
                    with Image.open(self.root/rec['image']) as im:crop=crop_normalized(im,digit_box)
                    learned=FeedbackDigitModel(self.root/('ml-folios' if explicit_folio else 'ml')).learn(crop,printed_number if explicit_folio else number,event['id'])
                    _atomic_json(self.root/('ml-folios' if explicit_folio else 'ml')/'updates'/(event['id']+'.json'),{'feedback':event['id'],'box':list(digit_box),'crop_sha256':_hash_image(crop),'model_update':learned})
                    event['model_update']=learned
            return event
    def additional_photo(self,candidate_id,number):
        """Explicitly link an additional photograph to an already confirmed face."""
        with self.lock:
            confirmed=[r for r in self.state['candidates'].values() if r['status']=='confirmed' and not r.get('identity_needs_review') and r['number']==number and r['id']!=candidate_id]
            if not confirmed:raise ValueError('Confirme primeiro uma fotografia de referência da face.')
            rec=self.state['candidates'][candidate_id];self.verify_source(rec['source'])
            if sha256(self.root/rec['image'])!=rec['image_sha256']:raise ValueError('Recorte alterado; validação inválida.')
            event={'id':uuid.uuid4().hex,'session':self.state['session'],'source_sha256':rec['source'],'crop_sha256':rec['image_sha256'],'candidate':candidate_id,'seconds':rec['seconds'],'old':{'status':rec['status'],'number':rec['number']},'action':'additional','label':number,'reference':confirmed[0]['id'],'operator':'operador local','at':utc(),'ml_training':'example_recorded_not_model_trained'}
            _atomic_json(self.root/'feedback'/f"{event['id']}.json",event);rec.update(status='additional',number=number,leaf=(number+1)//2,side='frente' if number%2 else 'verso',reference=confirmed[0]['id'],identity_needs_review=False);self.state['feedback'].append(event);self.save();return event
    def checkpoint(self,source,seconds,status):
        with self.lock:self.state['checkpoint'][source]={'seconds':seconds,'status':status,'time':utc()};self.save()
    def accounting(self):
        with self.lock:
            refs={};rows=list(self.state['candidates'].values())
            for r in rows:
                if r['status']=='confirmed' and not r.get('identity_needs_review') and r['number'] is not None:refs.setdefault(r['number'],[]).append(r['id'])
            conflicts={n:ids for n,ids in refs.items() if len({self.state['candidates'][i]['pixel_sha256'] for i in ids})>1}
            # One physical image cannot be asserted to represent two different faces.
            identities={}
            for r in rows:
                if r['status']=='confirmed' and not r.get('identity_needs_review'):identities.setdefault(r['pixel_sha256'],set()).add(r['number'])
            contradictory=set(n for v in identities.values() if len(v)>1 for n in v)
            valid=sorted(set(refs)-set(conflicts)-contradictory)
            leaves={i:(2*i-1 in valid and 2*i in valid) for i in range(1,self.state['expected_leaves']+1)}
            missing=sorted(set(range(1,self.state['expected_faces']+1))-set(valid))
            quality_blocked=[n for n in valid if all(self.state['candidates'][i].get('capture_quality') in ('recapturar','incerta') for i in refs[n]) ]
            return {'expected_faces':self.state['expected_faces'],'expected_leaves':self.state['expected_leaves'],'confirmed_unique':len(valid),'complete_leaves':sum(leaves.values()),'fronts':sum(n%2==1 for n in valid),'versos':sum(n%2==0 for n in valid),'candidates':len(rows),'pending':sum(x['status']=='pending' or x.get('identity_needs_review',False) for x in rows),'exact_duplicates':sum(x['exact_duplicate_of'] is not None for x in rows),'additional_photos':sum(x['status']=='additional' for x in rows),'discarded':sum(x['status']=='discard' for x in rows),'illegible':sum(x['status']=='illegible' for x in rows),'missing':missing,'conflicts':sorted(set(conflicts)|contradictory),'confirmed_numbers':valid,'training_examples':len(self.state['feedback']),'quality_blocked':quality_blocked,'complete':not missing and not conflicts and not contradictory and not quality_blocked}
    def export_inventory(self):
        with self.lock:
            z=self.accounting()
            if not z['complete']:raise ValueError('Inventário incompleto ou com conflitos. Nenhuma exportação final.')
            validated=[];verified_sources=set()
            for n in range(1,self.state['expected_faces']+1):
                r=next(x for x in self.state['candidates'].values() if x['status']=='confirmed' and not x.get('identity_needs_review') and x['number']==n and x.get('capture_quality') not in ('recapturar','incerta'))
                if r['source'] not in verified_sources:
                    if sha256(self.verify_source(r['source']))!=r['source']:raise ValueError('Fonte divergente.')
                    verified_sources.add(r['source'])
                if sha256(self.root/r['image'])!=r['image_sha256']:raise ValueError('Recorte divergente.')
                validated.append({'number':n,'leaf':r['leaf'],'side':r['side'],'source_sha256':r['source'],'seconds':r['seconds'],'box':r['box'],'crop':r['image'],'crop_sha256':r['image_sha256'],'feedback_id':next(e['id'] for e in reversed(self.state['feedback']) if e['candidate']==r['id'] and e['action'] in {'confirm','correct'})})
            out=self.root/'validated_inventory.json';_atomic_json(out,{'schema':1,'created':utc(),'accounting':z,'faces':validated,'scope':'inventory only; native project import explicit'})
            return out
    def candidates(self):
        with self.lock:return list(self.state['candidates'].values())

@dataclass
class ScanPlan:
    step_seconds:float=1.0
    max_samples:int=1200
    ocr:bool=False
    restart_from_beginning:bool=False

class MiningScanner:
    def __init__(self,store,source,plan=None,on_progress=None):
        self.store=store;self.source=source;self.plan=plan or ScanPlan();self.on_progress=on_progress or (lambda *_:None);self.stop=threading.Event();self.paused=threading.Event()
        self.cain_fallback=None
    def extract_faces(self,image):
        normal=faces_from_frame(image)
        if len(normal)!=1 or normal[0]['box']!=[0,0,*image.size]:return normal
        try:
            if self.cain_fallback is None:
                from .cain24_vision import Fallback
                from .runtime_paths import dados
                self.cain_fallback=Fallback(dados().parent/'CAIN_ESCRIBA_R24_VISION',str(self.store.root.resolve()))
            return self.cain_fallback.extract(image,normal,self.source)
        except (ImportError,OSError,ValueError,RuntimeError):
            return normal

    def run(self):
        p=self.store.verify_source(self.source);r=self.store.state['sources'][self.source]
        if r['kind']=='photo':
            with Image.open(p) as raw:im=ImageOps.exif_transpose(raw).convert('RGB')
            for face in self.extract_faces(im):self.store.add(self.source,0.,face['image'],face['box'],face['method'],detect_number=self.plan.ocr)
            self.store.checkpoint(self.source,0.,'complete');self.on_progress(1,1,0.);return
        video=VideoReader(p)
        try:
            increment=max(float(self.plan.step_seconds),1/video.fps)
            if self.plan.max_samples<1 or not math.isfinite(increment):raise ValueError('Amostragem inválida.')
            start=0.;last=self.store.state['checkpoint'].get(self.source,{})
            if not self.plan.restart_from_beginning and last.get('status') in {'running','paused','stopped'}:start=float(last.get('seconds',0))+increment
            total=max(0,int(math.ceil((video.duration-start)/increment)))
            positions=(start+k*increment for k in range(min(total,self.plan.max_samples)))
            previous=None
            samples=0
            for i,t in enumerate(positions,1):
                samples=i
                if self.stop.is_set():break
                while self.paused.is_set() and not self.stop.wait(.15):pass
                if self.stop.is_set():break
                frame=video.get(float(t));pixel=_hash_image(frame)
                # skip exact same temporal frame only, retain all distinct samples as candidates
                if pixel!=previous:
                    for face in self.extract_faces(frame):self.store.add(self.source,float(t),face['image'],face['box'],face['method'],detect_number=self.plan.ocr)
                previous=pixel;self.store.checkpoint(self.source,float(t),'running');self.on_progress(i,total,float(t))
            if samples:
                stopped=self.stop.is_set() or samples<total
                old=self.store.state['checkpoint'].get(self.source,{'seconds':max(0.,start-increment)})
                self.store.checkpoint(self.source,float(old['seconds']),'stopped' if stopped else 'complete')
        finally:video.close()

class R21Mining:
    """Workspace mixin; root integration calls workspace.r21_mining()."""
    def r21_mining(self):
        if not self.proj or not self.safe_leave():return
        # Parent's two-level navigation shell is kept. This view supplies only content.
        self.r21_next_code='miningvideo';c=self.shell('Pré-mineração e mineração de vídeo/fotos','01');self.current_view='r21_mining'
        root=self.app.lab.base.parent/'ESCRIBA_R21'/_hex(self.proj.namespace)/'media_mining'
        # A reviewed local project may link its existing mining journal on another disk.
        # Never infer it from similar book names or embed personal paths in packaged code.
        from .runtime_paths import preferencias
        links=preferencias().get('r21_mining_projects',{})
        linked=links.get(self.proj.namespace) if isinstance(links,dict) else None
        if isinstance(linked,str) and linked:
            candidate_root=Path(linked)
            if not (candidate_root/'mining-state.json').is_file():
                messagebox.showerror('Mineração','A pasta de mineração vinculada está indisponível. O processamento não será reiniciado.',parent=self.app);return
            root=candidate_root
        store=MiningStore(root);self.r21_media_store=store
        self.r21_media_frame=c
        # The approved layout is a balanced two-panel workspace. Keep requested sizes
        # low: the window owns available geometry; canvases grow/shrink on resize.
        CARD='#ffffff';EDGE='#dce4ef';TEXT='#162239';MUTED='#61718a';BLUE='#145ee7';GREEN='#079b68';RED='#db4255';LIGHT='#f4f7fb'
        def panel(parent,bg=CARD):return tk.Frame(parent,bg=bg,highlightthickness=1,highlightbackground=EDGE,bd=0)
        def caption(parent,text,sub=None):
            h=tk.Frame(parent,bg=CARD);h.pack(fill='x',padx=10,pady=(7,4))
            tk.Label(h,text=text,bg=CARD,fg=TEXT,font=('Segoe UI Semibold',10),anchor='w').pack(fill='x')
            if sub:tk.Label(h,text=sub,bg=CARD,fg=MUTED,font=('Segoe UI',8),anchor='w').pack(fill='x')
            return h
        def label(parent,text='',textvariable=None,font=('Segoe UI',9),fg=TEXT,bg=CARD,**kw):
            args={'text':text,'bg':bg,'fg':fg,'font':font,'anchor':'w'};args.update(kw)
            if textvariable is not None:args['textvariable']=textvariable
            return tk.Label(parent,**args)
        def solid(parent,text,cmd,color,active):
            return tk.Button(parent,text=text,command=cmd,bg=color,fg='white',activebackground=active,activeforeground='white',disabledforeground='#e2e8f0',font=('Segoe UI Semibold',9),relief='flat',bd=0,pady=2,cursor='hand2',takefocus=True,highlightthickness=1,highlightbackground=color)
        compact_style=ttk.Style(self.app);compact_style.configure('R22Mine.TButton',font=('Segoe UI',9),padding=(5,3),background='#edf2fa',foreground=TEXT,bordercolor=EDGE,relief='flat');compact_style.map('R22Mine.TButton',background=[('active','#edf3ff')]);compact_style.configure('R22MinePrimary.TButton',font=('Segoe UI Semibold',9),padding=(7,4),background=BLUE,foreground='#fff',bordercolor=BLUE,relief='flat');compact_style.map('R22MinePrimary.TButton',background=[('active','#2354c5'),('disabled','#c6cdd9')],foreground=[('active','#fff'),('disabled','#8490a2')]);compact_style.configure('R22Mine.TCombobox',padding=2)
        footer=panel(c);footer.pack(side='bottom',fill='x',pady=(6,0))
        status=tk.Label(footer,text='Escolha o vídeo ou fotos para analisar.',bg=CARD,fg=MUTED,font=('Segoe UI',9),anchor='w',justify='left',wraplength=680);status.pack(side='left',fill='x',expand=True,padx=8,pady=3)
        action=ttk.Frame(footer,style='WInner.TFrame');action.pack(side='right',padx=3,pady=1);action.pack_forget()
        mode_header=tk.Frame(c,bg=LIGHT);mode_header.pack(fill='x',pady=(0,4))
        mode_text=tk.StringVar(value='1. Extração: selecione o vídeo, confira a captura e avance para validação.')
        body=tk.Frame(c,bg=LIGHT);body.pack(fill='both',expand=True)
        body.columnconfigure(0,weight=1,uniform='mine-cols');body.columnconfigure(1,weight=1,uniform='mine-cols');body.rowconfigure(0,weight=1)
        left=panel(body);right=panel(body);left.grid(row=0,column=0,columnspan=2,sticky='nsew');right.grid(row=0,column=0,columnspan=2,sticky='nsew');right.grid_remove()
        # Proportional width, no rigid pane splitting or oversized widget geometry.
        left.columnconfigure(0,weight=0,minsize=195);left.columnconfigure(1,weight=0,minsize=260);left.columnconfigure(2,weight=1);left.rowconfigure(2,weight=1,minsize=170)
        right.columnconfigure(0,weight=1);right.columnconfigure(1,weight=0,minsize=305);right.rowconfigure(1,weight=1,minsize=180)
        lhead=tk.Frame(left,bg=CARD);lhead.grid(row=0,column=0,columnspan=2,sticky='ew',padx=10,pady=(8,4))
        media_title=tk.StringVar(value='ESTÚDIO DE EXTRAÇÃO DE VÍDEO / FOTOS');label(lhead,textvariable=media_title,font=('Segoe UI Semibold',11)).pack(fill='x')
        media_meta=tk.StringVar(value='Selecione uma mídia original do livro para iniciar a mineração.');label(lhead,textvariable=media_meta,fg=MUTED,font=('Segoe UI',8)).pack(fill='x')
        source_row=tk.Frame(left,bg=CARD);source_row.grid(row=1,column=0,rowspan=2,sticky='nsew',padx=(10,6),pady=(0,4));source_row.configure(width=200);source_row.pack_propagate(False)
        source_ids=[];selected_source=tk.StringVar(value='');source=ttk.Combobox(source_row,state='readonly',textvariable=selected_source,width=10)
        toolbar=tk.Frame(source_row,bg=CARD);toolbar.pack(side='top',fill='x',padx=2)
        source_filter=tk.StringVar(value='Vídeos' if any(r['kind']=='video' for r in store.state['sources'].values()) else 'Fotos / índice')
        filter_combo=ttk.Combobox(toolbar,textvariable=source_filter,values=['Vídeos','Fotos / índice','Todos'],state='readonly',width=13);filter_combo.pack(fill='x',pady=2)
        list_host=tk.Frame(source_row,bg=CARD);list_host.pack(fill='both',expand=True,pady=3)
        source_list=tk.Listbox(list_host,height=4,width=22,exportselection=False,activestyle='none',font=('Segoe UI',9));source_list.pack(side='left',fill='both',expand=True)
        source_scroll=ttk.Scrollbar(list_host,orient='vertical',command=source_list.yview);source_scroll.pack(side='right',fill='y');source_list.configure(yscrollcommand=source_scroll.set)
        player=tk.Frame(left,bg='#111a2b');player.grid(row=1,column=2,rowspan=2,sticky='nsew',padx=(0,10),pady=(0,4));player.columnconfigure(0,weight=1);player.rowconfigure(1,weight=1)
        frame_top=tk.Frame(player,bg='#111a2b');frame_top.grid(row=0,column=0,sticky='ew',padx=7,pady=(5,1));preview_title=tk.StringVar(value='PRÉVIA DO VÍDEO');label(frame_top,textvariable=preview_title,font=('Segoe UI Semibold',8),fg='#d9e5f4',bg='#111a2b').pack(side='left')
        framing=tk.StringVar(value='Sem fotograma');label(frame_top,textvariable=framing,font=('Segoe UI Semibold',8),fg='#71e0b6',bg='#111a2b').pack(side='right')
        canvas=tk.Canvas(player,bg='#111a2b',highlightthickness=0,height=1,width=1);canvas.grid(row=1,column=0,sticky='nsew')
        preview_tools=tk.Frame(left,bg=CARD);preview_tools.grid(row=0,column=2,sticky='new',padx=(0,10),pady=(8,2))
        ttk.Button(preview_tools,style='WButton.TButton',text='Vídeo',command=lambda:restore_video_preview()).pack(side='left',padx=2)
        ttk.Button(preview_tools,style='WButton.TButton',text='Página selecionada',command=lambda:choose_carousel(view.get('candidate'))).pack(side='left',padx=2)
        ttk.Button(preview_tools,style='WButton.TButton',text='−',command=lambda:zoom_extract(1/1.25)).pack(side='left',padx=2)
        ttk.Button(preview_tools,style='WButton.TButton',text='+',width=3,command=lambda:zoom_extract(1.25)).pack(side='left',padx=2)
        ttk.Button(preview_tools,style='WButton.TButton',text='Ajustar',command=lambda:zoom_extract(reset=True)).pack(side='left',padx=2)
        ttk.Button(preview_tools,style='WButton.TButton',text='Ampliar tela',command=lambda:open_expanded('page' if view['preview_kind']=='candidate' else 'video')).pack(side='right',padx=2)
        timeline=tk.Frame(player,bg='#192438');timeline.grid(row=2,column=0,sticky='ew',padx=0,pady=0)
        pos=tk.DoubleVar(value=0.);stamp=label(timeline,'Sem vídeo',font=('Segoe UI',8),fg='#e6edf7',bg='#192438',width=17);stamp.pack(side='right',padx=6)
        scale=ttk.Scale(timeline,from_=0,to=1,variable=pos);scale.pack(side='right',fill='x',expand=True,padx=7,pady=4)
        # Strip and operational controls below the video area (like the approved mock).
        strip_frame=tk.Frame(right,bg=CARD);strip_frame.grid(row=3,column=0,columnspan=2,sticky='ew',padx=10,pady=(1,4))
        strip_top=tk.Frame(strip_frame,bg=CARD);strip_top.pack(fill='x');label(strip_top,'FOTOGRAMAS EXTRAÍDOS & DETECÇÃO DE FACES',font=('Segoe UI Semibold',9)).pack(side='left');strip_count=tk.StringVar(value='0 candidatos');label(strip_top,textvariable=strip_count,font=('Segoe UI',8),fg=MUTED).pack(side='right')
        film=tk.Canvas(strip_frame,bg='#edf2f8',height=78,width=1,highlightthickness=0);film.pack(fill='x',pady=(3,0))
        bar=ttk.Scrollbar(strip_frame,orient='horizontal',command=film.xview);bar.pack(fill='x');film.configure(xscrollcommand=bar.set)
        extraction_strip=tk.Frame(left,bg=CARD);extraction_strip.grid(row=4,column=0,columnspan=3,sticky='ew',padx=10,pady=2);extraction_strip.grid_remove()
        extract_top=tk.Frame(extraction_strip,bg=CARD);extract_top.pack(fill='x')
        label(extract_top,'PÁGINAS EXTRAÍDAS DESTE VÍDEO',font=('Segoe UI Semibold',9)).pack(side='left')
        extract_count=tk.StringVar(value='0 recortes');label(extract_top,textvariable=extract_count,fg=MUTED).pack(side='right')
        film_extract=tk.Canvas(extraction_strip,bg='#edf2f8',height=78,width=1,highlightthickness=0);film_extract.pack(fill='x')
        sb_extract=ttk.Scrollbar(extraction_strip,orient='horizontal',command=film_extract.xview);sb_extract.pack(fill='x');film_extract.configure(xscrollcommand=sb_extract.set)
        controls=tk.Frame(source_row,bg=CARD);controls.pack(side='bottom',fill='x',before=list_host,pady=2)
        controls_buttons=tk.Frame(controls,bg=CARD);controls_buttons.pack(fill='x')
        capture_settings=None
        step=tk.DoubleVar(value=1.);ocr=tk.BooleanVar(value=bool(shutil.which('tesseract')))
        # Right: evidence card and separately magnified digit (never fabricated).
        rhead=tk.Frame(right,bg=CARD);rhead.grid(row=0,column=0,columnspan=2,sticky='ew',padx=10,pady=(8,3));label(rhead,'VALIDAÇÃO DO MINERADOR — nitidez e identificação',font=('Segoe UI Semibold',10)).pack(anchor='w')
        current_source_label=tk.StringVar(value='Fonte: nenhuma');label(rhead,textvariable=current_source_label,font=('Segoe UI Semibold',8),fg=BLUE).pack(anchor='w')
        zoom_row=tk.Frame(rhead,bg=CARD);zoom_row.pack(fill='x',pady=(4,1));zoom_var=tk.StringVar(value='100% · Ajustar')
        ttk.Button(zoom_row,text='−',command=lambda:zoom_review(1/1.25)).pack(side='left',padx=2)
        ttk.Button(zoom_row,text='+',command=lambda:zoom_review(1.25)).pack(side='left',padx=2)
        ttk.Button(zoom_row,text='Ajustar à tela',command=lambda:zoom_review(reset=True)).pack(side='left',padx=2)
        def toggle_digit():
            if digit_panel.winfo_manager():
                digit_panel.grid_remove();evidence.columnconfigure(1,weight=0,minsize=0)
            else:
                digit_panel.grid();evidence.columnconfigure(1,weight=0,minsize=135)
            draw_review();draw_digit()
        ttk.Button(zoom_row,text='Numeral ampliado',command=toggle_digit).pack(side='left',padx=2)
        tool_text=tk.StringVar(value='Navegar')
        def set_annotation_tool(kind):
            view['annotation_tool']=kind;view['annotation_points']=[]
            tool_text.set({'none':'Navegar','pagina':'Contorno da página','numeral':'Marcar número','simbolo':'Marca-texto (opcional)'}[kind])
            status.configure(text={'none':'Use a roda para zoom e botão direito para arrastar.','pagina':'Contorne a página: traço livre fechado, exemplo para localização.','numeral':'Arraste uma caixa apenas sobre o numeral impresso, se houver.','simbolo':'Opcional: passe por cima de um símbolo grande; a extração definitiva ocorre depois.'}[kind])
        tools_row=tk.Frame(rhead,bg=CARD);tools_row.pack(fill='x',pady=(2,1))
        for k,txt in [('none','Navegar'),('pagina','Contorno da página'),('numeral','Marcar número'),('simbolo','Marca-texto símbolo')]:
            b=ttk.Button(tools_row,text=txt,command=lambda k=k:set_annotation_tool(k));b.pack(side='left',padx=2)
            if k=='simbolo':
                def tip_enter(e,b=b):
                    tip=tk.Toplevel(b);tip.overrideredirect(True);tip.geometry(f'+{b.winfo_rootx()}+{b.winfo_rooty()+b.winfo_height()}');tk.Label(tip,text='Opcional: marcar símbolo grande. A extração de símbolos é na próxima etapa.',bg='#fff4c7',fg='#25354f',padx=8,pady=5).pack();b._tip=tip
                def tip_leave(e,b=b):
                    if getattr(b,'_tip',None):b._tip.destroy();b._tip=None
                b.bind('<Enter>',tip_enter);b.bind('<Leave>',tip_leave)
        label(tools_row,textvariable=tool_text,fg=BLUE).pack(side='left',padx=5)
        label(zoom_row,textvariable=zoom_var,fg=MUTED).pack(side='left',padx=5)
        label(zoom_row,'Roda: zoom | botão direito: arrastar',fg=MUTED,font=('Segoe UI',8)).pack(side='right')
        evidence=tk.Frame(right,bg=CARD);evidence.grid(row=1,column=0,rowspan=2,sticky='nsew',padx=10,pady=(3,4));evidence.columnconfigure(0,weight=1);evidence.columnconfigure(1,weight=0);evidence.rowconfigure(0,weight=1)
        review=tk.Canvas(evidence,bg='#e8f0f8',highlightthickness=1,highlightbackground=EDGE,height=1,width=1);review.grid(row=0,column=0,sticky='nsew',padx=(0,8))
        digit_panel=panel(evidence);digit_panel.grid(row=0,column=1,sticky='nsew');digit_panel.grid_remove();digit_panel.columnconfigure(0,weight=1);digit_panel.rowconfigure(1,weight=1)
        label(digit_panel,'NUMERAL',font=('Segoe UI Semibold',9),justify='center',anchor='center').grid(row=0,column=0,sticky='ew',padx=5,pady=(5,3))
        digit_canvas=tk.Canvas(digit_panel,bg='#ecf5f2',highlightthickness=0,height=1,width=1);digit_canvas.grid(row=1,column=0,sticky='nsew',padx=4,pady=2)
        digit_info=tk.StringVar(value='Marcar número');label(digit_panel,textvariable=digit_info,font=('Segoe UI',8),fg=MUTED,justify='center',anchor='center',wraplength=120).grid(row=2,column=0,sticky='ew',padx=2,pady=(1,2))
        inspector=tk.Frame(right,bg=CARD);inspector.grid(row=1,column=1,rowspan=2,sticky='nsew',padx=(0,10),pady=3);inspector.columnconfigure(0,weight=1);inspector.rowconfigure(0,weight=1);feedback_card=panel(inspector);feedback_card.grid(row=0,column=0,sticky='nsew',pady=(0,3));feedback_card.configure(width=305);feedback_card.columnconfigure(0,weight=1)
        feedback_title=tk.StringVar(value='Selecione a face a validar');label(feedback_card,textvariable=feedback_title,font=('Segoe UI Semibold',10),justify='center',anchor='center').grid(row=0,column=0,sticky='ew',padx=8,pady=(5,2))
        info=tk.StringVar(value='Nenhum candidato selecionado');label(feedback_card,textvariable=info,fg=MUTED,font=('Segoe UI',8),wraplength=480,justify='left').grid(row=1,column=0,sticky='ew',padx=8,pady=(0,2))
        number_row=tk.Frame(feedback_card,bg=CARD);number_row.grid(row=2,column=0,sticky='ew',padx=8,pady=(0,3));number=tk.StringVar();side=tk.StringVar(value='Escolher lado')
        number_caption=tk.StringVar(value='Folha / face');label(number_row,textvariable=number_caption,font=('Segoe UI Semibold',9)).pack(side='left')
        ttk.Entry(number_row,textvariable=number,width=5).pack(side='left',padx=4)
        side_combo=ttk.Combobox(number_row,textvariable=side,values=['Frente','Verso'],state='readonly',width=12);side_combo.pack(side='left',padx=4)
        label(number_row,'',font=('Segoe UI',8),fg=MUTED).pack(side='left',padx=2)
        primary_review=tk.Frame(feedback_card,bg=CARD);primary_review.grid(row=3,column=0,sticky='ew',padx=8,pady=(0,4));primary_review.columnconfigure(0,weight=1,uniform='confirm');primary_review.columnconfigure(1,weight=1,uniform='confirm')
        controls_review=tk.Frame(feedback_card,bg=CARD);controls_review.grid(row=4,column=0,sticky='ew',padx=8,pady=(0,5))
        # Accounting is a separate card of measured counts — physical leaves ≠ faces.
        accounting=panel(inspector,bg='#f7f9fc');accounting.grid(row=1,column=0,sticky='sew',pady=(1,3));accounting.columnconfigure(0,weight=1)
        account_head=tk.Frame(accounting,bg='#f7f9fc');account_head.grid(row=0,column=0,sticky='ew',padx=8,pady=(2,1));label(account_head,'CONTABILIDADE DO LIVRO',font=('Segoe UI Semibold',10),bg='#f7f9fc').pack(side='left');book_badge=tk.StringVar();label(account_head,textvariable=book_badge,font=('Segoe UI Semibold',8),fg=BLUE,bg='#e6efff',padx=7,pady=3).pack(side='right')
        count_vars={k:tk.StringVar(value='-') for k in ('complete_leaves','fronts','versos','confirmed_unique','pending','missing_count','exact_duplicates','conflict_count','additional_photos')}
        account_line=tk.StringVar(value='Nenhuma face conferida.')
        label(accounting,textvariable=account_line,font=('Segoe UI',8),bg='#f7f9fc',wraplength=285,justify='left').grid(row=1,column=0,padx=8,sticky='ew')
        progress=ttk.Progressbar(accounting,maximum=200,mode='determinate');progress.grid(row=2,column=0,sticky='ew',padx=8,pady=(1,1))
        detail=tk.StringVar(value='Aguardando fontes.');detail_label=label(accounting,textvariable=detail,font=('Segoe UI',8),fg=MUTED,bg='#f7f9fc',wraplength=285,justify='left');detail_label.grid(row=3,column=0,sticky='ew',padx=8,pady=(0,1))
        def adapt_mining_size(e=None):
            compact=self.app.winfo_height()<810
            if compact:detail_label.grid_remove()
            else:detail_label.grid()
        body.bind('<Configure>',adapt_mining_size,add='+')
        view={'reader':None,'playing':False,'after':None,'image':None,'candidate':None,'photos':[],'scanner':None,'thread':None,'viewport':None,'start':None,'rect':None}
        events=queue.Queue()
        from .r23_carousel import VerticalCarousel
        from .r23_annotations import similar_examples
        carousel=VerticalCarousel(left,lambda cid:choose_carousel(cid),lambda cid,approved:card_quality(cid,approved),lambda cid,num,side:card_identify(cid,num,side),lambda cid:card_mark(cid),lambda d:change_film_page(d))
        carousel.grid(row=1,column=1,rowspan=2,sticky='nsew',padx=(0,7),pady=(0,4))
        view.update(extract_zoom=1.,extract_pan=(0.,0.))
        def choose_carousel(cid):
            if not cid or cid not in view['visible_ids']:return
            select_candidate(cid);view.update(preview_kind='candidate',extract_zoom=1.,extract_pan=(0.,0.));view['playing']=False;render_extraction_preview()
        def card_quality(cid,approved):
            try:
                if approved:store.quality_review(cid,'nitida')
                else:store.review_face(cid,'discard') if store.book_config()['numbering']=='folios' else store.review(cid,'discard')
                refresh_film()
                if approved and cid in view['visible_ids']:choose_carousel(cid)
                elif view.get('candidate'):choose_carousel(view['candidate'])
                else:restore_video_preview()
                status.configure(text='Captura aprovada; folha/lado são registrados separadamente.' if approved else 'Recorte rejeitado; vídeo original preservado.')
            except (ValueError,OSError,KeyError) as e:messagebox.showerror('Revisar recorte',str(e),parent=self.app)
        def card_identify(cid,num,sd):
            try:
                n=int(num);r=store.state['candidates'][cid]
                if store.book_config()['numbering']=='folios':event=store.review_face(cid,'correct',n,sd,digit_box=r.get('manual_digit_box'))
                else:event=store.review(cid,'correct',n,digit_box=r.get('manual_digit_box'))
                carousel.drafts.pop(cid,None);refresh_film();choose_carousel(cid)
                status.configure(text='Identificação salva. '+('Exemplo do numeral processado.' if event.get('model_update') else 'Sem numeral marcado para aprendizado.'))
            except (ValueError,OSError,KeyError) as e:messagebox.showerror('Identificar folha',str(e),parent=self.app)
        def card_mark(cid):
            if cid not in view['visible_ids']:return
            select_candidate(cid);show_mode('validation');set_annotation_tool('numeral')
        def restore_video_preview():
            view['preview_kind']='source';render_extraction_preview()
        def zoom_extract(mult=1.,reset=False):
            if view['preview_kind']!='candidate':return
            view['extract_zoom']=1. if reset else max(1.,min(8.,view['extract_zoom']*mult))
            if reset:view['extract_pan']=(0.,0.)
            render_extraction_preview()
        def render_extraction_preview():
            if view['preview_kind']=='candidate':
                r=store.state['candidates'].get(view.get('candidate'));im=getattr(review,'_mine_image',None)
                if im is None or not r:placeholder(canvas,'Selecione uma página.','#d9e5f4');return
                preview_title.set('PÁGINA EXTRAÍDA • '+store.format_candidate(r));framing.set(f"{r['seconds']:.1f}s • {view['extract_zoom']*100:.0f}%")
                cw,ch=max(1,canvas.winfo_width()),max(1,canvas.winfo_height());ratio=min(cw/im.width,ch/im.height)*view['extract_zoom'];ratio=min(ratio,8192/max(im.size));z=im.resize((max(1,round(im.width*ratio)),max(1,round(im.height*ratio))),Image.Resampling.LANCZOS);photo=ImageTk.PhotoImage(z);canvas.delete('all');canvas.create_image((cw-z.width)//2+view['extract_pan'][0],(ch-z.height)//2+view['extract_pan'][1],image=photo,anchor='nw');canvas._mine_ref=photo
            elif view['image'] is not None:
                preview_title.set('PRÉVIA DO VÍDEO / FONTE');view['viewport']=paint(canvas,view['image'],view.get('overlay'));framing.set('Fotograma da fonte')
            else:placeholder(canvas,'Selecione uma fonte válida.','#d9e5f4')
        def extract_pan_start(e):
            if view['preview_kind']=='candidate':view['extract_pan_start']=(e.x,e.y,*view['extract_pan'])
        def extract_pan_move(e):
            if view.get('extract_pan_start'):
                x,y,px,py=view['extract_pan_start'];view['extract_pan']=(px+e.x-x,py+e.y-y);render_extraction_preview()
        canvas.bind('<MouseWheel>',lambda e:zoom_extract(1.25 if e.delta>0 else 1/1.25))
        canvas.bind('<ButtonPress-3>',extract_pan_start);canvas.bind('<B3-Motion>',extract_pan_move);canvas.bind('<ButtonRelease-3>',lambda e:view.pop('extract_pan_start',None))

        view.update(source_id=None,film_page=0,visible_ids=[],work_mode='extraction',review_zoom=1.,review_pan=(0.,0.),preview_kind='source',frame_identity=None,annotation_tool='none',annotation_points=[])
        media_range=tk.StringVar(value='Selecione um vídeo.')
        range_box=tk.Frame(left,bg=CARD);range_box.grid(row=3,column=0,columnspan=3,sticky='ew',padx=10,pady=3)
        label(range_box,textvariable=media_range,font=('Segoe UI',8),fg=MUTED,wraplength=520,justify='left').pack(side='left',fill='x',expand=True)
        range_buttons=tk.Frame(range_box,bg=CARD);range_buttons.pack(side='right',padx=2);capture_settings=tk.Frame(range_buttons,bg=CARD);capture_settings.grid(row=1,column=1,columnspan=2,sticky='ew')
        def cfg_dialog():
            if view['thread'] and view['thread'].is_alive():return
            old=store.book_config();w=tk.Toplevel(self.app);w.title('Configurar livro');w.transient(self.app);w.geometry('460x440')
            fields=[('Nome do livro',old.get('title','')),('Tipo',old['kind'] if old['kind']!='paginado' else 'Livro de atas sem margem'),('Folhas',str(old['leaves'])),('Largura (mm)',str(old['width_mm'] or 200)),('Altura (mm)',str(old['height_mm'] or 298))]
            vals=[]
            for i,(title,v) in enumerate(fields):
                ttk.Label(w,text=title).grid(row=i,column=0,sticky='w',padx=12,pady=5);var=tk.StringVar(value=v);ttk.Entry(w,textvariable=var,width=24).grid(row=i,column=1,sticky='ew',padx=12);vals.append(var)
            mode=tk.StringVar(value='Folhas: frente numerada, verso sem número' if old.get('numbering')=='folios' or old['kind']=='paginado' else 'Faces numeradas em sequência')
            ttk.Label(w,text='Numeração').grid(row=5,column=0,sticky='w',padx=12,pady=5);ttk.Combobox(w,textvariable=mode,state='readonly',values=['Folhas: frente numerada, verso sem número','Faces numeradas em sequência'],width=36).grid(row=6,column=0,columnspan=2,padx=12,sticky='ew')
            extra_enabled=tk.BooleanVar(value=bool(old.get('special_surfaces')));ttk.Checkbutton(w,text='Incluir capa, lombada e folhas sem número',variable=extra_enabled).grid(row=7,column=0,columnspan=2,sticky='w',padx=12,pady=4)
            def commit(add_page=False):
                try:
                    store.configure_book(vals[1].get(),int(vals[2].get()),float(vals[3].get().replace(',','.')),float(vals[4].get().replace(',','.')),'folios' if mode.get().startswith('Folhas:') else 'faces',title=vals[0].get());store.set_special_surfaces(extra_enabled.get() or add_page);w.destroy();refresh_film();select_candidate(view['candidate']) if view['candidate'] else None
                    if add_page:special_dialog(add_page=True)
                except (ValueError,OSError) as e:messagebox.showerror('Livro',str(e),parent=w)
            ttk.Button(w,text='+ Página',command=lambda:commit(True),style='WButton.TButton').grid(row=8,column=0,sticky='ew',padx=12,pady=8)
            ttk.Button(w,text='Salvar configuração',command=commit,style='WPrimary.TButton').grid(row=8,column=1,sticky='ew',padx=12,pady=8)
        def special_dialog(add_page=False):
            if add_page:store.add_special_page()
            cfg=store.book_config();surfaces=cfg['special_surfaces']
            if not surfaces:messagebox.showinfo('Superfícies','Habilite capa, lombada e folhas sem número em Configurar livro.',parent=self.app);return
            w=tk.Toplevel(self.app);w.title('Superfícies sem numeração — '+(cfg['title'] or 'Livro'));w.geometry('860x500');w.transient(self.app)
            ttk.Label(w,text='Fora das folhas numeradas | descreva a superfície e, quando tiver foto, vincule o recorte.',wraplength=780).pack(padx=12,pady=8)
            host=ttk.Frame(w);host.pack(fill='both',expand=True,padx=10)
            lst=tk.Listbox(host,width=42,exportselection=False);lst.pack(side='left',fill='both',expand=True)
            pane=ttk.Frame(host);pane.pack(side='right',fill='both',expand=True,padx=8)
            photo_preview=ttk.Label(pane,text='Sem foto vinculada',anchor='center');photo_preview.pack(fill='x',pady=4)
            note=tk.Text(pane,height=7,width=42,wrap='word');note.pack(fill='both',expand=True)
            desc=tk.StringVar();ttk.Label(pane,textvariable=desc,wraplength=350).pack(fill='x',pady=4)
            def update():
                old=lst.curselection();lst.delete(0,'end')
                for x in store.book_config()['special_surfaces']:
                    n=sum(r.get('special_surface_id')==x['id'] and r['status']=='special' for r in store.candidates())
                    lst.insert('end',x['name']+(' | foto vinculada' if n else ' | não verificada'))
                if old:lst.selection_set(old[0])
                else:lst.selection_set(0)
                select()
            def get():
                i=lst.curselection();return store.book_config()['special_surfaces'][i[0]] if i else None
            def select(e=None):
                x=get()
                if not x:return
                note.delete('1.0','end');note.insert('1.0',x['note']);desc.set('Descrição do autor, não confirmação de presença no vídeo.')
                linked=next((r for r in store.candidates() if r.get('special_surface_id')==x['id'] and r['status']=='special'),None)
                photo_preview.configure(image='',text='Sem foto vinculada');photo_preview.image=None
                if linked:
                    try:
                        with Image.open(store.root/linked['image']) as im:
                            thumb=im.convert('RGB');thumb.thumbnail((210,125),Image.Resampling.LANCZOS)
                        photo_preview.image=ImageTk.PhotoImage(thumb);photo_preview.configure(image=photo_preview.image,text='')
                    except OSError:photo_preview.configure(text='Foto indisponível')
            def save_note():
                x=get()
                if x:store.save_surface_note(x['id'],note.get('1.0','end-1c'));update()
            def link():
                x=get();cid=view.get('candidate')
                if not x or not cid:return
                try:store.review_special(cid,x['id']);refresh_film();update()
                except (ValueError,OSError,KeyError) as e:messagebox.showerror('Superfície',str(e),parent=w)
            def add_extra():
                store.add_special_page();update();lst.selection_clear(0,'end');lst.selection_set('end');lst.see('end');select()
            def attach_photo():
                x=get()
                if not x:return
                path=filedialog.askopenfilename(parent=w,title='Anexar foto da página extra',filetypes=[('Imagens','*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff')])
                if not path:return
                try:store.attach_special_photo(x['id'],path);refresh_sources();refresh_film();update()
                except (ValueError,OSError,KeyError) as e:messagebox.showerror('Foto',str(e),parent=w)
            ttk.Button(pane,text='+ Página',style='WButton.TButton',command=add_extra).pack(fill='x',pady=2)
            ttk.Button(pane,text='Anexar foto',command=attach_photo).pack(fill='x',pady=2)
            ttk.Button(pane,text='Salvar descrição',style='WPrimary.TButton',command=save_note).pack(fill='x',pady=3)
            ttk.Button(pane,text='Vincular recorte selecionado',command=link).pack(fill='x',pady=3)
            ttk.Button(pane,text='Voltar',command=w.destroy).pack(fill='x',pady=3);lst.bind('<<ListboxSelect>>',select);update()
            if add_page:lst.selection_clear(0,'end');lst.selection_set('end');lst.see('end');select()
        def source_range_dialog():
            if not get_sid() or (view['thread'] and view['thread'].is_alive()):return
            sid=get_sid();row=store.state['sources'][sid];rng=row.get('range') or {};hint=store.source_range_hint(sid)
            w=tk.Toplevel(self.app);w.title('Intervalo e quantidade esperada do vídeo');w.transient(self.app);w.geometry('470x315')
            ttk.Label(w,text=row['name'],wraplength=440).pack(padx=12,pady=8)
            if hint and not rng:ttk.Label(w,text=f'Sugestão do nome: folhas {hint[0]} a {hint[1]} (confira antes de salvar).',wraplength=440).pack(padx=12)
            form=ttk.Frame(w);form.pack(padx=12,pady=8,fill='x')
            lo=tk.StringVar(value=str(rng.get('first_leaf',hint[0] if hint else 1)));hi=tk.StringVar(value=str(rng.get('last_leaf',hint[1] if hint else store.state['expected_leaves'])))
            fs=tk.StringVar(value=rng.get('first_side','frente'));ls=tk.StringVar(value=rng.get('last_side','verso'));expected=tk.StringVar(value=str(rng.get('expected_visible_faces',0)));visible=tk.BooleanVar(value=rng.get('visibility_confirmed',False))
            for i,(title,v,sd) in enumerate([('Da folha',lo,fs),('Até a folha',hi,ls)]):
                ttk.Label(form,text=title).grid(row=i,column=0,sticky='w',pady=4);ttk.Entry(form,textvariable=v,width=7).grid(row=i,column=1,padx=5);ttk.Combobox(form,textvariable=sd,values=['frente','verso'],state='readonly',width=10).grid(row=i,column=2)
            ttk.Label(form,text='Faces visíveis esperadas (0 = não sei)').grid(row=2,column=0,columnspan=2,sticky='w',pady=5);ttk.Entry(form,textvariable=expected,width=7).grid(row=2,column=2)
            ttk.Checkbutton(w,text='Conferi que essa quantidade aparece no vídeo',variable=visible).pack(anchor='w',padx=12)
            def commit():
                try:store.set_source_range(sid,int(lo.get()),int(hi.get()),fs.get(),ls.get(),int(expected.get()),visible.get());w.destroy();refresh_count();refresh_sources()
                except (ValueError,OSError) as e:messagebox.showerror('Intervalo',str(e),parent=w)
            ttk.Button(w,text='Salvar intervalo',style='WPrimary.TButton',command=commit).pack(pady=10)
        ttk.Button(range_buttons,text='Configurar livro',command=cfg_dialog).grid(row=0,column=0,sticky='ew',padx=1)
        ttk.Button(range_buttons,text='Definir intervalo',command=source_range_dialog).grid(row=0,column=2,sticky='ew',padx=1);ttk.Button(range_buttons,text='Capas / extras',command=special_dialog).grid(row=0,column=3,sticky='ew',padx=1)
        ttk.Button(range_buttons,text='Reanalisar 0,5 s',command=lambda:start(True)).grid(row=1,column=0,sticky='ew',padx=1)

        self.r21_media_view=view;self.r21_media_widgets={'review':review,'numeral':digit_canvas,'player':canvas,'accounting':accounting}
        def show_mode(mode):
            if view['thread'] and view['thread'].is_alive() and mode=='validation':status.configure(text='Aguarde ou pause a extração antes de validar.');return
            view['work_mode']=mode
            if mode=='extraction':
                action.pack_forget();right.grid_remove();left.grid(row=0,column=0,columnspan=2,sticky='nsew');mode_text.set('1. Extração: vídeo grande e recortes da fonte selecionada.')
            else:
                view['playing']=False;action.pack(side='right',padx=3,pady=1);left.grid_remove();right.grid(row=0,column=0,columnspan=2,sticky='nsew');mode_text.set('2. Validação: amplie cada face, revise nitidez e identifique folha/lado.')
            extract_button.configure(style='WPrimary.TButton' if mode=='extraction' else 'WButton.TButton')
            validate_button.configure(style='WPrimary.TButton' if mode=='validation' else 'WButton.TButton')
            refresh_count()
        extract_button=ttk.Button(mode_header,text='1. Estúdio de extração',style='WPrimary.TButton',command=lambda:show_mode('extraction'));extract_button.pack(side='left',padx=3)
        validate_button=ttk.Button(mode_header,text='2. Validar páginas deste vídeo >',style='WButton.TButton',command=lambda:show_mode('validation'));validate_button.pack(side='left',padx=3)
        label(mode_header,textvariable=mode_text,bg=LIGHT,fg=MUTED,font=('Segoe UI',9)).pack(side='left',padx=8,fill='x',expand=True)
        self.r21_media_actions={'show_mode':show_mode}
        def paint(cv,im,overlay=None,upscale=False):
            cw=max(1,cv.winfo_width());ch=max(1,cv.winfo_height());p=im.copy();p.thumbnail((cw,ch),Image.Resampling.LANCZOS)
            if upscale:
                ratio=min(cw/max(1,p.width),ch/max(1,p.height));p=p.resize((max(1,round(p.width*ratio)),max(1,round(p.height*ratio))),Image.Resampling.NEAREST)
            px=(cw-p.width)//2;py=(ch-p.height)//2;tkim=ImageTk.PhotoImage(p);cv.delete('all');cv.create_image(px,py,image=tkim,anchor='nw');cv._mine_ref=tkim
            if overlay:
                for b in overlay:
                    cv.create_rectangle(px+b[0]*p.width/im.width,py+b[1]*p.height/im.height,px+b[2]*p.width/im.width,py+b[3]*p.height/im.height,outline='#209565',width=2)
            return (px,py,p.width,p.height)
        def placeholder(cv,text,fg='#61718a'):
            cv.delete('all');cv.create_text(max(10,cv.winfo_width()//2),max(12,cv.winfo_height()//2),text=text,fill=fg,justify='center',font=('Segoe UI',9),width=max(48,cv.winfo_width()-12))
        def draw_digit():
            im=getattr(review,'_mine_image',None);b=view.get('digit_box') or view.get('suggested_digit_box')
            if im is not None and b:
                crop=crop_normalized(im,b)
                if crop.width>0 and crop.height>0:paint(digit_canvas,crop,upscale=True);return
            placeholder(digit_canvas,'Sem numeral\nnítido ou\nselecionado')
        def draw_review():
            im=getattr(review,'_mine_image',None)
            if im is None:placeholder(review,'Selecione um candidato na tira ou fila.');return
            b=view.get('digit_box') or view.get('suggested_digit_box');over=[tuple(v*(im.width if i%2==0 else im.height) for i,v in enumerate(b))] if b else None
            cw=max(1,review.winfo_width());ch=max(1,review.winfo_height());factor=min(cw/im.width,ch/im.height)*view['review_zoom'];factor=min(factor,8192/max(im.size))
            ww=max(1,round(im.width*factor));hh=max(1,round(im.height*factor));px=(cw-ww)//2+view['review_pan'][0];py=(ch-hh)//2+view['review_pan'][1]
            z=im.resize((ww,hh),Image.Resampling.LANCZOS);photo=ImageTk.PhotoImage(z);review.delete('all');review.create_image(px,py,image=photo,anchor='nw');review._mine_ref=photo
            for box in over or []:review.create_rectangle(px+box[0]*ww/im.width,py+box[1]*hh/im.height,px+box[2]*ww/im.width,py+box[3]*hh/im.height,outline='#209565',width=2)
            view['review_viewport']=(px,py,ww,hh)
            r=store.state['candidates'].get(view.get('candidate'),{})
            for a in r.get('annotations',[]):
                coords=[z for pt in a['points'] for z in (px+pt[0]*ww,py+pt[1]*hh)]
                if a['kind']=='numeral':review.create_rectangle(px+a['box'][0]*ww,py+a['box'][1]*hh,px+a['box'][2]*ww,py+a['box'][3]*hh,outline='#1f9d75',width=3)
                elif a['kind']=='pagina' and len(coords)>=6:review.create_line(*coords,*coords[:2],fill='#2679ea',width=3)
                elif a['kind']=='simbolo' and len(coords)>=4:review.create_line(*coords,fill='#f2ce31',width=12,stipple='gray50',capstyle='round')
            suggest=view.get('annotation_suggestion')
            if suggest:
                b=suggest['box'];review.create_rectangle(px+b[0]*ww,py+b[1]*hh,px+b[2]*ww,py+b[3]*hh,outline='#d38b35',dash=(4,4),width=2)
        def zoom_review(multiplier=1.,reset=False):
            if reset:view['review_zoom']=1.;view['review_pan']=(0.,0.)
            else:view['review_zoom']=min(8.,max(1.,view['review_zoom']*multiplier))
            zoom_var.set(f"{view['review_zoom']*100:.0f}% do ajuste");draw_review()
        def pan_start(e):view['pan_start']=(e.x,e.y,*view['review_pan'])
        def pan_move(e):
            if view.get('pan_start'):
                x,y,px,py=view['pan_start'];view['review_pan']=(px+e.x-x,py+e.y-y);draw_review()
        def pan_end(e):view.pop('pan_start',None)
        review.bind('<MouseWheel>',lambda e:zoom_review(1.25 if e.delta>0 else 1/1.25))
        review.bind('<ButtonPress-3>',pan_start);review.bind('<B3-Motion>',pan_move);review.bind('<ButtonRelease-3>',pan_end)
        def clear_source_preview():
            view.update(image=None,viewport=None,frame_identity=None,crop_box=None,start=None,rect=None,preview_kind='source')
            canvas.delete('all');placeholder(canvas,'Sem fotograma disponível.','#d9e5f4')
        def show_image(im,source_id=None,seconds=None):
            view.update(frame_identity=(source_id if source_id is not None else get_sid(),float(pos.get() if seconds is None else seconds)),crop_box=None,start=None,rect=None,preview_kind='source')
            view['image']=im;rows=faces_from_frame(im);view['overlay']=[r['box'] for r in rows];view['viewport']=paint(canvas,im,view['overlay']);framing.set('Enquadramento candidato' if rows else 'Sem enquadramento')

        def get_sid():return view.get('source_id') if view.get('source_id') in source_ids else None
        def refresh_count():
            z=store.accounting();cfg=store.book_config();book_badge.set((cfg.get('title')+' | ' if cfg.get('title') else '')+f"{z['expected_leaves']} folhas / {z['expected_faces']} faces")
            folio=cfg['numbering']=='folios';number_caption.set(f"Folha (1–{z['expected_leaves']})" if folio else f"Face (1–{z['expected_faces']})");side_combo.configure(state='readonly' if folio else 'disabled')
            progress.configure(maximum=z['expected_faces'])
            if get_sid():
                sid=get_sid();sr=store.source_report(sid);rng=sr['range'];current_source_label.set('Fonte: '+store.state['sources'][sid]['name'])
                if rng:media_range.set(f"Vídeo: {store.face_label(rng['first'])} até {store.face_label(rng['last'])} | {sr['confirmed']}/{rng['expected_visible_faces'] or '?'} faces conferidas | {sr['candidates']} recortes. "+(f"Faltam {sr['missing_count']} faces visíveis; reanalisar ou revisar candidatos." if sr['needs_reanalysis'] else 'Conferir antes de finalizar.'))
                else:
                    hint=store.source_range_hint(sid);media_range.set(f"{sr['candidates']} recortes deste vídeo. "+(f"Nome sugere folhas {hint[0]}–{hint[1]}; confirme o intervalo." if hint else 'Defina intervalo e quantidade esperada.'))
            vals={**z,'missing_count':len(z['missing']),'conflict_count':len(z['conflicts'])}
            for key,var in count_vars.items():
                value=vals[key];var.set(f"{value} / {z['expected_faces']}" if key=='confirmed_unique' else f"{value} / {z['expected_leaves']}" if key=='complete_leaves' else str(value))
            account_line.set(f"{z['confirmed_unique']}/{z['expected_faces']} faces | {z['complete_leaves']} folhas completas | {z['pending']} a validar | {len(z['conflicts'])} conflitos");progress.configure(value=z['confirmed_unique'])
            detail.set(f"Ilegíveis: {z['illegible']} • Feedback: {z['training_examples']} exemplos • "+(('Conflitos: '+', '.join(map(str,z['conflicts'][:12]))) if z['conflicts'] else 'Sem conflito numérico.'))
            proceed.configure(state='normal' if z['complete'] else 'disabled')
        def select_candidate(cid):
            r=store.state['candidates'][cid];view['candidate']=cid
            if store.book_config()['numbering']=='folios':
                number.set('' if r.get('identity_needs_review') else str(r.get('leaf') or (r['ocr'].get('value') if r.get('ocr_numbering')=='folios' else '') or ''));side.set(r['side'].capitalize() if r.get('side') and not r.get('identity_needs_review') else 'Escolher lado')
            else:number.set(str(r['number'] or r['ocr'].get('value') or ''));side.set('Escolher lado')
            with Image.open(store.root/r['image']) as f:im=f.convert('RGB')
            review._mine_image=im;view['digit_box']=r.get('manual_digit_box');view['suggested_digit_box']=None;view['review_zoom']=1.;view['review_pan']=(0.,0.);zoom_var.set('100% do ajuste')
            view['annotation_suggestion']=similar_examples(store,cid,'pagina') if not any(a['kind']=='pagina' for a in r.get('annotations',[])) else None
            suggestions=[x for x in r['ocr'].get('evidence',[]) if isinstance(x,dict) and len(x.get('box',[]))==4]
            if len(suggestions)==1:view['suggested_digit_box']=list(suggestions[0]['box'])
            feedback_title.set(store.format_candidate(r)+' · identifique a folha e o lado' if store.book_config()['numbering']=='folios' else store.format_candidate(r)+' · confirmar face?')
            digit_info.set(('Sugestão: '+str(r['ocr'].get('value'))+' • confira') if view['suggested_digit_box'] else 'Marcar número')
            draw_review();draw_digit();near=len(r['similar_candidates']);info.set(f"{ {'pending':'A conferir','confirmed':'Identificada','duplicate':'Duplicada','discard':'Descartada','illegible':'Ilegível','additional':'Foto adicional'}.get(r['status'],r['status']) } • {r['seconds']:.2f}s • {r['method']} • {near} semelhantes a conferir"+(' • Duplicado exato' if r['exact_duplicate_of'] else ''))
            film.itemconfigure('mine_selected',outline=EDGE,width=1);film.dtag('mine_selected','mine_selected')
            for item in film.find_withtag('candidate_bg_'+cid):film.itemconfigure(item,outline=BLUE,width=2);film.addtag_withtag('mine_selected',item)
            for prev in film_extract.find_withtag('extract_selected'):film_extract.itemconfigure(prev,outline=EDGE,width=1)
            film_extract.dtag('extract_selected','extract_selected')
            for item in film_extract.find_withtag('extract_bg_'+cid):film_extract.itemconfigure(item,outline=BLUE,width=2);film_extract.addtag_withtag('extract_selected',item)
            if cid in view['visible_ids']:
                idx=view['visible_ids'].index(cid)-30*view['film_page'];total=max(1,min(30,len(view['visible_ids'])-30*view['film_page'])*107)
                if idx>=0:
                    for cv in (film,film_extract):
                        visible=max(1,cv.winfo_width());cv.xview_moveto(max(0.,min(1.,(idx*107-visible/2)/total)))
            carousel.highlight(cid,scroll=True)
        def refresh_film():
            sid=get_sid()
            rows=sorted([r for r in store.candidates() if r['source']==sid and r['status'] not in ('discard','illegible')],key=lambda r:(r['seconds'],r['box'],r['id'])) if sid else []
            view['visible_ids']=[r['id'] for r in rows];maxpage=max(0,(len(rows)-1)//30);view['film_page']=min(maxpage,view['film_page'])
            film.delete('all');film_extract.delete('all');view['photos']=[];x=5
            # Show most recent 100; review all remains available through queue dialog.
            for r in rows[30*view['film_page']:30*(view['film_page']+1)]:
                try:
                    with Image.open(store.root/r['image']) as f:im=f.convert('RGB');im.thumbnail((87,56),Image.Resampling.LANCZOS)
                    pic=ImageTk.PhotoImage(im);view['photos'].append(pic);tag='candidate_'+r['id'];film.create_rectangle(x,3,x+100,79,outline=BLUE if r['id']==view['candidate'] else EDGE,width=2 if r['id']==view['candidate'] else 1,fill='#fff',tags=(tag,'candidate_bg_'+r['id'])+ (('mine_selected',) if r['id']==view['candidate'] else ()));film.create_image(x+50,31,image=pic,tags=tag)
                    caption=('✓ ' if r.get('capture_quality')=='nitida' else '! ' if r.get('capture_quality')=='recapturar' else '')+store.short_candidate(r);film.create_text(x+50,64,text=caption,font=('Segoe UI',7),width=96,tags=tag);film.create_text(x+50,74,text=f"{r['seconds']:.1f}s",font=('Segoe UI',7),tags=tag)
                    film.tag_bind(tag,'<Button-1>',lambda e,k=r['id']:select_candidate(k))
                    film_extract.create_rectangle(x,3,x+100,79,outline=BLUE if r['id']==view['candidate'] else EDGE,width=2,fill='#fff',tags=(tag,'extract_bg_'+r['id']))
                    film_extract.create_image(x+50,31,image=pic,tags=tag);film_extract.create_text(x+50,64,text=caption,font=('Segoe UI',7),width=96,tags=tag);film_extract.create_text(x+50,74,text=f"{r['seconds']:.1f}s",font=('Segoe UI',7),tags=tag);film_extract.tag_bind(tag,'<Button-1>',lambda e,k=r['id']:select_candidate(k));x+=107
                except OSError:continue
            film.configure(scrollregion=(0,0,max(1,x),82));film_extract.configure(scrollregion=(0,0,max(1,x),82));refresh_count()
            strip_count.set(f"{len(rows)} ativos | lote {view['film_page']+1}/{maxpage+1}");extract_count.set(strip_count.get());carousel.render(rows[30*view['film_page']:30*(view['film_page']+1)],store.root,store.book_config()['numbering']=='folios',view['film_page'],maxpage,len(rows),view['candidate'],store.short_candidate)
            if view['candidate'] not in view['visible_ids']:view['candidate']=None
            if not view['candidate'] and rows:select_candidate(rows[30*view['film_page']]['id'])
            if not rows:
                review._mine_image=None;view['digit_box']=None;view['suggested_digit_box']=None;number.set('');side.set('Escolher lado');feedback_title.set('Nenhuma face extraída deste vídeo');draw_review();draw_digit()
        def change_film_page(delta):
            view['film_page']=max(0,view['film_page']+delta);view['candidate']=None;refresh_film()
        def next_candidate():
            ids=view['visible_ids']
            if not ids:return
            i=ids.index(view['candidate']) if view['candidate'] in ids else -1
            if i+1>=len(ids):return
            view['film_page']=(i+1)//30;refresh_film();select_candidate(ids[i+1])
        ttk.Button(strip_top,text='<',command=lambda:change_film_page(-1)).pack(side='right',padx=2)
        ttk.Button(strip_top,text='>',command=lambda:change_film_page(1)).pack(side='right',padx=2)
        ttk.Button(extract_top,text='<',command=lambda:change_film_page(-1)).pack(side='right',padx=2)
        ttk.Button(extract_top,text='>',command=lambda:change_film_page(1)).pack(side='right',padx=2)
        ttk.Button(extract_top,text='✓ Nítida + próxima',command=lambda:(mark_quality('nitida'),next_candidate())).pack(side='right',padx=2)
        ttk.Button(extract_top,text='Ampliar página',command=lambda:open_expanded('page')).pack(side='right',padx=2)
        def review_action(action,advance=False):
            cid=view['candidate']
            if not cid:return
            try:
                value=int(number.get()) if number.get().strip() else None
                event=(store.review_face(cid,action,value,side.get().lower(),digit_box=view.get('digit_box')) if store.book_config()['numbering']=='folios' else store.review(cid,action,value,digit_box=view.get('digit_box')))
                if advance:
                    refresh_film()
                    if action not in ('discard','illegible'):next_candidate()
                    return
                refresh_film();select_candidate(cid);status.configure(text='Feedback persistido. '+(f"Exemplares aprendidos: {event.get('model_update',{}).get('learned',0)}. " if event.get('model_update') else 'Sem recorte de numeral inequívoco para aprender. ')+'Original intacto.')
            except (ValueError,OSError,KeyError) as e:messagebox.showerror('Validação',str(e),parent=self.app)
        solid(primary_review,'Confirmar',lambda:review_action('confirm'),GREEN,'#087d57').grid(row=0,column=0,sticky='ew',padx=(0,2))
        solid(primary_review,'Confirmar + próxima >',lambda:review_action('correct',True),BLUE,'#2354c5').grid(row=0,column=1,sticky='ew',padx=(2,0))
        for i,(txt,cmd) in enumerate([('Ilegível — descartar',lambda:review_action('discard',True)),('Recapturar',lambda:mark_quality('recapturar')),('✓ Nítida',lambda:mark_quality('nitida')),('Foto adicional',lambda:link_additional())]):
            ttk.Button(controls_review,text=txt,command=cmd,style='WButton.TButton').grid(row=i//2,column=i%2,sticky='ew',padx=2,pady=1);controls_review.columnconfigure(i%2,weight=1)
        def link_additional():
            try:
                store.additional_photo(view['candidate'],store.face_id(int(number.get()),side.get().lower()) if store.book_config()['numbering']=='folios' else int(number.get()));refresh_film();select_candidate(view['candidate'])
            except (ValueError,OSError,KeyError) as e:messagebox.showerror('Foto adicional',str(e),parent=self.app)
        def mark_quality(quality):
            cid=view.get('candidate')
            if not cid:return
            try:
                store.quality_review(cid,quality)
                status.configure(text='Qualidade registrada; identidade continua independente.')
                refresh_film();select_candidate(cid)
            except (OSError,ValueError,KeyError) as e:messagebox.showerror('Qualidade',str(e),parent=self.app)
        def open_expanded(initial='page'):
            if not get_sid():return
            old=view.get('expanded')
            if old is not None and old.winfo_exists():old.lift();return
            sid=get_sid()
            w=tk.Toplevel(self.app);view['expanded']=w;w.title('Revisão ampliada — '+store.state['sources'][sid]['name']);w.geometry('1050x740');w.transient(self.app)
            try:w.state('zoomed')
            except tk.TclError:pass
            header=ttk.Frame(w);header.pack(fill='x',padx=12,pady=5)
            ttk.Label(header,text=store.state['sources'][sid]['name'],style='WHead.TLabel').pack(side='left')
            mode=tk.StringVar(value=initial);desc=tk.StringVar();exp_zoom=[1.];exp_pan=[0.,0.];exp_start=[];exp_zoom_text=tk.StringVar(value='100%')
            markbar=ttk.Frame(w);markbar.pack(fill='x',padx=12,pady=(0,3));exp_tool=tk.StringVar(value='none');exp_hint=tk.StringVar(value='Roda: zoom | botão direito: arrastar');exp_mark={'points':[],'cid':None,'viewport':None}
            focused=tk.Canvas(w,bg='#101827',highlightthickness=0);focused.pack(fill='both',expand=True,padx=12,pady=4)
            timebar=ttk.Frame(w);timebar.pack(fill='x',padx=12)
            ttk.Label(timebar,text='Posição do vídeo').pack(side='left');time_scale=ttk.Scale(timebar,from_=0,to=view['reader'].duration if view.get('reader') else 1,variable=pos);time_scale.pack(side='left',fill='x',expand=True,padx=8)
            ttk.Label(w,textvariable=desc).pack(fill='x',padx=12)
            bottom=ttk.Frame(w);bottom.pack(fill='x',padx=12,pady=5)
            ttk.Label(bottom,textvariable=number_caption).pack(side='left');ttk.Entry(bottom,textvariable=number,width=6).pack(side='left',padx=4)
            expand_side=ttk.Combobox(bottom,textvariable=side,values=['Frente','Verso'],state='readonly' if store.book_config()['numbering']=='folios' else 'disabled',width=12);expand_side.pack(side='left',padx=4)
            ef=tk.Canvas(w,bg='#edf2f8',height=102,highlightthickness=0);ef.pack(fill='x',padx=12)
            es=ttk.Scrollbar(w,orient='horizontal',command=ef.xview);es.pack(fill='x',padx=12,pady=(0,8));ef.configure(xscrollcommand=es.set)
            refs=[]
            def draw():
                if not w.winfo_exists():return
                r=store.state['candidates'].get(view.get('candidate'));im=view.get('image') if mode.get()=='video' else getattr(review,'_mine_image',None)
                if im is not None:
                    cw,ch=max(1,focused.winfo_width()),max(1,focused.winfo_height());ratio=min(cw/im.width,ch/im.height)*exp_zoom[0];ratio=min(ratio,8192/max(im.size));z=im.resize((max(1,round(im.width*ratio)),max(1,round(im.height*ratio))),Image.Resampling.LANCZOS);pic=ImageTk.PhotoImage(z);focused.delete('all');focused.create_image((cw-z.width)//2+exp_pan[0],(ch-z.height)//2+exp_pan[1],image=pic,anchor='nw');focused._mine_ref=pic
                    px=(cw-z.width)//2+exp_pan[0];py=(ch-z.height)//2+exp_pan[1]
                    exp_mark['viewport']=(px,py,z.width,z.height) if mode.get()=='page' else None
                    if mode.get()=='page' and r:
                        for a in r.get('annotations',[]):
                            xy=[v for pt in a['points'] for v in (px+pt[0]*z.width,py+pt[1]*z.height)]
                            if a['kind']=='numeral':focused.create_rectangle(px+a['box'][0]*z.width,py+a['box'][1]*z.height,px+a['box'][2]*z.width,py+a['box'][3]*z.height,outline='#1f9d75',width=3)
                            elif a['kind']=='pagina' and len(xy)>=6:focused.create_line(*xy,*xy[:2],fill='#2679ea',width=3)
                            elif a['kind']=='simbolo' and len(xy)>=4:focused.create_line(*xy,fill='#f2ce31',width=12,stipple='gray50',capstyle='round')
                else:exp_mark['viewport']=None;placeholder(focused,'Nenhum recorte selecionado.','#fff')
                desc.set(('Vídeo | '+f'{pos.get():.2f}s') if mode.get()=='video' else (store.format_candidate(r)+' | '+str(r.get('capture_quality','nitidez a conferir')) if r else 'Escolha uma miniatura deste vídeo'))
            def set_exp_tool(kind):
                exp_tool.set(kind);exp_mark['points']=[];exp_mark['cid']=None;focused.delete('exp_temp')
                if kind!='none' and mode.get()!='page':switch('page')
                exp_hint.set({'none':'Roda: zoom | botão direito: arrastar','pagina':'Contorne os limites da página','numeral':'Marque apenas o número impresso, se existir','simbolo':'Opcional: destaque um símbolo grande (extração na próxima etapa)'}[kind])
                focused.configure(cursor='crosshair' if kind!='none' else '')
            def exp_point(e,strict=False):
                vp=exp_mark['viewport']
                if mode.get()!='page' or not vp:return None
                x,y,a,b=vp
                if strict and not (x<=e.x<=x+a and y<=e.y<=y+b):return None
                return [max(0.,min(1.,(e.x-x)/max(1,a))),max(0.,min(1.,(e.y-y)/max(1,b)))]
            def exp_down(e):
                if exp_tool.get()=='none' or not view.get('candidate'):return
                p=exp_point(e,True)
                if p is not None:exp_mark.update(points=[p],cid=view['candidate'])
            def exp_motion(e):
                pts=exp_mark['points'];p=exp_point(e)
                if not pts or p is None or exp_mark['cid']!=view.get('candidate'):return
                x,y,a,b=exp_mark['viewport'];start=pts[-1]
                if exp_tool.get()=='numeral':
                    focused.delete('exp_temp');focused.create_rectangle(x+start[0]*a,y+start[1]*b,x+p[0]*a,y+p[1]*b,outline='#1f9d75',width=3,tags='exp_temp')
                else:
                    pts.append(p);focused.create_line(x+start[0]*a,y+start[1]*b,x+p[0]*a,y+p[1]*b,fill='#2679ea' if exp_tool.get()=='pagina' else '#f2ce31',width=3 if exp_tool.get()=='pagina' else 12,tags='exp_temp')
            def exp_up(e):
                pts=exp_mark['points'];cid=exp_mark['cid'];exp_mark.update(points=[],cid=None);p=exp_point(e)
                if pts and p is not None and cid==view.get('candidate'):
                    pts.append(p);persist_annotation(cid,exp_tool.get(),pts);draw();thumbs()
            for k,txt in [('none','Navegar'),('pagina','Contorno da página'),('numeral','Marcar número'),('simbolo','Marca-texto símbolo')]:
                ttk.Button(markbar,text=txt,command=lambda k=k:set_exp_tool(k),style='WButton.TButton').pack(side='left',padx=2)
            ttk.Label(markbar,textvariable=exp_hint).pack(side='left',padx=8)
            focused.bind('<ButtonPress-1>',exp_down);focused.bind('<B1-Motion>',exp_motion);focused.bind('<ButtonRelease-1>',exp_up)
            # Expose only for isolated native GUI test; same callbacks as visible controls.
            self.r21_media_actions['expanded_marks']={'set_tool':set_exp_tool,'down':exp_down,'motion':exp_motion,'up':exp_up,'viewport':lambda:exp_mark['viewport'],'canvas':focused}
            def thumbs():
                ef.delete('all');refs.clear()
                ids=view['visible_ids'][30*view['film_page']:30*(view['film_page']+1)]
                for j,cid in enumerate(ids):
                    r=store.state['candidates'][cid];x=5+118*j
                    try:
                        with Image.open(store.root/r['image']) as f:im=f.convert('RGB');im.thumbnail((106,70))
                    except OSError:continue
                    pic=ImageTk.PhotoImage(im);refs.append(pic);tag='ex'+cid
                    ef.create_rectangle(x,2,x+112,98,fill='#fff',outline=BLUE if cid==view['candidate'] else EDGE,width=2,tags=tag)
                    ef.create_image(x+56,36,image=pic,tags=tag);ef.create_text(x+56,79,text=store.short_candidate(r),font=('Segoe UI',7),width=106,tags=tag)
                    ef.create_text(x+56,92,text=('✓ ' if r.get('capture_quality')=='nitida' else '')+f"{r['seconds']:.1f}s",font=('Segoe UI',7),tags=tag)
                    ef.tag_bind(tag,'<Button-1>',lambda e,key=cid:choose(key))
                ef.configure(scrollregion=(0,0,max(1,118*len(ids)+8),102))
            def zoom_exp(mult=1.,reset=False):
                exp_zoom[0]=1. if reset else min(8.,max(1.,exp_zoom[0]*mult))
                if reset:exp_pan[:]=[0.,0.]
                exp_zoom_text.set(f'{exp_zoom[0]*100:.0f}%');draw()
            def drag_exp_start(e):exp_start[:]=[e.x,e.y,*exp_pan]
            def drag_exp_move(e):
                if exp_start:exp_pan[:]=[exp_start[2]+e.x-exp_start[0],exp_start[3]+e.y-exp_start[1]];draw()
            def choose(cid):
                select_candidate(cid);mode.set('page');zoom_exp(reset=True);thumbs()
            def switch(m):
                mode.set(m);exp_mark.update(points=[],cid=None);draw()
            def seek_exp(e=None):
                seek();mode.set('video');draw()
            def quality(q):
                mark_quality(q);draw();thumbs()
            def confirm():
                review_action('correct',True);draw();thumbs()
            def page_delta(delta):
                change_film_page(delta);mode.set('page');draw();thumbs()
            def sync_video():
                if not w.winfo_exists():return
                if mode.get()=='video' and view['playing']:draw()
                w.after(350,sync_video)
            def close():
                view['playing']=False;view['expanded']=None;w.destroy()
            ttk.Button(header,text='Vídeo',command=lambda:switch('video')).pack(side='left',padx=5)
            ttk.Button(header,text='Reproduzir / Pausar',command=lambda:(mode.set('video'),play(),draw())).pack(side='left',padx=5)
            ttk.Button(header,text='Página extraída',command=lambda:switch('page'),style='WButton.TButton').pack(side='left',padx=5)
            ttk.Button(header,text='−',command=lambda:zoom_exp(1/1.25),style='WButton.TButton').pack(side='left',padx=2)
            ttk.Button(header,text='+',command=lambda:zoom_exp(1.25),style='WButton.TButton').pack(side='left',padx=2)
            ttk.Button(header,text='Ajustar',command=lambda:zoom_exp(reset=True),style='WButton.TButton').pack(side='left',padx=2)
            ttk.Label(header,textvariable=exp_zoom_text).pack(side='left',padx=3)
            focused.bind('<MouseWheel>',lambda e:zoom_exp(1.25 if e.delta>0 else 1/1.25));focused.bind('<ButtonPress-3>',drag_exp_start);focused.bind('<B3-Motion>',drag_exp_move);focused.bind('<ButtonRelease-3>',lambda e:exp_start.clear())
            ttk.Button(header,text='Voltar',command=close).pack(side='right')
            ttk.Button(timebar,text='Capturar neste ponto',command=lambda:(capture_frame(),mode.set('page'),draw(),thumbs())).pack(side='right',padx=4)
            ttk.Button(bottom,text='✓ Nítida',command=lambda:quality('nitida')).pack(side='left',padx=3)
            ttk.Button(bottom,text='Recapturar',command=lambda:quality('recapturar')).pack(side='left',padx=3);ttk.Button(bottom,text='Ilegível — descartar',command=lambda:(review_action('discard',True),draw(),thumbs())).pack(side='left',padx=3)
            ttk.Button(bottom,text='Confirmar e próxima',style='WPrimary.TButton',command=confirm).pack(side='left',padx=3)
            ttk.Button(bottom,text='Lote anterior',command=lambda:page_delta(-1)).pack(side='right',padx=3)
            ttk.Button(bottom,text='Próximo lote',command=lambda:page_delta(1)).pack(side='right',padx=3)
            time_scale.bind('<ButtonRelease-1>',seek_exp);focused.bind('<Configure>',lambda e:draw());w.protocol('WM_DELETE_WINDOW',close);w.bind('<Escape>',lambda e:close());w.update_idletasks();draw();thumbs();sync_video()
        ttk.Button(range_buttons,text='Expandir vídeo',command=lambda:open_expanded('video')).grid(row=0,column=1,sticky='ew',padx=1);range_buttons.columnconfigure(0,weight=1);range_buttons.columnconfigure(1,weight=1)
        ttk.Button(action,text='Ampliar página',command=lambda:open_expanded('page')).pack(side='left',padx=2)
        def normalized_point(e):
            if not view.get('review_viewport'):return None
            x,y,w,h=view['review_viewport'];return [max(0.,min(1.,(e.x-x)/max(1,w))),max(0.,min(1.,(e.y-y)/max(1,h)))]
        def digit_down(e):
            if view['annotation_tool']=='none' or not view.get('candidate'):return
            p=normalized_point(e)
            if p:view['annotation_points']=[p];view['annotation_sid']=view['candidate']
        def digit_motion(e):
            pts=view.get('annotation_points',[])
            if not pts or view.get('annotation_sid')!=view.get('candidate'):return
            p=normalized_point(e)
            if not p:return
            x,y,w,h=view['review_viewport']
            if view['annotation_tool']=='numeral':
                review.delete('annotation_temp');a=pts[0];review.create_rectangle(x+a[0]*w,y+a[1]*h,x+p[0]*w,y+p[1]*h,width=2,outline='#1f9d75',tags='annotation_temp')
            else:
                a=pts[-1];pts.append(p);review.create_line(x+a[0]*w,y+a[1]*h,x+p[0]*w,y+p[1]*h,fill='#2679ea' if view['annotation_tool']=='pagina' else '#f2ce31',width=3 if view['annotation_tool']=='pagina' else 12,tags='annotation_temp')
        def digit_up(e):
            pts=view.pop('annotation_points',[]);view['annotation_points']=[]
            if not pts or view.get('annotation_sid')!=view.get('candidate'):return
            p=normalized_point(e)
            if not p:return
            pts.append(p);persist_annotation(view['candidate'],view['annotation_tool'],pts)
        def persist_annotation(cid,kind,pts):
            try:
                ev=store.record_annotation(cid,kind,pts)
                if kind=='numeral':
                    view['digit_box']=ev['box'];digit_info.set('Numeral marcado. Lendo recorte…')
                    def work():
                        try:val=store.read_marked_numeral(cid,ev['box']);events.put(('digit_result',cid,ev['id'],val))
                        except (ValueError,OSError,RuntimeError) as ex:events.put(('digit_result',cid,ev['id'],None))
                    threading.Thread(target=work,daemon=True).start()
                else:status.configure(text='Anotação registrada como exemplo de localização; não confirma identidade.')
                draw_review();draw_digit();refresh_film()
            except (OSError,ValueError,KeyError) as ex:status.configure(text=str(ex));draw_review()
        def queue_dialog():
            dialog=tk.Toplevel(self.app);dialog.title('Fila de validação');dialog.geometry('670x490');sid=get_sid();rows=[r for r in store.candidates() if r['source']==sid];lst=tk.Listbox(dialog);lst.pack(fill='both',expand=True,padx=10,pady=10)
            for r in rows:lst.insert('end',f"{r['status']} | {store.format_candidate(r)} | {r['seconds']:.2f}s | {r['id'][:8]}")
            def open_row(e=None):
                i=lst.curselection()
                if i:select_candidate(rows[i[0]]['id']);dialog.destroy()
            ttk.Button(dialog,text='Revisar selecionado',command=open_row).pack(pady=8);lst.bind('<Double-1>',open_row)
        def close_reader():
            view['playing']=False
            aid=view.pop('after',None)
            if aid is not None:
                try:c.after_cancel(aid)
                except tk.TclError:pass
            if view['reader']:view['reader'].close();view['reader']=None
        def refresh_sources():
            previous=get_sid()
            source_ids[:]=sorted((k for k,r in store.state['sources'].items() if source_filter.get()=='Todos' or (r['kind']=='video')==(source_filter.get()=='Vídeos')),key=lambda k:(store.state['sources'][k]['kind']!='video',store.state['sources'][k]['name'].casefold(),k))
            source.configure(values=[store.state['sources'][k]['name']+' ['+k[:8]+']' for k in source_ids])
            source_list.delete(0,'end')
            totals={}
            for rec in store.candidates():totals[rec['source']]=totals.get(rec['source'],0)+1
            for sid in source_ids:
                row=store.state['sources'][sid];source_list.insert('end',f"{row['name']} | {totals.get(sid,0)} recortes")
            if not source_ids:source.set('');view['source_id']=None
            if source_ids:
                index=source_ids.index(previous) if previous in source_ids else 0;view['source_id']=source_ids[index];source.current(index);source_list.selection_set(index);source_list.see(index)
        def select_source(e=None):
            i=source_list.curselection()
            if i and not (view['thread'] and view['thread'].is_alive()):
                source.current(i[0]);view['source_id']=source_ids[i[0]];view['candidate']=None;view['film_page']=0;refresh_film();open_source()
        source_list.bind('<<ListboxSelect>>',select_source);self.r21_media_actions['select_source']=select_source
        def select_filter(e=None):
            if view['thread'] and view['thread'].is_alive():return
            close_reader();view['candidate']=None;view['film_page']=0;refresh_sources();refresh_film();open_source()
        filter_combo.bind('<<ComboboxSelected>>',select_filter)
        def import_files():
            paths=filedialog.askopenfilenames(parent=self.app,title='Escolher mídia original do livro',filetypes=[('Vídeos e fotos','*.mp4 *.mov *.mkv *.avi *.webm *.jpg *.jpeg *.png *.webp *.tiff'),('Todos','*.*')]);
            if not paths:return
            imported=[]
            for p in paths:
                try:imported.append(store.source(p))
                except (OSError,ValueError) as e:messagebox.showwarning('Fonte',str(e),parent=self.app)
            source_filter.set('Vídeos' if any(Path(x).suffix.lower() in MEDIA for x in paths) else 'Fotos / índice')
            refresh_sources()
            new=next((sid for sid in imported if sid in source_ids),None)
            if new:
                ix=source_ids.index(new);view['source_id']=new;source.current(ix);source_list.selection_clear(0,'end');source_list.selection_set(ix);source_list.see(ix)
            view['film_page']=0;view['candidate']=None;refresh_film();open_source()
            # A range is deliberately requested at import for a single, newly selected video, not inferred as confirmed.
            if len(imported)==1 and new and store.state['sources'][new]['kind']=='video' and not store.state['sources'][new].get('range'):
                source_range_dialog()
        def open_source(e=None):
            if view['thread'] and view['thread'].is_alive():return
            close_reader();clear_source_preview();sid=get_sid()
            if not sid:return
            try:
                p=store.verify_source(sid);r=store.state['sources'][sid];media_title.set('ESTÚDIO DE EXTRAÇÃO — '+r['name']);media_meta.set(f"{r['kind'].title()} • {r['size']/1024/1024:.1f} MiB • SHA256 {sid[:12]}…")
                if r['kind']=='video':
                    rd=VideoReader(p);view['reader']=rd;media_meta.set(f"Duração: {rd.duration:.1f}s • {rd.fps:.2f} FPS • {rd.frames} fotogramas da fonte");scale.configure(to=rd.duration);pos.set(0.);stamp.configure(text=f"0.0 / {rd.duration:.1f}s");show_image(rd.get(0.),sid,0.)
                else:
                    with Image.open(p) as f:show_image(ImageOps.exif_transpose(f).convert('RGB'),sid,0.)
                    pos.set(0.);scale.configure(to=1);stamp.configure(text='Foto')
            except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:clear_source_preview();status.configure(text=str(e))
        def seek(e=None):
            if view['thread'] and view['thread'].is_alive():return
            if view['reader']:
                try:show_image(view['reader'].get(pos.get()),get_sid(),pos.get());stamp.configure(text=f"{pos.get():.1f} / {view['reader'].duration:.1f}s")
                except (OSError,RuntimeError,subprocess.SubprocessError) as ex:clear_source_preview();status.configure(text=str(ex));view['playing']=False
        def tick():
            if not c.winfo_exists():close_reader();return
            if not view['playing'] or not view['reader']:return
            pos.set(min(view['reader'].duration,pos.get()+.3));seek()
            if pos.get()>=view['reader'].duration:view['playing']=False;return
            view['after']=c.after(300,tick)
        def play():
            if not view['reader'] or (view['thread'] and view['thread'].is_alive()):return
            view['playing']=not view['playing']
            if view['playing']:tick()
        def manual_crop_down(e):
            if view['preview_kind']!='source' or not view['frame_identity']:return
            view['start']=(e.x,e.y)
            if view['rect']:canvas.delete(view['rect']);view['rect']=None
        def manual_crop_move(e):
            if view['start']:
                if view['rect']:canvas.delete(view['rect'])
                view['rect']=canvas.create_rectangle(*view['start'],e.x,e.y,outline='#ef9200',width=3)
        def manual_crop_up(e):
            if view['start'] and view['viewport'] and view['image']:
                px,py,dw,dh=view['viewport'];x1,y1=view['start'];x2,y2=e.x,e.y;im=view['image']
                b=[max(0,min(im.width,round((min(x1,x2)-px)*im.width/max(1,dw)))),max(0,min(im.height,round((min(y1,y2)-py)*im.height/max(1,dh)))),max(0,min(im.width,round((max(x1,x2)-px)*im.width/max(1,dw)))),max(0,min(im.height,round((max(y1,y2)-py)*im.height/max(1,dh))))]
                if b[2]-b[0]>=20 and b[3]-b[1]>=20:view['crop_box']=b
            view['start']=None
        def capture_frame():
            if not view['image'] or not get_sid() or view['preview_kind']!='source' or not view['frame_identity'] or view['frame_identity'][0]!=get_sid():status.configure(text='Nenhum fotograma válido da fonte selecionada.');return
            if view['thread'] and view['thread'].is_alive():return
            sid,timestamp=view['frame_identity'];im=view['image'];box=view.pop('crop_box',None)
            if box:rows=[{'image':im.crop(box),'box':box,'method':'recorte manual'}]
            else:rows=faces_from_frame(im)
            for r in rows:
                cid,_=store.add(sid,timestamp,r['image'],r['box'],r['method'],detect_number=ocr.get());select_candidate(cid)
            refresh_sources();refresh_film()
        def start(reanalyse=False):
            if not get_sid():return
            if view['thread'] and view['thread'].is_alive():return
            try:
                interval=0.5 if reanalyse else float(step.get())
                if not .1<=interval<=60:raise ValueError('Intervalo permitido: 0,1–60 segundos.')
            except (ValueError,tk.TclError) as e:status.configure(text=str(e));return
            view['playing']=False;sid=get_sid();use_ocr=ocr.get();scanner=MiningScanner(store,sid,ScanPlan(interval,1200,use_ocr,reanalyse),lambda i,n,t:events.put(('progress',i,n,t)))
            view['scanner']=scanner
            def work():
                try:
                    scanner.run()
                    sr=store.source_report(sid);last=store.state['checkpoint'].get(sid,{})
                    # One bounded retry only when even the number of eligible distinct image candidates is insufficient.
                    # More images do not prove physical coverage: otherwise wait for human review.
                    if not reanalyse and interval>.5 and not scanner.stop.is_set() and last.get('status')=='complete' and sr.get('automatic_retry_justified') and store.state['sources'][sid]['kind']=='video':
                        events.put(('retry',sr['eligible_unique_images'],sr['range']['expected_visible_faces']))
                        second=MiningScanner(store,sid,ScanPlan(.5,1200,use_ocr,True),lambda i,n,t:events.put(('progress',i,n,t)));view['scanner']=second;second.run()
                    events.put(('done',))
                except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:events.put(('error',str(e)))
            view['thread']=threading.Thread(target=work,daemon=True);view['thread'].start();status.configure(text='Extração automática iniciada. Candidatos aguardam validação.')
        def import_index():
            if view['thread'] and view['thread'].is_alive():return
            book=getattr(self.proj,'book',None)
            base=getattr(book,'base',None)
            if not base:return messagebox.showinfo('Índice', 'Não há índice nativo deste projeto.',parent=self.app)
            stop_event=threading.Event();view['index_stop']=stop_event;view['scanner']=None;view['playing']=False
            def work():
                try:
                    rec=store.import_reconciled(base,max_new=100,progress=lambda i,n,t:events.put(('progress',i,n,t)),stop=stop_event.is_set);events.put(('import_done',rec))
                except (OSError,ValueError,KeyError) as ex:events.put(('error',str(ex)))
            view['thread']=threading.Thread(target=work,daemon=True);view['thread'].start();status.configure(text='Reaproveitando até 100 referências do índice, sem confirmar páginas.')
        def pause():
            if view['scanner'] and view['thread'].is_alive():view['scanner'].paused.set();status.configure(text='Processamento pausado. As evidências já capturadas estão salvas.')
        def resume():
            if view['scanner'] and view['thread'].is_alive():view['scanner'].paused.clear();status.configure(text='Processamento retomado.')
            else:start()
        def stop():
            if view['scanner']:view['scanner'].stop.set()
            if view.get('index_stop'):view['index_stop'].set()
        def export_manifest():
            try:
                out=store.export_inventory()
                status.configure(text='Inventário conferido salvo em '+out.name+'. Importação no projeto exige etapa nativa explícita.')
            except (ValueError,OSError,KeyError) as e:messagebox.showerror('Inventário',str(e),parent=self.app)
        def poll():
            view['poll_id']=None
            if view.get('closing') or not c.winfo_exists():close_reader();stop();return
            refresh=False
            while True:
                try:event=events.get_nowait()
                except queue.Empty:break
                if event[0]=='digit_result':
                    if event[1]==view.get('candidate') and store.state['candidates'][event[1]].get('annotations',[])[-1]['id']==event[2]:
                        val=event[3];digit_info.set('Sugestão do recorte: '+str(val) if val else 'Sem leitura inequívoca no recorte');status.configure(text='OCR do recorte: '+(str(val) if val else 'sem leitura inequívoca')+' — confira e confirme manualmente.')
                        if val and not number.get().strip():number.set(str(val))
                elif event[0]=='progress':status.configure(text=f'Amostras analisadas: {event[1]}/{event[2]} • {event[3]:.2f}s. Candidatos ainda não confirmados.');refresh=True
                elif event[0]=='retry':status.configure(text=f"Faces distintas candidatas insuficientes ({event[1]}/{event[2]}). Uma reanálise a 0,5 s iniciada.");refresh=True
                elif event[0]=='done':refresh_sources();status.configure(text='Amostragem encerrada • revisar contabilidade/ausências.');refresh=True
                elif event[0]=='import_done':
                    receipt=event[1];status.configure(text=f"Índice reutilizado: {receipt['imported_candidates']} novas referências candidatas, {len(receipt['errors'])} erros. Repetir para próximos lotes.");refresh_sources();refresh=True
                else:status.configure(text='Falha de processamento: '+event[1]);refresh=True
            if refresh:refresh_film()
            view['poll_id']=c.after(250,poll)
        ttk.Button(toolbar,text='Escolher fonte',style='WButton.TButton',command=import_files).pack(fill='x',pady=2);ttk.Button(toolbar,text='Capturar fotograma',command=capture_frame).pack(fill='x',pady=2)
        tk.Button(timeline,text='▷ / II',command=play,bg='#192438',fg='white',activebackground='#30405a',activeforeground='white',bd=0,padx=7,pady=4).pack(side='left');scale.bind('<ButtonRelease-1>',seek)
        ttk.Button(controls_buttons,text='Extrair automaticamente',command=start,style='WPrimary.TButton').grid(row=0,column=0,columnspan=3,sticky='ew',pady=1)
        for j,(txt,cmd) in enumerate([('Pausar',pause),('Retomar',resume),('Parar',stop)]):
            ttk.Button(controls_buttons,text=txt,command=cmd).grid(row=1,column=j,sticky='ew',padx=1);controls_buttons.columnconfigure(j,weight=1)
        ttk.Label(capture_settings,text='Intervalo (s)').pack(side='left',padx=1);ttk.Entry(capture_settings,textvariable=step,width=4).pack(side='left');ttk.Checkbutton(capture_settings,text='OCR',variable=ocr).pack(side='left',padx=2)
        ttk.Button(capture_settings,text='Índice',command=import_index,style='WButton.TButton').pack(side='left',padx=2)
        ttk.Button(action,text='Revisar fila completa',style='WButton.TButton',command=queue_dialog).pack(side='left',padx=2)
        proceed=ttk.Button(action,text='Salvar inventário para decifração',style='WPrimary.TButton',command=export_manifest);proceed.pack(side='right',padx=2)
        source.bind('<<ComboboxSelected>>',open_source);canvas.bind('<Button-1>',manual_crop_down);canvas.bind('<B1-Motion>',manual_crop_move);canvas.bind('<ButtonRelease-1>',manual_crop_up);canvas.bind('<Configure>',lambda e:render_extraction_preview());review.bind('<Configure>',lambda e:draw_review());digit_canvas.bind('<Configure>',lambda e:draw_digit());review.bind('<Button-1>',digit_down);review.bind('<B1-Motion>',digit_motion);review.bind('<ButtonRelease-1>',digit_up)
        def destroy_mining(e):
            if e.widget is not c:return
            view['closing']=True;stop();close_reader()
            w=view.get('expanded')
            if w is not None and w.winfo_exists():w.destroy()
            for key in ('poll_id','initial_id'):
                aid=view.pop(key,None)
                if aid is not None:
                    try:c.after_cancel(aid)
                    except tk.TclError:pass
        c.bind('<Destroy>',destroy_mining,add='+')
        def compact_widgets(w):
            for child in w.winfo_children():
                if isinstance(child,ttk.Button) and child not in (extract_button,validate_button):
                    child.configure(style='R22MinePrimary.TButton' if child.cget('style')=='WPrimary.TButton' else 'R22Mine.TButton')
                compact_widgets(child)
        compact_widgets(body);compact_widgets(footer)
        self.r21_media_actions.update(select_candidate=select_candidate,seek=seek,position=pos,open_expanded=open_expanded,open_source=open_source,refresh_film=refresh_film,choose_carousel=choose_carousel,card_quality=card_quality,card_identify=card_identify,capture_frame=capture_frame,carousel=carousel,special_dialog=special_dialog,set_annotation_tool=set_annotation_tool,digit_down=digit_down,digit_motion=digit_motion,digit_up=digit_up);refresh_sources();refresh_film();view['poll_id']=c.after(250,poll)
        if source_ids:open_source()

def main():
    import argparse
    p=argparse.ArgumentParser(description='Mineração R21 local, candidatos e inventário revisado.')
    p.add_argument('--store',required=True,type=Path,help='Pasta de saída isolada, não a pasta da fonte.')
    sub=p.add_subparsers(dest='command',required=True)
    q=sub.add_parser('import-index');q.add_argument('base',type=Path);q.add_argument('--max-new',type=int,default=100);q.add_argument('--include-details',action='store_true')
    q=sub.add_parser('scan');q.add_argument('files',nargs='+',type=Path);q.add_argument('--step',type=float,default=1.);q.add_argument('--max-samples',type=int,default=1200);q.add_argument('--ocr',action='store_true')
    sub.add_parser('accounting')
    sub.add_parser('export-reviewed')
    args=p.parse_args();store=MiningStore(args.store)
    if args.command=='import-index':
        if args.max_new<1 or args.max_new>10000:raise ValueError('Limite do lote inválido')
        print(json.dumps(store.import_reconciled(args.base,args.max_new,args.include_details),ensure_ascii=False,indent=2))
    elif args.command=='scan':
        for path in args.files:
            sid=store.source(path);scanner=MiningScanner(store,sid,ScanPlan(args.step,args.max_samples,args.ocr))
            try:scanner.run()
            except KeyboardInterrupt:scanner.stop.set();raise
        print(json.dumps(store.accounting(),ensure_ascii=False,indent=2))
    elif args.command=='accounting':print(json.dumps(store.accounting(),ensure_ascii=False,indent=2))
    elif args.command=='export-reviewed':print(store.export_inventory())
if __name__=='__main__':main()
