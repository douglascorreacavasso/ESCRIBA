"""Human-reviewed hierarchical digitization, never semantic inference from ink alone."""
from pathlib import Path
import hashlib,json,os,uuid,io,math
import numpy as np
import cv2
from PIL import Image,ImageDraw,ImageFilter
from .projeto_revisao import digest
from .r17_group_crops import group_crop

def stable(x):return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def atomic(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name(path.name+'.'+uuid.uuid4().hex+'.tmp')
    with tmp.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
def jsonbytes(obj):return json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2).encode('utf8')
def cuts(values):
    v=sorted(set(round(float(x),6) for x in values))
    if any(not math.isfinite(x) or not .01<x<.99 for x in v) or any(b-a<.015 for a,b in zip(v,v[1:])):raise ValueError('Divisoes proximas demais ou fora da imagem')
    return v

def ink_mask(im,threshold=15,remove_rules=False,connected_only=False):
    rgba=np.array(im.convert('RGBA'));gray=cv2.cvtColor(rgba[:,:,:3],cv2.COLOR_RGB2GRAY)
    bg=cv2.GaussianBlur(gray,(0,0),max(2,min(12,min(gray.shape)/15)))
    delta=bg.astype(np.int16)-gray.astype(np.int16)
    otsu,_=cv2.threshold(gray,0,255,cv2.THRESH_BINARY_INV|cv2.THRESH_OTSU)
    dark_limit=max(0,otsu-max(0,int(threshold)-10)*.45)
    m=(((gray<=dark_limit)|((delta>=int(threshold))&(gray<=otsu+7))) & (rgba[:,:,3]>0)).astype(np.uint8)*255
    if remove_rules and m.shape[1]>=40:
        # Remove long horizontal proposals, preserve supported vertical intersections.
        k=cv2.getStructuringElement(cv2.MORPH_RECT,(max(25,round(m.shape[1]*.62)),1));rules=cv2.morphologyEx(m,cv2.MORPH_OPEN,k)
        vertical=cv2.morphologyEx(m,cv2.MORPH_OPEN,cv2.getStructuringElement(cv2.MORPH_RECT,(1,max(3,min(11,round(m.shape[0]*.025))))));m=cv2.bitwise_or(cv2.subtract(m,rules),cv2.bitwise_and(rules,vertical))
    if connected_only:
        # Optional; do not apply to multi-part glyphs or infer missing long strokes.
        closed=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8));n,labels,stats,_=cv2.connectedComponentsWithStats(closed,8)
        if n>1:
            dominant=1+int(np.argmax(stats[1:,cv2.CC_STAT_AREA]));m=(labels==dominant).astype(np.uint8)*255
    return Image.fromarray(m,'L')

def propose_divisions(mask,axis):
    m=np.asarray(mask)>0;length=m.shape[axis];orth=m.shape[1-axis]
    if length<12 or orth<3:return []
    projection=m.sum(axis=1-axis);active=projection>=max(1,round(orth*.008));runs=[];start=None
    for i,on in enumerate(list(active)+[False]):
        if on and start is None:start=i
        elif not on and start is not None:
            if i-start>=2:runs.append((start,i))
            start=None
    if len(runs)<2:return []
    gap=max(3,round(length*(.018 if axis==0 else .012)))
    proposals=[round((a[1]+b[0])/(2*length),6) for a,b in zip(runs,runs[1:]) if b[0]-a[1]>=gap]
    return cuts(proposals[:100]) if proposals else []
def intervals(v):return list(zip([0.]+cuts(v),cuts(v)+[1.]))
def line_crop(group,line_cuts,index):
    a,b=intervals(line_cuts)[index];return group.crop((0,round(a*group.height),group.width,round(b*group.height))),(a,b)
def occurrences(group,origin,page_size,state):
    x0,y0,x1,y1=origin;pw,ph=page_size;items=[]
    for li,(a,b) in enumerate(intervals(state['line_cuts'])):
        for si,(c,d) in enumerate(intervals(state['symbol_cuts'].get(str(li),[]))):
            lx0,lx1=round(c*group.width),round(d*group.width);ly0,ly1=round(a*group.height),round(b*group.height)
            if lx1<=lx0 or ly1<=ly0:continue
            bbox=[(x0+lx0)/pw,(y0+ly0)/ph,(x0+lx1)/pw,(y0+ly1)/ph]
            ident=stable([state['project'],state['page'],state['source_sha'],state['group'],li,si,bbox])[:24]
            items.append(dict(id=ident,line=li+1,ordinal=si+1,local_box=[lx0,ly0,lx1,ly1],page_box=bbox))
    return items

def apply_brush(mask,ops):
    out=mask.copy();draw=ImageDraw.Draw(out);w,h=out.size
    for op in ops:
        x,y,r,add=op;x=float(x);y=float(y);r=float(r)
        if not (0<=x<=1 and 0<=y<=1 and 0<r<=.2):raise ValueError('Pincel invalido')
        radius=max(1,round(r*min(w,h)));cx=round(x*(w-1));cy=round(y*(h-1));draw.ellipse((cx-radius,cy-radius,cx+radius,cy+radius),fill=255 if add else 0)
    return out

def trace_rgba(mask):
    ink=Image.new('RGBA',mask.size,(0,0,0,0));ink.putalpha(mask);return ink

def shape_vector(mask):
    box=mask.getbbox()
    if not box:return None
    im=mask.crop(box);im.thumbnail((42,42),Image.Resampling.LANCZOS);result=Image.new('L',(48,48));result.paste(im,((48-im.width)//2,(48-im.height)//2));return np.asarray(result)>=128

def similarity(a,b):
    x,y=shape_vector(a),shape_vector(b)
    if x is None or y is None:return None
    return float((x&y).sum()/max(1,(x|y).sum()))

class GroupStore:
    def __init__(self,base,project,page,source,region,page_size,origin,group_order=1):
        self.source=source;self.project_dir=Path(base)/stable(project);self.key=stable([project,page,source['sha'],region['id'],region.get('box'),region.get('polygon')]);self.root=self.project_dir/self.key
        self.initial=dict(version=1,project=project,page=page,page_label=str(page),source_sha=source['sha'],group=region['id'],group_order=int(group_order),group_type=region.get('type','Indeterminado'),group_box=region['box'],polygon=region.get('polygon'),page_size=list(page_size),origin=list(origin),line_cuts=[],symbol_cuts={},symbols={},alerts={},notes='',lines_confirmed=False,confirmed_line_partitions=[],group_confirmed=False,revision=0)
    def load(self):
        p=self.root/'current.json'
        if not p.is_file():return self.initial.copy()|{'line_cuts':[],'symbol_cuts':{},'symbols':{},'alerts':{}}
        state=json.loads(p.read_text(encoding='utf8'))
        if any(state.get(k)!=self.initial[k] for k in ('project','page','source_sha','group','group_box','polygon','origin')):raise ValueError('Registro de outra origem')
        state.setdefault('alerts',{});state.setdefault('lines_confirmed',False);state.setdefault('confirmed_line_partitions',[]);return state
    def commit(self,state):
        if digest(self.source['path'])!=self.source['sha']:raise ValueError('Origem alterada')
        if state['source_sha']!=self.source['sha']:raise ValueError('Origem incompatível')
        state=dict(state);state['revision']=int(state['revision'])+1;data=jsonbytes(state);rev=self.root/'revisions'/f"{state['revision']:06d}-{hashlib.sha256(data).hexdigest()[:12]}.json"
        if rev.exists():raise ValueError('Revisao ja existe')
        atomic(rev,data);atomic(self.root/'current.json',data);return state
    def update_cuts(self,state,line=None,values=None):
        value=cuts(values);state=dict(state)
        if line is None:
            if value==state['line_cuts']:return state
            state['line_cuts']=value;state['symbol_cuts']={};state['symbols']={};state['alerts']={};state['lines_confirmed']=False;state['confirmed_line_partitions']=[]
        else:
            if value==state['symbol_cuts'].get(str(line),[]):return state
            state['symbol_cuts']=dict(state['symbol_cuts']);state['symbol_cuts'][str(line)]=value;state['symbols']={k:r for k,r in state['symbols'].items() if r['line']!=line+1};state['alerts']={k:r for k,r in state['alerts'].items() if r['line']!=line+1};state['confirmed_line_partitions']=[i for i in state['confirmed_line_partitions'] if i!=line]
        state['group_confirmed']=False;return self.commit(state)
    def confirm_partition(self,state,line=None):
        state=dict(state);state['group_confirmed']=False
        if line is None:state['lines_confirmed']=True
        else:
            if not state['lines_confirmed']:raise ValueError('Confira primeiro as divisoes de linhas')
            if not 0<=line<len(intervals(state['line_cuts'])):raise ValueError('Linha inexistente')
            state['confirmed_line_partitions']=sorted(set(state['confirmed_line_partitions']+[int(line)]))
        return self.commit(state)
    def set_order(self,state,page_label,order):
        if not str(page_label).strip() or not 1<=int(order)<=10000:raise ValueError('Identificacao ou ordem invalida')
        state=dict(state);state['page_label']=str(page_label).strip()[:200];state['group_order']=int(order);state['group_confirmed']=False;return self.commit(state)
    def confirm_symbol(self,state,occ,mask,params,ops,note=''):
        if not mask.getbbox():raise ValueError('Traco vazio; indique ou ajuste o simbolo')
        if list(mask.size)!=[occ['local_box'][2]-occ['local_box'][0],occ['local_box'][3]-occ['local_box'][1]]:raise ValueError('Mascara fora da caixa original')
        b=io.BytesIO();mask.save(b,format='PNG');data=b.getvalue();sha=hashlib.sha256(data).hexdigest();target=self.root/'masks'/(sha+'.png')
        if not target.exists():atomic(target,data)
        state=dict(state);state['symbols']=dict(state['symbols']);state['symbols'][occ['id']]=dict(occ,mask_sha=sha,params=params,ops=ops,note=str(note)[:2000],confirmed=True);state['alerts']=dict(state.get('alerts',{}));state['alerts'].pop(occ['id'],None);state['group_confirmed']=False;return self.commit(state)
    def mark_alert(self,state,occ,note):
        state=dict(state);state['alerts']=dict(state.get('alerts',{}));state['alerts'][occ['id']]=dict(occ,note=str(note)[:2000],confirmed=False);state['symbols']=dict(state['symbols']);state['symbols'].pop(occ['id'],None);state['group_confirmed']=False;return self.commit(state)
    def mask(self,record):
        p=self.root/'masks'/(record['mask_sha']+'.png')
        if digest(p)!=record['mask_sha']:raise ValueError('Mascara alterada')
        with Image.open(p) as im:return im.convert('L')
    def confirm_group(self,state,items):
        if not state.get('lines_confirmed') or set(state.get('confirmed_line_partitions',[]))!=set(range(len(intervals(state['line_cuts'])))):raise ValueError('Confira as divisoes de linhas e de simbolos antes do grupo')
        if not items or any(not state['symbols'].get(x['id'],{}).get('confirmed') for x in items):raise ValueError('Ainda existem simbolos nao conferidos')
        for x in items:self.mask(state['symbols'][x['id']])
        state=dict(state);state['group_confirmed']=True;return self.commit(state)
    def compare(self,mask,exclude=None,limit=8):
        results=[]
        for p in self.project_dir.glob('*/current.json'):
            try:
                data=json.loads(p.read_text(encoding='utf8'))
                if data.get('project')!=self.initial['project']:continue
                symbols=list(data.get('symbols',{}).values());symbols.sort(key=lambda r:(r['line'],r['ordinal']))
                for i,r in enumerate(symbols):
                    if not r.get('confirmed') or r['id']==exclude:continue
                    h=r['mask_sha'];fp=p.parent/'masks'/(h+'.png')
                    if digest(fp)!=h:continue
                    with Image.open(fp) as im:score=similarity(mask,im.convert('L'))
                    if score is not None:results.append(dict(id=r['id'],page=data['page'],page_label=data['page_label'],group=data['group'],line=r['line'],ordinal=r['ordinal'],page_box=r['page_box'],score=score,prev=symbols[i-1]['id'] if i>0 else None,next=symbols[i+1]['id'] if i+1<len(symbols) else None,note=r.get('note',''),meaning=None))
            except (OSError,ValueError,KeyError,TypeError):continue
        return sorted(results,key=lambda x:(-x['score'],x['id']))[:limit]

def reconstruction_ready(expected_group_keys,states,all_pages_confirmed=False):
    if not all_pages_confirmed or not expected_group_keys:return False
    return set(expected_group_keys)==set(states) and all(v.get('group_confirmed') and v.get('symbols') for v in states.values())
