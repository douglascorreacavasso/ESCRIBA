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
            ocr=number if number is not None else (suggest_number(image,self.state['expected_faces']) if detect_number and not exact else {'value':None,'method':'numeração a conferir','evidence':[]})
            if detect_number and not exact:
                learned=learned_suggestion(image,FeedbackDigitModel(self.root/'ml'),self.state['expected_faces'])
                if ocr['value'] is None and learned['value'] is not None:ocr=learned
                elif learned['value'] is not None and learned['value']!=ocr['value']:
                    ocr={'value':None,'method':'OCR e exemplares divergentes — revisar','evidence':ocr['evidence']+learned['evidence']}
            rec={'id':identity,'source':source_id,'seconds':float(timecode),'box':list(box),'method':method,'image':stored,'image_sha256':sha256(self.root/stored),'pixel_sha256':pixel_hash,'dhash':finger,'sharpness':sharpness(image),'exact_duplicate_of':exact,'similar_candidates':similar[:12],'status':'duplicate' if exact else 'pending','ocr':ocr,'number':None,'leaf':None,'side':None,'created':utc()}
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

    def review(self,candidate_id,action,number=None,operator='operador local',digit_box=None):
        if action not in {'confirm','correct','discard','illegible','pending'}:raise ValueError('Ação desconhecida.')
        with self.lock:
            rec=self.state['candidates'][candidate_id];source=self.verify_source(rec['source'])
            
            if sha256(self.root/rec['image'])!=rec['image_sha256']:raise ValueError('Recorte alterado; validação inválida.')
            if action in {'confirm','correct'}:
                if number is None and action=='confirm':number=rec['ocr']['value']
                if isinstance(number,bool) or not isinstance(number,int) or not 1<=number<=self.state['expected_faces']:raise ValueError('Confirme um número entre 1 e 200.')
            else:number=None
            old={'status':rec['status'],'number':rec['number']};status='confirmed' if action in {'confirm','correct'} else ('pending' if action=='pending' else action)
            rec.update(status=status,number=number,leaf=(number+1)//2 if number else None,side=('frente' if number%2 else 'verso') if number else None)
            event={'id':uuid.uuid4().hex,'session':self.state['session'],'source_sha256':rec['source'],'crop_sha256':rec['image_sha256'],'candidate':candidate_id,'seconds':rec['seconds'],'old':old,'action':action,'label':number,'operator':operator,'at':utc(),'ml_training':'example_recorded_not_model_trained'}
            _atomic_json(self.root/'feedback'/f"{event['id']}.json",event);self.state['feedback'].append(event);self.save()
            # Learn only from a specifically selected digit crop or a single OCR region.
            if action in {'confirm','correct'}:
                if digit_box is None:
                    boxes=[x['box'] for x in rec['ocr'].get('evidence',[]) if isinstance(x,dict) and len(x.get('box',[]))==4]
                    if len(boxes)==1:digit_box=boxes[0]
                if isinstance(digit_box,(list,tuple)) and len(digit_box)==4 and all(isinstance(v,(int,float)) and 0<=v<=1 for v in digit_box) and digit_box[0]<digit_box[2] and digit_box[1]<digit_box[3]:
                    with Image.open(self.root/rec['image']) as im:crop=crop_normalized(im,digit_box)
                    learned=FeedbackDigitModel(self.root/'ml').learn(crop,number,event['id'])
                    _atomic_json(self.root/'ml'/'updates'/(event['id']+'.json'),{'feedback':event['id'],'box':list(digit_box),'crop_sha256':_hash_image(crop),'model_update':learned})
                    event['model_update']=learned
            return event
    def additional_photo(self,candidate_id,number):
        """Explicitly link an additional photograph to an already confirmed face."""
        with self.lock:
            confirmed=[r for r in self.state['candidates'].values() if r['status']=='confirmed' and r['number']==number and r['id']!=candidate_id]
            if not confirmed:raise ValueError('Confirme primeiro uma fotografia de referência da face.')
            rec=self.state['candidates'][candidate_id];self.verify_source(rec['source'])
            if sha256(self.root/rec['image'])!=rec['image_sha256']:raise ValueError('Recorte alterado; validação inválida.')
            event={'id':uuid.uuid4().hex,'session':self.state['session'],'source_sha256':rec['source'],'crop_sha256':rec['image_sha256'],'candidate':candidate_id,'seconds':rec['seconds'],'old':{'status':rec['status'],'number':rec['number']},'action':'additional','label':number,'reference':confirmed[0]['id'],'operator':'operador local','at':utc(),'ml_training':'example_recorded_not_model_trained'}
            _atomic_json(self.root/'feedback'/f"{event['id']}.json",event);rec.update(status='additional',number=number,leaf=(number+1)//2,side='frente' if number%2 else 'verso',reference=confirmed[0]['id']);self.state['feedback'].append(event);self.save();return event
    def checkpoint(self,source,seconds,status):
        with self.lock:self.state['checkpoint'][source]={'seconds':seconds,'status':status,'time':utc()};self.save()
    def accounting(self):
        with self.lock:
            refs={};rows=list(self.state['candidates'].values())
            for r in rows:
                if r['status']=='confirmed' and r['number'] is not None:refs.setdefault(r['number'],[]).append(r['id'])
            conflicts={n:ids for n,ids in refs.items() if len({self.state['candidates'][i]['pixel_sha256'] for i in ids})>1}
            # One physical image cannot be asserted to represent two different faces.
            identities={}
            for r in rows:
                if r['status']=='confirmed':identities.setdefault(r['pixel_sha256'],set()).add(r['number'])
            contradictory=set(n for v in identities.values() if len(v)>1 for n in v)
            valid=sorted(set(refs)-set(conflicts)-contradictory)
            leaves={i:(2*i-1 in valid and 2*i in valid) for i in range(1,self.state['expected_leaves']+1)}
            missing=sorted(set(range(1,self.state['expected_faces']+1))-set(valid))
            return {'expected_faces':self.state['expected_faces'],'expected_leaves':self.state['expected_leaves'],'confirmed_unique':len(valid),'complete_leaves':sum(leaves.values()),'fronts':sum(n%2==1 for n in valid),'versos':sum(n%2==0 for n in valid),'candidates':len(rows),'pending':sum(x['status']=='pending' for x in rows),'exact_duplicates':sum(x['exact_duplicate_of'] is not None for x in rows),'additional_photos':sum(x['status']=='additional' for x in rows),'discarded':sum(x['status']=='discard' for x in rows),'illegible':sum(x['status']=='illegible' for x in rows),'missing':missing,'conflicts':sorted(set(conflicts)|contradictory),'confirmed_numbers':valid,'training_examples':len(self.state['feedback']),'complete':not missing and not conflicts and not contradictory}
    def export_inventory(self):
        with self.lock:
            z=self.accounting()
            if not z['complete']:raise ValueError('Inventário incompleto ou com conflitos. Nenhuma exportação final.')
            validated=[];verified_sources=set()
            for n in range(1,self.state['expected_faces']+1):
                r=next(x for x in self.state['candidates'].values() if x['status']=='confirmed' and x['number']==n)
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

class MiningScanner:
    def __init__(self,store,source,plan=None,on_progress=None):
        self.store=store;self.source=source;self.plan=plan or ScanPlan();self.on_progress=on_progress or (lambda *_:None);self.stop=threading.Event();self.paused=threading.Event()
    def run(self):
        p=self.store.verify_source(self.source);r=self.store.state['sources'][self.source]
        if r['kind']=='photo':
            with Image.open(p) as raw:im=ImageOps.exif_transpose(raw).convert('RGB')
            for face in faces_from_frame(im):self.store.add(self.source,0.,face['image'],face['box'],face['method'],detect_number=self.plan.ocr)
            self.store.checkpoint(self.source,0.,'complete');self.on_progress(1,1,0.);return
        video=VideoReader(p)
        try:
            increment=max(float(self.plan.step_seconds),1/video.fps)
            if self.plan.max_samples<1 or not math.isfinite(increment):raise ValueError('Amostragem inválida.')
            start=0.;last=self.store.state['checkpoint'].get(self.source,{})
            if last.get('status') in {'running','paused','stopped'}:start=float(last.get('seconds',0))+increment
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
                    for face in faces_from_frame(frame):self.store.add(self.source,float(t),face['image'],face['box'],face['method'],detect_number=self.plan.ocr)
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
            return tk.Button(parent,text=text,command=cmd,bg=color,fg='white',activebackground=active,activeforeground='white',disabledforeground='#e2e8f0',font=('Segoe UI Semibold',10),relief='flat',bd=0,pady=4,cursor='hand2',takefocus=True,highlightthickness=1,highlightbackground=color)
        footer=panel(c);footer.pack(side='bottom',fill='x',pady=(6,0))
        status=tk.Label(footer,text='Escolha o vídeo ou fotos para analisar.',bg=CARD,fg=MUTED,font=('Segoe UI',9),anchor='w',justify='left',wraplength=680);status.pack(side='left',fill='x',expand=True,padx=10,pady=6)
        action=ttk.Frame(footer,style='WInner.TFrame');action.pack(side='right',padx=6,pady=4)
        body=tk.Frame(c,bg=LIGHT);body.pack(fill='both',expand=True)
        body.columnconfigure(0,weight=1,uniform='mine-cols');body.columnconfigure(1,weight=1,uniform='mine-cols');body.rowconfigure(0,weight=1)
        left=panel(body);right=panel(body);left.grid(row=0,column=0,sticky='nsew',padx=(0,5));right.grid(row=0,column=1,sticky='nsew',padx=(5,0))
        # Proportional width, no rigid pane splitting or oversized widget geometry.
        left.columnconfigure(0,weight=1);left.rowconfigure(2,weight=1)
        right.columnconfigure(0,weight=1);right.rowconfigure(1,weight=1,minsize=143)
        lhead=tk.Frame(left,bg=CARD);lhead.grid(row=0,column=0,sticky='ew',padx=10,pady=(8,4))
        media_title=tk.StringVar(value='ESTÚDIO DE EXTRAÇÃO DE VÍDEO / FOTOS');label(lhead,textvariable=media_title,font=('Segoe UI Semibold',11)).pack(fill='x')
        media_meta=tk.StringVar(value='Selecione uma mídia original do livro para iniciar a mineração.');label(lhead,textvariable=media_meta,fg=MUTED,font=('Segoe UI',8)).pack(fill='x')
        source_row=tk.Frame(left,bg=CARD);source_row.grid(row=1,column=0,sticky='ew',padx=10,pady=(0,5))
        source_ids=[];selected_source=tk.StringVar(value='');source=ttk.Combobox(source_row,state='readonly',textvariable=selected_source,width=10);source.pack(side='left',fill='x',expand=True)
        toolbar=tk.Frame(source_row,bg=CARD);toolbar.pack(side='right',padx=(5,0))
        player=tk.Frame(left,bg='#111a2b');player.grid(row=2,column=0,sticky='nsew',padx=10,pady=(0,4));player.columnconfigure(0,weight=1);player.rowconfigure(1,weight=1)
        frame_top=tk.Frame(player,bg='#111a2b');frame_top.grid(row=0,column=0,sticky='ew',padx=7,pady=(5,1));label(frame_top,'PREVIEW DA FONTE',font=('Segoe UI Semibold',8),fg='#d9e5f4',bg='#111a2b').pack(side='left')
        framing=tk.StringVar(value='Sem fotograma');label(frame_top,textvariable=framing,font=('Segoe UI Semibold',8),fg='#71e0b6',bg='#111a2b').pack(side='right')
        canvas=tk.Canvas(player,bg='#111a2b',highlightthickness=0,height=1,width=1);canvas.grid(row=1,column=0,sticky='nsew')
        timeline=tk.Frame(player,bg='#192438');timeline.grid(row=2,column=0,sticky='ew',padx=0,pady=0)
        pos=tk.DoubleVar(value=0.);stamp=label(timeline,'Sem vídeo',font=('Segoe UI',8),fg='#e6edf7',bg='#192438',width=17);stamp.pack(side='right',padx=6)
        scale=ttk.Scale(timeline,from_=0,to=1,variable=pos);scale.pack(side='right',fill='x',expand=True,padx=7,pady=4)
        # Strip and operational controls below the video area (like the approved mock).
        strip_frame=tk.Frame(left,bg=CARD);strip_frame.grid(row=3,column=0,sticky='ew',padx=10,pady=(1,4))
        strip_top=tk.Frame(strip_frame,bg=CARD);strip_top.pack(fill='x');label(strip_top,'FOTOGRAMAS EXTRAÍDOS & DETECÇÃO DE FACES',font=('Segoe UI Semibold',9)).pack(side='left');strip_count=tk.StringVar(value='0 candidatos');label(strip_top,textvariable=strip_count,font=('Segoe UI',8),fg=MUTED).pack(side='right')
        film=tk.Canvas(strip_frame,bg='#edf2f8',height=82,width=1,highlightthickness=0);film.pack(fill='x',pady=(3,0))
        bar=ttk.Scrollbar(strip_frame,orient='horizontal',command=film.xview);bar.pack(fill='x');film.configure(xscrollcommand=bar.set)
        controls=tk.Frame(left,bg=CARD);controls.grid(row=4,column=0,sticky='ew',padx=10,pady=(0,7))
        controls_buttons=tk.Frame(controls,bg=CARD);controls_buttons.pack(fill='x')
        capture_settings=tk.Frame(controls,bg=CARD);capture_settings.pack(fill='x',pady=(4,0))
        step=tk.DoubleVar(value=1.);ocr=tk.BooleanVar(value=bool(shutil.which('tesseract')))
        # Right: evidence card and separately magnified digit (never fabricated).
        rhead=tk.Frame(right,bg=CARD);rhead.grid(row=0,column=0,sticky='ew',padx=10,pady=(8,3));label(rhead,'VALIDAÇÃO DO MINERADOR (ML)',font=('Segoe UI Semibold',11)).pack(fill='x');label(rhead,'Confirmação da captura, identificação da face e feedback rastreável.',font=('Segoe UI',8),fg=MUTED).pack(fill='x')
        evidence=tk.Frame(right,bg=CARD);evidence.grid(row=1,column=0,sticky='nsew',padx=10,pady=(3,4));evidence.columnconfigure(0,weight=3,uniform='evidence');evidence.columnconfigure(1,weight=1,uniform='evidence');evidence.rowconfigure(0,weight=1)
        review=tk.Canvas(evidence,bg='#e8f0f8',highlightthickness=1,highlightbackground=EDGE,height=1,width=1);review.grid(row=0,column=0,sticky='nsew',padx=(0,8))
        digit_panel=panel(evidence);digit_panel.grid(row=0,column=1,sticky='nsew');digit_panel.columnconfigure(0,weight=1);digit_panel.rowconfigure(1,weight=1)
        label(digit_panel,'NUMERAL',font=('Segoe UI Semibold',9),justify='center',anchor='center').grid(row=0,column=0,sticky='ew',padx=5,pady=(5,3))
        digit_canvas=tk.Canvas(digit_panel,bg='#ecf5f2',highlightthickness=0,height=1,width=1);digit_canvas.grid(row=1,column=0,sticky='nsew',padx=4,pady=2)
        digit_info=tk.StringVar(value='Marcar número');label(digit_panel,textvariable=digit_info,font=('Segoe UI',8),fg=MUTED,justify='center',anchor='center',wraplength=120).grid(row=2,column=0,sticky='ew',padx=2,pady=(1,2))
        feedback_card=panel(right);feedback_card.grid(row=2,column=0,sticky='ew',padx=10,pady=(1,5));feedback_card.columnconfigure(0,weight=1)
        feedback_title=tk.StringVar(value='Selecione a face a validar');label(feedback_card,textvariable=feedback_title,font=('Segoe UI Semibold',10),justify='center',anchor='center').grid(row=0,column=0,sticky='ew',padx=8,pady=(5,2))
        info=tk.StringVar(value='Nenhum candidato selecionado');label(feedback_card,textvariable=info,fg=MUTED,font=('Segoe UI',8),wraplength=480,justify='left').grid(row=1,column=0,sticky='ew',padx=8,pady=(0,2))
        number_row=tk.Frame(feedback_card,bg=CARD);number_row.grid(row=2,column=0,sticky='ew',padx=8,pady=(0,3));number=tk.StringVar();label(number_row,'Número (1–200)',font=('Segoe UI Semibold',9)).pack(side='left');ttk.Entry(number_row,textvariable=number,width=7).pack(side='left',padx=5);label(number_row,'Arraste o numeral para ensinar o modelo.',font=('Segoe UI',8),fg=MUTED).pack(side='left',padx=4)
        primary_review=tk.Frame(feedback_card,bg=CARD);primary_review.grid(row=3,column=0,sticky='ew',padx=8,pady=(0,4));primary_review.columnconfigure(0,weight=1,uniform='confirm');primary_review.columnconfigure(1,weight=1,uniform='confirm')
        controls_review=tk.Frame(feedback_card,bg=CARD);controls_review.grid(row=4,column=0,sticky='ew',padx=8,pady=(0,5))
        # Accounting is a separate card of measured counts — physical leaves ≠ faces.
        accounting=panel(right,bg='#f7f9fc');accounting.grid(row=3,column=0,sticky='ew',padx=10,pady=(1,3));accounting.columnconfigure(0,weight=1)
        account_head=tk.Frame(accounting,bg='#f7f9fc');account_head.grid(row=0,column=0,sticky='ew',padx=8,pady=(5,4));label(account_head,'CONTABILIDADE DE PÁGINAS',font=('Segoe UI Semibold',10),bg='#f7f9fc').pack(side='left');label(account_head,'100 folhas / 200 faces',font=('Segoe UI Semibold',8),fg=BLUE,bg='#e6efff',padx=7,pady=3).pack(side='right')
        counts=tk.Frame(accounting,bg='#f7f9fc');counts.grid(row=1,column=0,sticky='ew',padx=6);count_vars={}
        for j in range(3):counts.columnconfigure(j,weight=1,uniform='countcol')
        fields=[('complete_leaves','Folhas completas'),('fronts','Frentes'),('versos','Versos'),('confirmed_unique','Faces confirmadas'),('pending','A validar'),('missing_count','Ausentes'),('exact_duplicates','Duplicadas'),('conflict_count','Conflitos'),('additional_photos','Fotos adicionais')]
        for i,(key,title) in enumerate(fields):
            box=panel(counts);box.grid(row=i//3,column=i%3,sticky='ew',padx=1,pady=1);box.columnconfigure(0,weight=1);count_vars[key]=tk.StringVar(value='—');label(box,title,font=('Segoe UI',8),fg=MUTED).grid(row=0,column=0,sticky='w',padx=2);label(box,textvariable=count_vars[key],font=('Segoe UI Semibold',8),fg=GREEN if key=='confirmed_unique' else RED if key=='conflict_count' else TEXT).grid(row=0,column=1,sticky='e',padx=2)
        progress=ttk.Progressbar(accounting,maximum=200,mode='determinate');progress.grid(row=2,column=0,sticky='ew',padx=8,pady=(3,2))
        detail=tk.StringVar(value='Aguardando fontes.');label(accounting,textvariable=detail,font=('Segoe UI',8),fg=MUTED,bg='#f7f9fc',wraplength=490,justify='left').grid(row=3,column=0,sticky='ew',padx=8,pady=(0,5))
        view={'reader':None,'playing':False,'after':None,'image':None,'candidate':None,'photos':[],'scanner':None,'thread':None,'viewport':None,'start':None,'rect':None}
        events=queue.Queue()
        self.r21_media_view=view;self.r21_media_widgets={'review':review,'numeral':digit_canvas,'player':canvas,'accounting':accounting}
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
            view['review_viewport']=paint(review,im,over)
        def show_image(im):
            view['image']=im;rows=faces_from_frame(im);view['overlay']=[r['box'] for r in rows];view['viewport']=paint(canvas,im,view['overlay']);framing.set('Enquadramento candidato' if rows else 'Sem enquadramento')

        def refresh_count():
            z=store.accounting()
            vals={**z,'missing_count':len(z['missing']),'conflict_count':len(z['conflicts'])}
            for key,var in count_vars.items():
                value=vals[key];var.set(f"{value} / {z['expected_faces']}" if key=='confirmed_unique' else f"{value} / {z['expected_leaves']}" if key=='complete_leaves' else str(value))
            progress.configure(value=z['confirmed_unique']);strip_count.set(f"{z['candidates']} candidatos")
            detail.set(f"Ilegíveis: {z['illegible']} • Feedback: {z['training_examples']} exemplos • "+(('Conflitos: '+', '.join(map(str,z['conflicts'][:12]))) if z['conflicts'] else 'Sem conflito numérico.'))
            proceed.configure(state='normal' if z['complete'] else 'disabled')
        def select_candidate(cid):
            r=store.state['candidates'][cid];view['candidate']=cid;number.set(str(r['number'] or r['ocr'].get('value') or ''))
            with Image.open(store.root/r['image']) as f:im=f.convert('RGB')
            review._mine_image=im;view['digit_box']=None;view['suggested_digit_box']=None
            suggestions=[x for x in r['ocr'].get('evidence',[]) if isinstance(x,dict) and len(x.get('box',[]))==4]
            if len(suggestions)==1:view['suggested_digit_box']=list(suggestions[0]['box'])
            predicted=r['number'] or r['ocr'].get('value')
            feedback_title.set(f"Página {predicted:02d} — confirmar número?" if isinstance(predicted,int) else 'Face candidata — informe ou confirme o número')
            digit_info.set(('Sugestão: '+str(r['ocr'].get('value'))+' • confira') if view['suggested_digit_box'] else 'Marcar número')
            draw_review();draw_digit();near=len(r['similar_candidates']);info.set(f"{r['status']} • {r['seconds']:.2f}s • {r['method']} • {near} semelhantes a conferir"+(' • Duplicado exato' if r['exact_duplicate_of'] else ''))
            film.itemconfigure('mine_selected',outline=EDGE,width=1);film.dtag('mine_selected','mine_selected')
            for item in film.find_withtag('candidate_bg_'+cid):film.itemconfigure(item,outline=BLUE,width=2);film.addtag_withtag('mine_selected',item)
        def refresh_film():
            rows=store.candidates();film.delete('all');view['photos']=[];x=5
            # Show most recent 100; review all remains available through queue dialog.
            for r in rows[-100:]:
                try:
                    with Image.open(store.root/r['image']) as f:im=f.convert('RGB');im.thumbnail((87,56),Image.Resampling.LANCZOS)
                    pic=ImageTk.PhotoImage(im);view['photos'].append(pic);tag='candidate_'+r['id'];film.create_rectangle(x,3,x+100,79,outline=BLUE if r['id']==view['candidate'] else EDGE,width=2 if r['id']==view['candidate'] else 1,fill='#fff',tags=(tag,'candidate_bg_'+r['id'])+ (('mine_selected',) if r['id']==view['candidate'] else ()));film.create_image(x+50,31,image=pic,tags=tag)
                    caption=f"P. {r['number'] or r['ocr'].get('value') or '?'} | {r['seconds']:.1f}s";film.create_text(x+50,68,text=caption,font=('Segoe UI',8),tags=tag)
                    film.tag_bind(tag,'<Button-1>',lambda e,k=r['id']:select_candidate(k));x+=107
                except OSError:continue
            film.configure(scrollregion=(0,0,max(1,x),82));refresh_count()
            if not view['candidate'] and rows:select_candidate(rows[0]['id'])
        def review_action(action):
            cid=view['candidate']
            if not cid:return
            try:
                value=int(number.get()) if number.get().strip() else None
                event=store.review(cid,action,value,digit_box=view.get('digit_box'))
                refresh_film();select_candidate(cid);status.configure(text='Feedback persistido. '+(f"Exemplares aprendidos: {event.get('model_update',{}).get('learned',0)}. " if event.get('model_update') else 'Sem recorte de numeral inequívoco para aprender. ')+'Original intacto.')
            except (ValueError,OSError,KeyError) as e:messagebox.showerror('Validação',str(e),parent=self.app)
        solid(primary_review,'✓ Confirmar • Treinar ML',lambda:review_action('confirm'),GREEN,'#087d57').grid(row=0,column=0,sticky='ew',padx=(0,3))
        solid(primary_review,'✎ Corrigir número',lambda:review_action('correct'),RED,'#b72c3f').grid(row=0,column=1,sticky='ew',padx=(3,0))
        for i,(txt,cmd) in enumerate([('Descartar',lambda:review_action('discard')),('Ilegível',lambda:review_action('illegible')),('Recapturar',lambda:review_action('pending')),('Foto adicional',lambda:link_additional())]):
            ttk.Button(controls_review,text=txt,command=cmd,style='WButton.TButton').grid(row=0,column=i,sticky='ew',padx=2);controls_review.columnconfigure(i,weight=1)
        def link_additional():
            try:
                store.additional_photo(view['candidate'],int(number.get()));refresh_film();select_candidate(view['candidate'])
            except (ValueError,OSError,KeyError) as e:messagebox.showerror('Foto adicional',str(e),parent=self.app)
        def digit_down(e):
            view['digit_start']=(e.x,e.y)
        def digit_up(e):
            if not view.get('digit_start') or not view.get('review_viewport'):return
            x,y,w,h=view['review_viewport'];ax,ay=view.pop('digit_start');b=[max(0.,min(1.,(min(ax,e.x)-x)/max(1,w))),max(0.,min(1.,(min(ay,e.y)-y)/max(1,h))),max(0.,min(1.,(max(ax,e.x)-x)/max(1,w))),max(0.,min(1.,(max(ay,e.y)-y)/max(1,h)))]
            if b[2]-b[0]>.004 and b[3]-b[1]>.004:
                view['digit_box']=b;digit_info.set('Recorte manual');draw_review();draw_digit();status.configure(text='Recorte do numeral selecionado para aprendizado após confirmação.')
        def queue_dialog():
            dialog=tk.Toplevel(self.app);dialog.title('Fila de validação');dialog.geometry('670x490');rows=store.candidates();lst=tk.Listbox(dialog);lst.pack(fill='both',expand=True,padx=10,pady=10)
            for r in rows:lst.insert('end',f"{r['status']} • P. {r['number'] or r['ocr'].get('value') or '?'} • {r['seconds']:.2f}s • {r['id'][:8]}")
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
            previous=source_ids[source.current()] if 0<=source.current()<len(source_ids) else None
            source_ids[:]=sorted(store.state['sources'],key=lambda k:(store.state['sources'][k]['kind']!='video',store.state['sources'][k]['name'].casefold(),k))
            source.configure(values=[store.state['sources'][k]['name']+' ['+k[:8]+']' for k in source_ids])
            if source_ids:source.current(source_ids.index(previous) if previous in source_ids else 0)
        def import_files():
            paths=filedialog.askopenfilenames(parent=self.app,title='Escolher mídia original do livro',filetypes=[('Vídeos e fotos','*.mp4 *.mov *.mkv *.avi *.webm *.jpg *.jpeg *.png *.webp *.tiff'),('Todos','*.*')]);
            if not paths:return
            for p in paths:
                try:store.source(p)
                except (OSError,ValueError) as e:messagebox.showwarning('Fonte',str(e),parent=self.app)
            refresh_sources();open_source()
        def open_source(e=None):
            if source.current()<0:return
            if view['thread'] and view['thread'].is_alive():return
            close_reader();sid=source_ids[source.current()]
            try:
                p=store.verify_source(sid);r=store.state['sources'][sid];media_title.set('ESTÚDIO DE EXTRAÇÃO — '+r['name']);media_meta.set(f"{r['kind'].title()} • {r['size']/1024/1024:.1f} MiB • SHA256 {sid[:12]}…")
                if r['kind']=='video':
                    rd=VideoReader(p);view['reader']=rd;media_meta.set(f"Duração: {rd.duration:.1f}s • {rd.fps:.2f} FPS • {rd.frames} fotogramas da fonte");scale.configure(to=rd.duration);pos.set(0.);stamp.configure(text=f"0.0 / {rd.duration:.1f}s");show_image(rd.get(0.))
                else:
                    with Image.open(p) as f:show_image(ImageOps.exif_transpose(f).convert('RGB'))
                    pos.set(0.);scale.configure(to=1);stamp.configure(text='Foto')
            except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as e:status.configure(text=str(e))
        def seek(e=None):
            if view['thread'] and view['thread'].is_alive():return
            if view['reader']:
                try:show_image(view['reader'].get(pos.get()));stamp.configure(text=f"{pos.get():.1f} / {view['reader'].duration:.1f}s")
                except (OSError,RuntimeError,subprocess.SubprocessError) as ex:status.configure(text=str(ex));view['playing']=False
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
            if not view['image'] or source.current()<0:return
            if view['thread'] and view['thread'].is_alive():return
            sid=source_ids[source.current()];im=view['image'];box=view.pop('crop_box',None)
            if box:rows=[{'image':im.crop(box),'box':box,'method':'recorte manual'}]
            else:rows=faces_from_frame(im)
            for r in rows:
                cid,_=store.add(sid,pos.get(),r['image'],r['box'],r['method'],detect_number=ocr.get());select_candidate(cid)
            refresh_film()
        def start():
            if source.current()<0:return
            if view['thread'] and view['thread'].is_alive():return
            try:
                interval=float(step.get())
                if not .1<=interval<=60:raise ValueError('Intervalo permitido: 0,1–60 segundos.')
            except (ValueError,tk.TclError) as e:status.configure(text=str(e));return
            view['playing']=False;sid=source_ids[source.current()];scanner=MiningScanner(store,sid,ScanPlan(interval,1200,ocr.get()),lambda i,n,t:events.put(('progress',i,n,t)))
            view['scanner']=scanner
            def work():
                try:scanner.run();events.put(('done',))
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
                if event[0]=='progress':status.configure(text=f'Amostras analisadas: {event[1]}/{event[2]} • {event[3]:.2f}s. Candidatos ainda não confirmados.');refresh=True
                elif event[0]=='done':status.configure(text='Amostragem encerrada • revisar contabilidade/ausências.');refresh=True
                elif event[0]=='import_done':
                    receipt=event[1];status.configure(text=f"Índice reutilizado: {receipt['imported_candidates']} novas referências candidatas, {len(receipt['errors'])} erros. Repetir para próximos lotes.");refresh_sources();refresh=True
                else:status.configure(text='Falha de processamento: '+event[1]);refresh=True
            if refresh:refresh_film()
            view['poll_id']=c.after(250,poll)
        ttk.Button(toolbar,text='Escolher fonte',style='WButton.TButton',command=import_files).pack(side='left',padx=3);ttk.Button(toolbar,text='Capturar fotograma',command=capture_frame).pack(side='left',padx=3)
        tk.Button(timeline,text='▷ / II',command=play,bg='#192438',fg='white',activebackground='#30405a',activeforeground='white',bd=0,padx=7,pady=4).pack(side='left');scale.bind('<ButtonRelease-1>',seek)
        for label,cmd in [('Extrair automaticamente',start),('Pausar',pause),('Retomar',resume),('Parar',stop)]:ttk.Button(controls_buttons,text=label,command=cmd,style='WPrimary.TButton' if label.startswith('Extrair') else 'WButton.TButton').pack(side='left',padx=2,fill='x',expand=True)
        ttk.Label(capture_settings,text='Intervalo (s)').pack(side='left',padx=(5,0));ttk.Entry(capture_settings,textvariable=step,width=4).pack(side='left');ttk.Checkbutton(capture_settings,text='OCR',variable=ocr).pack(side='left',padx=4);ttk.Button(capture_settings,text='Reaproveitar índice',command=import_index,style='WButton.TButton').pack(side='right',padx=2)
        ttk.Button(action,text='Revisar fila completa',style='WButton.TButton',command=queue_dialog).pack(side='left',padx=2)
        proceed=ttk.Button(action,text='Salvar inventário para decifração',style='WPrimary.TButton',command=export_manifest);proceed.pack(side='right',padx=2)
        source.bind('<<ComboboxSelected>>',open_source);canvas.bind('<Button-1>',manual_crop_down);canvas.bind('<B1-Motion>',manual_crop_move);canvas.bind('<ButtonRelease-1>',manual_crop_up);canvas.bind('<Configure>',lambda e:view.update(viewport=paint(canvas,view['image'],view.get('overlay'))) if view['image'] is not None else placeholder(canvas,'Selecione um vídeo ou fotos para iniciar a extração.','#d9e5f4'));review.bind('<Configure>',lambda e:draw_review());digit_canvas.bind('<Configure>',lambda e:draw_digit());review.bind('<Button-1>',digit_down);review.bind('<ButtonRelease-1>',digit_up)
        def destroy_mining(e):
            if e.widget is not c:return
            view['closing']=True;stop();close_reader()
            for key in ('poll_id','initial_id'):
                aid=view.pop(key,None)
                if aid is not None:
                    try:c.after_cancel(aid)
                    except tk.TclError:pass
        c.bind('<Destroy>',destroy_mining,add='+')
        refresh_sources();refresh_film();view['poll_id']=c.after(250,poll)
        if source_ids:view['initial_id']=c.after_idle(open_source)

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
