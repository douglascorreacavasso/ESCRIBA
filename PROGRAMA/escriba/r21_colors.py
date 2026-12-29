"""ESCRIBA R21: physical ink palette, independent color markings and contextual review.

The extraction is a deterministic, source-linked candidate detector, not an HTR
engine; palette extraction does not establish the pigment's chemical identity.
Vector output uses editable paths and preserves observed ink color estimates.
Color markup never mutates the source crop or the vector's ink layer.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
import hashlib, json, os, re, uuid, math
from xml.etree import ElementTree as ET
import numpy as np
from PIL import Image, ImageFilter, ImageDraw, ImageEnhance

DEFAULT_MARKS=('#2960DB','#E62891','#E4B900','#10A35C','#EE731D')
HEX=re.compile(r"^#[0-9A-Fa-f]{6}$")

def checked_hex(value: str) -> str:
    if not isinstance(value,str) or not HEX.fullmatch(value):
        raise ValueError("Cor inválida; use #RRGGBB.")
    return value.upper()

def rgbhex(rgb) -> str:
    return '#' + ''.join(f'{int(v):02X}' for v in rgb)

def rgb_of(hexcode):
    value=checked_hex(hexcode)
    return tuple(int(value[i:i+2],16) for i in (1,3,5))

def sha_file(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1<<20),b''):h.update(block)
    return h.hexdigest()

def sha_image(im):
    im=im.convert('RGBA')
    prefix=f'{im.size[0]}x{im.size[1]}:RGBA:'.encode()
    return hashlib.sha256(prefix+im.tobytes()).hexdigest()

def _mask_array(mask,size):
    if mask.size!=size:
        raise ValueError('Máscara e recorte precisam ter as mesmas dimensões.')
    return np.asarray(mask.convert('L'))>0

def candidate_color_mask(image, sensitivity=30):
    """Candidate mask from local dark contrast and local chromatic contrast.

    Use on a selected crop or manually review a whole-page mask. It does not
    turn high-saturation paper or stains into a claim of physical ink.
    """
    sensitivity=int(sensitivity)
    if not 5<=sensitivity<=100:raise ValueError('Sensibilidade fora de 5–100.')
    im=image.convert('RGB');a=np.asarray(im,dtype=np.int16)
    if min(im.size)<3:raise ValueError('Recorte pequeno demais.')
    # Local envelope follows uneven lighting; the second branch catches bright
    # chromatic strokes such as fluorescent highlighter that are not very dark.
    k=max(3,min(17,(min(im.size)//10)|1))
    gray=im.convert('L')
    lum=np.asarray(gray,dtype=np.int16)
    upper=np.asarray(gray.filter(ImageFilter.MaxFilter(k)),dtype=np.int16)
    background=np.asarray(im.filter(ImageFilter.MedianFilter(k)),dtype=np.int16)
    contrast=np.max(np.abs(a-background),axis=2)
    chroma=a.max(2)-a.min(2)
    bg_chroma=background.max(2)-background.min(2)
    mask=(upper-lum>=sensitivity)|((chroma-bg_chroma>=sensitivity)&(contrast>=sensitivity))
    return Image.fromarray(mask.astype('uint8')*255,'L')

def extract_ink_palette(image,mask=None,max_colors=6,sensitivity=30):
    """Return observed RGB medians and coverage of masked source pixels.

    Counts describe the sampled mask, not OCR or ML confidence. Explicit
    masks are preferred; automatic masks stay marked as candidates.
    """
    if not 1<=int(max_colors)<=16:raise ValueError('Paleta limitada a 1–16 cores.')
    source=image.convert('RGB')
    chosen=mask if mask is not None else candidate_color_mask(source,sensitivity)
    rgb=np.asarray(source)[_mask_array(chosen,source.size)]
    if not len(rgb):return []
    # Deterministic bounded 4-bit RGB bins; combine nearby candidate colors.
    keys=(rgb[:,0].astype('uint16')//16)*256+(rgb[:,1].astype('uint16')//16)*16+rgb[:,2].astype('uint16')//16
    order_pixels=np.argsort(keys,kind='stable');ordered_rgb=rgb[order_pixels]
    uniq,starts,counts=np.unique(keys[order_pixels],return_index=True,return_counts=True)
    order=sorted(range(len(uniq)),key=lambda i:(-int(counts[i]),int(uniq[i])))
    # Keep even small but distinct chromatic strokes. Ignore one-pixel noise.
    minimum=max(2,math.ceil(len(rgb)*.003))
    clusters=[]
    for j in order:
        if counts[j]<minimum and clusters:continue
        px=ordered_rgb[starts[j]:starts[j]+counts[j]]
        representative=np.median(px,axis=0).astype(int)
        nearest=next((i for i,c in enumerate(clusters) if np.linalg.norm(representative-c['rgb'])<=27),None)
        if nearest is None:
            if len(clusters)>=max_colors:continue
            clusters.append({'rgb':representative,'count':len(px)})
        else:
            c=clusters[nearest];n=c['count']+len(px)
            c['rgb']=np.rint((c['rgb']*c['count']+representative*len(px))/n).astype(int);c['count']=n
    clusters.sort(key=lambda x:-x['count'])
    return [
        {'hex':rgbhex(c['rgb']),'rgb':[int(x) for x in c['rgb']],
         'pixels':int(c['count']),'coverage':round(c['count']/len(rgb),5),
         'source':'masked_observed_rgb','automatic_mask':mask is None}
        for c in clusters
    ]

def source_color_rgba(image,mask,flat_color=None):
    """Preserve observed per-pixel RGB behind the approved mask.

    Optional sampled flat RGB is a preview, never treated as exact physical
    pigment. Transparent pixels contain zero RGB to prevent bleed.
    """
    im=image.convert('RGB');m=mask.convert('L')
    selected=_mask_array(m,im.size)
    a=np.zeros((im.height,im.width,4),dtype=np.uint8)
    a[:,:,:3]=np.asarray(im)
    if flat_color is not None:a[:,:,:3]=rgb_of(flat_color)
    a[:,:,:3][~selected]=0
    a[:,:,3]=np.asarray(m)
    return Image.fromarray(a,'RGBA')

def preview_marking(image,mask,color,opacity=.36):
    """Compose a non-destructive overlay, not an edited source."""
    if not 0<=float(opacity)<=1:raise ValueError('Opacidade inválida.')
    src=image.convert('RGBA')
    _mask_array(mask,src.size)
    overlay=Image.new('RGBA',src.size,rgb_of(color))
    overlay.putalpha(mask.convert('L').point(lambda x:round(x*float(opacity))))
    return Image.alpha_composite(src,overlay)

def sampled_color(image,x,y):
    im=image.convert('RGB')
    x=int(x);y=int(y)
    if not(0<=x<im.width and 0<=y<im.height):raise ValueError('Amostra fora do recorte.')
    return rgbhex(im.getpixel((x,y)))

def path_colors(paths,image,mask,palette=None):
    """Assign sampled physical ink candidate colors to normalized paths.

    At each path point use the nearest masked sample in a local window, then
    choose nearest observed palette color. This avoids filling marker colors
    or paper into the SVG. Paths with no ink evidence are left unknown.
    """
    im=image.convert('RGB');a=np.asarray(im);m=_mask_array(mask,im.size);w,h=im.size
    pal=palette if palette is not None else extract_ink_palette(im,mask)
    colors=np.array([rgb_of(p['hex']) for p in pal]) if pal else None
    if colors is None:return [None for _ in paths]
    out=[]
    r=max(2,min(9,round(min(w,h)*.05)))
    for path in paths:
        votes=Counter()
        for point in path:
            x,y=map(float,point[:2])
            if not(0<=x<=1 and 0<=y<=1):raise ValueError('Caminho fora da página.')
            px=min(w-1,round(x*(w-1)));py=min(h-1,round(y*(h-1)))
            left=max(0,px-r);right=min(w,px+r+1);top=max(0,py-r);bottom=min(h,py+r+1)
            coords=np.argwhere(m[top:bottom,left:right])
            if not len(coords):continue
            dy=coords[:,0]+top-py;dx=coords[:,1]+left-px
            nearest=coords[np.argmin(dx*dx+dy*dy)]
            sample=a[nearest[0]+top,nearest[1]+left].astype(int)
            k=int(np.argmin(((colors-sample)**2).sum(1)))
            votes[pal[k]['hex']]+=1
        out.append(votes.most_common(1)[0][0] if votes else None)
    return out

def export_color_svg(path,paths,colors,size,width=2.0,markings=(),source_sha='',curve=0.0,path_builder=None):
    """Editable SVG vector, separate hidden markup layer; atomic save.

    Unresolved paths use neutral gray and are annotated; no claim of exact
    reconstruction. Markups use only normalized rectangle overlays.
    """
    w,h=map(int,size)
    if w<1 or h<1 or not 0<float(width)<=100:raise ValueError('Dimensões inválidas.')
    if len(paths)!=len(colors):raise ValueError('Cor faltando para caminho.')
    ns='http://www.w3.org/2000/svg';ET.register_namespace('',ns)
    root=ET.Element('{'+ns+'}svg',{'viewBox':f'0 0 {w} {h}','width':str(w),'height':str(h)})
    meta=ET.SubElement(root,'metadata');meta.text=json.dumps({'source_sha256':source_sha,'scope':'vector_color_candidate','physical_pigment_verified':False,'markup_separate':True},ensure_ascii=False)
    ink=ET.SubElement(root,'g',{'id':'ink-vector','fill':'none','stroke-linecap':'round','stroke-linejoin':'round'})
    for i,(points,col) in enumerate(zip(paths,colors)):
        coords=[]
        for point in points:
            x,y=map(float,point[:2])
            if not(0<=x<=1 and 0<=y<=1):raise ValueError('Coordenada de vetor inválida.')
            coords.append((x*(w-1),y*(h-1)))
        if len(coords)<2:continue
        d='M '+' L '.join(f'{x:.5f},{y:.5f}' for x,y in coords)
        if path_builder is not None:
            native=ET.fromstring(path_builder([points],size,width,curve))
            geometry=next((z.get('d') for z in native.iter() if z.tag.split('}')[-1]=='path'),None)
            if geometry:d=geometry
        elem=ET.SubElement(ink,'path',{'id':f'path-{i+1}','d':d,'stroke':checked_hex(col) if col else '#808080','stroke-width':str(width),'data-color-status':'observed-candidate' if col else 'unresolved'})
    layer=ET.SubElement(root,'g',{'id':'annotation-layer','visibility':'hidden'})
    for index,entry in enumerate(markings):
        box=entry.get('box')
        if not isinstance(box,(list,tuple)) or len(box)!=4:raise ValueError('Marcação precisa de caixa normalizada.')
        x0,y0,x1,y1=map(float,box)
        if not(0<=x0<x1<=1 and 0<=y0<y1<=1):raise ValueError('Caixa inválida.')
        elem=ET.SubElement(layer,'rect',{'id':f'mark-{index+1}','x':str(x0*w),'y':str(y0*h),'width':str((x1-x0)*w),'height':str((y1-y0)*h),'stroke':checked_hex(entry['color']),'stroke-width':'2','fill':'none'})
        title=ET.SubElement(elem,'title');title.text=str(entry.get('label',''))[:300]
    data=ET.tostring(root,encoding='utf-8',xml_declaration=True)
    target=Path(path);target.parent.mkdir(parents=True,exist_ok=True)
    atom_write(target,data)
    return {'sha256':hashlib.sha256(data).hexdigest(),'paths':len(ink),'unresolved':sum(x is None for x in colors),'annotation_layer':'hidden','source_sha256':source_sha}

def atom_write(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    with tmp.open('xb') as f:f.write(data);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)

def key(value):
    return hashlib.sha256(str(value).encode('utf8')).hexdigest()

class ColorLedger:
    """Append-only per-project/page/item events; source and crop hashes retained."""
    def __init__(self,base,project):
        self.project=str(project);self.root=Path(base)/'ESCRIBA_R21'/key(project)/'color_events'
    def _dir(self,page,item):
        return self.root/key(page)/key(item)
    def _save(self,page,item,source,kind,payload,scope='symbol'):
        if scope not in ('symbol','group','page','drawing','text'):raise ValueError('Escopo inválido.')
        origin=Path(source['path']);sha=source['sha']
        if not re.fullmatch(r'[0-9a-fA-F]{64}',sha) or sha_file(origin)!=sha.lower():raise ValueError('Origem alterada ou sem hash válido.')
        eid=uuid.uuid4().hex
        out={'version':1,'event_id':eid,'project':self.project,'page':str(page),'item':str(item),'source_sha256':sha.lower(),'scope':scope,'kind':kind,'created':datetime.now(timezone.utc).isoformat(),'payload':payload}
        profile_path=self.root.parent/'profiles.json'
        try:
            ps=json.loads(profile_path.read_text(encoding='utf8'))
            out['profile_id']=next((p['id'] for p in ps.get('profiles',[]) if str(page) in list(map(str,p.get('pages',[])))),None)
        except (OSError,ValueError,KeyError):out['profile_id']=None
        out['record_sha256']=hashlib.sha256(json.dumps(out,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8')).hexdigest()
        path=self._dir(page,item)/(eid+'.json')
        atom_write(path,json.dumps(out,ensure_ascii=False,sort_keys=True,indent=2).encode('utf8'))
        return out
    def events(self,page,item,source_sha=None):
        out=[]
        for f in self._dir(page,item).glob('*.json'):
            try:
                event=json.loads(f.read_text(encoding='utf8'))
                if event.get('project')!=self.project or event.get('page')!=str(page) or event.get('item')!=str(item):continue
                if source_sha is not None and event.get('source_sha256')!=source_sha.lower():continue
                raw={k:v for k,v in event.items() if k!='record_sha256'}
                check=hashlib.sha256(json.dumps(raw,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf8')).hexdigest()
                if event.get('record_sha256')!=check:continue
                out.append(event)
            except (OSError,ValueError,KeyError):continue
        return sorted(out,key=lambda e:(e.get('created',''),e.get('event_id','')))
    def mark(self,page,item,source,color,label,scope='symbol',box=None):
        color=checked_hex(color);label=str(label).strip()[:300]
        if box is not None:
            x0,y0,x1,y1=map(float,box)
            if not(0<=x0<x1<=1 and 0<=y0<y1<=1):raise ValueError('Região fora da imagem.')
            box=[x0,y0,x1,y1]
        return self._save(page,item,source,'marking',{'color':color,'label':label,'box':box,'layer':'annotation','does_not_edit_ink':True},scope)
    def physical(self,page,item,source,crop,mask,palette,selected=None,scope='symbol',confirmed=False):
        _mask_array(mask,crop.size)
        observation=[]
        for p in palette:
            color=checked_hex(p['hex'])
            observation.append({'hex':color,'pixels':int(p.get('pixels',0)),'coverage':float(p.get('coverage',0))})
        if selected is not None:
            selected=checked_hex(selected)
            if selected not in [x['hex'] for x in observation]:raise ValueError('A cor deve ter sido amostrada.')
        data={'crop_sha256':sha_image(crop),'mask_sha256':sha_image(mask),'palette':observation,'selected':selected,'human_confirmed':bool(confirmed),'layer':'physical_ink_candidate','pigment_identity_confirmed':False,'model_training_performed':False}
        return self._save(page,item,source,'physical_observation',data,scope)
    def literal(self,page,item,source,text):
        if not str(text).strip():raise ValueError('Registre primeiro a transcrição literal.')
        return self._save(page,item,source,'literal_transcript',{'text':str(text),'human_registered':True,'automatic_htr':False},'text')
    def review(self,page,item,source,suggestion,decision,scope='text'):
        if decision not in ('accepted','rejected','keep_original','unknown'):raise ValueError('Decisão inválida.')
        return self._save(page,item,source,'context_feedback',{'suggestion':suggestion,'decision':decision,'human_confirmed':True,'model_training_performed':False},scope)

@dataclass(frozen=True)
class ContextCandidate:
    start:int
    end:int
    original:str
    proposal:str
    explanation:str
    context:str
    kind:str
    def as_dict(self):return asdict(self)

def contextual_candidates(text):
    """Conservative Portuguese review candidates, not general semantic decoding.

    Specialized check on visible, already transcribed Portuguese. Preserve
    original until user explicitly accepts. Context always quoted literally.
    """
    text=str(text);out=[];used=set()
    def add(match,proposal,explanation,kind):
        span=match.span()
        if span in used:return
        used.add(span)
        out.append(ContextCandidate(span[0],span[1],match.group(),proposal,explanation,text[max(0,span[0]-55):min(len(text),span[1]+55)],kind))
    # Repetition may be intentional (e.g. stylistic); always suggestion.
    for m in re.finditer(r'\b([\wÀ-ÿ]{2,})[ \t]+\1\b',text,re.IGNORECASE):
        add(m,m.group(1),'Repetição consecutiva; confira se é intencional.','sentido')
    rules=[(r'\ba gente fomos\b','a gente foi','Possível concordância singular com “a gente”.'),
           
           (r'\beles fazerem\b','eles fizeram','Possível verbo no passado; confirme se o contexto indica ação concluída.')]
    for pat,replacement,reason in rules:
        for m in re.finditer(pat,text,re.IGNORECASE):
            candidate=replacement.capitalize() if m.group()[0].isupper() else replacement
            add(m,candidate,reason,'português')
    return sorted(out,key=lambda s:s.start)

def apply_context_candidate(text,candidate):
    """Only replace the exact candidate span; refuse edits to stale text."""
    d=candidate.as_dict() if isinstance(candidate,ContextCandidate) else candidate
    a,b=int(d['start']),int(d['end'])
    if not(0<=a<=b<=len(text)) or text[a:b]!=d['original']:
        raise ValueError('Texto mudou; gere novas sugestões antes de aplicar.')
    return text[:a]+str(d['proposal'])+text[b:]

def masked_rgb_hash(image,mask):
    """Hash only the source pixels used by the confirmed glyph, plus mask."""
    rgb=np.asarray(image.convert('RGB')).copy()
    m=np.asarray(mask.convert('L'))
    _mask_array(mask,image.size)
    rgb[m==0]=0
    h=hashlib.sha256(f'{image.width}x{image.height}:RGB+MASK:'.encode())
    h.update(m.tobytes());h.update(rgb.tobytes())
    return h.hexdigest()

def physical_record(image,mask,enabled=True):
    return {'mode':'observed_rgb_masked' if enabled else 'neutral_ink',
            'mask_and_rgb_sha256':masked_rgb_hash(image,mask),
            'palette':extract_ink_palette(image,mask) if enabled else [],
            'human_confirmed':True,
            'pigment_identity_confirmed':False}

def physical_layer_from_record(source_crop,mask,record):
    """For reconstruction, render approved observed RGB and reject tampering.

    Old R18/R19 symbols without color metadata retain neutral ink behavior.
    Marker overlay is never used in reconstructed physical pages.
    """
    data=record.get('params',{}).get('physical_color')
    if not data or data.get('mode')=='neutral_ink':
        layer=Image.new('RGBA',mask.size,(24,24,24,0));layer.putalpha(mask);return layer
    if data.get('mode')!='observed_rgb_masked' or data.get('human_confirmed') is not True:
        raise ValueError('Modo de cor não conferido.')
    if data.get('mask_and_rgb_sha256')!=masked_rgb_hash(source_crop,mask):
        raise ValueError('A origem da cor ou a máscara mudou.')
    return source_color_rgba(source_crop,mask)

def isolate_color(image,mask,color,tolerance=36):
    """Return subset of mask near observed RGB, for inspection only."""
    target=np.array(rgb_of(color),dtype=np.int32)
    a=np.asarray(image.convert('RGB'),dtype=np.int32)
    m=np.asarray(mask.convert('L'))
    _mask_array(mask,image.size)
    if not 0<=int(tolerance)<=220:raise ValueError('Tolerância de cor inválida.')
    diff=((a-target)**2).sum(2)
    return Image.fromarray(np.where(diff<=int(tolerance)**2,m,0).astype('uint8'),'L')

def color_path_segments(paths,image,mask,palette=None):
    """Partition a vector path into contiguous observed-color intervals.

    Samples source-aligned points along each segment including interior
    positions. As color transitions are candidates, adjacent parts share a
    point and unresolved parts remain visibly neutral in the exported SVG.
    """
    pal=palette if palette is not None else extract_ink_palette(image,mask)
    rgb=np.asarray(image.convert('RGB'),dtype=np.int32);valid=_mask_array(mask,image.size)
    w,h=image.size;r=max(2,min(8,round(min(w,h)*.035)))
    available=np.array([rgb_of(p['hex']) for p in pal],dtype=np.int32) if pal else None
    def at(p):
        if available is None:return None
        x,y=map(float,p[:2]);px=min(w-1,round(x*(w-1)));py=min(h-1,round(y*(h-1)))
        lx=max(0,px-r);rx=min(w,px+r+1);ty=max(0,py-r);by=min(h,py+r+1)
        pos=np.argwhere(valid[ty:by,lx:rx])
        if not len(pos):return None
        best=pos[np.argmin((pos[:,0]+ty-py)**2+(pos[:,1]+lx-px)**2)]
        s=rgb[best[0]+ty,best[1]+lx]
        k=int(np.argmin(((available-s)**2).sum(1)))
        return pal[k]['hex']
    out=[];colors=[]
    for path in paths:
        if len(path)<2:continue
        samples=[tuple(map(float,path[0][:2]))]
        for p1,p2 in zip(path,path[1:]):
            x1,y1=map(float,p1[:2]);x2,y2=map(float,p2[:2])
            if any(not 0<=z<=1 for z in (x1,y1,x2,y2)):raise ValueError('Caminho fora do recorte.')
            n=max(1,min(128,math.ceil(math.hypot((x2-x1)*w,(y2-y1)*h)/3)))
            samples.extend((x1+(x2-x1)*k/n,y1+(y2-y1)*k/n) for k in range(1,n+1))
        # Keep geometry points; color segmentation is based on each segment midpoint.
        segment_colors=[at(((a[0]+b[0])/2,(a[1]+b[1])/2)) for a,b in zip(samples,samples[1:])]
        # Avoid re-tessellation when color is constant: retain original nodes.
        if len(set(segment_colors))==1:
            out.append(path);colors.append(segment_colors[0]);continue
        start=0
        for i in range(1,len(segment_colors)+1):
            if i==len(segment_colors) or segment_colors[i]!=segment_colors[start]:
                out.append([list(x) for x in samples[start:i+1]]);colors.append(segment_colors[start]);start=i
    return out,colors

# Native Tk integration is intentionally a mixin: put R21Colors before R19Flow
# and R13Views in the existing Workspace MRO. No original route is removed.
import tkinter as tk
from tkinter import ttk,filedialog,colorchooser,messagebox
from PIL import ImageTk,ImageOps,ImageChops
import copy

class R21Colors:
    def _r21_color_ledger(self):
        return ColorLedger(self.app.lab.base.parent,self.proj.namespace)

    @staticmethod
    def _r21_color_button(parent,color,command,selected=False):
        bg=checked_hex(color);r,g,b=rgb_of(bg)
        fg='white' if .299*r+.587*g+.114*b<135 else '#182336'
        return tk.Button(parent,text=bg[1:],bg=bg,fg=fg,activebackground=bg,activeforeground=fg,
                         relief='sunken' if selected else 'flat',width=6,padx=1,pady=1,
                         font=('Segoe UI',8,'bold'),command=command,takefocus=True)

    @staticmethod
    def _r21_fill_swatches(parent,colors,command,selected=None):
        for child in parent.winfo_children():child.destroy()
        for i,color in enumerate(list(dict.fromkeys(colors))[:8]):
            R21Colors._r21_color_button(parent,color,lambda x=color:command(x),color==selected).grid(row=i//6,column=i%6,sticky='ew',padx=1,pady=1)

    def _r21_custom_color(self,current,callback):
        _,color=colorchooser.askcolor(initialcolor=current,parent=self.app,title='Cor de marcação (não tinta física)')
        if color:callback(checked_hex(color))

    def _r21_latest(self,page,item,sha,kind='marking'):
        events=self._r21_color_ledger().events(page,item,sha)
        return next((e for e in reversed(events) if e.get('kind')==kind),None)

    def structure(self):
        self.r21_group_mark_cache={};self.r21_group_mark_key=None
        result=super().structure()
        status=getattr(self,'struct_status',None)
        if status is None or not status.winfo_exists():return result
        area=ttk.Frame(status.master,style='WInner.TFrame');area.pack(fill='x',before=status,pady=2)
        ttk.Label(area,text='Marcação do grupo',style='WMuted.TLabel').pack(side='left',padx=(0,4))
        self.r21_group_color=tk.StringVar(value=DEFAULT_MARKS[0])
        sw=ttk.Frame(area,style='WInner.TFrame');sw.pack(side='left')
        def choose(col):
            self.r21_group_color.set(col)
            self._r21_fill_swatches(sw,[col],choose,col)
        choose(self.r21_group_color.get())
        ttk.Button(area,text='Cor…',style='R20Tool.TButton',command=lambda:self._r21_custom_color(self.r21_group_color.get(),choose)).pack(side='left')
        self.r21_group_label=ttk.Entry(area,width=15);self.r21_group_label.pack(side='left',fill='x',expand=True,padx=3)
        ttk.Button(area,text='Marcar',style='R20Tool.TButton',command=self.r21_mark_group).pack(side='right')
        self.r21_group_color_widgets=area
        return result

    def r21_mark_group(self):
        if not getattr(self,'struct_pick',None) or self.struct_pick.get('manual'):
            self.struct_status.configure(text='Selecione primeiro o grupo registrado ou candidato.');return
        try:
            p=self.struct_pick
            self._r21_color_ledger().mark(self.struct_row['id'],p['id'],self.struct_source,
                self.r21_group_color.get(),self.r21_group_label.get(),'group',p['box'])
            self.r21_group_mark_key=None;self.struct_draw()
            self.struct_status.configure(text='Marcação de cor registrada separadamente; imagem e grupo preservados.')
        except (OSError,ValueError,KeyError) as e:self.struct_status.configure(text=str(e))

    def struct_draw(self):
        result=super().struct_draw()
        if not getattr(self,'struct_origin',None) or not getattr(self,'struct_source',None) or not getattr(self,'struct_row',None):return result
        regions=getattr(self,'struct_regions',[])
        key_=(self.proj.namespace,self.struct_row['id'],self.struct_source['sha'],tuple(r['id'] for r in regions))
        if getattr(self,'r21_group_mark_key',None)!=key_:
            self.r21_group_mark_cache={r['id']:self._r21_latest(self.struct_row['id'],r['id'],self.struct_source['sha']) for r in regions}
            self.r21_group_mark_key=key_
        ox,oy,w,h=self.struct_origin
        for r in regions:
            event=self.r21_group_mark_cache.get(r['id'])
            if not event:continue
            reviewed=r['label'].startswith('Revis');mode=self.struct_filter.get()
            if (mode=='Registrados' and not reviewed) or (mode=='Candidatos' and reviewed):continue
            color=event['payload']['color'];x0,y0,x1,y1=r['box']
            self.struct_canvas.create_rectangle(ox+x0*w+2,oy+y0*h+2,ox+x1*w-2,oy+y1*h-2,outline=color,width=3,dash=(4,2),tags='r21-marking')
            label=event['payload'].get('label','')
            if label:self.struct_canvas.create_text(ox+x0*w+20,oy+y0*h+20,text=label[:26],fill=color,anchor='nw',tags='r21-marking')
        return result

    def d18_refine(self):
        self.r21_color_ready=False
        result=super().d18_refine()
        if not getattr(self,'d18_refine_canvases',None):return result
        if len(self.d18_refine_canvases)!=3:return result
        right=self.d18_refine_canvases[0].master.master.master
        progression=self.d18_refine_canvases[0].master.master
        palette_host=ttk.Frame(right,style='WInner.TFrame')
        palette_host.pack(fill='both',expand=True,after=progression,pady=1)
        scroll=ttk.Scrollbar(palette_host,orient='vertical',style='W.Vertical.TScrollbar');scroll.pack(side='right',fill='y')
        pc=tk.Canvas(palette_host,bg='white',highlightthickness=0,width=1,height=1,yscrollcommand=scroll.set)
        pc.pack(side='left',fill='both',expand=True);scroll.configure(command=pc.yview)
        area=ttk.Frame(pc,style='WInner.TFrame',padding=1)
        window=pc.create_window(0,0,anchor='nw',window=area)
        area.bind('<Configure>',lambda e:pc.configure(scrollregion=pc.bbox('all')))
        pc.bind('<Configure>',lambda e:pc.itemconfigure(window,width=e.width))
        def wheel(e):
            pc.yview_scroll(-int(e.delta/120),'units');return 'break'
        pc.bind('<MouseWheel>',wheel);area.bind('<MouseWheel>',wheel)
        self.r21_palette_canvas=pc;self.r21_palette_host=palette_host
        old=self.d18_state['symbols'].get(self.d18_occ['id'],{}).get('params',{})
        self.r21_preserve_rgb=tk.BooleanVar(value=old.get('physical_color',{}).get('mode')!='neutral_ink')
        settings=old.get('color_extraction',{})
        self.r21_include_color=tk.BooleanVar(value=bool(settings.get('include',False)))
        self.r21_color_sensitivity=tk.IntVar(value=int(settings.get('sensitivity',30)))
        self.r21_color_filter_saved=settings.get('include_selected')
        self.r21_ink_selected=tk.StringVar(value=self.r21_color_filter_saved or '')
        self.r21_color_only=tk.BooleanVar(value=False)
        self.r21_show_marking=tk.BooleanVar(value=True)
        self.r21_show_ink=tk.BooleanVar(value=True);self.r21_marker_neon=tk.BooleanVar(value=False)
        self.r21_mark_scope=tk.StringVar(value='Símbolo selecionado')
        self.r21_mark_color=tk.StringVar(value=DEFAULT_MARKS[0])
        self.r21_mark_text=tk.StringVar()
        self.r21_color_palette=[];self.r21_symbol_marks={};self.r21_mark_cache_key=None
        head=ttk.Frame(area,style='WInner.TFrame');head.pack(fill='x')
        ttk.Label(head,text='TINTA ORIGINAL',style='WHead.TLabel',font=('Segoe UI Semibold',9)).pack(side='left')
        ttk.Button(head,text='Conta-gotas',style='R20Tool.TButton',command=self.r21_eyedropper).pack(side='right')
        self.r21_ink_swatches=ttk.Frame(area,style='WInner.TFrame');self.r21_ink_swatches.pack(fill='x')
        head=ttk.Frame(area,style='WInner.TFrame');head.pack(fill='x')
        ttk.Label(head,text='MARCAÇÃO / ETIQUETAS',style='WHead.TLabel',font=('Segoe UI Semibold',9)).pack(side='left')
        ttk.Button(head,text='+ Cor',style='R20Tool.TButton',command=lambda:self._r21_custom_color(self.r21_mark_color.get(),self.r21_choose_mark)).pack(side='right')
        self.r21_annotation_swatches=ttk.Frame(area,style='WInner.TFrame');self.r21_annotation_swatches.pack(fill='x')
        row=ttk.Frame(area,style='WInner.TFrame');row.pack(fill='x',pady=2)
        ttk.Label(row,text='Legenda',style='WMuted.TLabel').pack(side='left',padx=(0,4))
        ttk.Entry(row,textvariable=self.r21_mark_text,width=11).pack(side='left',fill='x',expand=True)
        ttk.Button(area,text='Aplicar marcação à seleção',style='WPrimary.TButton',command=self.r21_apply_marking).pack(fill='x',pady=1)
        row=ttk.Frame(area,style='WInner.TFrame');row.pack(fill='x')
        ttk.Checkbutton(row,text='Preservar cor da tinta',variable=self.r21_preserve_rgb,command=self.d18_refine_draw).pack(side='left')
        ttk.Checkbutton(row,text='Realce marcação',variable=self.r21_marker_neon,command=self.r21_refresh_marks).pack(side='right')
        layers=ttk.Frame(area,style='WInner.TFrame');layers.pack(fill='x')
        ttk.Label(layers,text='Camadas',style='WMuted.TLabel').pack(side='left')
        ttk.Checkbutton(layers,text='Tinta',variable=self.r21_show_ink,command=self.d18_refine_draw).pack(side='left')
        ttk.Checkbutton(layers,text='Vetor',variable=self.r19_overlay,command=self.d18_refine_draw).pack(side='left')
        ttk.Checkbutton(layers,text='Marcação',variable=self.r21_show_marking,command=self.r21_refresh_marks).pack(side='right')
        row=ttk.Frame(area,style='WInner.TFrame');row.pack(fill='x')
        ttk.Button(row,text='Seleção e camadas…',style='R20Tool.TButton',command=self.r21_color_dialog).pack(side='left')
        ttk.Button(row,text='SVG colorido',style='R20Tool.TButton',command=self.r21_export_symbol_colors).pack(side='right')
        extras=ttk.Frame(area,style='WInner.TFrame');extras.pack(fill='x')
        ttk.Checkbutton(extras,text='Aprender com correção',variable=self.r19_learn).pack(side='left')
        self.r21_note_editor_button=ttk.Button(extras,text='Nota / dica…',style='R20Tool.TButton',command=self._r21_edit_symbol_note);self.r21_note_editor_button.pack(side='right')
        self.r21_color_widgets=area
        self._r21_layout_refine(right,progression,area,palette_host)
        self.r21_color_ready=True
        self.r21_color_initial=self._r21_color_state()
        self.r21_choose_mark(DEFAULT_MARKS[0]);self.r21_refresh_ink()
        event=self._r21_latest(self.d18_row['id'],self.d18_occ['id'],self.d18_store.source['sha'])
        if event:
            self.r21_mark_text.set(event['payload'].get('label',''))
            self.r21_choose_mark(event['payload']['color'])
        self.d18_refine_draw();self.r21_refresh_marks()
        return result

    def _r21_layout_refine(self,right,progression,area,palette_host):
        """Responsive three-panel symbol editor: compact fixed actions, true scroll."""
        left=self.r19_line_canvas.master;center=self.r19_vector_canvas.master.master;panels=right.master
        self.r21_refine_panels=(left,center,right)
        for i,(panel,weight) in enumerate(zip(self.r21_refine_panels,(28,38,34))):
            panel.configure(width=1,height=1);panel.pack_propagate(False)
            panels.columnconfigure(i,weight=weight,uniform='r21-symbol-three',minsize=0)
        panels.rowconfigure(0,weight=1)
        style=ttk.Style(self.app)
        for name,bg,fg in [('R21Compact.TButton','#edf2fa','#17345B'),('R21CompactActive.TButton','#DCE8FF','#1748A3'),('R21CompactPrimary.TButton','#2960DB','white')]:
            style.configure(name,padding=(3,1),font=('Segoe UI',8),background=bg,foreground=fg,borderwidth=1)
            style.map(name,background=[('active','#DCE8FF' if name!='R21CompactPrimary.TButton' else '#2354C5')],foreground=[('active','#1748A3' if name!='R21CompactPrimary.TButton' else 'white')])
        style.configure('R21Compact.TCheckbutton',padding=0,font=('Segoe UI',8))
        style.configure('R21Compact.TMenubutton',padding=(4,1),font=('Segoe UI',8))
        # A single full-width view/tool ribbon; old duplicate controls hidden.
        for native in list(center.winfo_children())[1:3]:native.pack_forget()
        toolbar=ttk.Frame(self.d18_body,style='WCard.TFrame',padding=1)
        toolbar.pack(fill='x',before=panels,pady=(0,2))
        for text,cmd in [('Desfazer',self.r19_undo_vector),('Refazer',self.r19_redo_vector)]:
            ttk.Button(toolbar,text=text,style='R21Compact.TButton',command=cmd).pack(side='left',padx=1)
        ttk.Label(toolbar,text='Original',style='WMuted.TLabel').pack(side='left',padx=(5,1))
        ttk.Scale(toolbar,from_=0,to=1,variable=self.r19_opacity,command=lambda v:self.d18_refine_draw(),length=130).pack(side='left',fill='x',expand=True)
        ttk.Label(toolbar,text='Vetor',style='WMuted.TLabel').pack(side='left',padx=2)
        for text,var in [('Remover pauta',self.d18_rules),('Espelhar',self.r19_mirror),('Grade',self.r19_grid)]:
            ttk.Checkbutton(toolbar,text=text,variable=var,style='R21Compact.TCheckbutton',command=self.d18_refine_draw).pack(side='left',padx=4)
        self.r21_refine_toolbar=toolbar

        # Center: fixed bottom control rows reserved BEFORE the flexible editor.
        edit=self.r19_vector_canvas.master;rail=next(iter(self.r20_tools.values())).master
        siblings=list(center.winfo_children());edit_index=siblings.index(edit)
        for native in siblings[edit_index+1:]:native.pack_forget()
        footer=ttk.Frame(center,style='WInner.TFrame',padding=1)
        footer.pack(side='bottom',fill='x',before=edit,pady=1);self.r21_vector_footer=footer
        row=ttk.Frame(footer,style='WInner.TFrame');row.pack(fill='x')
        ttk.Label(row,text='Esp.',style='WMuted.TLabel').pack(side='left')
        ttk.Spinbox(row,from_=1,to=64,textvariable=self.r19_width,width=3,command=self.d18_refine_draw).pack(side='left')
        ttk.Label(row,text='Limiar',style='WMuted.TLabel').pack(side='left',padx=2)
        ttk.Scale(row,from_=4,to=40,variable=self.d18_threshold,command=lambda v:self.d18_refine_draw(),length=45).pack(side='left',fill='x',expand=True)
        ttk.Label(row,text='Curva',style='WMuted.TLabel').pack(side='left',padx=2)
        ttk.Scale(row,from_=0,to=1,variable=self.r19_curve,command=lambda v:self.d18_refine_draw(),length=45).pack(side='left',fill='x',expand=True)
        row=ttk.Frame(footer,style='WInner.TFrame');row.pack(fill='x')
        ttk.Label(row,text='Zoom',style='WMuted.TLabel').pack(side='left')
        ttk.Scale(row,from_=1,to=4,variable=self.r19_zoom,command=lambda v:self.d18_refine_draw(),length=40).pack(side='left',fill='x',expand=True)
        for label,cmd in [('Ajustar',self.r19_fit),('Inverter',self.r19_reverse),('+ Nó',lambda:self.r20_tool('Inserir no')),('− Nó',lambda:self.r20_tool('Excluir no'))]:
            ttk.Button(row,text=label,style='R21Compact.TButton',command=cmd).pack(side='left',padx=1)
        more=ttk.Menubutton(row,text='Mais ▾',style='R21Compact.TMenubutton');menu=tk.Menu(more,tearoff=0)
        for label,cmd in [('Finalizar caneta',self.r20_finish_pen),('Refazer caminho',self.r19_reset_vector),('Aplicar vetor',self.r19_apply_vector),('Limpar seleção',self.r20_clear_selection),('Traço original',self.r19_restore_trace),('Desfazer pincel',self.d18_undo_brush),('Raio / máscara conectada…',self._r21_native_brush_dialog),('Exportar SVG geométrico',self.r19_export_svg)]:
            menu.add_command(label=label,command=cmd)
        more.configure(menu=menu);more.pack(side='right',padx=1);self.r21_vector_more=more
        # Native count callback still writes to the same public attribute, but
        # its compact label lives in the reserved footer, not clipped below it.
        self.r19_vector_count=ttk.Label(footer,text='',style='WMuted.TLabel',font=('Segoe UI',8),wraplength=340)
        self.r19_vector_count.pack(anchor='w')
        self.r21_vector_footer_controls=tuple(row.winfo_children())
        edit.pack_configure(fill='both',expand=True,pady=1)
        for b in self.r20_tools.values():
            b.pack_configure(pady=0)
        self._r21_compact_tools()
        # Rail remains 8 working native buttons. If a very short window gives
        # less than their natural height, use two compact columns rather than
        # clipping tools. At normal height it restores the approved vertical rail.
        def arrange_rail(e=None):
            short=edit.winfo_height()<sum(b.winfo_reqheight() for b in self.r20_tools.values())+4
            if short==getattr(rail,'_r21_short',None):return
            rail._r21_short=short
            for b in self.r20_tools.values():b.pack_forget();b.grid_forget()
            if short:
                for i,b in enumerate(self.r20_tools.values()):b.grid(row=i//2,column=i%2,sticky='ew',padx=1,pady=0)
                rail.columnconfigure(0,weight=1);rail.columnconfigure(1,weight=1)
            else:
                for b in self.r20_tools.values():b.pack(fill='x',pady=0)
        edit.bind('<Configure>',arrange_rail,add='+')

        # Compact bottom of the right pane: leave only the action strip and
        # approve-next fixed. Note/dica and learning live in scroll palette.
        bottom=self.d18_note.master;acts=self.d18_confirm_button.master
        for child in bottom.winfo_children():
            if isinstance(child,ttk.Checkbutton) or child is self.d18_note:child.pack_forget()
            elif child is acts:
                acts.pack_configure(pady=0)
                for b in acts.winfo_children():b.configure(style='R21Compact.TButton')
            elif isinstance(child,ttk.Button):child.configure(style='R21CompactPrimary.TButton');child.pack_configure(pady=1)
        bottom.pack_configure(pady=1);self.r21_approval_footer=bottom
        heading=next((w for w in right.winfo_children() if isinstance(w,ttk.Label)),None)
        if heading:heading.configure(font=('Segoe UI Semibold',10))
        # Three authentic progression cards, one horizontal row. Reset empty
        # R19 grid uniform rows to prevent the old vertical allocation.
        progression.configure(height=100);progression.grid_propagate(False)
        progression.pack_configure(fill='x',expand=False,pady=1)
        for i in range(3):progression.rowconfigure(i,weight=0,uniform='',minsize=0,pad=0)
        progression.rowconfigure(0,weight=1)
        titles=('Recorte justo','Traço reforçado','Glifo isolado')
        for i,can in enumerate(self.d18_refine_canvases):
            card=can.master
            card.grid_configure(row=0,column=i,sticky='nsew',padx=1,pady=0)
            card.configure(width=1,height=1,padding=2);card.pack_propagate(False)
            progression.columnconfigure(i,weight=1,uniform='r21-progression')
            label=next((w for w in card.winfo_children() if isinstance(w,ttk.Label)),None)
            if label is not None:label.configure(text=titles[i],font=('Segoe UI Semibold',8),wraplength=100)
            can.configure(height=55,width=1)
        self.r21_progression_row=progression
        # Reserve 115 pixels for the top physical and markup palettes at
        # 1200x700; all actions below remain accessible via visible scrollbar.
        def right_resize(e=None):
            available=right.winfo_height()-bottom.winfo_reqheight()-(heading.winfo_reqheight() if heading else 18)-20
            target=max(67,min(115,available-112))
            if int(progression.cget('height'))!=target:progression.configure(height=target)
        right.bind('<Configure>',right_resize,add='+');bottom.bind('<Configure>',right_resize,add='+')
        self.app.after_idle(lambda:right_resize() if right.winfo_exists() else None)
        # Minimize control padding in the palette scroll body without deleting
        # tools; user can scroll to note editor, layers and SVG export.
        def compact_descendants(parent):
            for child in parent.winfo_children():
                if isinstance(child,ttk.Button):child.configure(style='R21CompactPrimary.TButton' if 'Aplicar marcação' in str(child.cget('text')) else 'R21Compact.TButton')
                elif isinstance(child,ttk.Checkbutton):child.configure(style='R21Compact.TCheckbutton')
                elif isinstance(child,ttk.Frame):compact_descendants(child)
        compact_descendants(area)
        palette_host.pack_configure(fill='both',expand=True,pady=0)
        self.r21_palette_canvas.yview_moveto(0)

        # Left: reserve the footer before flexible order list. Compact filters
        # fit one row, and the manuscript strip adapts to available height.
        filt=next(iter(self.r20_filters.values())).master
        for i,(key,b) in enumerate(self.r20_filters.items()):
            b.grid_configure(row=0,column=i,padx=1,pady=0,sticky='ew')
            filt.columnconfigure(i,weight=1,uniform='r21-filter')
        self._r21_compact_filters()
        self.r19_line_canvas.configure(width=1,height=96)
        self.r19_line_canvas.pack_configure(fill='x',expand=False,before=filt,pady=(2,2))
        self.r19_filter_count.pack_configure(after=filt)
        nav=next(w for w in left.winfo_children() if isinstance(w,ttk.Frame) and any(isinstance(x,ttk.Button) and 'Anterior' in str(x.cget('text')) for x in w.winfo_children()))
        options=next(w for w in left.winfo_children() if isinstance(w,ttk.Frame) and any(isinstance(x,ttk.Checkbutton) and str(x.cget('text'))=='Caixas' for x in w.winfo_children()))
        nav.pack_forget();options.pack_forget()
        nav.pack(side='bottom',fill='x',before=self.r19_line_canvas,pady=1)
        options.pack(side='bottom',fill='x',before=self.r19_line_canvas,pady=0)
        for b in nav.winfo_children():
            if isinstance(b,ttk.Button):b.configure(style='R21Compact.TButton')
        for b in options.winfo_children():
            if isinstance(b,ttk.Checkbutton):b.configure(style='R21Compact.TCheckbutton')
        self.r21_order_footer=nav;self.r21_order_options=options
        order=ttk.Frame(left,style='WInner.TFrame');order.pack(fill='both',expand=True,pady=1)
        ttk.Label(order,text='ORDEM DE LEITURA',style='WHead.TLabel',font=('Segoe UI Semibold',9)).pack(anchor='w')
        tablebox=ttk.Frame(order,style='WInner.TFrame');tablebox.pack(fill='both',expand=True)
        style.configure('R21Order.Treeview',rowheight=33,font=('Segoe UI',8))
        tree=ttk.Treeview(tablebox,columns=('mark','num','status'),show='tree headings',selectmode='browse',height=2,style='R21Order.Treeview')
        tree.heading('#0',text='Símbolo');tree.column('#0',width=78,minwidth=48,stretch=True)
        tree.heading('mark',text='✓');tree.column('mark',width=24,minwidth=22,stretch=False,anchor='center')
        tree.heading('num',text='Nº');tree.column('num',width=31,minwidth=27,stretch=False,anchor='center')
        tree.heading('status',text='Estado');tree.column('status',width=74,minwidth=58,stretch=True)
        sy=ttk.Scrollbar(tablebox,orient='vertical',command=tree.yview)
        tree.configure(yscrollcommand=sy.set);sy.pack(side='right',fill='y');tree.pack(side='left',fill='both',expand=True)
        tree.tag_configure('reviewed',foreground='#13744B');tree.tag_configure('pending',foreground='#54647A');tree.tag_configure('doubt',foreground='#A86618')
        self.r21_order_tree=tree;self.r21_order_signature=None;self.r21_order_updating=False;self.r21_order_images={}
        key_=(self.proj.namespace,self.d18_row['id'],self.d18_state['group'],self.d18_line)
        if getattr(self,'r21_checked_key',None)!=key_:self.r21_checked_occ=set();self.r21_checked_key=key_
        tree.bind('<Button-1>',self._r21_order_click,add='+');tree.bind('<<TreeviewSelect>>',self._r21_order_select)
        def left_resize(e=None):
            target=max(64,min(125,round(left.winfo_height()*.28)))
            if int(self.r19_line_canvas.cget('height'))!=target:self.r19_line_canvas.configure(height=target)
        left.bind('<Configure>',left_resize,add='+')

    def _r21_compact_tools(self):
        for key,b in getattr(self,'r20_tools',{}).items():
            if b.winfo_exists():b.configure(style='R21CompactActive.TButton' if key==self.r19_mode.get() else 'R21Compact.TButton')

    def _r21_compact_filters(self):
        for key,b in getattr(self,'r20_filters',{}).items():
            if b.winfo_exists():b.configure(style='R21CompactActive.TButton' if key==self.r19_filter.get() else 'R21Compact.TButton')

    def r20_tool(self,key):
        result=super().r20_tool(key)
        if getattr(self,'r21_color_ready',False):self._r21_compact_tools()
        return result

    def r20_set_filter(self,key):
        result=super().r20_set_filter(key)
        if getattr(self,'r21_color_ready',False):self._r21_compact_filters()
        return result

    def _r21_edit_symbol_note(self):
        win=tk.Toplevel(self.app);win.title('Dica do autor / símbolo');win.geometry('420x230');win.transient(self.app)
        f=ttk.Frame(win,padding=12);f.pack(fill='both',expand=True)
        ttk.Label(f,text='Nota vinculada ao símbolo; não é tradução confirmada.',wraplength=385).pack(anchor='w')
        text=tk.Text(f,height=5,wrap='word');text.pack(fill='both',expand=True,pady=7);text.insert('1.0',self.d18_note.get('1.0','end-1c'))
        def save():
            self.d18_note.delete('1.0','end');self.d18_note.insert('1.0',text.get('1.0','end-1c'));win.destroy()
            self.d18_status.set('Nota em edição; confirme o símbolo ou registre dúvida para salvar.')
        ttk.Button(f,text='Aplicar nota',command=save).pack(anchor='e')

    def _r21_native_brush_dialog(self):
        win=tk.Toplevel(self.app);win.title('Pincel e máscara');win.geometry('370x180');win.transient(self.app)
        f=ttk.Frame(win,padding=12);f.pack(fill='both',expand=True)
        ttk.Label(f,text='Raio do pincel de refino').pack(anchor='w')
        ttk.Scale(f,from_=.008,to=.12,variable=self.d18_radius).pack(fill='x',pady=5)
        ttk.Checkbutton(f,text='Somente traço conectado',variable=self.d18_connected,command=self.d18_refine_draw).pack(anchor='w',pady=4)
        ttk.Button(f,text='Fechar',command=win.destroy).pack(anchor='e',pady=5)

    def _r21_order_click(self,event):
        tree=self.r21_order_tree
        if tree.identify_column(event.x)!='#1':return
        item=tree.identify_row(event.y)
        if not item:return 'break'
        if item in self.r21_checked_occ:self.r21_checked_occ.remove(item)
        else:self.r21_checked_occ.add(item)
        tree.set(item,'mark','☑' if item in self.r21_checked_occ else '☐')
        self.r21_order_signature=None
        return 'break'

    def _r21_order_select(self,event=None):
        tree=getattr(self,'r21_order_tree',None)
        if not tree or not tree.winfo_exists() or self.r21_order_updating:return
        selected=tree.selection()
        if not selected:return
        item=selected[0]
        index=next((i for i,v in enumerate(self.r19_line_items) if v['id']==item),None)
        if index is None or index==self.d18_symbol:return
        if self.d18_has_unsaved():
            self.d18_status.set('Confirme ou descarte o símbolo atual antes de trocar de item.')
            if tree.exists(self.d18_occ['id']):
                self.r21_order_updating=True;tree.selection_set(self.d18_occ['id']);self.r21_order_updating=False
            return
        self.d18_symbol=index;self.d18_show('Refino')

    def _r21_order_render(self):
        tree=getattr(self,'r21_order_tree',None)
        if not tree or not tree.winfo_exists():return
        items=list(self.r19_line_items)
        state=self.r19_filter.get()
        signature=(tuple((r['id'],self.r19_item_status.get(i,'')) for i,r in enumerate(items)),state,self.d18_occ['id'],tuple(sorted(self.r21_checked_occ)))
        if signature==self.r21_order_signature:return
        self.r21_order_signature=signature;self.r21_order_updating=True
        try:
            tree.delete(*tree.get_children());self.r21_order_images={}
            for i,r in enumerate(items):
                status=self.r19_item_status.get(i,'Pendentes')
                if state=='Recorrentes':
                    rec=self.d18_state['symbols'].get(r['id'])
                    matched=self.d18_store.compare(self.d18_store.mask(rec),exclude=r['id'],limit=1) if rec else []
                    if not matched or matched[0]['score']<.85:continue
                elif state not in ('Todos',status):continue
                crop=self.d18_group.crop(r['local_box']).convert('RGBA')
                crop.thumbnail((70,32),Image.Resampling.LANCZOS)
                background=Image.new('RGBA',(74,34),'#F4F6FA')
                background.alpha_composite(crop,((74-crop.width)//2,(34-crop.height)//2))
                thumb=ImageTk.PhotoImage(background.convert('RGB'));self.r21_order_images[r['id']]=thumb
                display='Em edição' if r['id']==self.d18_occ['id'] else {'Revisados':'Revisado','Duvida':'Dúvida','Pendentes':'Pendente'}.get(status,status)
                tags=('reviewed',) if status=='Revisados' else ('doubt',) if status=='Duvida' else ('pending',)
                tree.insert('','end',iid=r['id'],image=thumb,values=('☑' if r['id'] in self.r21_checked_occ else '☐',f"{r['ordinal']:03d}",display),tags=tags)
            if tree.exists(self.d18_occ['id']):
                tree.selection_set(self.d18_occ['id']);tree.see(self.d18_occ['id'])
        finally:self.r21_order_updating=False

    def _r21_order_click(self,event):
        tree=self.r21_order_tree
        if tree.identify_column(event.x)!='#1':return
        item=tree.identify_row(event.y)
        if not item:return 'break'
        if item in self.r21_checked_occ:self.r21_checked_occ.remove(item)
        else:self.r21_checked_occ.add(item)
        tree.set(item,'mark','☑' if item in self.r21_checked_occ else '☐')
        self.r21_order_signature=None
        return 'break'

    def _r21_order_select(self,event=None):
        tree=getattr(self,'r21_order_tree',None)
        if not tree or not tree.winfo_exists() or self.r21_order_updating:return
        selected=tree.selection()
        if not selected:return
        item=selected[0]
        index=next((i for i,v in enumerate(self.r19_line_items) if v['id']==item),None)
        if index is None or index==self.d18_symbol:return
        if self.d18_has_unsaved():
            self.d18_status.set('Confirme ou descarte o símbolo atual antes de trocar de item.')
            if tree.exists(self.d18_occ['id']):
                self.r21_order_updating=True;tree.selection_set(self.d18_occ['id']);self.r21_order_updating=False
            return
        self.d18_symbol=index;self.d18_show('Refino')

    def _r21_order_render(self):
        tree=getattr(self,'r21_order_tree',None)
        if not tree or not tree.winfo_exists():return
        items=list(self.r19_line_items)
        state=self.r19_filter.get()
        signature=(tuple((r['id'],self.r19_item_status.get(i,'')) for i,r in enumerate(items)),state,self.d18_occ['id'],tuple(sorted(self.r21_checked_occ)))
        if signature==self.r21_order_signature:return
        self.r21_order_signature=signature;self.r21_order_updating=True
        try:
            tree.delete(*tree.get_children());self.r21_order_images={}
            for i,r in enumerate(items):
                status=self.r19_item_status.get(i,'Pendentes')
                if state=='Recorrentes':
                    rec=self.d18_state['symbols'].get(r['id'])
                    matched=self.d18_store.compare(self.d18_store.mask(rec),exclude=r['id'],limit=1) if rec else []
                    if not matched or matched[0]['score']<.85:continue
                elif state not in ('Todos',status):continue
                crop=self.d18_group.crop(r['local_box']).convert('RGBA')
                crop.thumbnail((70,32),Image.Resampling.LANCZOS)
                background=Image.new('RGBA',(74,34),'#F4F6FA')
                background.alpha_composite(crop,((74-crop.width)//2,(34-crop.height)//2))
                thumb=ImageTk.PhotoImage(background.convert('RGB'));self.r21_order_images[r['id']]=thumb
                display='Em edição' if r['id']==self.d18_occ['id'] else {'Revisados':'Revisado','Duvida':'Dúvida','Pendentes':'Pendente'}.get(status,status)
                tags=('reviewed',) if status=='Revisados' else ('doubt',) if status=='Duvida' else ('pending',)
                tree.insert('','end',iid=r['id'],image=thumb,values=('☑' if r['id'] in self.r21_checked_occ else '☐',f"{r['ordinal']:03d}",display),tags=tags)
            if tree.exists(self.d18_occ['id']):
                tree.selection_set(self.d18_occ['id']);tree.see(self.d18_occ['id'])
        finally:self.r21_order_updating=False

    def _r21_color_state(self):
        if not getattr(self,'r21_color_ready',False):return None
        if not getattr(self,'r21_color_widgets',None) or not self.r21_color_widgets.winfo_exists():return None
        return (self.r21_preserve_rgb.get(),self.r21_include_color.get(),self.r21_color_sensitivity.get(),self.r21_color_filter_saved)

    def d18_has_unsaved(self):
        result=super().d18_has_unsaved()
        if result:return result
        if getattr(self,'d18_stage','')!='Refino':return False
        cur=self._r21_color_state()
        return cur is not None and cur!=getattr(self,'r21_color_initial',cur)

    def d18_discard(self):
        if self._r21_color_state() is not None:
            keep,inc,sensitivity,flt=self.r21_color_initial
            self.r21_preserve_rgb.set(keep);self.r21_include_color.set(inc)
            self.r21_color_sensitivity.set(sensitivity);self.r21_color_filter_saved=flt
        return super().d18_discard()

    def r19_base_mask(self):
        original=super().r19_base_mask()
        if not getattr(self,'r21_color_ready',False) or not self._r21_color_state() or not self.r21_include_color.get():return original
        crop=self.d18_symbol_im
        try:
            more=candidate_color_mask(crop,self.r21_color_sensitivity.get())
            if self.r21_color_filter_saved:
                more=isolate_color(crop,more,self.r21_color_filter_saved)
            more=ImageChops.multiply(more,crop.convert('RGBA').getchannel('A'))
            # Respect native free lasso / seed tools and user brush operations.
            union=ImageChops.lighter(original,more)
            return self.r20_apply_selection(union)
        except ValueError:return original

    def r21_refresh_ink(self):
        if self._r21_color_state() is None:return
        self.r21_color_palette=extract_ink_palette(self.d18_symbol_im,self.d18_mask)
        codes=[p['hex'] for p in self.r21_color_palette]
        current=self.r21_ink_selected.get()
        if current not in codes:self.r21_ink_selected.set(codes[0] if codes else '')
        self._r21_fill_swatches(self.r21_ink_swatches,codes,self.r21_choose_ink,self.r21_ink_selected.get())
        if not codes:ttk.Label(self.r21_ink_swatches,text='Sem pixels de tinta selecionados',style='WMuted.TLabel').pack(anchor='w')

    def r21_choose_ink(self,color):
        self.r21_ink_selected.set(color)
        self._r21_fill_swatches(self.r21_ink_swatches,[p['hex'] for p in self.r21_color_palette],self.r21_choose_ink,color)
        self.d18_refine_draw()

    def r21_choose_mark(self,color):
        self.r21_mark_color.set(checked_hex(color))
        palette=list(dict.fromkeys(DEFAULT_MARKS+(self.r21_mark_color.get(),)))
        self._r21_fill_swatches(self.r21_annotation_swatches,palette,self.r21_choose_mark,self.r21_mark_color.get())

    def r21_eyedropper(self):
        canvas=self.r19_vector_canvas
        self.d18_status.set('Conta-gotas: clique no recorte. A amostra será lida da imagem original, não do destaque.')
        # Independent one-shot bindtag; existing node and brush bindings remain intact.
        tag='R21Eye'+uuid.uuid4().hex
        oldtags=canvas.bindtags();canvas.bindtags((tag,)+oldtags)
        def sample(e):
            try:
                p=self.r19_point(e)
                if not p:return 'break'
                im=self.d18_symbol_im;x=min(im.width-1,round(p[0]*(im.width-1)));y=min(im.height-1,round(p[1]*(im.height-1)))
                c=sampled_color(im,x,y)
                if not bool(self.d18_mask.getpixel((x,y))):
                    self.d18_status.set('Amostra fora da máscara; ajuste a seleção de tinta.');return 'break'
                if c not in [p['hex'] for p in self.r21_color_palette]:
                    self.r21_color_palette.append({'hex':c,'rgb':list(rgb_of(c)),'pixels':1,'coverage':0,'source':'eyedropper_masked_observed_rgb'})
                self.r21_choose_ink(c);self.d18_status.set('Cor observada: '+c)
                return 'break'
            finally:
                canvas.unbind_class(tag,'<ButtonPress-1>')
        def release(e):
            canvas.bindtags(oldtags);canvas.unbind_class(tag,'<ButtonRelease-1>');return 'break'
        canvas.bind_class(tag,'<ButtonPress-1>',sample)
        canvas.bind_class(tag,'<ButtonRelease-1>',release)

    def r21_color_dialog(self):
        win=tk.Toplevel(self.app);win.title('Cor física, seleção e marcação');win.geometry('440x360');win.transient(self.app)
        f=ttk.Frame(win,padding=14);f.pack(fill='both',expand=True)
        ttk.Label(f,text='A tinta física vem da máscara e da foto original. A marcação não altera nenhum pixel da imagem.',wraplength=400).pack(anchor='w',pady=5)
        ttk.Button(f,text='Reextrair paleta da máscara',command=self.r21_refresh_ink).pack(fill='x',pady=4)
        ttk.Checkbutton(f,text='Visualizar somente cor selecionada (prévia)',variable=self.r21_color_only,command=self.d18_refine_draw).pack(anchor='w')
        ttk.Label(f,text='Sensibilidade para tinta colorida').pack(anchor='w')
        ttk.Scale(f,from_=8,to=100,variable=self.r21_color_sensitivity).pack(fill='x')
        def include(selected=False):
            if selected and not self.r21_ink_selected.get():return
            self.r21_include_color.set(True);self.r21_color_filter_saved=self.r21_ink_selected.get() if selected else None
            self.d18_refine_draw();self.r21_refresh_ink()
            self.d18_status.set('Máscara colorida candidata; confira antes de aprovar. Use Refazer caminho se desejar novos vetores.')
        ttk.Button(f,text='Incluir tinta cromática candidata',command=include).pack(fill='x',pady=3)
        ttk.Button(f,text='Incluir apenas cor observada selecionada',command=lambda:include(True)).pack(fill='x',pady=3)
        ttk.Button(f,text='Voltar à máscara nativa',command=lambda:(self.r21_include_color.set(False),setattr(self,'r21_color_filter_saved',None),self.d18_refine_draw(),self.r21_refresh_ink())).pack(fill='x',pady=3)
        ttk.Label(f,text='Escopo da etiqueta').pack(anchor='w',pady=(8,0))
        ttk.Combobox(f,textvariable=self.r21_mark_scope,values=['Símbolo selecionado','Símbolos marcados','Todos os símbolos da linha','Grupo atual'],state='readonly').pack(fill='x',pady=3)
        ttk.Button(f,text='Fechar',command=win.destroy).pack(anchor='e',pady=5)

    def r21_apply_marking(self):
        try:
            page=self.d18_row['id'];source=self.d18_store.source;ledger=self._r21_color_ledger()
            scope=self.r21_mark_scope.get()
            if scope=='Grupo atual':
                items=[(self.d18_state['group'],self.d18_state['group_box'],'group')]
            elif scope=='Todos os símbolos da linha':
                items=[(x['id'],x['page_box'],'symbol') for x in self.d18_items() if x['line']==self.d18_line+1]
            elif scope=='Símbolos marcados' or (scope=='Símbolo selecionado' and getattr(self,'r21_checked_occ',set())):
                items=[(x['id'],x['page_box'],'symbol') for x in self.d18_items() if x['id'] in self.r21_checked_occ]
                if not items:raise ValueError('Marque ao menos um símbolo na ordem de leitura.')
            else:items=[(self.d18_occ['id'],self.d18_occ['page_box'],'symbol')]
            for item,box,kind in items:ledger.mark(page,item,source,self.r21_mark_color.get(),self.r21_mark_text.get(),kind,box)
            self.r21_mark_cache_key=None;self.r21_refresh_marks()
            self.d18_status.set(f'{len(items)} etiqueta(s) registrada(s) sem alterar a tinta.')
        except (ValueError,OSError,KeyError) as e:self.d18_status.set(str(e))

    def r21_refresh_marks(self):
        self.r21_mark_cache_key=None
        self.r19_draw_line()
        self.d18_refine_draw()

    def _r21_symbol_mark(self,item):
        page=self.d18_row['id'];source=self.d18_store.source['sha']
        items=list(getattr(self,'r19_line_items',[]))
        if not any(v['id']==self.d18_occ['id'] for v in items):items.append(self.d18_occ)
        cache_key=(self.proj.namespace,page,source,tuple(x['id'] for x in items))
        if self.r21_mark_cache_key!=cache_key:
            self.r21_symbol_marks={x['id']:self._r21_latest(page,x['id'],source) for x in items}
            self.r21_symbol_marks[self.d18_state['group']]=self._r21_latest(page,self.d18_state['group'],source)
            self.r21_mark_cache_key=cache_key
        return self.r21_symbol_marks.get(item)

    def r19_draw_line(self):
        result=super().r19_draw_line()
        if self._r21_color_state() is None:return result
        self._r21_order_render()
        if not self.r21_show_marking.get() or not getattr(self,'r19_line_disp',None):return result
        x,y,w,h,iw,_,_=self.r19_line_disp
        for occ in self.r19_line_items:
            event=self._r21_symbol_mark(occ['id']) or self._r21_symbol_mark(self.d18_state['group'])
            if not event:continue
            color=event['payload']['color'];left=x+occ['local_box'][0]/iw*w;right=x+occ['local_box'][2]/iw*w
            self.r19_line_canvas.create_rectangle(left+1,y+2,right-1,y+h-2,outline=color,width=5 if self.r21_marker_neon.get() else 3,tags='r21-marking')
        return result

    def d18_refine_draw(self):
        result=super().d18_refine_draw()
        if self._r21_color_state() is None:return result
        if not getattr(self,'d18_refine_canvases',None) or not all(c.winfo_exists() for c in self.d18_refine_canvases):return result
        if self.r21_preserve_rgb.get():
            mask=self.d18_mask
            if self.r21_color_only.get() and self.r21_ink_selected.get():mask=isolate_color(self.d18_symbol_im,mask,self.r21_ink_selected.get())
            self.d18_display(self.d18_refine_canvases[2],source_color_rgba(self.d18_symbol_im,mask))
        return result

    def r19_draw_center(self):
        if self._r21_color_state() is None:return super().r19_draw_center()
        can=self.r19_vector_canvas;orig=self.d18_white(self.d18_symbol_im)
        from .r18_digitization import trace_rgba
        mask=self.d18_mask
        if self.r21_color_only.get() and self.r21_ink_selected.get():mask=isolate_color(self.d18_symbol_im,mask,self.r21_ink_selected.get())
        tr=self.d18_white(source_color_rgba(self.d18_symbol_im,mask) if self.r21_preserve_rgb.get() else trace_rgba(mask))
        im=Image.blend(tr,orig,self.r19_opacity.get()) if self.r21_show_ink.get() else Image.new('RGB',orig.size,'white')
        if self.r19_mirror.get():im=ImageOps.mirror(im)
        cw,ch=max(24,can.winfo_width()),max(24,can.winfo_height());scale=min((cw-12)/im.width,(ch-12)/im.height)*self.r19_zoom.get()
        im=im.resize((max(1,int(im.width*scale)),max(1,int(im.height*scale))),Image.Resampling.LANCZOS)
        x=int((cw-im.width)/2+self.r19_pan[0]);y=int((ch-im.height)/2+self.r19_pan[1]);ph=ImageTk.PhotoImage(im)
        can.delete('all');can.create_image(x,y,image=ph,anchor='nw');can._photo=ph
        if self.r19_grid.get() and scale*10>=6:
            for px in range(0,self.d18_symbol_im.width,10):can.create_line(x+px*scale,y,x+px*scale,y+im.height,fill='#d0d8e4',dash=(2,3))
            for py in range(0,self.d18_symbol_im.height,10):can.create_line(x,y+py*scale,x+im.width,y+py*scale,fill='#d0d8e4',dash=(2,3))
        if self.r21_show_marking.get():
            event=self._r21_symbol_mark(self.d18_occ['id']) or self._r21_symbol_mark(self.d18_state['group'])
            if event:
                col=event['payload']['color'];can.create_rectangle(x,y,x+im.width,y+im.height,outline=col,width=5 if self.r21_marker_neon.get() else 3,tags='r21-marking')
                if event['payload'].get('label'):can.create_text(x+3,y+3,text=event['payload']['label'][:32],anchor='nw',fill=col,tags='r21-marking')
        return x,y,im.width,im.height

    def r19_alert(self):
        result=super().r19_alert()
        if self._r21_color_state() is not None and self.d18_occ['id'] in self.d18_state.get('alerts',{}):
            self.r21_color_initial=self._r21_color_state()
        return result

    def d18_confirm_symbol(self):
        state=self._r21_color_state()
        if state is None:return super().d18_confirm_symbol()
        try:
            note=self.d18_note.get('1.0','end-1c')
            params=dict(threshold=self.d18_threshold.get(),remove_rules=self.d18_rules.get(),connected_only=self.d18_connected.get(),
                        vector_paths=copy.deepcopy(self.r19_paths),vector_width=self.r19_width.get(),vector_curve=self.r19_curve.get(),
                        lasso=copy.deepcopy(self.r20_lasso),component_seed=copy.deepcopy(self.r20_seed),vector_applied=self.r19_apply,
                        writing_direction_inferred=False,learning_eligible=self.r19_learn.get(),
                        physical_color=physical_record(self.d18_symbol_im,self.d18_mask,state[0]),
                        color_extraction={'include':state[1],'sensitivity':state[2],'include_selected':state[3]})
            self.d18_state=self.d18_store.confirm_symbol(self.d18_state,self.d18_occ,self.d18_mask,params,list(self.d18_ops),note)
            self.d18_note_initial=note;self.d18_initial_ops=copy.deepcopy(self.d18_ops);self.d18_initial_params=(self.d18_threshold.get(),self.d18_rules.get(),self.d18_connected.get());self.r19_initial=self.r19_snapshot()
            self.r21_color_initial=state
            if state[0]:
                p=params['physical_color']['palette']
                selected=self.r21_ink_selected.get()
                self._r21_color_ledger().physical(self.d18_row['id'],self.d18_occ['id'],self.d18_store.source,
                    self.d18_symbol_im,self.d18_mask,p,selected if selected in [x['hex'] for x in p] else None,confirmed=True)
            self.d18_status.set(f"Símbolo conferido; {len(self.d18_state['symbols'])}/{len(self.d18_items())}. Cor e origem preservadas; feedback registrado, não HTR treinado.")
        except (ValueError,OSError,KeyError) as e:self.d18_status.set(str(e))

    def r21_export_symbol_colors(self):
        from .r19_trace import svg_paths
        target=filedialog.asksaveasfilename(parent=self.app,defaultextension='.svg',filetypes=[('SVG','*.svg')],title='Exportar vetor colorido candidato')
        if not target:return
        try:
            if sha_file(self.d18_store.source['path'])!=self.d18_store.source['sha']:raise ValueError('Origem alterada.')
            paths,colors=color_path_segments(self.r19_paths,self.d18_symbol_im,self.d18_mask)
            event=self._r21_symbol_mark(self.d18_occ['id'])
            marks=[event['payload']|{'box':[0,0,1,1]}] if event else []
            r=export_color_svg(target,paths,colors,self.d18_symbol_im.size,width=self.r19_width.get(),markings=marks,source_sha=self.d18_store.source['sha'],curve=self.r19_curve.get(),path_builder=svg_paths)
            self.d18_status.set(f"SVG com {r['paths']} caminhos candidatos; {r['unresolved']} cores sem amostra. Marcação separada.")
        except (OSError,ValueError,KeyError) as e:self.d18_status.set(str(e))

    def mode_writing(self):
        """Three equal, native-backed panes for Portuguese and colored graphics."""
        if not self.proj or not self.safe_leave():return
        self.book_stop();self.flow_mode='Escrita cursiva';self.remember_mode('Escrita cursiva')
        c=self.shell('ESCRITA CURSIVA — PORTUGUÊS, SENTIDO E CORES','04')
        self.current_view='writing';self.writing_dirty=False;self.writing_dict=None;self.writing_associations=[];self.writing_decisions=[];self.writing_request=None;self.writing_queue=None
        self.writing_source=None;self.writing_raw=None;self.writing_order=[];self.writing_marks={};self.writing_options=[];self.writing_events=[]
        self.r21_w_mask=None;self.r21_w_crop=None;self.r21_w_palette=[];self.r21_w_item=None;self.r21_w_current_color=tk.StringVar(value='')
        self.r21_w_mark_color=tk.StringVar(value=DEFAULT_MARKS[0]);self.r21_w_mark_label=tk.StringVar()
        self.r21_w_preserve=tk.BooleanVar(value=True);self.r21_w_neon=tk.BooleanVar(value=False);self.r21_w_show_marks=tk.BooleanVar(value=False)
        self.r21_w_sensitivity=tk.IntVar(value=30);self.r21_w_isolate=tk.BooleanVar(value=False);self.r21_w_page_marks={}
        self.r21_w_saturation=tk.DoubleVar(value=1.0);self.r21_w_zoom=tk.DoubleVar(value=1.0);self.r21_w_layer=tk.StringVar(value='Originais')
        self.r21_w_vector=None;self.r21_w_vector_info='Vetor ainda não calculado';self.r21_w_orig_disp=None
        body=ttk.Frame(c,style='W.TFrame');body.pack(fill='both',expand=True)
        left=ttk.Frame(body,style='WCard.TFrame',padding=9,width=1,height=1)
        center=ttk.Frame(body,style='WCard.TFrame',padding=9,width=1,height=1)
        outer=ttk.Frame(body,style='WCard.TFrame',width=1,height=1)
        self.r21_w_columns=(left,center,outer)
        for i,(panel,weight) in enumerate(zip(self.r21_w_columns,(32,34,34))):
            body.columnconfigure(i,weight=weight,uniform='r21-writing-thirds',minsize=0)
            panel.grid(row=0,column=i,sticky='nsew',padx=3);panel.pack_propagate(False)
        body.rowconfigure(0,weight=1)
        # Right inspector spans its own 34% column; explicit scrollbar protects
        # all controls at the reduced window size, never steals center width.
        scrollbar=ttk.Scrollbar(outer,orient='vertical',style='W.Vertical.TScrollbar');scrollbar.pack(side='right',fill='y')
        sidecv=tk.Canvas(outer,bg='white',highlightthickness=0,yscrollcommand=scrollbar.set,width=1)
        scrollbar.configure(command=sidecv.yview);sidecv.pack(side='left',fill='both',expand=True)
        side=ttk.Frame(sidecv,style='WInner.TFrame',padding=9);win=sidecv.create_window(0,0,anchor='nw',window=side)
        side.bind('<Configure>',lambda e:sidecv.configure(scrollregion=sidecv.bbox('all')))
        sidecv.bind('<Configure>',lambda e:sidecv.itemconfigure(win,width=e.width))
        sidecv.bind('<MouseWheel>',lambda e:(sidecv.yview_scroll(-int(e.delta/120),'units'),'break')[1])
        self.inspector_canvas=sidecv;self.r21_w_side=side
        # Left: large original and source-linked navigation, not a narrow list.
        ttk.Label(left,text='DIGITALIZAÇÃO DE PÁGINA (CURSIVA)',style='WHead.TLabel',font=('Segoe UI Semibold',11)).pack(anchor='w')
        ttk.Label(left,text='Manuscrito fotografado • seleção e marcações reais',style='WMuted.TLabel').pack(anchor='w',pady=(0,3))
        self.r21_w_page=ttk.Combobox(left,state='readonly',values=[row['name'] for row in self.rows]);self.r21_w_page.pack(fill='x',pady=3)
        if self.rows:self.r21_w_page.current(max(0,min(self.book_index,len(self.rows)-1)))
        self.r21_w_page.bind('<<ComboboxSelected>>',lambda e:self.r21_w_load_page())
        imagebody=ttk.Frame(left,style='WInner.TFrame');imagebody.pack(fill='both',expand=True,pady=3)
        y=ttk.Scrollbar(imagebody,orient='vertical');y.pack(side='right',fill='y')
        x=ttk.Scrollbar(imagebody,orient='horizontal');x.pack(side='bottom',fill='x')
        self.writing_canvas=tk.Canvas(imagebody,bg='#E8EDF4',height=200,width=1,highlightthickness=0,xscrollcommand=x.set,yscrollcommand=y.set)
        self.writing_canvas.pack(fill='both',expand=True);x.configure(command=self.writing_canvas.xview);y.configure(command=self.writing_canvas.yview)
        self.writing_canvas.bind('<Configure>',lambda e:self.writing_draw());self.writing_canvas.bind('<Button-1>',self.r21_w_select_from_page)
        row=ttk.Frame(left,style='WInner.TFrame');row.pack(fill='x',pady=3)
        ttk.Label(row,text='Zoom',style='WMuted.TLabel').pack(side='left')
        ttk.Button(row,text='−',style='R20Tool.TButton',command=lambda:self.r21_w_set_zoom(.85)).pack(side='left',padx=2)
        self.r21_w_zoom_label=ttk.Label(row,text='100%',style='WMuted.TLabel');self.r21_w_zoom_label.pack(side='left',padx=2)
        ttk.Button(row,text='+',style='R20Tool.TButton',command=lambda:self.r21_w_set_zoom(1.18)).pack(side='left',padx=2)
        ttk.Button(row,text='Enquadrar',style='WButton.TButton',command=lambda:self.r21_w_set_zoom(reset=True)).pack(side='left',padx=2)
        ttk.Button(row,text='Reanalisar',style='WButton.TButton',command=self.writing_suggest).pack(side='right')
        drawer=ttk.Frame(left,style='WInner.TFrame');self.r21_w_drawer=drawer
        def toggle_drawer():
            if drawer.winfo_manager():drawer.pack_forget();self.r21_w_drawer_button.configure(text='▸ Símbolos / ordem e associação')
            else:drawer.pack(fill='x',pady=3);self.r21_w_drawer_button.configure(text='▾ Símbolos / ordem e associação')
        self.r21_w_drawer_button=ttk.Button(left,text='▸ Símbolos / ordem e associação',style='WButton.TButton',command=toggle_drawer)
        self.r21_w_drawer_button.pack(fill='x',pady=2)
        self.writing_list=tk.Listbox(drawer,height=3,exportselection=False,bg='#f5f7fb',fg='#182336',selectbackground='#2960DB');self.writing_list.pack(fill='x',pady=3)
        self.writing_list.bind('<<ListboxSelect>>',lambda e:(self.writing_draw(),self.r21_w_selected_changed()))
        row=ttk.Frame(drawer,style='WInner.TFrame');row.pack(fill='x')
        ttk.Button(row,text='↑',style='WButton.TButton',command=lambda:self.writing_move(-1)).pack(side='left')
        ttk.Button(row,text='↓',style='WButton.TButton',command=lambda:self.writing_move(1)).pack(side='left')
        self.writing_assoc=ttk.Entry(row);self.writing_assoc.pack(side='left',fill='x',expand=True,padx=3)
        ttk.Button(drawer,text='Homologar associação do sinal',style='WButton.TButton',command=self.writing_associate).pack(fill='x',pady=2)
        ttk.Button(drawer,text='Consultar associação exata',style='WButton.TButton',command=self.writing_lookup).pack(fill='x',pady=2)
        # Center: distinct literal/revised views, transparent review cards.
        ttk.Label(center,text='TEXTO DIGITALIZADO / TRANSCRIÇÃO',style='WHead.TLabel',font=('Segoe UI Semibold',11)).pack(anchor='w')
        ttk.Label(center,text='HTR não homologado • revisão de texto humano/importado',style='WMuted.TLabel',wraplength=420).pack(anchor='w',pady=(0,4))
        self.r21_w_notebook=ttk.Notebook(center);self.r21_w_notebook.pack(fill='both',expand=True,pady=3)
        literal=ttk.Frame(self.r21_w_notebook,style='WInner.TFrame');revised=ttk.Frame(self.r21_w_notebook,style='WInner.TFrame')
        self.r21_w_notebook.add(literal,text='Original (literal)');self.r21_w_notebook.add(revised,text='Revisada (sugerida)')
        self.r21_w_literal=tk.Text(literal,height=5,wrap='word',bg='#F6F8FC',fg='#182336',state='disabled',padx=8,pady=8);self.r21_w_literal.pack(fill='both',expand=True)
        self.writing_text=tk.Text(revised,height=5,wrap='word',bg='white',fg='#182336',padx=8,pady=8);self.writing_text.pack(fill='both',expand=True)
        self.writing_text.bind('<<Modified>>',self.writing_change);self.writing_text.edit_modified(False)
        self.r21_w_notebook.select(revised)
        row=ttk.Frame(center,style='WInner.TFrame');row.pack(fill='x',pady=3)
        ttk.Button(row,text='Registrar literal',style='WButton.TButton',command=self.r21_register_literal).pack(side='left',padx=2)
        ttk.Button(row,text='Importar texto',style='WButton.TButton',command=self.r21_import_transcription).pack(side='left',padx=2)
        ttk.Button(row,text='Analisar texto',style='WPrimary.TButton',command=self.writing_suggest).pack(side='right',padx=2)
        self.r21_w_review_cards={}
        self._r21_make_review_card(center,'portugues','Correção de ortografia e concordância','#FFF4DE','#A45B10')
        self._r21_make_review_card(center,'sentido','Análise de sentido • evidência contextual','#EAF2FF','#1E5BBC')
        # Compact native alternatives list remains available for selecting a
        # different proposal; actual decisions are also exposed on the cards.
        row=ttk.Frame(center,style='WInner.TFrame');row.pack(fill='x',pady=2)
        ttk.Label(row,text='Alternativas do motor',style='WMuted.TLabel').pack(side='left')
        ttk.Button(row,text='Importar léxico',style='R20Tool.TButton',command=self.writing_dictionary).pack(side='right')
        self.writing_suggestions=tk.Listbox(center,exportselection=False,height=2,bg='#F5F7FB',fg='#182336')
        self.writing_suggestions.pack(fill='x');self.writing_suggestions.bind('<<ListboxSelect>>',lambda e:self.writing_explain())
        self.writing_status=ttk.Label(center,text='Registre ou importe uma transcrição. Nenhuma leitura automática é simulada.',style='WMuted.TLabel',wraplength=410)
        self.writing_status.pack(anchor='w',fill='x',pady=3)
        self.writing_status.bind('<Configure>',lambda e:self.writing_status.configure(wraplength=max(150,e.width-5)))
        foot=ttk.Frame(c,style='WInner.TFrame');foot.pack(fill='x',side='bottom',pady=3)
        ttk.Button(foot,text='Salvar versão separada',style='WPrimary.TButton',command=self.writing_save).pack(side='left',padx=3)
        ttk.Button(foot,text='Restaurar última',style='WButton.TButton',command=self.writing_restore).pack(side='left',padx=3)
        ttk.Button(foot,text='Descartar rascunho',style='WButton.TButton',command=self.writing_discard).pack(side='left',padx=3)
        ttk.Button(foot,text='Exportar texto',style='WButton.TButton',command=self.r21_export_transcription).pack(side='right',padx=3)
        def next_stage():
            if self.writing_dirty:
                self.writing_save()
                if self.writing_dirty:return
            if hasattr(self,'r21_action'):self.r21_action('book3d')
            else:self.r19_go(4)
        ttk.Button(foot,text='Avançar para Estúdio 3D ›',style='WPrimary.TButton',command=next_stage).pack(side='right',padx=3)
        # Right: direct palette controls and paired original/vector previews.
        ttk.Label(side,text='CORES, DESENHOS E ELEMENTOS GRÁFICOS',style='WHead.TLabel',font=('Segoe UI Semibold',11),wraplength=430).pack(anchor='w')
        ttk.Label(side,text='Tinta da fonte, máscara e vetores candidatos',style='WMuted.TLabel').pack(anchor='w',pady=(0,4))
        row=ttk.Frame(side,style='WInner.TFrame');row.pack(fill='x')
        ttk.Checkbutton(row,text='Preservar desenhos',variable=self.r21_w_preserve,command=self.r21_w_draw_preview).pack(side='left')
        ttk.Checkbutton(row,text='Realce neon da marcação',variable=self.r21_w_neon,command=lambda:(self.writing_draw(),self.r21_w_draw_preview())).pack(side='right')
        sliders=ttk.Frame(side,style='WInner.TFrame');sliders.pack(fill='x',pady=3)
        for i,(name,var,lo,hi,callback) in enumerate([('Sensibilidade de cor',self.r21_w_sensitivity,8,100,None),('Saturação da prévia',self.r21_w_saturation,0,2,lambda e:self.r21_w_draw_preview())]):
            f=ttk.Frame(sliders,style='WInner.TFrame');f.grid(row=0,column=i,sticky='ew',padx=3);sliders.columnconfigure(i,weight=1,uniform='sliders')
            ttk.Label(f,text=name,style='WMuted.TLabel').pack(anchor='w')
            kwargs={'command':callback} if callback else {}
            ttk.Scale(f,from_=lo,to=hi,variable=var,**kwargs).pack(fill='x')
        row=ttk.Frame(side,style='WInner.TFrame');row.pack(fill='x',pady=2)
        ttk.Checkbutton(row,text='Separar por cor',variable=self.r21_w_isolate,command=self.r21_w_draw_preview).pack(side='left')
        ttk.Button(row,text='Conta-gotas',style='R20Tool.TButton',command=self.r21_w_eyedropper).pack(side='right')
        ttk.Button(row,text='Extrair paleta',style='WPrimary.TButton',command=self.r21_w_extract).pack(side='right',padx=4)
        ttk.Separator(side).pack(fill='x',pady=4)
        ttk.Label(side,text='PALETA ORIGINAL — TINTA OBSERVADA',style='WHead.TLabel',font=('Segoe UI Semibold',10)).pack(anchor='w')
        self.r21_w_pal_row=ttk.Frame(side,style='WInner.TFrame');self.r21_w_pal_row.pack(fill='x',pady=3)
        ttk.Label(self.r21_w_pal_row,text='Selecione uma região e extraia as cores.',style='WMuted.TLabel').pack(anchor='w')
        ttk.Label(side,text='Paleta de marcação • não altera a tinta',style='WMuted.TLabel').pack(anchor='w')
        self.r21_w_marker_row=ttk.Frame(side,style='WInner.TFrame');self.r21_w_marker_row.pack(fill='x',pady=2)
        self.r21_w_choose_marker(DEFAULT_MARKS[0])
        row=ttk.Frame(side,style='WInner.TFrame');row.pack(fill='x')
        ttk.Entry(row,textvariable=self.r21_w_mark_label).pack(side='left',fill='x',expand=True)
        ttk.Button(row,text='+ Cor',style='R20Tool.TButton',command=lambda:self._r21_custom_color(self.r21_w_mark_color.get(),self.r21_w_choose_marker)).pack(side='left',padx=2)
        ttk.Button(row,text='Marcar região',style='WButton.TButton',command=self.r21_w_mark).pack(side='right')
        ttk.Separator(side).pack(fill='x',pady=4)
        ttk.Label(side,text='CAMADAS DE VISUALIZAÇÃO',style='WHead.TLabel',font=('Segoe UI Semibold',10)).pack(anchor='w')
        row=ttk.Frame(side,style='WInner.TFrame');row.pack(fill='x',pady=2)
        for layer in ('Originais','Marcações','Vetores'):
            ttk.Radiobutton(row,text=layer,variable=self.r21_w_layer,value=layer,command=self.r21_w_layer_changed).pack(side='left',fill='x',expand=True)
        ttk.Label(side,text='ELEMENTO GRÁFICO: ORIGINAL × VETOR',style='WHead.TLabel',font=('Segoe UI Semibold',10)).pack(anchor='w',pady=(3,2))
        compares=ttk.Frame(side,style='WInner.TFrame');compares.pack(fill='x')
        self.r21_w_compare=compares
        for i in range(2):compares.columnconfigure(i,weight=1,uniform='r21-compare')
        first=ttk.Frame(compares,style='WCard.TFrame',padding=3);first.grid(row=0,column=0,sticky='nsew',padx=2)
        second=ttk.Frame(compares,style='WCard.TFrame',padding=3);second.grid(row=0,column=1,sticky='nsew',padx=2)
        self.r21_w_original_preview=tk.Canvas(first,bg='#F0F3F8',width=1,height=104,highlightthickness=0);self.r21_w_original_preview.pack(fill='x')
        ttk.Label(first,text='Original • tinta',style='WMuted.TLabel').pack(anchor='center')
        self.r21_w_preview=tk.Canvas(second,bg='#F0F3F8',width=1,height=104,highlightthickness=0);self.r21_w_preview.pack(fill='x')
        self.r21_w_vector_label=ttk.Label(second,text='Vetor pendente',style='WMuted.TLabel',wraplength=150);self.r21_w_vector_label.pack(anchor='center')
        for can in (self.r21_w_original_preview,self.r21_w_preview):can.bind('<Configure>',lambda e:self.r21_w_draw_preview())
        row=ttk.Frame(side,style='WInner.TFrame');row.pack(fill='x',pady=3)
        ttk.Button(row,text='Registrar observação',style='WButton.TButton',command=self.r21_w_save_observation).pack(side='left',fill='x',expand=True,padx=2)
        ttk.Button(row,text='Salvar arte PNG',style='WButton.TButton',command=lambda:self.r21_w_export_art('png')).pack(side='right',fill='x',expand=True,padx=2)
        ttk.Button(side,text='Vetorizar mantendo a cor da tinta (SVG)',style='WPrimary.TButton',command=lambda:self.r21_w_export_art('svg')).pack(fill='x',pady=3)
        self.r21_w_color_status=ttk.Label(side,text='Selecione um símbolo ou a página. Paleta da fonte; sem significado inferido.',style='WMuted.TLabel',wraplength=410);self.r21_w_color_status.pack(anchor='w',fill='x',pady=3)
        self.r21_w_color_status.bind('<Configure>',lambda e:self.r21_w_color_status.configure(wraplength=max(150,e.width-5)))
        if self.rows:self.r21_w_load_page(initial=True)

    def _r21_make_review_card(self,parent,key,title,bg,fg):
        card=tk.Frame(parent,bg=bg,highlightbackground='#D7DFEE',highlightthickness=1,padx=8,pady=4)
        card.pack(fill='x',pady=3)
        tk.Label(card,text=title,bg=bg,fg=fg,font=('Segoe UI',10,'bold'),anchor='w').pack(fill='x')
        var=tk.StringVar(value='Aguardando análise da transcrição.')
        description=tk.Label(card,textvariable=var,bg=bg,fg='#182336',font=('Segoe UI',9),wraplength=390,justify='left',anchor='nw')
        description.pack(fill='x',pady=2);description.bind('<Configure>',lambda e:description.configure(wraplength=max(130,e.width-4)))
        actions=tk.Frame(card,bg=bg);actions.pack(fill='x')
        accept=ttk.Button(actions,text='Trocar',style='R20Tool.TButton',state='disabled',command=lambda:self._r21_review_card_decide(key,True));accept.pack(side='left',padx=(0,4))
        keep=ttk.Button(actions,text='Manter',style='R20Tool.TButton',state='disabled',command=lambda:self._r21_review_card_decide(key,False));keep.pack(side='left')
        self.r21_w_review_cards[key]={'frame':card,'var':var,'accept':accept,'keep':keep,'index':None}

    def _r21_review_card_decide(self,key,accept):
        card=self.r21_w_review_cards[key];i=card['index']
        if i is None or not 0<=i<len(self.writing_options):return
        self.writing_suggestions.selection_clear(0,'end');self.writing_suggestions.selection_set(i)
        return self.writing_apply() if accept else self.writing_reject()

    def _r21_update_review_cards(self,preferred=None):
        cards=getattr(self,'r21_w_review_cards',{})
        if not cards:return
        for key,card in cards.items():
            if not card['frame'].winfo_exists():continue
            indices=[i for i,(r,a) in enumerate(self.writing_options) if (r.get('kind')=='sentido')==(key=='sentido')]
            ix=preferred if preferred in indices else indices[0] if indices else None
            card['index']=ix
            if ix is None:
                card['var'].set('Nenhuma proposta disponível. Analise um texto transcrito em português.')
                card['accept'].configure(state='disabled');card['keep'].configure(state='disabled')
            else:
                r,a=self.writing_options[ix]
                context=r.get('context') or r.get('explanation','')
                if len(context)>185:context=context[:182]+'…'
                card['var'].set(f"{r['original']} → {a}\n{context}")
                card['accept'].configure(state='normal');card['keep'].configure(state='normal')

    def r21_w_set_zoom(self,factor=1.0,reset=False):
        self.r21_w_zoom.set(1.0 if reset else max(.65,min(4.0,self.r21_w_zoom.get()*factor)))
        self.r21_w_zoom_label.configure(text=f'{round(self.r21_w_zoom.get()*100)}%');self.writing_draw()

    def r21_w_select_from_page(self,event):
        if not self.r21_w_orig_disp:return
        c=self.writing_canvas;x=c.canvasx(event.x);y=c.canvasy(event.y);ox,oy,w,h=self.r21_w_orig_disp
        if not(ox<=x<=ox+w and oy<=y<=oy+h):return
        u=(x-ox)/w;v=(y-oy)/h
        candidates=[(i,b) for i,k in enumerate(self.writing_order) if (b:=self.writing_marks[k].get('box')) and b[0]<=u<=b[2] and b[1]<=v<=b[3]]
        if not candidates:return
        i,_=min(candidates,key=lambda it:(it[1][2]-it[1][0])*(it[1][3]-it[1][1]))
        self.writing_list.selection_clear(0,'end');self.writing_list.selection_set(i);self.writing_list.see(i)
        self.writing_draw();self.r21_w_selected_changed()

    def r21_w_layer_changed(self):
        self.r21_w_show_marks.set(self.r21_w_layer.get()=='Marcações')
        self.writing_draw();self.r21_w_draw_preview()

    def r21_w_load_page(self,initial=False):
        if self.writing_dirty and not initial:
            self.r21_w_page.current(self.book_index)
            self.writing_status.configure(text='Salve ou descarte o rascunho antes de trocar a página.');return
        i=self.r21_w_page.current()
        if i<0:return
        if getattr(self,'writing_request',None):self.writing_request.set();self.writing_request=None
        self.book_index=i;self.writing_row=self.rows[i]
        try:
            self.writing_source,self.writing_raw=self.r9_open_image(self.writing_row)
            sy=self.proj.page(self.writing_row)['symbols'];self.writing_marks={x['id']:x for x in sy};self.writing_order=list(self.writing_marks)
            self.writing_text.delete('1.0','end');self.writing_text.edit_modified(False);self.writing_dirty=False
            self.writing_associations=[];self.writing_decisions=[];self.writing_options=[];self.writing_suggestions.delete(0,'end')
            self.writing_render_order();self.writing_restore();self.writing_text.edit_modified(False);self.writing_dirty=False
            self.r21_w_page_marks={};self.r21_w_load_marks()
            self.r21_w_mask=None;self.r21_w_crop=None;self.r21_w_palette=[];self.r21_w_item=None;self.r21_w_vector=None;self.r21_w_vector_info='Vetor ainda não calculado'
            self._r21_update_review_cards()
            self._r21_fill_swatches(self.r21_w_pal_row,[],self.r21_w_choose_ink)
            self.r21_w_refresh_literal();self.writing_draw();self.r21_w_draw_preview()
            # The actual available transcription can be reviewed automatically.
            # A blank transcription is never invented from the image.
            if self.writing_text.get('1.0','end-1c').strip():
                self.app.after_idle(lambda:self.writing_suggest() if self.current_view=='writing' and self.writing_text.winfo_exists() and self.book_index==i else None)
        except (ValueError,OSError,KeyError) as e:self.writing_status.configure(text=str(e))

    def r21_w_refresh_literal(self):
        if not self.writing_source:return
        event=self._r21_latest(self.writing_row['id'],'literal',self.writing_source['sha'],'literal_transcript')
        text=event['payload']['text'] if event else 'Nenhuma versão literal foi registrada para esta página.'
        self.r21_w_literal.configure(state='normal');self.r21_w_literal.delete('1.0','end');self.r21_w_literal.insert('1.0',text);self.r21_w_literal.configure(state='disabled')

    def r21_register_literal(self):
        if not self.writing_source:return
        try:
            self._r21_color_ledger().literal(self.writing_row['id'],'literal',self.writing_source,self.writing_text.get('1.0','end-1c'))
            self.r21_w_refresh_literal();self.writing_status.configure(text='Transcrição literal registrada em versão independente.')
        except (OSError,ValueError) as e:self.writing_status.configure(text=str(e))

    def r21_import_transcription(self):
        if not self.writing_source:return
        p=filedialog.askopenfilename(parent=self.app,title='Importar transcrição textual em português',filetypes=[('Texto UTF-8','*.txt *.md')])
        if not p:return
        try:
            path=Path(p)
            if path.stat().st_size>4_000_000:raise ValueError('Texto acima de 4 MB; divida por página.')
            text=path.read_text(encoding='utf-8-sig')
            if self.writing_text.get('1.0','end-1c').strip() and not messagebox.askyesno('Transcrição','Substituir apenas o rascunho textual? A versão já salva permanece.',parent=self.app):return
            self.writing_text.delete('1.0','end');self.writing_text.insert('1.0',text);self.writing_dirty=True
            self.r21_register_literal();self.writing_status.configure(text='Transcrição importada, não HTR. Revise a correspondência com a página.')
            self.writing_suggest()
        except (OSError,ValueError,UnicodeError) as e:self.writing_status.configure(text=str(e))

    def r21_export_transcription(self):
        if not self.writing_source:return
        target=filedialog.asksaveasfilename(parent=self.app,defaultextension='.txt',filetypes=[('Texto','*.txt')],title='Exportar versão textual revisada')
        if not target:return
        try:
            if sha_file(self.writing_source['path'])!=self.writing_source['sha']:raise ValueError('Origem alterada.')
            atom_write(target,self.writing_text.get('1.0','end-1c').encode('utf8'))
            self.writing_status.configure(text='Texto exportado separadamente; original preservado.')
        except (OSError,ValueError) as e:self.writing_status.configure(text=str(e))

    def writing_suggest(self):
        from .r14_ptbr import available,grammar
        if getattr(self,'writing_dict',None) or available():return super().writing_suggest()
        if getattr(self,'writing_request',None):self.writing_request.set();self.writing_request=None
        self.writing_snapshot=self.writing_text.get('1.0','end-1c')
        self.writing_show(grammar(self.writing_snapshot))
        self.writing_status.configure(text='VERO indisponível; regras PT-BR e revisão de contexto local. Sugestões precisam de confirmação.')

    def writing_poll(self,out,cancel,snapshot):
        import queue
        if cancel.is_set() or self.current_view!='writing' or not self.writing_text.winfo_exists() or self.writing_request is not cancel:return
        try:kind,value=out.get_nowait()
        except queue.Empty:
            self.app.after(80,lambda:self.writing_poll(out,cancel,snapshot));return
        self.writing_request=None
        if snapshot!=self.writing_text.get('1.0','end-1c'):
            self.writing_status.configure(text='Texto alterado durante a revisão; recalcule.');return
        if kind=='error':
            from .r14_ptbr import grammar
            self.writing_show(grammar(snapshot));self.writing_status.configure(text='VERO indisponível: '+str(value)+' • revisão contextual limitada disponível.');return
        self.writing_show(value or [])

    def writing_show(self,rows):
        rows=list(rows or [])
        actual=self.writing_text.get('1.0','end-1c')
        native_spans={(tuple(r.get('span',[])),a) for r in rows for a in r.get('alternatives',[])}
        for candidate in contextual_candidates(actual):
            if ((candidate.start,candidate.end),candidate.proposal) in native_spans:continue
            rows.append({'span':[candidate.start,candidate.end],'original':candidate.original,'alternatives':[candidate.proposal],
                         'kind':candidate.kind,'rule':'R21-CONTEXTO-CANDIDATO','explanation':candidate.explanation+' Contexto: '+candidate.context,
                         'context':candidate.context,'confirmed':False})
        rows.sort(key=lambda r:r['span'][0])
        result=super().writing_show(rows)
        self._r21_update_review_cards()
        return result

    def writing_explain(self):
        result=super().writing_explain()
        ix=self.writing_suggestions.curselection()
        self._r21_update_review_cards(ix[0] if ix else None)
        return result

    def _r21_feedback_selected(self):
        ix=self.writing_suggestions.curselection()
        if not ix:return None
        row,alt=self.writing_options[ix[0]]
        return dict(row)|{'chosen_alternative':alt}

    def writing_apply(self):
        selected=self._r21_feedback_selected();before=self.writing_text.get('1.0','end-1c')
        result=super().writing_apply()
        after=self.writing_text.get('1.0','end-1c')
        if selected and before!=after and self.writing_source:
            try:self._r21_color_ledger().review(self.writing_row['id'],'writing-review',self.writing_source,selected,'accepted')
            except (OSError,ValueError) as e:self.writing_status.configure(text='Decisão no rascunho; recibo não gravado: '+str(e))
        self._r21_update_review_cards()
        return result

    def writing_reject(self):
        selected=self._r21_feedback_selected()
        result=super().writing_reject()
        if selected and self.writing_source:
            try:self._r21_color_ledger().review(self.writing_row['id'],'writing-review',self.writing_source,selected,'keep_original')
            except (OSError,ValueError) as e:self.writing_status.configure(text='Decisão no rascunho; recibo não gravado: '+str(e))
        self._r21_update_review_cards()
        return result

    def r21_w_load_marks(self):
        if not self.writing_source:return
        sha=self.writing_source['sha'];page=self.writing_row['id']
        self.r21_w_page_marks={k:self._r21_latest(page,k,sha) for k in self.writing_marks}
        self.r21_w_page_marks[page]=self._r21_latest(page,page,sha)

    def writing_draw(self):
        if not getattr(self,'writing_raw',None) or not getattr(self,'writing_canvas',None):return
        c=self.writing_canvas
        if not c.winfo_exists():return
        im=self.writing_raw.convert('RGB')
        # The vector layer is a display-only composite of the selected region;
        # the exact raw page remains available under Originais.
        if getattr(self,'r21_w_layer',None) and self.r21_w_layer.get()=='Vetores' and self.r21_w_vector is not None and self.r21_w_item:
            _,box,_=self.r21_w_item;x0,y0,x1,y1=[round(v*(im.width if i%2==0 else im.height)) for i,v in enumerate(box)]
            if x1>x0 and y1>y0:
                layer=self.r21_w_vector.resize((x1-x0,y1-y0),Image.Resampling.LANCZOS)
                white=Image.new('RGBA',layer.size,'white');white.alpha_composite(layer);im=im.copy();im.paste(white.convert('RGB'),(x0,y0))
        cw,ch=max(30,c.winfo_width()),max(30,c.winfo_height())
        zoom=self.r21_w_zoom.get() if getattr(self,'r21_w_zoom',None) else 1.0
        scale=max(.01,min((cw-12)/im.width,(ch-12)/im.height)*zoom)
        w,h=max(1,round(im.width*scale)),max(1,round(im.height*scale))
        display=im.resize((w,h),Image.Resampling.LANCZOS);ox=max(4,(cw-w)//2);oy=max(4,(ch-h)//2)
        ph=ImageTk.PhotoImage(display);c.delete('all');c.create_image(ox,oy,image=ph,anchor='nw');c._photo=ph
        c.configure(scrollregion=(0,0,max(cw,w+8),max(ch,h+8)));self.r21_w_orig_disp=(ox,oy,w,h)
        if getattr(self,'r21_w_show_marks',None) and self.r21_w_show_marks.get():
            for k,event in self.r21_w_page_marks.items():
                if not event:continue
                entry=event['payload'];b=entry.get('box')
                if not b:continue
                x0,y0,x1,y1=b;color=entry['color']
                c.create_rectangle(ox+w*x0,oy+h*y0,ox+w*x1,oy+h*y1,outline=color,width=5 if self.r21_w_neon.get() else 3,tags='r21-marking')
                if entry.get('label'):c.create_text(ox+w*x0+4,oy+h*y0+4,text=entry['label'][:26],anchor='nw',fill=color,tags='r21-marking')
        ix=self.writing_list.curselection()
        if ix:
            k=self.writing_order[ix[0]];b=self.writing_marks[k].get('box')
            if b:c.create_rectangle(ox+w*b[0]+2,oy+h*b[1]+2,ox+w*b[2]-2,oy+h*b[3]-2,outline='#2960DB',width=2,dash=(3,2))

    def _r21_w_selected(self):
        if not self.writing_source or self.writing_raw is None:raise ValueError('Nenhuma página aberta.')
        ix=self.writing_list.curselection()
        if ix:
            key=self.writing_order[ix[0]];box=self.writing_marks[key].get('box')
            if not box or len(box)!=4 or not(0<=box[0]<box[2]<=1 and 0<=box[1]<box[3]<=1):raise ValueError('Região não válida.')
            im=self.writing_raw.crop(tuple(round(v*(self.writing_raw.width if i%2==0 else self.writing_raw.height)) for i,v in enumerate(box)))
            return key,list(box),im,'symbol'
        return self.writing_row['id'],[0,0,1,1],self.writing_raw.copy(),'page'

    def r21_w_selected_changed(self):
        self.r21_w_crop=None;self.r21_w_mask=None;self.r21_w_palette=[];self.r21_w_item=None;self.r21_w_vector=None;self.r21_w_vector_info='Vetor ainda não calculado'
        self._r21_fill_swatches(self.r21_w_pal_row,[],self.r21_w_choose_ink)
        self.r21_w_draw_preview()

    def r21_w_extract(self):
        try:
            key,box,im,scope=self._r21_w_selected()
            # Work on bounded preview; preserve full-resolution source for export.
            sample=im.copy();sample.thumbnail((900,900),Image.Resampling.LANCZOS)
            mask=candidate_color_mask(sample,self.r21_w_sensitivity.get())
            self.r21_w_item=(key,box,scope);self.r21_w_crop=sample;self.r21_w_mask=mask
            self.r21_w_palette=extract_ink_palette(sample,mask)
            colors=[p['hex'] for p in self.r21_w_palette];self.r21_w_current_color.set(colors[0] if colors else '')
            self._r21_fill_swatches(self.r21_w_pal_row,colors,self.r21_w_choose_ink,self.r21_w_current_color.get())
            self.r21_w_color_status.configure(text=f'{len(colors)} cores observadas na máscara candidata. Confira o recorte e a seleção; não são pigmentos verificados.')
            self.r21_w_vectorize_preview()
            self.r21_w_draw_preview()
        except (ValueError,OSError) as e:self.r21_w_color_status.configure(text=str(e))

    def r21_w_choose_ink(self,color):
        self.r21_w_current_color.set(checked_hex(color))
        self._r21_fill_swatches(self.r21_w_pal_row,[p['hex'] for p in self.r21_w_palette],self.r21_w_choose_ink,color)
        self.r21_w_draw_preview()

    def r21_w_choose_marker(self,color):
        self.r21_w_mark_color.set(checked_hex(color))
        self._r21_fill_swatches(self.r21_w_marker_row,list(dict.fromkeys(DEFAULT_MARKS+(color,))),self.r21_w_choose_marker,color)

    def r21_w_eyedropper(self):
        c=self.writing_canvas
        if not self.writing_source:return
        self.r21_w_color_status.configure(text='Clique no manuscrito original para amostrar um pixel. A amostra pode ser papel, não tinta.')
        tag='R21Eye'+uuid.uuid4().hex;oldtags=c.bindtags();c.bindtags((tag,)+oldtags)
        def sample(e):
            try:
                if not self.r21_w_orig_disp:return 'break'
                ox,oy,w,h=self.r21_w_orig_disp;cx,cy=c.canvasx(e.x),c.canvasy(e.y)
                if not(ox<=cx<ox+w and oy<=cy<oy+h):return 'break'
                x=min(self.writing_raw.width-1,round((cx-ox)/w*self.writing_raw.width));y=min(self.writing_raw.height-1,round((cy-oy)/h*self.writing_raw.height))
                color=sampled_color(self.writing_raw,x,y)
                # Only add to observed palette if the selected, source-linked
                # candidate crop and its mask contain the clicked point.
                if self.r21_w_item and self.r21_w_crop is not None:
                    _,b,_=self.r21_w_item;u=x/max(1,self.writing_raw.width);v=y/max(1,self.writing_raw.height)
                    if b[0]<=u<b[2] and b[1]<=v<b[3]:
                        px=min(self.r21_w_crop.width-1,int((u-b[0])/(b[2]-b[0])*self.r21_w_crop.width));py=min(self.r21_w_crop.height-1,int((v-b[1])/(b[3]-b[1])*self.r21_w_crop.height))
                        if self.r21_w_mask.getpixel((px,py))>0:
                            if color not in [p['hex'] for p in self.r21_w_palette]:self.r21_w_palette.append({'hex':color,'rgb':list(rgb_of(color)),'pixels':1,'coverage':0})
                            self.r21_w_choose_ink(color)
                            self.r21_w_color_status.configure(text='Amostra de tinta candidata: '+color);return 'break'
                self.r21_w_color_status.configure(text='Pixel '+color+' fora da máscara selecionada; não adicionado como tinta.')
                return 'break'
            finally:c.bindtags(oldtags);c.unbind_class(tag,'<ButtonPress-1>');self.writing_draw()
        c.bind_class(tag,'<ButtonPress-1>',sample)

    def r21_w_mark(self):
        try:
            key,box,_,scope=self._r21_w_selected()
            self._r21_color_ledger().mark(self.writing_row['id'],key,self.writing_source,self.r21_w_mark_color.get(),self.r21_w_mark_label.get(),scope,box)
            self.r21_w_load_marks();self.r21_w_layer.set('Marcações');self.r21_w_layer_changed()
            self.r21_w_color_status.configure(text='Marcação registrada. A tinta e a imagem continuam intactas.')
        except (ValueError,OSError) as e:self.r21_w_color_status.configure(text=str(e))

    def r21_w_vectorize_preview(self):
        self.r21_w_vector=None;self.r21_w_vector_info='Máscara candidata; vetor pendente'
        if self.r21_w_crop is None or self.r21_w_mask is None or not self.r21_w_mask.getbbox():return
        try:
            from .r19_trace import paths_from_mask,curve_points
            paths,width,truncated=paths_from_mask(self.r21_w_mask,max_paths=300)
            parts,colors=color_path_segments(paths,self.r21_w_crop,self.r21_w_mask,self.r21_w_palette)
            if not parts:return
            im=Image.new('RGBA',self.r21_w_crop.size,(0,0,0,0));d=ImageDraw.Draw(im);w,h=im.size
            for part,color in zip(parts,colors):
                pts=[(round(x*(w-1)),round(y*(h-1))) for x,y in curve_points(part,.15)]
                if len(pts)<2:continue
                fill=rgb_of(color or '#808080')+(255,)
                d.line(pts,fill=fill,width=width,joint='curve')
                radius=max(1,width//2)
                for x,y in (pts[0],pts[-1]):d.ellipse((x-radius,y-radius,x+radius,y+radius),fill=fill)
            self.r21_w_vector=im
            self.r21_w_vector_info=f'Vetor candidato • {len(parts)} caminhos'+(' (limite)' if truncated else '')
        except (ImportError,ValueError,RuntimeError) as e:self.r21_w_vector_info='Vetor indisponível; máscara candidata: '+str(e)[:65]

    def r21_w_draw_preview(self):
        if not getattr(self,'r21_w_preview',None) or not self.r21_w_preview.winfo_exists():return
        other=getattr(self,'r21_w_original_preview',None)
        if not other or not other.winfo_exists():return
        if self.r21_w_crop is None or self.r21_w_mask is None:
            for can in (other,self.r21_w_preview):
                can.delete('all');can.create_text(max(4,can.winfo_width()//2),max(4,can.winfo_height()//2),text='Aguardando extração',fill='#65768D',font=('Segoe UI',9),anchor='center')
            self.r21_w_vector_label.configure(text='Vetor pendente')
            return
        self.r9_canvas_image(other,self.r21_w_crop)
        if not self.r21_w_preserve.get():
            self.r21_w_preview.delete('all');self.r21_w_preview.create_text(8,8,text='Arte não incluída',anchor='nw');return
        mask=self.r21_w_mask
        if self.r21_w_isolate.get() and self.r21_w_current_color.get():mask=isolate_color(self.r21_w_crop,mask,self.r21_w_current_color.get())
        if self.r21_w_vector is not None:
            layer=self.r21_w_vector.copy()
            if self.r21_w_isolate.get() and self.r21_w_current_color.get():
                layer.putalpha(isolate_color(layer,layer.getchannel('A'),self.r21_w_current_color.get()))
        else:layer=source_color_rgba(self.r21_w_crop,mask)
        bg=Image.new('RGBA',layer.size,'white');bg.alpha_composite(layer)
        if self.r21_w_item and self.r21_w_show_marks.get():
            event=self.r21_w_page_marks.get(self.r21_w_item[0])
            if event:
                d=ImageDraw.Draw(bg);width=max(1,min(bg.size)//35)
                d.rectangle((0,0,bg.width-1,bg.height-1),outline=rgb_of(event['payload']['color'])+(255,),width=width*2 if self.r21_w_neon.get() else width)
        display=ImageEnhance.Color(bg.convert('RGB')).enhance(self.r21_w_saturation.get())
        self.r9_canvas_image(self.r21_w_preview,display)
        self.r21_w_vector_label.configure(text=self.r21_w_vector_info)

    def r21_w_save_observation(self):
        if not self.r21_w_item or self.r21_w_mask is None:return self.r21_w_color_status.configure(text='Extraia primeiro a paleta.')
        try:
            item,_,scope=self.r21_w_item
            current=self.r21_w_current_color.get()
            self._r21_color_ledger().physical(self.writing_row['id'],item,self.writing_source,self.r21_w_crop,self.r21_w_mask,self.r21_w_palette,
                                                current if current in [p['hex'] for p in self.r21_w_palette] else None,scope,True)
            self.r21_w_color_status.configure(text='Amostra aprovada pelo autor; recibo local, sem treinamento HTR alegado.')
        except (ValueError,OSError) as e:self.r21_w_color_status.configure(text=str(e))

    def r21_w_export_art(self,kind):
        if not self.r21_w_preserve.get():
            self.r21_w_color_status.configure(text='Ative Preservar desenhos para exportar a arte.');return
        if self.r21_w_crop is None or self.r21_w_mask is None:return self.r21_w_color_status.configure(text='Extraia primeiro a paleta.')
        try:
            key,box,im,scope=self._r21_w_selected()
            if key!=self.r21_w_item[0]:raise ValueError('Seleção alterada; extraia novamente.')
            if sha_file(self.writing_source['path'])!=self.writing_source['sha']:raise ValueError('Origem alterada.')
            target=filedialog.asksaveasfilename(parent=self.app,defaultextension='.'+kind,filetypes=[(kind.upper(),'*.'+kind)],title='Exportar desenho candidato')
            if not target:return
            # Preview mask is explicitly enlarged to source resolution, never
            # described as exact high-res semantic segmentation.
            mask=self.r21_w_mask.resize(im.size,Image.Resampling.NEAREST)
            if self.r21_w_isolate.get() and self.r21_w_current_color.get():
                mask=isolate_color(im,mask,self.r21_w_current_color.get())
            if kind=='png':
                import io
                data=io.BytesIO();source_color_rgba(im,mask).save(data,format='PNG');atom_write(target,data.getvalue())
                self.r21_w_color_status.configure(text='PNG com tinta RGB da fonte e alfa da máscara candidata; sem marcações.')
            elif kind=='svg':
                from .r19_trace import paths_from_mask,svg_paths
                paths,width,truncated=paths_from_mask(mask,max_paths=300)
                paths,colors=color_path_segments(paths,im,mask)
                event=self.r21_w_page_marks.get(key);marks=[event['payload']|{'box':[0,0,1,1]}] if event else []
                r=export_color_svg(target,paths,colors,im.size,width,marks,self.writing_source['sha'],curve=.15,path_builder=svg_paths)
                self.r21_w_color_status.configure(text=f"SVG candidato: {r['paths']} caminhos; {r['unresolved']} sem amostra de cor. {'Limite de caminhos atingido.' if truncated else ''}")
            else:raise ValueError('Formato não disponível.')
        except (ValueError,OSError,ImportError) as e:self.r21_w_color_status.configure(text=str(e))
