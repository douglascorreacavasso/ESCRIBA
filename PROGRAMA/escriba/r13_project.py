"""Project-scoped navigation and reversible writing records; no scanner or HTR execution."""
from pathlib import Path
import json,os,uuid,datetime,hashlib,re
from collections import Counter
from .projeto_revisao import key,digest
def read(p,default):
    try:return json.loads(Path(p).read_text(encoding='utf8'))
    except FileNotFoundError:return default
def write_new(p,value):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    t=p.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    with t.open('x',encoding='utf8') as f:json.dump(value,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
    os.replace(t,p)
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
class ProjectState:
    def __init__(self,root):self.root=Path(root)/'PROJETOS_R13'
    def file(self,namespace):return self.root/key(namespace)/'navigation.json'
    def load(self,namespace):return read(self.file(namespace),{'page_id':None,'mode':'Livro','at':None})
    def remember(self,namespace,project,page_id,mode):
        state={'namespace':namespace,'name':project,'page_id':page_id,'mode':mode,'at':now()}
        write_new(self.file(namespace),state);return state
    def history(self):
        rows=[]
        for f in self.root.glob('*/navigation.json'):
            try:r=read(f,{});rows.append(r)
            except (ValueError,OSError):continue
        return sorted(rows,key=lambda r:r.get('at') or '',reverse=True)
    def save_writing(self,namespace,page,source,text,order,associations,decisions=None):
        if digest(source['path'])!=source['sha']:raise ValueError('A origem mudou; recarregue.')
        if not text.strip() and not associations:raise ValueError('Informe texto ou associe uma marca.')
        r={'id':uuid.uuid4().hex,'namespace':namespace,'page':page,'source_sha256':source['sha'],'at':now(),'text':text,'order':list(order),'associations':list(associations),'language_review':list(decisions or []),'confirmed_translation':False,'htr_trained':False}
        write_new(self.root/key(namespace)/'writing'/key(page)/(r['id']+'.json'),r);return r
    def writing(self,namespace,page,sha):
        rows=[]
        for f in (self.root/key(namespace)/'writing'/key(page)).glob('*.json'):
            try:r=read(f,{})
            except (ValueError,OSError):continue
            if r.get('namespace')==namespace and r.get('page')==page and r.get('source_sha256')==sha:rows.append(r)
        return sorted(rows,key=lambda r:r['at'])
    def approved_exact(self,namespace,fingerprint):
        matches=set()
        for f in (self.root/key(namespace)/'writing').glob('*/*.json'):
            try:r=read(f,{})
            except (ValueError,OSError):continue
            if r.get('namespace')!=namespace:continue
            for a in r.get('associations',[]):
                if a.get('human_confirmed') is True and a.get('crop_sha256')==fingerprint:matches.add(a['text'])
        return sorted(matches)
def crop_fingerprint(im,box):
    from .projeto_revisao import validbox
    if not validbox(box):return None
    w,h=im.size;b=[round(v*(w if i%2==0 else h)) for i,v in enumerate(box)]
    crop=im.crop(tuple(b)).convert('RGB')
    return hashlib.sha256((str(crop.size)+':RGB:').encode()+crop.tobytes()).hexdigest() if crop.width and crop.height else None
def edit_distance(a,b):
    row=list(range(len(b)+1))
    for x in a:
        nxt=[row[0]+1]
        for j,y in enumerate(b,1):nxt.append(min(row[j]+1,nxt[-1]+1,row[j-1]+(x!=y)))
        row=nxt
    return row[-1]
def dictionary(path):
    raw=Path(path).read_bytes();text=raw.decode('utf-8-sig')
    words={w.strip().casefold() for w in text.splitlines() if re.fullmatch(r"[^\W\d_]+(?:[-'][^\W\d_]+)*",w.strip(),re.UNICODE)}
    if not words:raise ValueError('Lista UTF-8 sem palavras válidas')
    return {'sha':hashlib.sha256(raw).hexdigest(),'words':words,'name':Path(path).name}
def suggest(text,d):
    if not d:return []
    words=d['words'];out=[]
    for m in re.finditer(r"[^\W\d_]+(?:[-'][^\W\d_]+)*",text,re.UNICODE):
        w=m.group();low=w.casefold()
        if low in words:continue
        threshold=1 if len(low)<6 else 2
        options=sorted((edit_distance(low,v),v) for v in words if abs(len(v)-len(low))<=threshold)
        options=[(n,v) for n,v in options if n<=threshold]
        if options:
            best=options[0][0];out.append({'span':list(m.span()),'original':w,'alternatives':[v for n,v in options if n==best][:5],'distance':best,'dictionary_sha':d['sha'],'confirmed':False})
    return out
