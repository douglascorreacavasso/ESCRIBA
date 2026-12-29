"""R21 independent writing profiles and resumable, provenance-bound optical analysis.
This module deliberately does not infer language, HTR, physical page numbering, or translation.
"""
from __future__ import annotations
from pathlib import Path
import copy, hashlib, inspect, json, os, uuid, threading, queue, math
from datetime import datetime, timezone
import numpy as np
from PIL import Image, ImageOps, ImageTk, ImageDraw
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

PALETTE=['#1f64e7','#17a477','#9361d1','#de7c29','#0099ab','#b95b7a']
CARD='#fff';EDGE='#dbe4f1';BG='#f3f7fc';TEXT='#17233a';MUTED='#60718b';BLUE='#155ee5';GREEN='#098d68'
def _utc():return datetime.now(timezone.utc).isoformat()
def _atomic(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name('.'+path.name+'.'+uuid.uuid4().hex+'.tmp')
    with tmp.open('x',encoding='utf8') as f:json.dump(obj,f,ensure_ascii=False,allow_nan=False,indent=2);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
def _hash(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def _token(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def interval_label(ids,page_order):
    """Display indexed row positions, not claims of printed or physical page numbers."""
    wanted=set(ids);nums=sorted({i+1 for i,p in enumerate(page_order) if p in wanted});groups=[]
    for n in nums:
        if groups and n==groups[-1][-1]+1:groups[-1][-1]=n
        else:groups.append([n,n])
    return ', '.join(str(a) if a==b else f'{a}–{b}' for a,b in groups) or 'Nenhuma página'

def thumbnail_cell_size(grid_width,grid_height,columns=2,rows=3):
    """Reserve space for two single-line labels and card padding before sizing image."""
    if grid_width<=10 or grid_height<=10:return (42,42)
    cell_w=max(22,grid_width//columns-6);cell_h=max(22,grid_height//rows-4)
    h=max(20,min(83,cell_h-38));w=max(18,min(78,cell_w-12,round(h*.88)))
    return w,h

class ProfilePlan:
    def __init__(self,store,rows):
        self.store=store;self.rows=list(rows);self.ids=[r['id'] for r in rows]
        if len(self.ids)!=len(set(self.ids)):raise ValueError('Índice contém IDs de página duplicados.')
        raw=store.profiles();self.profiles=copy.deepcopy(raw.get('profiles',[]));self.cross=bool(raw.get('cross_profiles',False))
    def get(self,pid):
        p=next((p for p in self.profiles if p['id']==pid),None)
        if p is None:raise ValueError('Perfil inexistente.')
        return p
    def _ordered(self,pages):
        pages=list(pages);s=set(pages)
        if not s or len(s)!=len(pages) or not s<=set(self.ids):raise ValueError('Selecione páginas válidas, sem duplicatas.')
        return [i for i in self.ids if i in s]
    def _validate(self,profiles):
        seen=set();names=set();pids=set()
        for p in profiles:
            name=p['name'].strip()
            if not name or name.casefold() in names or p['id'] in pids:raise ValueError('Cada perfil precisa de nome e identificador únicos.')
            names.add(name.casefold());pids.add(p['id']);p['name']=name;p['pages']=self._ordered(p['pages'])
            if seen&set(p['pages']):raise ValueError('Páginas já atribuídas a outro perfil; retire-as antes ou combine perfis explicitamente.')
            seen.update(p['pages'])
        return profiles
    def _commit(self,candidate,cross=None,action='edit'):
        old=copy.deepcopy(self.profiles);candidate=self._validate(copy.deepcopy(candidate));cross=self.cross if cross is None else bool(cross)
        rec=self.store.set_profiles(candidate,self.ids,cross)
        receipt={'schema':1,'id':uuid.uuid4().hex,'at':_utc(),'action':action,'before':old,'after':candidate,'cross_before':self.cross,'cross_after':cross,'profiles_sha256':_token(candidate)}
        _atomic(self.store.root/'profiles_history'/(receipt['id']+'.json'),receipt)
        self.profiles=copy.deepcopy(candidate);self.cross=cross;return rec
    def create(self,name,pages,note=''):
        p={'id':uuid.uuid4().hex,'name':name,'pages':list(pages),'note':note};self._commit(self.profiles+[p],action='create');return p['id']
    def edit(self,pid,name,note,pages=None):
        p=self.get(pid);c=[dict(x,name=name,note=note,pages=list(pages) if pages is not None else p['pages']) if x['id']==pid else x for x in self.profiles];self._commit(c,action='edit')
    def assign(self,pid,pages,move=False):
        self.get(pid);pages=self._ordered(pages);chosen=set(pages);out=[]
        for p in self.profiles:
            if p['id']==pid:out.append(dict(p,pages=[i for i in self.ids if i in set(p['pages'])|chosen]))
            elif chosen&set(p['pages']):
                if not move:raise ValueError('A seleção pertence a outro perfil. Confirme a transferência.')
                remaining=[i for i in p['pages'] if i not in chosen]
                if not remaining:raise ValueError('Transferência esvaziaria outro perfil; use combinar perfis.')
                out.append(dict(p,pages=remaining))
            else:out.append(p)
        self._commit(out,action='assign')
    def combine(self,pids,name,note=''):
        pids=set(pids)
        if len(pids)<2:raise ValueError('Selecione dois ou mais perfis.')
        chosen=[self.get(i) for i in pids];pages=[i for i in self.ids if any(i in p['pages'] for p in chosen)];new={'id':uuid.uuid4().hex,'name':name,'note':note,'pages':pages}
        out=[p for p in self.profiles if p['id'] not in pids]+[new];self._commit(out,action='combine');return new['id']
    def split(self,pid,pages,name,note=''):
        p=self.get(pid);pages=self._ordered(pages);a=set(pages)
        if not a<set(p['pages']):raise ValueError('Para dividir, selecione parte (não todas) das páginas do perfil.')
        new={'id':uuid.uuid4().hex,'name':name,'note':note,'pages':pages};out=[dict(x,pages=[i for i in x['pages'] if i not in a]) if x['id']==pid else x for x in self.profiles]+[new];self._commit(out,action='split');return new['id']
    def remove(self,pid):
        self.get(pid);self._commit([p for p in self.profiles if p['id']!=pid],action='remove_group_only')
    def set_cross(self,enabled):
        self._commit(self.profiles,cross=enabled,action='scope')
    def snapshot(self,pids=None):
        chosen=[p for p in self.profiles if pids is None or p['id'] in set(pids)]
        chosen=copy.deepcopy(chosen)
        if not chosen:raise ValueError('Crie ou selecione ao menos um perfil.')
        self._validate(chosen);return chosen

def _load_page(project,row):
    """Read original through native project source mapping, compare hash, never replace it."""
    source=project.page(row)
    if row.get('sha') and row['sha']!=source['sha']:raise ValueError('Hash do índice não corresponde à fonte.')
    p=Path(source['path'])
    if _hash(p)!=source['sha']:raise ValueError('Fonte alterada; revise o índice.')
    with Image.open(p) as f:
        if f.width*f.height>25_000_000:raise ValueError('Fonte acima de 25 MP.')
        im=ImageOps.exif_transpose(f).convert('RGB')
    return source,im

def _fallback_ink(im):
    """Simple local optical test adapter used if OpenCV unavailable; no fake native results."""
    gray=np.asarray(ImageOps.grayscale(im),dtype=np.float32);bg=np.percentile(gray,80)
    return Image.fromarray(((bg-gray)>=max(22,bg*.12)).astype(np.uint8)*255),Image.new('L',im.size)
def optical_features(image,mask_provider=None,max_size=700):
    im=image.convert('RGB').copy();im.thumbnail((max_size,max_size),Image.Resampling.LANCZOS)
    if mask_provider is None:
        try:
            from .r21_paper import ink_and_ruling
            mask_provider=ink_and_ruling;engine='r21_paper.ink_and_ruling'
        except ImportError:mask_provider=_fallback_ink;engine='PIL/NumPy fallback'
    else:engine=getattr(mask_provider,'__name__','adaptador óptico')
    mask,ruling=mask_provider(im);a=np.asarray(mask)>0;line=np.asarray(ruling)>0
    ink=a&~line
    occupied=np.flatnonzero(ink.mean(axis=1)>.04);bands=[]
    for y in occupied:
        if bands and y==bands[-1][1]+1:bands[-1][1]=int(y)
        else:bands.append([int(y),int(y)])
    h,w=ink.shape;row=ink.mean(axis=1);col=ink.mean(axis=0)
    # Descriptors deliberately only optical/layout features, not identity of writing.
    grad_h=float(np.abs(np.diff(ink.astype(np.int8),axis=1)).mean()) if w>1 else 0.
    grad_v=float(np.abs(np.diff(ink.astype(np.int8),axis=0)).mean()) if h>1 else 0.
    heights=[(b-a+1)/max(1,h) for a,b in bands]
    features=[float(ink.mean()),float(row.std()),float(col.std()),grad_h,grad_v,len(bands)/max(1,h),float(np.median(heights)) if heights else 0.]
    return {'engine':engine,'ink_fraction':float(ink.mean()),'ruling_fraction':float(line.mean()),'line_candidates':bands,'dimensions':[w,h],'features':features}
def transition_suggestions(pages,minimum=4):
    """Flag large neighbor descriptor changes as optical hypotheses. No assignments changed."""
    if len(pages)<minimum:return []
    z=np.array([p['features'] for p in pages],dtype=float)
    if z.ndim!=2 or not np.isfinite(z).all():raise ValueError('Descritores ópticos inválidos.')
    med=np.median(z,axis=0);scale=np.maximum(np.median(np.abs(z-med),axis=0)*1.4826,.008)
    d=np.clip(np.abs(np.diff(z,axis=0))/scale,0,12).mean(axis=1)
    middle=float(np.median(d));mad=float(np.median(np.abs(d-middle)));threshold=max(.45,middle+2.5*max(mad,.07))
    return [{'between':[pages[i]['page'],pages[i+1]['page']],'distance_optical':round(float(x),5),'threshold':round(threshold,5),'state':'transição candidata; revisão humana'} for i,x in enumerate(d) if x>threshold]

def native_page_runs(project,profile,expected_sources):
    """Call native runs scoped by page_ids (or original range fallback), then verify every result."""
    from . import r11_linguistics as engine
    allowed=set(profile['pages']);book=getattr(project,'book',None)
    if not allowed:return [],'Nenhuma fonte óptica verificada neste perfil'
    if not book:return [],'Índice gráfico de sequências não disponível'
    sig=inspect.signature(engine.runs)
    if 'page_ids' in sig.parameters:r=engine.runs(project,page_ids=allowed)
    else:
        r=[]
        for i,f in enumerate(book.faces):
            if f['id'] in allowed:r.extend(engine.runs(project,first=i,last=i+1))
    for item in r:
        p=item['page_id']
        if p not in allowed:raise ValueError('Motor nativo retornou página fora do perfil.')
        if item.get('source_sha256')!=expected_sources.get(p):raise ValueError('Sequência não corresponde à fonte óptica verificada.')
    return r,'r11_linguistics.runs; escopo por IDs'
def native_sequence_summary(runs):
    from .r11_linguistics import sequence_summary
    return sequence_summary(runs,n=None) if runs else {'units':0,'groups':0,'pairs':0,'scope':'sem sequências candidatas disponíveis; sem inferência'}

class ProfileProcessor:
    """Immutable profile membership snapshot; per-page receipts and separately scoped summaries."""
    def __init__(self,store,project,rows,profiles,cross=False,progress=None,load_page=_load_page,optical=optical_features,get_runs=native_page_runs,summarize=native_sequence_summary):
        self.store=store;self.project=project;self.rows={r['id']:r for r in rows};self.profiles=copy.deepcopy(profiles);self.cross=bool(cross);self.progress=progress or (lambda _:None)
        self.load_page=load_page;self.optical=optical;self.get_runs=get_runs;self.summarize=summarize;self.pause_event=threading.Event();self.stop_event=threading.Event()
        self.tasks=[];seen=set()
        for p in self.profiles:
            for ident in p['pages']:
                if ident not in self.rows or ident in seen:raise ValueError('Páginas ausentes ou sobrepostas; escopo inválido.')
                self.tasks.append((p['id'],ident));seen.add(ident)
        if not self.tasks:raise ValueError('Não há páginas atribuídas.')
        self.scope={'namespace':getattr(project,'namespace',store.namespace),'profiles':self.profiles,'sources':{i:self.rows[i].get('sha') for _,i in self.tasks},'cross_profiles_requested':self.cross}
        self.fingerprint=_token(self.scope);self.folder=store.root/'analysis_jobs'/self.fingerprint
        self.state_path=self.folder/'state.json';self.state=None
    def _save(self):
        self.state['updated']=_utc();_atomic(self.state_path,self.state)
    def _event(self,status,profile=None,stage=None):
        state=self.state;self.progress({'status':status,'profile_id':profile,'stage':stage,'done':len(state['results'])+len(state['profile_summaries']),'total':len(self.tasks)+len(self.profiles),'failed':sum(r['state']=='falha' for r in state['results'])+sum(r['state']=='falha' for r in state['profile_summaries']),'job_id':state['id']})
    def run(self,restart=False):
        if self.state_path.exists() and not restart:
            self.state=json.loads(self.state_path.read_text(encoding='utf8'))
            if self.state.get('fingerprint')!=self.fingerprint:raise ValueError('Escopo de retomada incompatível.')
            for receipt in self.state.get('results',[]):
                if receipt['state']!='a_revisar':continue
                source=self.project.page(self.rows[receipt['page']])
                if source['sha']!=receipt['source_sha256'] or _hash(source['path'])!=receipt['source_sha256']:raise ValueError('Fonte de rodada anterior mudou. Inicie nova rodada após conferir o índice.')
            if self.state.get('status')=='complete':self._event('complete');return self.state
        else:
            if restart and self.state_path.exists():
                previous=json.loads(self.state_path.read_text(encoding='utf8'));_atomic(self.folder/'history'/(previous['id']+'.json'),previous)
            self.state={'schema':1,'id':uuid.uuid4().hex,'created':_utc(),'fingerprint':self.fingerprint,**self.scope,'status':'running','results':[],'profile_summaries':[],'comparisons':[],'scope':'análise óptica e estatística de sequências candidatas; não tradução, HTR ou identificação física'}
        self.state['status']='running';self._save();self._event('running')
        def gate():
            if self.stop_event.is_set():return False
            if self.pause_event.is_set():
                self.state['status']='paused';self._save();self._event('paused')
                while self.pause_event.is_set() and not self.stop_event.wait(.12):pass
                if self.stop_event.is_set():return False
                self.state['status']='running';self._save();self._event('running')
            return not self.stop_event.is_set()
        done={(r['profile_id'],r['page']) for r in self.state['results']}
        for pid,ident in self.tasks:
            if not gate():break
            if (pid,ident) in done:continue
            row=self.rows[ident]
            try:
                source,im=self.load_page(self.project,row);features=self.optical(im)
                receipt={'profile_id':pid,'page':ident,'source_sha256':source['sha'],**features,'state':'a_revisar','at':_utc()}
            except Exception as e:receipt={'profile_id':pid,'page':ident,'error':str(e),'state':'falha','at':_utc()}
            self.state['results'].append(receipt);_atomic(self.folder/'pages'/self.state['id']/( _token([pid,ident])+'.json'),receipt);self._save();self._event('running',pid,'Extração óptica / grupos e linhas')
        if self.stop_event.is_set():self.state['status']='stopped';self._save();self._event('stopped');return self.state
        done_profiles={r['profile_id'] for r in self.state['profile_summaries']}
        for p in self.profiles:
            if not gate():break
            pid=p['id']
            if pid in done_profiles:continue
            scope=[r for r in self.state['results'] if r['profile_id']==pid and r['state']=='a_revisar'];expected={r['page']:r['source_sha256'] for r in scope}
            try:
                # Failed pages are excluded, not silently reused in sequence statistics.
                scoped=dict(p,pages=[i for i in p['pages'] if i in expected]);r,engine=self.get_runs(self.project,scoped,expected)
                if any(x['page_id'] not in expected or x.get('source_sha256')!=expected[x['page_id']] for x in r):raise ValueError('Sequência fora do escopo ou fonte divergente.')
                summary=self.summarize(r);receipt={'profile_id':pid,'name':p['name'],'pages':list(expected),'expected_page_count':len(p['pages']),'excluded_pages':[i for i in p['pages'] if i not in expected],'source_sha256':expected,'sequence_engine':engine,'run_count':len(r),'summary':summary,'state':'a_revisar','at':_utc()}
            except Exception as e:receipt={'profile_id':pid,'name':p['name'],'pages':list(expected),'error':str(e),'state':'falha','at':_utc()}
            self.state['profile_summaries'].append(receipt);_atomic(self.folder/'profiles'/self.state['id']/( _token(pid)+'.json'),receipt);self._save();self._event('running',pid,'Sequências / hipóteses estatísticas')
        if self.stop_event.is_set():self.state['status']='stopped';self._save();self._event('stopped');return self.state
        if self.cross:
            summaries=[x for x in self.state['profile_summaries'] if x['state']=='a_revisar']
            comparisons=[]
            for a,b in [(x,y) for i,x in enumerate(summaries) for y in summaries[i+1:]]:
                ka={x[0] for x in a['summary'].get('zipf',[])};kb={x[0] for x in b['summary'].get('zipf',[])}
                comparisons.append({'profile_a':a['profile_id'],'profile_b':b['profile_id'],'shared_candidate_labels':len(ka&kb),'union_candidate_labels':len(ka|kb),'scope':'comparação descritiva autorizada; sem fundir sequências, rótulos ou aprendizado'})
            self.state['comparisons']=comparisons
        self.state['status']='complete';self._save();_atomic(self.store.root/'analysis'/(self.state['id']+'.json'),self.state);self._event('complete');return self.state

class R21Profiles:
    """Independent UI mixin, mounted before R21Design; no changes to root classes."""
    def r21_profiles(self):
        if not self.proj or not self.safe_leave():return
        self.r21_next_code='profiles';c=self.shell('Perfis de escrita e processamento','01');self.current_view='profiles'
        store=self.r21_store();plan=ProfilePlan(store,self.rows);project=self.proj;rows=list(self.rows);row_by={r['id']:r for r in rows}
        initial_scope=getattr(self,'r21_scope_id','*');valid_ids={p['id'] for p in plan.profiles};active={'id':initial_scope if initial_scope in valid_ids else None};selected=set(plan.get(active['id'])['pages']) if active['id'] else set();combined=set();thumbs={};thumb_refs=[];profile_refs=[];thumb_widgets={};thumb_label_widgets={};self.r21_scope_id=initial_scope if initial_scope in valid_ids else '*'
        worker={'thread':None,'proc':None,'kind':None,'stop':None,'pause':None,'closing':False,'poll_id':None}
        messages=queue.Queue();self.r21_profile_plan=plan
        def panel(parent,bg=CARD):return tk.Frame(parent,bg=bg,bd=0,highlightthickness=1,highlightbackground=EDGE)
        def lab(parent,text='',var=None,fg=TEXT,bg=CARD,font=('Segoe UI',9),**kw):
            args=dict(text=text,bg=bg,fg=fg,font=font,anchor='w',justify='left');args.update(kw)
            if var is not None:args['textvariable']=var
            return tk.Label(parent,**args)
        def btn(parent,text,cmd,primary=False,**kw):
            return ttk.Button(parent,text=text,command=cmd,style='WPrimary.TButton' if primary else 'WButton.TButton',**kw)
        def busy():return bool(worker['thread'] and worker['thread'].is_alive())
        def editable():
            if busy():messagebox.showinfo('Perfis','Pause ou encerre a rodada antes de mudar o escopo.',parent=self.app);return False
            return True
        def error(e):self.r9_error(e)
        def thumbnail(ident,size=(76,91)):
            # Only six page thumbnails + visible profile cards. Never alter source.
            cache_key=(ident,size)
            if cache_key in thumbs:return thumbs[cache_key]
            try:
                source,im=_load_page(project,row_by[ident]);im.thumbnail(size,Image.Resampling.LANCZOS)
                bg=Image.new('RGB',size,'#edf1f7');bg.paste(im,((size[0]-im.width)//2,(size[1]-im.height)//2))
            except (ValueError,OSError,KeyError):bg=Image.new('RGB',size,'#edf1f7');ImageDraw.Draw(bg).text((5,5),'Sem imagem',fill='#64748b')
            pic=ImageTk.PhotoImage(bg);thumbs[cache_key]=pic
            while len(thumbs)>24:thumbs.pop(next(iter(thumbs)))
            return pic
        # Contextual toolbar below global module navigation.
        toolbar=panel(c);toolbar.pack(fill='x',pady=(0,5));toolbar.columnconfigure(6,weight=1)
        toolbar_actions=[]
        # Fixed footer gives status and review action visibility at reduced resolution.
        footer=panel(c);footer.pack(side='bottom',fill='x',pady=(5,0));status=tk.StringVar(value='Atribua páginas a perfis independentes.');lab(footer,var=status,fg=MUTED,wraplength=680,font=('Segoe UI',9)).pack(side='left',fill='x',expand=True,padx=9,pady=6)
        footer_buttons=tk.Frame(footer,bg=CARD);footer_buttons.pack(side='right',padx=7,pady=4)
        body=tk.Frame(c,bg=BG);body.pack(fill='both',expand=True)
        body.columnconfigure(0,weight=3,uniform='profilescols');body.columnconfigure(1,weight=5,uniform='profilescols');body.columnconfigure(2,weight=4,uniform='profilescols');body.rowconfigure(0,weight=1)
        left=panel(body);mid=panel(body);right=panel(body);left.grid(row=0,column=0,sticky='nsew',padx=(0,4));mid.grid(row=0,column=1,sticky='nsew',padx=4);right.grid(row=0,column=2,sticky='nsew',padx=(4,0))
        left.columnconfigure(0,weight=1);left.rowconfigure(2,weight=1)
        mid.columnconfigure(0,weight=1);mid.rowconfigure(1,weight=1)
        right.columnconfigure(0,weight=1);right.rowconfigure(2,weight=1)
        # LEFT: thumbnail-based selection, search + paging. Selection persists across pages.
        lhead=tk.Frame(left,bg=CARD);lhead.grid(row=0,column=0,sticky='ew',padx=9,pady=(8,4));lab(lhead,'PÁGINAS DO PROJETO',font=('Segoe UI Semibold',10)).pack(fill='x');lab(lhead,'Seleção múltipla • ordem do índice',fg=MUTED,font=('Segoe UI',8)).pack(fill='x')
        search=tk.StringVar();searchrow=tk.Frame(left,bg=CARD);searchrow.grid(row=1,column=0,sticky='ew',padx=9,pady=(0,4));entry=ttk.Entry(searchrow,textvariable=search,width=8);entry.pack(fill='x',expand=True);selection_text=tk.StringVar(value='0 selecionadas');lab(searchrow,var=selection_text,fg=BLUE,font=('Segoe UI Semibold',8)).pack(anchor='w',pady=(2,0))
        gridframe=tk.Frame(left,bg=CARD,height=1,width=1);gridframe.grid(row=2,column=0,sticky='nsew',padx=7,pady=2);gridframe.grid_propagate(False);gridframe.columnconfigure(0,weight=1,uniform='thumb');gridframe.columnconfigure(1,weight=1,uniform='thumb')
        for r in range(3):gridframe.rowconfigure(r,weight=1,uniform='thumbrow')
        thumb_layout={'size':None,'pending':None}
        leftfoot=tk.Frame(left,bg=CARD);leftfoot.grid(row=3,column=0,sticky='ew',padx=8,pady=(3,7));pagination=tk.Frame(leftfoot,bg=CARD);pagination.pack(fill='x');page_text=tk.StringVar(value='0 páginas');page_state={'offset':0,'visible':[]}
        # CENTER: card list, not Listbox; scrollbar only for overflow.
        chead=tk.Frame(mid,bg=CARD);chead.grid(row=0,column=0,sticky='ew',padx=9,pady=(8,5));profile_count=tk.StringVar();lab(chead,var=profile_count,font=('Segoe UI Semibold',11)).pack(side='left');lab(chead,'Análise por perfil, sem misturar dados.',fg=MUTED,font=('Segoe UI',8)).pack(side='right')
        scrollhost=tk.Frame(mid,bg=CARD);scrollhost.grid(row=1,column=0,sticky='nsew',padx=8)
        cardcanvas=tk.Canvas(scrollhost,bg=CARD,highlightthickness=0,width=1,height=1);cardcanvas.pack(side='left',fill='both',expand=True);ys=ttk.Scrollbar(scrollhost,orient='vertical',command=cardcanvas.yview);ys.pack(side='right',fill='y');cardcanvas.configure(yscrollcommand=ys.set)
        cards=tk.Frame(cardcanvas,bg=CARD);win=cardcanvas.create_window(0,0,anchor='nw',window=cards);cards.columnconfigure(0,weight=1)
        cards.bind('<Configure>',lambda e:cardcanvas.configure(scrollregion=cardcanvas.bbox('all')));cardcanvas.bind('<Configure>',lambda e:cardcanvas.itemconfigure(win,width=max(1,e.width)))
        transition_card=panel(mid,bg='#f0f6ff');transition_card.grid(row=2,column=0,sticky='ew',padx=9,pady=(4,7));lab(transition_card,'DETECTAR MUDANÇA DE PADRÃO',fg=BLUE,bg='#f0f6ff',font=('Segoe UI Semibold',9)).pack(anchor='w',padx=8,pady=(5,0));transition_text=tk.StringVar(value='Compare descritores ópticos consecutivos. Sugestões exigem revisão.');lab(transition_card,var=transition_text,bg='#f0f6ff',fg=MUTED,wraplength=400,font=('Segoe UI',8)).pack(fill='x',padx=8,pady=(1,4))
        # RIGHT: scope, independent processing and measured progress.
        phead=tk.Frame(right,bg=CARD);phead.grid(row=0,column=0,sticky='ew',padx=9,pady=(5,2));lab(phead,'PROCESSAMENTO AUTOMÁTICO',font=('Segoe UI Semibold',10)).pack(fill='x');lab(phead,'Estatística e óptica, sem traduzir o manuscrito.',font=('Segoe UI',8),fg=MUTED).pack(fill='x')
        scope_box=panel(right,bg='#f7f9fc');scope_box.grid(row=1,column=0,sticky='ew',padx=8,pady=(1,3));scope_head=tk.Frame(scope_box,bg='#f7f9fc');scope_head.pack(fill='x',padx=5,pady=(3,1));lab(scope_head,'Escopo',font=('Segoe UI Semibold',9),bg='#f7f9fc').pack(side='left',padx=(0,4));scope_var=tk.StringVar(value='Todos os perfis');scope=ttk.Combobox(scope_head,state='readonly',textvariable=scope_var,width=9);scope.pack(side='left',fill='x',expand=True)
        lab(scope_box,'✓ Análise separada por perfil',bg='#f7f9fc',fg=GREEN,font=('Segoe UI Semibold',8)).pack(anchor='w',padx=6,pady=0)
        cross=tk.BooleanVar(value=plan.cross)
        stagecard=panel(right);stagecard.grid(row=2,column=0,sticky='nsew',padx=8,pady=2);lab(stagecard,'ETAPAS DO PROCESSAMENTO',font=('Segoe UI Semibold',9)).pack(anchor='w',padx=7,pady=(3,1))
        stage_area=tk.Frame(stagecard,bg=CARD);stage_area.pack(fill='both',expand=True,padx=4,pady=(0,2))
        stage_canvas=tk.Canvas(stage_area,bg=CARD,highlightthickness=0,height=1,width=1);stage_canvas.pack(side='left',fill='both',expand=True)
        stage_scroll=ttk.Scrollbar(stage_area,orient='vertical',command=stage_canvas.yview);stage_scroll.pack(side='right',fill='y');stage_canvas.configure(yscrollcommand=stage_scroll.set)
        stage_list=tk.Frame(stage_canvas,bg=CARD);stage_win=stage_canvas.create_window(0,0,window=stage_list,anchor='nw');stage_list.columnconfigure(0,weight=1)
        stage_list.bind('<Configure>',lambda e:stage_canvas.configure(scrollregion=stage_canvas.bbox('all')));stage_canvas.bind('<Configure>',lambda e:stage_canvas.itemconfigure(stage_win,width=max(1,e.width)))
        stage_canvas.bind('<MouseWheel>',lambda e:stage_canvas.yview_scroll(-1 if e.delta>0 else 1,'units'));stage_canvas.bind('<Button-4>',lambda e:stage_canvas.yview_scroll(-1,'units'));stage_canvas.bind('<Button-5>',lambda e:stage_canvas.yview_scroll(1,'units'))
        stage_rows=[]
        stages=[('Fonte e extração óptica','source'),('Grupos e linhas candidatas','lines'),('Sequências e símbolos do índice','runs'),('Estatística por perfil','summary'),('Fila de revisão humana','review')]
        stage_vars={}
        for title,key in stages:
            row=tk.Frame(stage_list,bg=CARD);row.grid(row=len(stage_rows),column=0,sticky='ew',padx=1,pady=0);stage_rows.append(row);lab(row,title,font=('Segoe UI',8)).pack(side='left');var=tk.StringVar(value='Aguardando');stage_vars[key]=var;lab(row,var=var,font=('Segoe UI Semibold',8),fg=BLUE,bg='#e9f1ff',padx=3,pady=0).pack(side='right')
        progress_card=panel(right,bg='#f7f9fc');progress_card.grid(row=3,column=0,sticky='ew',padx=8,pady=(4,3));progress_head=tk.Frame(progress_card,bg='#f7f9fc');progress_head.pack(fill='x',padx=6,pady=(5,1));lab(progress_head,'Progresso real da análise',font=('Segoe UI Semibold',9),bg='#f7f9fc').pack(side='left');progress_text=tk.StringVar(value='0 / 0');lab(progress_head,var=progress_text,font=('Segoe UI Semibold',9),fg=BLUE,bg='#f7f9fc').pack(side='right')
        progress=ttk.Progressbar(progress_card,mode='determinate',maximum=1);progress.pack(fill='x',padx=6,pady=4);queue_text=tk.StringVar(value='Fila: 0 resultados a revisar');lab(progress_card,var=queue_text,fg=MUTED,bg='#f7f9fc',font=('Segoe UI',8),wraplength=280).pack(anchor='w',padx=6,pady=(0,4))
        pcontrols=tk.Frame(right,bg=CARD);pcontrols.grid(row=4,column=0,sticky='ew',padx=8,pady=(1,5));
        for j in range(4):pcontrols.columnconfigure(j,weight=1)
        def refresh_scope():
            scope.configure(values=['Todos os perfis']+[p['name'] for p in plan.profiles]);ids=[p['id'] for p in plan.profiles];chosen=getattr(self,'r21_scope_id','*');scope.current(1+ids.index(chosen) if chosen in ids else 0)
        def update_selection():
            selection_text.set(f'{len(selected)} páginas selecionadas')
            for ident,(card,var) in thumb_widgets.items():
                checked=ident in selected;var.set(checked);card.configure(highlightbackground=BLUE if checked else EDGE,highlightthickness=2 if checked else 1)
        def filtered():
            q=search.get().strip().casefold()
            return [r['id'] for r in rows if not q or q in str(r.get('name','')).casefold() or q in r['id'].casefold()]
        def toggle(ident):
            if ident in selected:selected.remove(ident)
            else:selected.add(ident)
            update_selection()
        def render_thumbs():
            for child in gridframe.winfo_children():child.destroy()
            thumb_widgets.clear();thumb_label_widgets.clear();thumb_refs.clear();all_ids=filtered();limit=6;size=len(all_ids);offset=page_state['offset'];offset=min(max(0,offset),(max(0,size-1)//limit)*limit);page_state['offset']=offset
            visible=all_ids[offset:offset+limit];page_state['visible']=visible;thumb_size=thumbnail_cell_size(gridframe.winfo_width(),gridframe.winfo_height());thumb_layout['size']=thumb_size;compact=thumb_size[1]<65
            membership={i:(j,p['name']) for j,p in enumerate(plan.profiles) for i in p['pages']}
            for i,ident in enumerate(visible):
                card=panel(gridframe,bg=CARD);card.grid(row=i//2,column=i%2,sticky='nsew',padx=2,pady=2);card.columnconfigure(0,weight=1);card.rowconfigure(0,weight=1)
                var=tk.BooleanVar(value=ident in selected);thumb_widgets[ident]=(card,var)
                image=thumbnail(ident,thumb_size);thumb_refs.append(image)
                image_w=tk.Label(card,image=image,bg=CARD,cursor='hand2');image_w.grid(row=0,column=0,sticky='n',pady=(1,0));image_w.bind('<Button-1>',lambda e,k=ident:toggle(k))
                page_name=str(row_by[ident].get('name',ident));cap=13 if compact else 19;page_name=page_name[:cap-1]+'…' if len(page_name)>cap else page_name;page_label=tk.Label(card,text=page_name,bg=CARD,fg=TEXT,font=('Segoe UI Semibold',8),width=cap,anchor='center',pady=0);page_label.grid(row=1,column=0,sticky='ew');page_label.bind('<Button-1>',lambda e,k=ident:toggle(k))
                member=membership.get(ident);chip=lab(card,(member[1][:12] if compact else member[1][:16]) if member else 'Sem perfil',fg=PALETTE[member[0]%len(PALETTE)] if member else MUTED,font=('Segoe UI',8),anchor='center',pady=0);chip.grid(row=2,column=0,sticky='ew',padx=2);thumb_label_widgets[ident]=(page_label,chip);chip.bind('<Button-1>',lambda e,k=ident:toggle(k))
                cb=ttk.Checkbutton(card,variable=var,command=lambda k=ident:toggle(k));cb.place(x=2,y=2)
            page_text.set(f'{offset+1 if size else 0}–{min(offset+limit,size)} de {size}');update_selection()
        def cancel_thumb_resize(e=None):
            if e is not None and e.widget is not gridframe:return
            pending=thumb_layout.get('pending');thumb_layout['pending']=None
            if pending is not None:
                try:gridframe.after_cancel(pending)
                except tk.TclError:pass
        def thumb_resize(e=None):
            if worker.get('closing'):return
            new=thumbnail_cell_size(gridframe.winfo_width(),gridframe.winfo_height());old=thumb_layout.get('size')
            if old is not None and max(abs(new[i]-old[i]) for i in range(2))<5:return
            if thumb_layout['pending'] is not None:
                try:gridframe.after_cancel(thumb_layout['pending'])
                except tk.TclError:pass
            def refresh_after_resize():
                thumb_layout['pending']=None
                if not worker.get('closing') and gridframe.winfo_exists():render_thumbs()
            thumb_layout['pending']=gridframe.after(70,refresh_after_resize)
        gridframe.bind('<Configure>',thumb_resize);gridframe.bind('<Destroy>',cancel_thumb_resize,add='+')
        def select_card(pid):
            active['id']=pid;self.r21_scope_id=pid;self.r21_active_profile_id=pid;self.r21_selected_profile_id=pid
            selected.clear();selected.update(plan.get(pid)['pages']);render_thumbs();render_cards()
        def toggle_combine(pid,var):
            if var.get():combined.add(pid)
            else:combined.discard(pid)
        def render_cards():
            for child in cards.winfo_children():child.destroy()
            profile_refs.clear()
            profile_count.set(f'Perfis de escrita ({len(plan.profiles)})');refresh_scope()
            if not plan.profiles:
                empty=panel(cards,bg='#f7faff');empty.grid(row=0,column=0,sticky='ew',pady=6);lab(empty,'Nenhum perfil cadastrado',font=('Segoe UI Semibold',12),fg=TEXT,bg='#f7faff').pack(anchor='w',padx=12,pady=(12,3));lab(empty,'Selecione as páginas à esquerda e crie um perfil com nome e observações. Nenhuma análise será combinada automaticamente.',fg=MUTED,bg='#f7faff',wraplength=330).pack(fill='x',padx=12,pady=(0,10));return
            for i,p in enumerate(plan.profiles):
                color=PALETTE[i%len(PALETTE)];card=panel(cards);card.configure(highlightbackground=BLUE if active['id']==p['id'] else EDGE,highlightthickness=2 if active['id']==p['id'] else 1);card.grid(row=i,column=0,sticky='ew',pady=3,padx=2);card.columnconfigure(1,weight=1)
                head=tk.Frame(card,bg=CARD);head.grid(row=0,column=0,columnspan=2,sticky='ew',padx=7,pady=(5,3));tick=tk.BooleanVar(value=p['id'] in combined);ttk.Checkbutton(head,variable=tick,command=lambda k=p['id'],v=tick:toggle_combine(k,v)).pack(side='left')
                name=lab(head,p['name'],font=('Segoe UI Semibold',10),fg=color,cursor='hand2');name.pack(side='left',fill='x',expand=True);name.bind('<Button-1>',lambda e,k=p['id']:select_card(k));btn(head,'Selecionar',lambda k=p['id']:select_card(k)).pack(side='right')
                representative=thumbnail(p['pages'][0],(70,72)) if p['pages'] and p['pages'][0] in row_by else None
                if representative:profile_refs.append(representative);image=tk.Label(card,image=representative,bg=CARD,cursor='hand2');image.grid(row=1,column=0,rowspan=2,sticky='nw',padx=(8,5),pady=(0,6));image.bind('<Button-1>',lambda e,k=p['id']:select_card(k))
                interval=interval_label(p['pages'],plan.ids)
                lab(card,f'{len(p["pages"])} pág. • índice {interval}',font=('Segoe UI Semibold',8),fg=TEXT,wraplength=365).grid(row=1,column=1,sticky='ew',padx=(0,7),pady=(1,2))
                note=p.get('note','').strip() or 'Sem observações';lab(card,note[:220],font=('Segoe UI',8),fg=MUTED,wraplength=365).grid(row=2,column=1,sticky='nsew',padx=(0,7),pady=(0,5))
                tk.Frame(card,bg=color,height=3).grid(row=3,column=0,columnspan=2,sticky='ew')
        def ask_profile(title,old=None):
            name=simpledialog.askstring(title,'Nome do perfil:',initialvalue=old['name'] if old else '',parent=self.app)
            if not name:return None
            note=simpledialog.askstring(title,'Observações sobre a escrita:',initialvalue=old.get('note','') if old else '',parent=self.app)
            if note is None:return None
            return name,note
        def sync(status_text,pid=None):
            if pid:active['id']=pid;self.r21_scope_id=pid;self.r21_active_profile_id=pid;self.r21_selected_profile_id=pid
            valid={p['id'] for p in plan.profiles};combined.intersection_update(valid)
            if active['id'] not in valid:active['id']=None;self.r21_scope_id='*';self.r21_active_profile_id=None;self.r21_selected_profile_id=None
            render_thumbs();render_cards();status.set(status_text)
        def new_profile():
            if not editable():return
            if not selected:return messagebox.showinfo('Perfil','Selecione páginas nas miniaturas.',parent=self.app)
            got=ask_profile('Novo perfil')
            if got:
                try:pid=plan.create(got[0],[i for i in plan.ids if i in selected],got[1]);sync('Perfil criado com escopo independente.',pid)
                except ValueError as e:error(e)
        def edit_profile():
            if not editable():return
            try:old=plan.get(active['id'])
            except ValueError as e:return error(e)
            got=ask_profile('Editar perfil',old)
            if got:
                try:plan.edit(old['id'],*got);sync('Nome e observações salvos.',old['id'])
                except ValueError as e:error(e)
        def assign_pages():
            if not editable():return
            try:
                p=plan.get(active['id']);ordered=[i for i in plan.ids if i in selected]
                if not ordered:raise ValueError('Selecione as páginas a atribuir.')
                clashes=set(ordered)&{i for x in plan.profiles if x['id']!=p['id'] for i in x['pages']}
                if clashes and not messagebox.askyesno('Atribuir páginas',f'Transferir explicitamente {len(clashes)} páginas de outros perfis?',parent=self.app):return
                plan.assign(p['id'],ordered,move=bool(clashes));sync('Páginas atribuídas.',p['id'])
            except ValueError as e:error(e)
        def combine_profiles():
            if not editable():return
            if len(combined)<2:return messagebox.showinfo('Combinar','Marque as caixas de dois ou mais cartões de perfil.',parent=self.app)
            got=ask_profile('Combinar perfis')
            if got:
                try:pid=plan.combine(combined,*got);combined.clear();selected.clear();selected.update(plan.get(pid)['pages']);sync('Perfis combinados por decisão explícita.',pid)
                except ValueError as e:error(e)
        def split_profile():
            if not editable():return
            if not active['id']:return messagebox.showinfo('Dividir','Selecione um cartão de perfil e marque parte das suas páginas.',parent=self.app)
            got=ask_profile('Dividir perfil')
            if got:
                try:pid=plan.split(active['id'],[i for i in plan.ids if i in selected],*got);sync('Perfil dividido; nenhum original foi alterado.',pid)
                except ValueError as e:error(e)
        def remove_profile():
            if not editable():return
            if not active['id']:return
            if not messagebox.askyesno('Remover agrupamento','Remover somente o perfil, mantendo todas as páginas?',parent=self.app):return
            try:plan.remove(active['id']);selected.clear();sync('Agrupamento removido; fontes preservadas.')
            except ValueError as e:error(e)
        def cross_changed():
            if not editable():cross.set(plan.cross);return
            try:plan.set_cross(cross.get());status.set('Comparação entre perfis habilitada; sequências continuam isoladas.' if cross.get() else 'Perfis isolados; cruzamentos desativados.')
            except ValueError as e:cross.set(plan.cross);error(e)
        ttk.Checkbutton(scope_box,text='Comparar entre perfis (opcional)',variable=cross,command=cross_changed).pack(anchor='w',padx=6,pady=(1,2))
        def move(delta):
            page_state['offset']=max(0,page_state['offset']+delta*6);render_thumbs()
        btn(pagination,'‹ Anterior',lambda:move(-1)).pack(side='left');lab(pagination,var=page_text,font=('Segoe UI',8),fg=MUTED).pack(side='left',fill='x',expand=True,padx=4);btn(pagination,'Próxima ›',lambda:move(1)).pack(side='right')
        selrow=tk.Frame(leftfoot,bg=CARD);selrow.pack(fill='x',pady=(4,0));btn(selrow,'Marcar visíveis',lambda:(selected.update(page_state['visible']),update_selection())).pack(side='left');btn(selrow,'Limpar',lambda:(selected.clear(),update_selection())).pack(side='right')
        search.trace_add('write',lambda *_:(page_state.update(offset=0),render_thumbs()))
        def detection():
            if busy():return
            task_ids=[i for i in plan.ids if i in selected] if selected else list(plan.ids)
            if len(task_ids)<4:return messagebox.showinfo('Padrões','Selecione pelo menos quatro páginas na ordem do índice.',parent=self.app)
            stop=threading.Event();pause=threading.Event();worker.update(kind='transition',proc=None,stop=stop,pause=pause)
            def work():
                observations=[];errors=[]
                for index,ident in enumerate(task_ids,1):
                    if stop.is_set():break
                    while pause.is_set() and not stop.wait(.15):pass
                    if stop.is_set():break
                    try:
                        source,im=_load_page(project,row_by[ident]);features=optical_features(im);observations.append({'page':ident,'source_sha256':source['sha'],'features':features['features']})
                    except Exception as e:errors.append({'page':ident,'error':str(e)})
                    messages.put(('transition_progress',index,len(task_ids)))
                findings=transition_suggestions(observations) if len(observations)>=4 else []
                receipt={'at':_utc(),'requested_pages':task_ids,'observations':observations,'errors':errors,'suggestions':findings,'state':'stopped' if stop.is_set() else 'complete','scope':'hipóteses ópticas entre páginas selecionadas na ordem do índice; nenhum perfil alterado'}
                _atomic(store.root/'transition_suggestions'/(uuid.uuid4().hex+'.json'),receipt);messages.put(('transition_done',receipt))
            worker['thread']=threading.Thread(target=work,daemon=True);worker['thread'].start();status.set('Detectando mudanças ópticas; nenhum perfil será alterado.')
        def scope_changed(e=None):
            ix=scope.current();self.r21_scope_id='*' if ix<=0 else plan.profiles[ix-1]['id']
            status.set('Escopo: todos os perfis em rodadas independentes.' if ix<=0 else 'Escopo: '+plan.profiles[ix-1]['name'])
        scope.bind('<<ComboboxSelected>>',scope_changed)
        def choose_scope():
            ix=scope.current();self.r21_scope_id='*' if ix<=0 else plan.profiles[ix-1]['id'];return plan.snapshot(None if ix<=0 else [plan.profiles[ix-1]['id']])
        def start(restart=False):
            if busy():return
            try:chosen=choose_scope();proc=ProfileProcessor(store,project,rows,chosen,plan.cross,lambda ev:messages.put(('profile_event',ev)))
            except ValueError as e:return error(e)
            worker.update(kind='profile',proc=proc,stop=None,pause=None)
            def work():
                try:result=proc.run(restart=restart);messages.put(('profile_done',result))
                except Exception as e:messages.put(('error',str(e)))
            worker['thread']=threading.Thread(target=work,daemon=True);worker['thread'].start();status.set('Rodada iniciada com escopo congelado para não misturar dados.');worker['snapshot']=copy.deepcopy(chosen)
        def pause():
            if worker['kind']=='profile' and worker['proc'] and busy():worker['proc'].pause_event.set()
            elif worker['kind']=='transition' and busy():worker['pause'].set();status.set('Detecção pausada.')
        def resume():
            if worker['kind']=='profile' and worker['proc'] and busy():worker['proc'].pause_event.clear()
            elif worker['kind']=='transition' and busy():worker['pause'].clear();status.set('Detecção retomada.')
            else:start()
        def stop():
            if worker.get('proc'):worker['proc'].stop_event.set()
            if worker.get('stop'):worker['stop'].set()
        def open_review():
            if busy():return messagebox.showinfo('Revisão','Pause ou encerre o processamento antes de abrir a revisão.',parent=self.app)
            ident=next((i for i in plan.ids if i in selected),None)
            if not ident and active['id']:ident=plan.get(active['id'])['pages'][0]
            if not ident:return messagebox.showinfo('Revisão','Selecione uma página nas miniaturas.',parent=self.app)
            self.review(row_by[ident])
        def close_on_destroy(e):
            if e.widget is not c:return
            worker['closing']=True;stop();cancel_thumb_resize()
            pending=worker.get('poll_id');worker['poll_id']=None
            if pending is not None:
                try:c.after_cancel(pending)
                except tk.TclError:pass
        c.bind('<Destroy>',close_on_destroy,add='+')
        btn(transition_card,'Detectar padrão agora',detection).pack(anchor='e',padx=7,pady=(0,5))
        for i,(txt,cmd) in enumerate([('＋ Novo perfil',new_profile),('Atribuir páginas',assign_pages),('Editar nome / nota',edit_profile),('Combinar perfis',combine_profiles),('Dividir perfil',split_profile),('Excluir agrupamento',remove_profile)]):
            b=btn(toolbar,txt,cmd,primary=(i==0));b.grid(row=0,column=i,sticky='ew',padx=3,pady=4)
        btn(pcontrols,'Iniciar análise automática',start,primary=True).grid(row=0,column=0,columnspan=4,sticky='ew',pady=(0,3))
        for i,(txt,cmd) in enumerate([('Pausar',pause),('Retomar',resume),('Parar',stop)]):btn(pcontrols,txt,cmd).grid(row=1,column=i,sticky='ew',padx=2)
        btn(pcontrols,'Nova rodada',lambda:start(True) if messagebox.askyesno('Nova rodada','Reanalisar mesmo escopo? Recibos anteriores serão preservados.',parent=self.app) else None).grid(row=1,column=3,sticky='ew',padx=2)
        btn(footer_buttons,'Abrir revisão humana',open_review,primary=True).pack(side='right')
        self.r21_profile_start=start;self.r21_profile_pause=pause;self.r21_profile_resume=resume;self.r21_profile_stop=stop;self.r21_profile_status=status;self.r21_profile_select=select_card;self.r21_profile_refresh=lambda:(render_thumbs(),render_cards());self.r21_profile_widgets={'thumb_grid':gridframe,'thumb_labels':thumb_label_widgets,'stage_canvas':stage_canvas,'stage_rows':stage_rows,'stage_scroll':stage_scroll}
        def poll():
            worker['poll_id']=None
            if worker.get('closing') or not c.winfo_exists():stop();return
            while True:
                try:event=messages.get_nowait()
                except queue.Empty:break
                if event[0]=='profile_event':
                    d=event[1];progress.configure(maximum=max(1,d['total']),value=d['done']);progress_text.set(f"{d['done']} / {d['total']}")
                    stage=d['stage'] or '';state=d['status'];profile_name=next((p['name'] for p in plan.profiles if p['id']==d['profile_id']),'')
                    if stage.startswith('Extração'):stage_vars['source'].set('Em análise' if state=='running' else state);stage_vars['lines'].set('Candidatos')
                    if stage.startswith('Sequências'):stage_vars['source'].set('Processadas');stage_vars['lines'].set('Candidatos');stage_vars['runs'].set('Em análise');stage_vars['summary'].set('Em análise')
                    status.set(f"{state.title()} • {profile_name or 'Escopo da rodada'} • {stage or 'Recibos salvos'}")
                    queue_text.set(f"Processados: {d['done']} • Falhas: {d['failed']} • Resultados requerem revisão")
                elif event[0]=='profile_done':
                    r=event[1];ok=sum(x['state']=='a_revisar' for x in r['results']);failed=sum(x['state']=='falha' for x in r['results']);summaries=sum(x['state']=='a_revisar' for x in r['profile_summaries'])
                    if r['status']=='complete':
                        for k in ('source','lines','runs','summary'):stage_vars[k].set('Revisar' if failed else 'Calculado')
                        stage_vars['review'].set('A revisar');queue_text.set(f'Fila: {ok} páginas / {summaries} resumos • {failed} falhas');status.set('Rodada encerrada; resultados de cada perfil permanecem isolados. Revisão humana necessária.')
                    else:status.set('Rodada interrompida; retome o mesmo escopo para continuar dos recibos.')
                elif event[0]=='transition_progress':
                    progress.configure(maximum=max(1,event[2]),value=event[1]);progress_text.set(f'{event[1]} / {event[2]}');transition_text.set(f'Analisadas {event[1]} de {event[2]} páginas.')
                elif event[0]=='transition_done':
                    receipt=event[1];suggestions=receipt['suggestions'];first=suggestions[0]['between'] if suggestions else None
                    transition_text.set(f"{len(suggestions)} mudanças candidatas • {len(receipt['errors'])} falhas"+(f" • Primeira: {interval_label(first,plan.ids)}" if first else ' • Nenhuma transição acima do limiar.'));status.set('Sugestões ópticas registradas; nenhum agrupamento foi alterado.')
                else:status.set('Falha: '+event[1])
            if not worker.get('closing') and c.winfo_exists():worker['poll_id']=c.after(180,poll)
        render_thumbs();render_cards();worker['poll_id']=c.after(180,poll)
