"""R21 standalone image four-panel studio. All operations produce derived copies.
Original bytes are never replaced; mask and annotation are auditable sidecars.
"""
from __future__ import annotations
from pathlib import Path
import copy, hashlib, io, json, os, uuid, math, time
from datetime import datetime, timezone
import numpy as np
from PIL import Image,ImageOps,ImageDraw,ImageChops,ImageTk
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog

BG='#f3f7fd';CARD='#fff';EDGE='#dae5f4';INK='#18263b';MUTED='#657791';BLUE='#195bd6';AMBER='#c27c1e'
DEFAULT_PARAMS={'contrast':1.,'sharpness':1.,'k':.2,'shadow':False,'binary':False,'invert':False,'denoise':1,'remove_ruling':False,'preserve_color':True,'use_mask':False}
def _now():return datetime.now(timezone.utc).isoformat()
def _hash(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def _blob(im):
    out=io.BytesIO();im.save(out,format='PNG');return out.getvalue()
def _point(p):
    if len(p)!=2 or not all(isinstance(v,(int,float)) and math.isfinite(v) and 0<=v<=1 for v in p):raise ValueError('Ponto fora da imagem.')
    return [float(x) for x in p]
def _box(points):
    b=[min(x[0] for x in points),min(x[1] for x in points),max(x[0] for x in points),max(x[1] for x in points)]
    if b[2]<=b[0] or b[3]<=b[1]:raise ValueError('Seleção vazia.')
    return b
def _rect(points):
    a,b,c,d=_box(points);return [[a,b],[c,b],[c,d],[a,d]]
def _pixel_points(points,size):
    w,h=size;return [(round(max(0,min(1,x))*max(0,w-1)),round(max(0,min(1,y))*max(0,h-1))) for x,y in points]
def _pixel_box(b,size):
    w,h=size;out=(max(0,int(math.floor(b[0]*w))),max(0,int(math.floor(b[1]*h))),min(w,int(math.ceil(b[2]*w))),min(h,int(math.ceil(b[3]*h))))
    if out[2]-out[0]<2 or out[3]-out[1]<2:raise ValueError('Seleção menor que dois pixels.')
    return out
def _polygon_mask(points,size):
    m=Image.new('L',size);ImageDraw.Draw(m).polygon(_pixel_points(points,size),fill=255);return m
def _clip_polygon(points,b):
    """Sutherland-Hodgman clip against rectangle in normalized coords."""
    result=[list(p) for p in points]
    for axis,bound,greater in [(0,b[0],True),(0,b[2],False),(1,b[1],True),(1,b[3],False)]:
        if not result:break
        out=[]
        def inside(p):return p[axis]>=bound if greater else p[axis]<=bound
        for u,v in zip(result[-1:]+result[:-1],result):
            iu,iv=inside(u),inside(v)
            if iu!=iv:
                diff=v[axis]-u[axis]
                if abs(diff)>1e-12:
                    t=(bound-u[axis])/diff;x=[u[j]+t*(v[j]-u[j]) for j in (0,1)];x[axis]=bound;out.append(x)
            if iv:out.append(v)
        result=out
    return result
def _luma_preserve(original,gray):
    y,cb,cr=original.convert('YCbCr').split();return Image.merge('YCbCr',(gray.convert('L'),cb,cr)).convert('RGB')
def _ruling_candidate(image):
    """Native candidate detection and inpainting only; never replace source."""
    from .r21_paper import ink_and_ruling,extract_texture
    _,lines=ink_and_ruling(image,threshold=20,separate_ruling=True)
    if not lines.getbbox():return image,0
    out,m=extract_texture(image,lines,ruling=None,preserve_ruling=False,radius=2)
    return out,int(np.count_nonzero(np.asarray(m)))

class ImageArtSession:
    """Edit history contains recipes, not a copy of full original pixels per action."""
    def __init__(self,source):
        p=Path(source).resolve(strict=True)
        if not p.is_file() or p.stat().st_size>100_000_000:raise ValueError('Arquivo de imagem ausente ou acima de 100 MB.')
        self.source=p;self.sha256=_hash(p)
        with Image.open(p) as im:
            if im.width*im.height>25_000_000:raise ValueError('Imagem acima de 25 MP.')
            self.original=ImageOps.exif_transpose(im).convert('RGB')
        self.state={'ops':[],'selection':None,'regions':[],'strokes':[],'params':copy.deepcopy(DEFAULT_PARAMS),'note':''}
        self.history=[];self.future=[];self.saved_state=None;self.last_receipt=None
    def _commit(self):
        self.history.append(copy.deepcopy(self.state));self.history=self.history[-30:];self.future=[]
    def undo(self):
        if not self.history:return False
        self.future.append(copy.deepcopy(self.state));self.state=self.history.pop();return True
    def redo(self):
        if not self.future:return False
        self.history.append(copy.deepcopy(self.state));self.state=self.future.pop();return True
    def selection(self,kind,points):
        pts=[_point(p) for p in points]
        if kind=='rect':
            if len(pts)<2:raise ValueError('Defina dois cantos.')
            pts=_rect(pts)
        elif kind=='lasso':
            if len(pts)<3:raise ValueError('Laço precisa de pelo menos três pontos.')
            _box(pts)
        else:raise ValueError('Seleção desconhecida.')
        if _polygon_mask(pts,(100,100)).getbbox() is None:raise ValueError('Seleção vazia.')
        self._commit();self.state['selection']={'kind':kind,'points':pts};return self.state['selection']
    def clear_selection(self):
        if self.state['selection'] is not None:self._commit();self.state['selection']=None
    def rotate(self):
        # Positive 90° CCW. Normalized x,y -> y,1-x.
        self._commit();self.state['ops'].append({'kind':'rotate','angle':90})
        for region in self.state['regions']:
            region['points']=[[y,1-x] for x,y in region['points']]
        for st in self.state['strokes']:st['points']=[[y,1-x] for x,y in st['points']]
        if self.state['selection']:self.state['selection']['points']=[[y,1-x] for x,y in self.state['selection']['points']]
        import base64
        for key in ('mask_stencil','erase_stencil'):
            if self.state.get(key):
                with Image.open(io.BytesIO(base64.b64decode(self.state[key],validate=True))) as m:self.state[key]=base64.b64encode(_blob(m.transpose(Image.Transpose.ROTATE_90))).decode('ascii')
    def crop(self):
        sel=self.state['selection']
        if not sel:raise ValueError('Marque uma seleção retangular ou laço antes de recortar.')
        working=self.working();b=_box(sel['points']);px=_pixel_box(b,working.size);w,h=working.size
        # Exact bounds correspond to source pixels, avoiding normalized rounding drift.
        c=[px[0]/w,px[1]/h,px[2]/w,px[3]/h];nw,nh=px[2]-px[0],px[3]-px[1]
        def map_p(p):return [(p[0]-c[0])/max(1e-9,c[2]-c[0]),(p[1]-c[1])/max(1e-9,c[3]-c[1])]
        self._commit();self.state['ops'].append({'kind':'crop','box':c,'pixel_box':list(px),'polygon':copy.deepcopy(sel['points']) if sel['kind']=='lasso' else None})
        regions=[]
        for region in self.state['regions']:
            clipped=_clip_polygon(region['points'],c)
            if len(clipped)>=3:regions.append(dict(region,points=[[max(0,min(1,v)) for v in map_p(q)] for q in clipped]))
        self.state['regions']=regions
        # The exact geometric crop of the rendered preparation mask is re-encoded as
        # a compressed binary stencil. Future brush strokes remain vector operations.
        positive,negative=self.paint_layers(working.size,state=self.history[-1])
        positive=positive.crop(px);negative=negative.crop(px)
        if sel['kind']=='lasso':
            polygon=[map_p(p) for p in sel['points']];shape=_polygon_mask(polygon,(nw,nh))
            positive=ImageChops.multiply(positive,shape);negative=ImageChops.multiply(negative,shape)
        # Keep manual inclusion/exclusion independent of editable region geometry.
        import base64
        self.state['strokes']=[];self.state['mask_stencil']=base64.b64encode(_blob(positive)).decode('ascii');self.state['erase_stencil']=base64.b64encode(_blob(negative)).decode('ascii');self.state['mask_stencil_size']=[nw,nh];self.state['selection']=None
    def reset_geometry(self):
        self._commit();self.state['ops']=[];self.state['selection']=None;self.state['strokes']=[];self.state['regions']=[];self.state.pop('mask_stencil',None);self.state.pop('erase_stencil',None);self.state.pop('mask_stencil_size',None)
    def add_region(self,name,kind='main'):
        sel=self.state['selection']
        if not sel:raise ValueError('Marque uma seleção primeiro.')
        if not name.strip():raise ValueError('Informe nome da região.')
        if kind not in ('main','aux','noise'):raise ValueError('Tipo de região inválido.')
        self._commit();r={'id':uuid.uuid4().hex,'name':name.strip(),'kind':kind,'points':copy.deepcopy(sel['points']),'visible':True}
        self.state['regions'].append(r);return r
    def toggle_region(self,ident):
        r=next((x for x in self.state['regions'] if x['id']==ident),None)
        if not r:raise ValueError('Região inexistente.')
        self._commit();r['visible']=not r['visible']
    def remove_region(self,ident):
        if not any(x['id']==ident for x in self.state['regions']):raise ValueError('Região inexistente.')
        self._commit();self.state['regions']=[x for x in self.state['regions'] if x['id']!=ident]
    def stroke(self,points,erase=False,width=.025):
        pts=[_point(p) for p in points]
        if not pts or not .002<=width<=.5:raise ValueError('Traço inválido.')
        self._commit();self.state['strokes'].append({'points':pts,'erase':bool(erase),'width':float(width)});self.state['params']['use_mask']=True
    def set_params(self,params):
        d=dict(self.state['params'],**params)
        if not .5<=float(d['contrast'])<=3 or not .5<=float(d['sharpness'])<=3 or not .05<=float(d['k'])<=.6 or int(d['denoise']) not in (1,3,5):raise ValueError('Parâmetro inválido.')
        if d!=self.state['params']:self._commit();self.state['params']=d
    def set_note(self,text):
        text=str(text)[:4000]
        if self.state['note']!=text:self._commit();self.state['note']=text
    def working(self,state=None):
        s=self.state if state is None else state;im=self.original.copy()
        for op in s['ops']:
            if op['kind']=='rotate':im=im.transpose(Image.Transpose.ROTATE_90)
            elif op['kind']=='crop':
                b=op['box'];px=tuple(op.get('pixel_box') or _pixel_box(b,im.size));out=im.crop(px)
                if op.get('polygon'):
                    pts=[[(x-b[0])/(b[2]-b[0]),(y-b[1])/(b[3]-b[1])] for x,y in op['polygon']]
                    out=Image.composite(out,Image.new('RGB',out.size,'white'),_polygon_mask(pts,out.size))
                im=out
        return im
    def paint_layers(self,size,state=None):
        s=self.state if state is None else state
        masks=[]
        for key in ('mask_stencil','erase_stencil'):
            if s.get(key):
                import base64
                with Image.open(io.BytesIO(base64.b64decode(s[key],validate=True))) as raw:m=raw.convert('L').resize(size,Image.Resampling.NEAREST)
            else:m=Image.new('L',size)
            masks.append(m)
        positive,negative=masks
        for st in s['strokes']:
            pts=_pixel_points(st['points'],size);wid=max(1,round(st['width']*min(size)));shape=Image.new('L',size);draw=ImageDraw.Draw(shape)
            if len(pts)>1:draw.line(pts,fill=255,width=wid,joint='curve')
            for x,y in pts:
                r=max(1,wid//2);draw.ellipse((x-r,y-r,x+r,y+r),fill=255)
            if st['erase']:negative=ImageChops.lighter(negative,shape);positive=ImageChops.subtract(positive,shape)
            else:positive=ImageChops.lighter(positive,shape);negative=ImageChops.subtract(negative,shape)
        return positive,negative
    def mask(self,size,state=None):
        s=self.state if state is None else state;m=Image.new('L',size)
        for r in s['regions']:
            if r.get('visible',True) and r['kind']!='noise':m=ImageChops.lighter(m,_polygon_mask(r['points'],size))
        for r in s['regions']:
            if r.get('visible',True) and r['kind']=='noise':m=ImageChops.subtract(m,_polygon_mask(r['points'],size))
        positive,negative=self.paint_layers(size,state)
        return ImageChops.subtract(ImageChops.lighter(m,positive),negative)
    def preview(self,limit=1800,engine=None):
        """Native enhance on a bounded derived image; actual mask controls treated area."""
        if engine is None:
            from .r9_engines import enhance
            engine=enhance
        original=self.working();derived=original.copy();derived.thumbnail((limit,limit),Image.Resampling.LANCZOS);params=self.state['params'];ruling_pixels=0
        if params['remove_ruling']:derived,ruling_pixels=_ruling_candidate(derived)
        gray=engine(derived,params)
        treated=_luma_preserve(derived,gray) if params['preserve_color'] and not(params['binary'] or params['invert']) else gray.convert('RGB')
        mask=self.mask(derived.size);base=original.resize(treated.size,Image.Resampling.LANCZOS)
        if params['use_mask']:treated=Image.composite(treated,base,mask)
        return treated,mask,{'source_dimensions':list(self.original.size),'working_dimensions':list(original.size),'preview_dimensions':list(treated.size),'mask_pixels':int(np.count_nonzero(np.asarray(mask))),'ruling_candidate_pixels':ruling_pixels,'native_engine':getattr(engine,'__name__','enhance')}
    def save(self,dest,engine=None):
        """Create new PNG + mask + receipt exclusively. No overwrite including source."""
        dest=Path(dest).resolve()
        if dest.suffix.lower()!='.png':raise ValueError('Salve uma nova cópia PNG.')
        if dest==self.source or _hash(self.source)!=self.sha256:raise ValueError('A origem está protegida ou foi alterada.')
        mask_path=dest.with_name(dest.stem+'.mask.png');receipt_path=dest.with_name(dest.stem+'.receipt.json')
        for p in (dest,mask_path,receipt_path):
            if p.exists():raise FileExistsError('Escolha um nome novo para preservar todas as cópias.')
        derived,mask,details=self.preview(1800,engine);im_b=_blob(derived);mask_b=_blob(mask)
        receipt={'schema':1,'at':_now(),'source_path':str(self.source),'source_sha256':self.sha256,'preview_sha256':hashlib.sha256(im_b).hexdigest(),'mask_sha256':hashlib.sha256(mask_b).hexdigest(),'params':self.state['params'],'geometry':self.state['ops'],'regions':self.state['regions'],'strokes':self.state['strokes'],'note':self.state['note'],**details,'scope':'copia_tratada_candidata; não confirmação de símbolo, página ou tradução','source_preserved':True}
        dest.parent.mkdir(parents=True,exist_ok=True);created=[]
        try:
            for p,data in [(dest,im_b),(mask_path,mask_b),(receipt_path,json.dumps(receipt,ensure_ascii=False,indent=2,allow_nan=False).encode('utf8'))]:
                with p.open('xb') as out:created.append(p);out.write(data);out.flush();os.fsync(out.fileno())
            if _hash(self.source)!=self.sha256:raise ValueError('A origem mudou durante a gravação.')
        except BaseException:
            for p in created:
                try:p.unlink()
                except OSError:pass
            raise
        self.saved_state=copy.deepcopy(self.state);self.last_receipt=receipt;return dest,receipt

class R21ImageArt:
    """Workspace mixin: no edits to R21Design or source data."""
    def r21_image_studio(self):
        if not self.safe_leave():return
        self.r21_next_code='image';c=self.shell('Preparação técnica e desenho • imagem avulsa','02');self.current_view='image_studio'
        view={'session':None,'zoom':1.,'viewport':None,'tool':'rect','gesture':None,'original':None,'treated':None,'mask':None,'after':None,'closed':False,'sync':False,'region':None}
        self.r21_image_art_view=view
        def panel(parent,bg=CARD):return tk.Frame(parent,bg=bg,bd=0,highlightthickness=1,highlightbackground=EDGE)
        def lab(parent,text='',var=None,fg=INK,bg=CARD,font=('Segoe UI',9),**kw):
            d=dict(text=text,bg=bg,fg=fg,font=font,anchor='w',justify='left');d.update(kw)
            if var is not None:d['textvariable']=var
            return tk.Label(parent,**d)
        def button(parent,text,cmd,primary=False,**kw):return ttk.Button(parent,text=text,command=cmd,style='WPrimary.TButton' if primary else 'WButton.TButton',**kw)
        toolbar=panel(c);toolbar.pack(fill='x',pady=(0,5))
        footer=panel(c);footer.pack(side='bottom',fill='x',pady=(5,0));status=tk.StringVar(value='Origem protegida. Importe uma imagem para começar.');lab(footer,var=status,fg=MUTED,font=('Segoe UI',9),wraplength=570).pack(side='left',fill='x',expand=True,padx=9,pady=6)
        bottom_actions=tk.Frame(footer,bg=CARD);bottom_actions.pack(side='right',padx=6,pady=4)
        body=tk.Frame(c,bg=BG);body.pack(fill='both',expand=True)
        for i,w in enumerate((28,27,23,22)):body.columnconfigure(i,weight=w,uniform='imagecols')
        body.rowconfigure(0,weight=1)
        original_card,treated_card,technical,draw_card=[panel(body) for _ in range(4)]
        for i,p in enumerate((original_card,treated_card,technical,draw_card)):p.grid(row=0,column=i,sticky='nsew',padx=(0 if i==0 else 4,0 if i==3 else 4))
        for p in (original_card,treated_card,draw_card):p.columnconfigure(0,weight=1);p.rowconfigure(1,weight=1)
        lab(original_card,'Imagem original / área de trabalho',font=('Segoe UI Semibold',10),fg=BLUE).grid(row=0,column=0,sticky='ew',padx=8,pady=6)
        original_cv=tk.Canvas(original_card,bg='#edf3f9',highlightthickness=1,highlightbackground=EDGE,width=1,height=1);original_cv.grid(row=1,column=0,sticky='nsew',padx=7,pady=(0,4))
        otools=tk.Frame(original_card,bg=CARD);otools.grid(row=2,column=0,sticky='ew',padx=6,pady=(0,5));show_selection=tk.BooleanVar(value=True);show_mask=tk.BooleanVar(value=True)
        ttk.Checkbutton(otools,text='Seleção',variable=show_selection,command=lambda:draw_original()).pack(side='left');ttk.Checkbutton(otools,text='Máscara',variable=show_mask,command=lambda:draw_original()).pack(side='right')
        lab(treated_card,'Prévia do recorte tratado',font=('Segoe UI Semibold',10),fg=BLUE).grid(row=0,column=0,sticky='ew',padx=8,pady=6)
        treated_cv=tk.Canvas(treated_card,bg='#edf3f9',highlightthickness=1,highlightbackground=EDGE,width=1,height=1);treated_cv.grid(row=1,column=0,sticky='nsew',padx=7,pady=(0,4))
        tfoot=tk.Frame(treated_card,bg=CARD);tfoot.grid(row=2,column=0,sticky='ew',padx=6,pady=(0,5));geometry=tk.StringVar(value='Sem recorte');lab(tfoot,var=geometry,fg=MUTED,font=('Segoe UI',8)).pack(side='left',fill='x',expand=True);button(tfoot,'Reajustar',lambda:reset_crop()).pack(side='right')
        # Real tools in a scrollable inspector (compact at 1200×700).
        technical.columnconfigure(0,weight=1);technical.rowconfigure(1,weight=1)
        lab(technical,'Melhoria técnica',font=('Segoe UI Semibold',10),fg=BLUE).grid(row=0,column=0,sticky='ew',padx=8,pady=6)
        thost=tk.Frame(technical,bg=CARD);thost.grid(row=1,column=0,sticky='nsew',padx=4,pady=(0,4));techcv=tk.Canvas(thost,bg=CARD,highlightthickness=0,width=1,height=1);techcv.pack(side='left',fill='both',expand=True);sb=ttk.Scrollbar(thost,orient='vertical',command=techcv.yview);sb.pack(side='right',fill='y');techcv.configure(yscrollcommand=sb.set)
        tech=tk.Frame(techcv,bg=CARD);techwin=techcv.create_window(0,0,anchor='nw',window=tech);tech.columnconfigure(1,weight=1);tech.bind('<Configure>',lambda e:techcv.configure(scrollregion=techcv.bbox('all')));techcv.bind('<Configure>',lambda e:techcv.itemconfigure(techwin,width=max(1,e.width)));techcv.bind('<MouseWheel>',lambda e:techcv.yview_scroll(-1 if e.delta>0 else 1,'units'))
        vars={k:(tk.BooleanVar(value=v) if isinstance(v,bool) else tk.DoubleVar(value=v) if isinstance(v,float) else tk.IntVar(value=v)) for k,v in DEFAULT_PARAMS.items()}
        row=0
        for title,key,lo,hi in [('Contraste','contrast',.5,3.),('Nitidez','sharpness',.5,3.),('Limiar Sauvola','k',.05,.6)]:
            lab(tech,title,font=('Segoe UI Semibold',8)).grid(row=row,column=0,sticky='w',padx=3,pady=(3,1));scale=ttk.Scale(tech,from_=lo,to=hi,variable=vars[key],command=lambda e:param_changed());scale.grid(row=row,column=1,sticky='ew',padx=3);val=tk.Label(tech,text=f'{DEFAULT_PARAMS[key]:.2f}',bg='#edf4ff',fg=BLUE,font=('Segoe UI',8),width=5);val.grid(row=row,column=2,padx=2);vars[key].trace_add('write',lambda *_,k=key,w=val:w.configure(text=f'{vars[k].get():.2f}'));row+=1
        lab(tech,'Ruído / mediana',font=('Segoe UI Semibold',8)).grid(row=row,column=0,sticky='w',padx=3,pady=3);denoise=ttk.Combobox(tech,values=[1,3,5],state='readonly',textvariable=vars['denoise'],width=4);denoise.grid(row=row,column=1,columnspan=2,sticky='ew',padx=3);denoise.bind('<<ComboboxSelected>>',lambda e:param_changed());row+=1
        for title,key in [('Suavizar sombra','shadow'),('Binarização Sauvola','binary'),('Inverter (preto / branco)','invert'),('Remover pauta candidata','remove_ruling'),('Preservar cor','preserve_color')]:
            ttk.Checkbutton(tech,text=title,variable=vars[key],command=lambda:param_changed()).grid(row=row,column=0,columnspan=3,sticky='w',padx=3,pady=1);row+=1
        sep=tk.Frame(tech,bg=EDGE,height=1);sep.grid(row=row,column=0,columnspan=3,sticky='ew',pady=6);row+=1
        lab(tech,'Máscara e regiões',font=('Segoe UI Semibold',10),fg=BLUE).grid(row=row,column=0,columnspan=3,sticky='ew',padx=3,pady=(1,4));row+=1
        ttk.Checkbutton(tech,text='Usar máscara de preparação',variable=vars['use_mask'],command=lambda:param_changed()).grid(row=row,column=0,columnspan=3,sticky='w',padx=3,pady=1);row+=1
        reg_type=tk.StringVar(value='Principal');regrow=tk.Frame(tech,bg=CARD);regrow.grid(row=row,column=0,columnspan=3,sticky='ew',padx=3,pady=3);cb=ttk.Combobox(regrow,state='readonly',textvariable=reg_type,values=['Principal','Auxiliar','Ruído (ignorar)'],width=12);cb.pack(side='left',fill='x',expand=True);button(regrow,'＋ Região',lambda:add_region()).pack(side='right',padx=(3,0));row+=1
        region_frame=tk.Frame(tech,bg=CARD);region_frame.grid(row=row,column=0,columnspan=3,sticky='ew',padx=3,pady=2);row+=1
        lab(tech,'Máscara pintada aplica tratamento apenas à cobertura selecionada. Regiões de ruído podem ser excluídas.',fg=MUTED,bg='#eef5ff',wraplength=205,font=('Segoe UI',8),padx=5,pady=5).grid(row=row,column=0,columnspan=3,sticky='ew',padx=3,pady=5)
        # Fourth column: actual preview, reference note and native output routes.
        dhead=tk.Frame(draw_card,bg=CARD);dhead.grid(row=0,column=0,sticky='ew',padx=7,pady=(6,3));lab(dhead,'Preparação / Desenho avulso',font=('Segoe UI Semibold',10),fg=BLUE).pack(fill='x')
        tabbar=tk.Frame(dhead,bg=CARD);tabbar.pack(fill='x',pady=(3,0));button(tabbar,'Preparação',lambda:draw_preview(),primary=True).pack(side='left',fill='x',expand=True,padx=(0,2));button(tabbar,'Desenho avulso',lambda:open_native_drawing()).pack(side='right',fill='x',expand=True)
        preview_host=tk.Frame(draw_card,bg=CARD);preview_host.grid(row=1,column=0,sticky='nsew',padx=7,pady=(1,3));lab(preview_host,'Prévia do desenho',font=('Segoe UI Semibold',9),fg=BLUE).pack(anchor='w',pady=(0,2));drawing_cv=tk.Canvas(preview_host,bg='#edf3f9',highlightthickness=1,highlightbackground=EDGE,width=1,height=1);drawing_cv.pack(fill='both',expand=True)
        note_host=tk.Frame(draw_card,bg=CARD);note_host.grid(row=2,column=0,sticky='ew',padx=7,pady=3);lab(note_host,'Anotação de referência',font=('Segoe UI Semibold',9),fg=BLUE).pack(anchor='w');note=tk.Text(note_host,height=3,width=1,wrap='word',font=('Segoe UI',9),bg='#f7faff',fg=INK,bd=0,highlightbackground=EDGE,highlightthickness=1);note.pack(fill='x',pady=(3,1))
        outputs=tk.Frame(draw_card,bg=CARD);outputs.grid(row=3,column=0,sticky='ew',padx=7,pady=(0,6))
        def session_required():
            if view['session'] is None:raise ValueError('Importe uma imagem primeiro.')
            return view['session']
        def error(e):self.r9_error(e)
        def placeholder(cv,text):
            cv.delete('all');cv.create_text(max(10,cv.winfo_width()//2),max(12,cv.winfo_height()//2),text=text,font=('Segoe UI',9),fill=MUTED,width=max(40,cv.winfo_width()-16),justify='center')
        def paint(cv,im,zoom=1,overlay=False):
            if im is None:placeholder(cv,'Aguardando imagem');return None
            cw=max(1,cv.winfo_width());ch=max(1,cv.winfo_height());z=min(cw/im.width,ch/im.height)*zoom
            w=max(1,round(im.width*z));h=max(1,round(im.height*z))
            # Prevent display-scale allocation from becoming unbounded.
            if w*h>6_000_000:
                ratio=math.sqrt(6_000_000/(w*h));w=max(1,round(w*ratio));h=max(1,round(h*ratio))
            dst=im.resize((w,h),Image.Resampling.LANCZOS);ph=ImageTk.PhotoImage(dst);x=(cw-w)//2;y=(ch-h)//2;cv.delete('all');cv.create_image(x,y,image=ph,anchor='nw');cv._art_ref=ph;return (x,y,w,h)
        def draw_original():
            im=view['original'];s=view['session']
            if im is None or s is None:placeholder(original_cv,'Importe uma imagem ou desenho.');return
            base=im
            if show_mask.get() and view['mask'] is not None:
                m=view['mask'].resize(im.size,Image.Resampling.NEAREST).point(lambda x:round(x*.25));base=Image.composite(Image.new('RGB',im.size,'#1c75ea'),im,m)
            box=paint(original_cv,base,view['zoom']);view['viewport']=box
            if not box:return
            x,y,w,h=box
            for r in s.state['regions']:
                if not r['visible']:continue
                coords=[u for a,b in r['points'] for u in (x+a*w,y+b*h)]
                if len(coords)>=6:original_cv.create_polygon(*coords,outline=AMBER if r['kind']=='noise' else BLUE,fill='',dash=(4,3),width=2)
            sel=s.state['selection']
            if show_selection.get() and sel:
                coords=[u for a,b in sel['points'] for u in (x+a*w,y+b*h)];original_cv.create_polygon(*coords,outline=BLUE,fill='',width=2,dash=(5,3))
        def draw_preview():
            paint(treated_cv,view['treated'],view['zoom']);paint(drawing_cv,view['treated'],1)
        def refresh_regions():
            for child in region_frame.winfo_children():child.destroy()
            s=view['session']
            if s is None or not s.state['regions']:lab(region_frame,'Nenhuma região marcada',fg=MUTED,font=('Segoe UI',8)).pack(anchor='w');return
            for r in s.state['regions']:
                line=panel(region_frame,bg='#fff8e9' if r['kind']=='noise' else '#edf4ff');line.pack(fill='x',pady=1);name=r['name'][:24];lab(line,name,fg=AMBER if r['kind']=='noise' else BLUE,bg='#fff8e9' if r['kind']=='noise' else '#edf4ff',font=('Segoe UI Semibold',8)).pack(side='left',fill='x',expand=True,padx=3);button(line,'Vis.' if r['visible'] else 'Oculta',lambda k=r['id']:toggle_region(k)).pack(side='right',padx=1);button(line,'×',lambda k=r['id']:delete_region(k)).pack(side='right',padx=1)
        def refresh():
            s=view['session']
            if s is None:return
            try:
                work=s.working();work.thumbnail((1100,1100),Image.Resampling.LANCZOS);view['original']=work
                out,mask,details=s.preview(1100);view['treated']=out;view['mask']=mask
                geometry.set(f"{details['working_dimensions'][0]} × {details['working_dimensions'][1]} px");draw_original();draw_preview();refresh_regions()
                self.r21_image_art_session=s
                status.set(f"Origem preservada • máscara: {details['mask_pixels']} pixels da prévia • pauta candidata: {details['ruling_candidate_pixels']} pixels")
            except (OSError,ValueError,RuntimeError,ImportError) as e:status.set(str(e));error(e)
        def cancel_after():
            aid=view.get('after');view['after']=None
            if aid:
                try:c.after_cancel(aid)
                except tk.TclError:pass
        def flush_params():
            cancel_after()
            s=view['session']
            if s is not None:s.set_params({k:v.get() for k,v in vars.items()})
        def param_changed():
            if view['sync'] or view['closed'] or view['session'] is None:return
            cancel_after()
            def run():
                view['after']=None
                if not view['closed'] and c.winfo_exists():flush_params();refresh()
            view['after']=c.after(160,run)
        def sync_vars():
            s=view['session'];view['sync']=True
            for k,v in vars.items():v.set(s.state['params'][k] if s else DEFAULT_PARAMS[k])
            note.delete('1.0','end')
            if s:note.insert('1.0',s.state['note'])
            view['sync']=False
        def import_source():
            f=filedialog.askopenfilename(parent=self.app,title='Importar imagem ou desenho original',filetypes=[('Imagens','*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff'),('Todos','*.*')])
            if not f:return
            try:
                new=ImageArtSession(f);cancel_after();view['session']=new;view['zoom']=1.;zoom_text.set('100%');sync_vars();refresh()
            except (ValueError,OSError) as e:error(e)
        def commit_note():
            s=session_required();s.set_note(note.get('1.0','end').rstrip('\n'))
        def action(fn):
            try:flush_params();commit_note();fn(session_required());sync_vars();refresh()
            except (ValueError,OSError,RuntimeError) as e:error(e)
        def add_region():
            name=simpledialog.askstring('Região','Nome da região selecionada:',parent=self.app)
            if name:action(lambda s:s.add_region(name,{'Principal':'main','Auxiliar':'aux','Ruído (ignorar)':'noise'}[reg_type.get()]))
        def toggle_region(k):action(lambda s:s.toggle_region(k))
        def delete_region(k):action(lambda s:s.remove_region(k))
        def reset_crop():action(lambda s:s.reset_geometry())
        def zoom(delta):
            view['zoom']=max(.5,min(3.,view['zoom']*delta));zoom_text.set(f'{round(100*view["zoom"])}%');draw_original();draw_preview()
        def point(e):
            if not view['viewport']:return None
            x,y,w,h=view['viewport'];return [max(0,min(1,(e.x-x)/max(1,w))),max(0,min(1,(e.y-y)/max(1,h)))]
        def down(e):
            p=point(e)
            if p is not None and view['session']:view['gesture']=[p]
        def motion(e):
            p=point(e)
            if p is None or view['gesture'] is None:return
            points=view['gesture'];points.append(p);x,y,w,h=view['viewport'];original_cv.delete('gesture')
            if tool.get()=='rect':
                a=points[0];original_cv.create_rectangle(x+a[0]*w,y+a[1]*h,x+p[0]*w,y+p[1]*h,outline=BLUE,dash=(4,3),width=2,tags='gesture')
            else:
                coords=[v for a,b in points for v in (x+a*w,y+b*h)]
                if len(coords)>=4:original_cv.create_line(*coords,fill=AMBER if tool.get()=='erase' else BLUE,width=4 if tool.get() in ('brush','erase') else 2,tags='gesture')
        def up(e):
            p=point(e);points=view.get('gesture');view['gesture']=None;original_cv.delete('gesture')
            if p is None or points is None:return
            points.append(p)
            try:
                s=session_required();mode=tool.get()
                if mode in ('rect','lasso'):s.selection(mode,[points[0],points[-1]] if mode=='rect' else points)
                else:s.stroke(points,erase=(mode=='erase'));vars['use_mask'].set(True)
                refresh()
            except (ValueError,OSError) as ex:status.set(str(ex))
        def save_to(dest=None):
            s=session_required();flush_params();commit_note()
            if dest is None:
                dest=filedialog.asksaveasfilename(parent=self.app,title='Salvar cópia tratada (novo arquivo)',defaultextension='.png',filetypes=[('PNG','*.png')],initialfile=s.source.stem+'-tratada.png')
                if not dest:return None
            out,receipt=s.save(dest);status.set(f'Cópia + máscara + anotação salvas: {out.name}. Origem intacta.');self.r21_image_art_output=out;return out
        def save_copy():
            try:return save_to()
            except (ValueError,OSError,RuntimeError,ImportError) as e:error(e)
        def internal_copy():
            folder=self.app.lab.base.parent/'ESCRIBA_R21_IMAGE_ART'/'copies';folder.mkdir(parents=True,exist_ok=True)
            return save_to(folder/(uuid.uuid4().hex+'.png'))
        def open_native_drawing():
            if not view['session']:
                # Existing manual drawing entry supports importing separately.
                return self.standalone_drawing()
            try:
                out=internal_copy()
                if out:
                    from .desenho_avulso import preparar
                    from .desenho_simbolos import abrir
                    self.app.safe(lambda:abrir(self.app,preparar(self.app.lab.base.parent/'mesas'/'desenho_manual',out),0))
            except (ValueError,OSError,RuntimeError,ImportError) as e:error(e)
        def analyze_drawing():
            try:
                out=internal_copy()
                if out:
                    from .tela_mesa_traducao import abrir
                    folder=self.app.lab.base.parent/'mesas'/'avulsas'/uuid.uuid4().hex
                    self.app.safe(lambda:abrir(self.app,folder,out))
            except (ValueError,OSError,RuntimeError,ImportError) as e:error(e)
        def send_project():
            try:
                s=session_required();lab_native=self.app.lab;ids=list(lab_native.livros())
                if not ids:raise ValueError('Nenhum livro local disponível. O acervo pesquisado não será alterado automaticamente.')
                current=getattr(getattr(self,'proj',None),'ident',None)
                if current in ids:ident=current
                else:
                    options=[(i,lab_native.livro(i)['nome']) for i in ids]
                    dialog=tk.Toplevel(self.app);dialog.title('Escolher projeto local');dialog.transient(self.app);dialog.geometry('440x310');choice=ttk.Combobox(dialog,state='readonly',values=[n for _,n in options]);choice.pack(fill='x',padx=12,pady=12);choice.current(0);result={'id':None}
                    def accept():
                        if choice.current()>=0:result['id']=options[choice.current()][0];dialog.destroy()
                    ttk.Button(dialog,text='Selecionar projeto',command=accept).pack(pady=8);dialog.grab_set();self.app.wait_window(dialog);ident=result['id']
                    if ident is None:return
                name=lab_native.livro(ident)['nome']
                if not messagebox.askyesno('Enviar cópia derivada',f'Importar uma nova imagem candidata no livro local “{name}”? A origem e páginas existentes não serão substituídas.',parent=self.app):return
                out=internal_copy();sha=_hash(out);before=set(lab_native.paginas(ident));page=lab_native.importar(ident,out,rotacao=0)
                if page not in lab_native.paginas(ident):raise ValueError('Importação não confirmou página no catálogo.')
                # Publication receipt is separate, references the exact derived copy.
                rec={'at':_now(),'project':ident,'name':name,'page':page,'source_sha256':s.sha256,'derived_sha256':sha,'derived_path':str(out),'already_present':page in before,'scope':'referência de imagem candidata; não página física confirmada'}
                receipt=out.with_name(out.stem+'.project.json')
                with receipt.open('x',encoding='utf8') as f:json.dump(rec,f,ensure_ascii=False,indent=2)
                status.set(('Cópia já cadastrada em ' if page in before else 'Cópia enviada ao projeto ')+name+' • recibo local salvo.')
            except (ValueError,OSError,RuntimeError,ImportError,KeyError) as e:error(e)
        def back():
            if view['session']:
                try:flush_params();commit_note()
                except ValueError:return
                if view['session'].saved_state!=view['session'].state and not messagebox.askyesno('Sair da preparação','Há alterações não salvas na bancada. Voltar sem exportar?',parent=self.app):return
            if getattr(self,'proj',None):self.r21_action('01')
            else:self.r21_home() if hasattr(self,'r21_home') else self.r21_library()
        def close(e):
            if e.widget is c:view['closed']=True;cancel_after()
        c.bind('<Destroy>',close,add='+')
        tool=tk.StringVar(value='rect');zoom_text=tk.StringVar(value='100%')
        buttons=[('＋ Importar imagem',import_source,True),('Retangular',lambda:tool.set('rect'),False),('Laço',lambda:tool.set('lasso'),False),('Recortar',lambda:action(lambda s:s.crop()),False),('Girar 90°',lambda:action(lambda s:s.rotate()),False),('− Zoom',lambda:zoom(.8),False),('+ Zoom',lambda:zoom(1.25),False),('Pincel',lambda:tool.set('brush'),False),('Borracha',lambda:tool.set('erase'),False),('Desfazer',lambda:action(lambda s:s.undo()),False),('Refazer',lambda:action(lambda s:s.redo()),False)]
        tool_buttons={};toolmap={'Retangular':'rect','Laço':'lasso','Pincel':'brush','Borracha':'erase'}
        for i,(text,cmd,primary) in enumerate(buttons):
            b=button(toolbar,text,cmd,primary=primary);b.pack(side='left',fill='x',expand=True,padx=2,pady=4)
            if text in toolmap:tool_buttons[toolmap[text]]=b
        def highlight_tool(*_):
            for key,b in tool_buttons.items():b.configure(style='WPrimary.TButton' if key==tool.get() else 'WButton.TButton')
        tool.trace_add('write',highlight_tool);highlight_tool()
        lab(toolbar,var=zoom_text,fg=BLUE,font=('Segoe UI Semibold',8)).pack(side='left',padx=4)
        for title,cmd,primary in [('Importar desenho para análise',analyze_drawing,False),('Salvar cópia tratada',save_copy,True),('Abrir no editor de símbolo',open_native_drawing,False),('Enviar a projeto local',send_project,False)]:button(outputs,title,cmd,primary=primary).pack(fill='x',pady=2)
        button(bottom_actions,'Voltar ao acervo',back).pack(side='left',padx=2);button(bottom_actions,'Salvar e abrir desenho',open_native_drawing,primary=True).pack(side='left',padx=2)
        original_cv.bind('<Button-1>',down);original_cv.bind('<B1-Motion>',motion);original_cv.bind('<ButtonRelease-1>',up)
        for cv,draw in [(original_cv,draw_original),(treated_cv,draw_preview),(drawing_cv,draw_preview)]:
            cv.bind('<Configure>',lambda e,f=draw:f());cv.bind('<MouseWheel>',lambda e:zoom(1.15 if e.delta>0 else 1/1.15));cv.bind('<Button-4>',lambda e:zoom(1.15));cv.bind('<Button-5>',lambda e:zoom(1/1.15))
        self.r21_image_art_widgets={'original':original_cv,'treated':treated_cv,'drawing':drawing_cv,'technical':techcv,'toolbar':toolbar,'footer':footer}
        self.r21_image_art_refresh=refresh;self.r21_image_art_save=save_to;self.r21_image_art_set_source=lambda path:(view.update(session=ImageArtSession(path)),sync_vars(),refresh())
        draw_original();draw_preview();refresh_regions()
