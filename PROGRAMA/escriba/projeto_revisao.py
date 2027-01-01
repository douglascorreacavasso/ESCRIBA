"""Project navigation and source-linked review; no scanner execution."""
from pathlib import Path, PureWindowsPath
import hashlib,json,uuid,datetime,math,os
from PIL import Image,ImageTk,ImageOps
import tkinter as tk
from tkinter import ttk,messagebox
from .runtime_paths import acervo_pesquisado
from .acervo_identity_alias import resolve_acervo_namespace
from .livro_pesquisado import LivroPesquisado
from .tema import INK,PAPER,PANEL,TEAL

def digest(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def key(s):return hashlib.sha256(str(s).encode()).hexdigest()
def obj(p):
    return json.loads(Path(p).read_text(encoding='utf8'))
def validbox(b):
    return isinstance(b,(list,tuple)) and len(b)==4 and all(isinstance(x,(int,float)) and math.isfinite(x) and 0<=x<=1 for x in b) and b[0]<b[2] and b[1]<b[3]
def safe_rel(base,rel):
    q=PureWindowsPath(rel)
    if q.is_absolute() or q.drive or '..' in q.parts:raise ValueError('Caminho fora do projeto')
    p=base.joinpath(*q.parts).resolve()
    if not p.is_relative_to(base.resolve()):raise ValueError('Caminho fora do projeto')
    return p
class Catalog:
    def __init__(self,lab):self.lab=lab;self.projects={}
    def list(self):
        self.projects={}
        root=acervo_pesquisado()
        if root is not None and root.is_dir():
            self.projects['@acervo']={'name':'Livro Azul — acervo pesquisado','base':root,'type':'acervo','ready':(root/'_ESCRIBA_RETROATIVO'/'RECONCILIACAO_FACES.json').is_file()}
        for ident in self.lab.livros():
            try:
                d=self.lab.livro(ident)
                self.projects[ident]={'name':d['nome'],'base':self.lab.base/ident,'type':'local','ready':True}
            except (ValueError,OSError,KeyError):continue
        return self.projects
    def open(self,ident):
        pr=self.projects[ident]
        if pr['type']=='acervo':
            return Archive(ident,pr)
        return Manual(ident,pr)
class Archive:
    def __init__(self,ident,pr):
        self.ident=ident;self.namespace=resolve_acervo_namespace(ident,pr['base']);self.name=pr['name'];self.book=LivroPesquisado(pr['base']) if pr['ready'] else None
    def pages(self):
        if not self.book:return []
        return [{'id':g['id'],'name':self.book.nome(i),'state':('Falta associar referência' if g.get('detalhe_pendente') else 'Marcações disponíveis • revisão pendente' if any(validbox(b) for r in self.book.linhas.get(g['id'],[]) if r.get('captura','').split(':')[1:2]==[g['referencia']['sha256']] for b in r.get('caixas',[])) else 'Sem marcações — falta validar processamento'),'index':i,'sha':g['referencia']['sha256']} for i,g in enumerate(self.book.faces)]
    def page(self,row):
        g=self.book.faces[row['index']];ref=g['referencia'];p=safe_rel(self.book.base,ref['arquivo'])
        sy=[]
        for l in self.book.linhas.get(g['id'],[]):
            if l.get('captura','').split(':')[1:2]!=[ref['sha256']]:continue
            for j,(t,b) in enumerate(zip(l.get('tokens',[]),l.get('caixas',[]))):
                if validbox(b):
                    sy.append({'id':f"{l['id']}:{j}","box":b,"label":str(t or 'Sem grupo'),"status":"Candidato" if t else "Sem grupo"})
        return {'path':p,'sha':ref['sha256'],'symbols':sy,'mapped':True}
class Manual:
    def __init__(self,ident,pr):self.ident=ident;self.namespace=ident+':'+key(pr['base'].resolve());self.name=pr['name'];self.base=pr['base']
    def pages(self):
        out=[]
        for p in sorted(self.base.glob('p_*')):
            if not p.is_dir() or p.name.endswith('.tmp') or not p.resolve().is_relative_to(self.base.resolve()):continue
            try:d=obj(p/'meta.json')
            except (ValueError,OSError):continue
            out.append({'id':p.name,'name':d.get('nome',p.name),'state':'Marcações disponíveis • revisão pendente' if (p/'simbolos.json').is_file() else 'Falta processar','path':p,'sha':d.get('sha256','')})
        return out
    def page(self,row):
        p=row['path'];d=obj(p/'meta.json');sy=[]
        # Legacy processing applies orientation/crop transforms. Never pretend a processed box maps to raw coordinates.
        if (p/'simbolos.json').is_file():
            dd=obj(p/'simbolos.json');size=dd.get('tamanho',[])
            for s in dd.get('simbolos',[]):
                sy.append({'id':str(s.get('id','')),'box':None,'label':str(s.get('id','')),'status':'Candidato (mesa técnica)'})
        return {'path':p/'original.bin','sha':d.get('sha256',''),'symbols':sy,'mapped':False}
class Ledger:
    """Each event is immutable, with project/page/source provenance; no source writes."""
    def __init__(self,base):self.base=Path(base)
    def _dir(self,project,page):return self.base/key(project)/key(page)
    def list(self,project,page,sha):
        dst=self._dir(project,page)
        if not dst.is_dir():return []
        rows=[]
        for p in sorted(dst.glob('*.json')):
            try:r=obj(p)
            except (ValueError,OSError):continue
            if r.get('project')==project and r.get('page')==page and r.get('source_sha256')==sha:rows.append(r)
        return sorted(rows,key=lambda r:r['at'])
    def save(self,project,page,source,symbol,decision,note):
        if decision not in ('Aceitar marcação','Corrigir marcação','Indeterminado','Marcação ausente','Rótulo de página','Região estrutural','Confirmar correspondência','Rejeitar correspondência','Hipótese fonética','Hipótese textual'):raise ValueError('Decisão inválida')
        sha=source['sha']
        if len(sha)!=64 or digest(source['path'])!=sha:raise ValueError('Origem alterada; recarregue a página')
        if symbol and symbol.get('box') is not None and not validbox(symbol['box']):raise ValueError('Limites inválidos')
        if decision=='Aceitar marcação' and not symbol:raise ValueError('Selecione uma marcação para aceitar')
        if decision=='Marcação ausente' and not (symbol and validbox(symbol.get('box'))):raise ValueError('Trace uma caixa na fotografia para identificar a marcação ausente')
        if not note.strip() and decision in ('Corrigir marcação','Marcação ausente','Rótulo de página'):raise ValueError('Informe o feedback')
        dst=self._dir(project,page);dst.mkdir(parents=True,exist_ok=True)
        event={'version':1,'id':uuid.uuid4().hex,'at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'project':project,'page':page,'source_sha256':sha,'symbol':symbol,'decision':decision,'note':note.strip()[:1000]}
        target=dst/(event['id']+'.json');tmp=dst/(event['id']+'.tmp')
        with tmp.open('x',encoding='utf8') as f:json.dump(event,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
        os.replace(tmp,target)
        return event
class ProjectPanel(ttk.Frame):
    def __init__(self,app,legacy):
        super().__init__(app,padding=12);self.app=app;self.legacy=legacy;self.catalog=Catalog(app.lab);self.ledger=Ledger(app.lab.base.parent/'REVISAO_PROJETOS');self.proj=None;self.rows=[];self.source=None;self.row=None;self.pick=None;self.photo=None;self.start=None
    def clear(self):
        for c in self.winfo_children():c.destroy()
        self.source=None;self.row=None;self.pick=None;self.photo=None;self.start=None;self.raw=None
    def dirty(self):
        return bool(getattr(self,'note',None) and self.note.winfo_exists() and self.note.get('1.0','end').strip())
    def home(self):
        if self.dirty():
            self.history.configure(text='Rascunho pendente. Registre o feedback ou limpe o texto antes de sair.');return
        self.app._project_technical=False
        for w in self.app._project_legacy_header:w.pack_forget()
        for w in self.legacy:w.pack_forget()
        self.pack(fill='both',expand=True,before=self.app.status)
        self.clear();self.proj=None
        ttk.Label(self,text='Biblioteca de projetos',style='Section.TLabel').pack(anchor='w')
        ttk.Label(self,text='Abra um livro para conferir páginas, processamento e marcações. As revisões não alteram a fotografia.',wraplength=850).pack(anchor='w',pady=6)
        cards=ttk.Frame(self);cards.pack(fill='both',expand=True)
        projects=self.catalog.list()
        self.cards={}
        for i,(ident,pr) in enumerate(projects.items()):
            c=ttk.Frame(cards,padding=18,style='Card.TFrame');c.grid(row=i//3,column=i%3,sticky='nw',padx=6,pady=8);cards.columnconfigure(i%3,weight=0);c.configure(width=320)
            ttk.Label(c,text='▣  '+pr['name'],style='Section.TLabel',wraplength=270).pack(anchor='w')
            ttk.Label(c,text=('Acervo existente — abrir sem processar' if pr['ready'] else 'Falta processar • acervo existente'),style='Card.TLabel',wraplength=270).pack(anchor='w',pady=8)
            b=ttk.Button(c,text='Abrir projeto',command=lambda ident=ident:self.open(ident));b.pack(anchor='e');self.cards[ident]=b
        ttk.Button(self,text='Novo livro',command=self.new).pack(anchor='w',pady=8)
    def new(self):
        from tkinter import simpledialog
        n=simpledialog.askstring('Novo projeto','Nome do livro',parent=self.app)
        if n:
            self.app.lab.novo(n);self.home()
    def open(self,ident):
        try:pr=self.catalog.open(ident);rows=pr.pages()
        except (ValueError,OSError,TypeError,KeyError) as e:
            messagebox.showerror('Projeto',f'Não foi possível abrir: {e}',parent=self.app);return
        self.clear();self.proj=pr;self.rows=rows
        head=ttk.Frame(self);head.pack(fill='x')
        ttk.Button(head,text='← Projetos',command=self.home).pack(side='left')
        ttk.Label(head,text=pr.name,style='Section.TLabel').pack(side='left',padx=12)
        ttk.Button(head,text='Mesa técnica existente',command=self.technical).pack(side='right')
        body=ttk.Panedwindow(self,orient='horizontal');body.pack(fill='both',expand=True,pady=12)
        l=ttk.Frame(body,padding=6);m=ttk.Frame(body,padding=6);r=ttk.Frame(body,padding=6);body.add(l,weight=2);body.add(m,weight=5);body.add(r,weight=3)
        ttk.Label(l,text=f'Páginas / faces ({len(self.rows)})',style='Section.TLabel').pack(anchor='w')
        self.pages=tk.Listbox(l,width=34,exportselection=False);self.pages.pack(fill='both',expand=True)
        sx=ttk.Scrollbar(l,orient='horizontal',command=self.pages.xview);sx.pack(fill='x');self.pages.configure(xscrollcommand=sx.set)
        for p in self.rows:self.pages.insert('end',self.row_text(p))
        self.pages.bind('<<ListboxSelect>>',self.select_page)
        ttk.Label(l,text='Sem marcações não significa símbolo ausente. Confira a origem.',wraplength=240).pack(anchor='w',pady=8)
        if not self.rows:ttk.Label(m,text='Falta processar: nenhuma página indexada neste projeto.',wraplength=400).pack()
        self.pagelabel=ttk.Label(m,text='Selecione uma página',style='Section.TLabel',wraplength=480);self.pagelabel.pack(anchor='w',fill='x');m.bind('<Configure>',lambda e:self.pagelabel.configure(wraplength=max(100,e.width-14)))
        self.canvas=tk.Canvas(m,bg='#d9cbb1',highlightthickness=0);self.canvas.pack(fill='both',expand=True)
        self.canvas.bind('<ButtonPress-1>',self.down);self.canvas.bind('<ButtonRelease-1>',self.up);self.canvas.bind('<Configure>',self.resize)
        ttk.Label(r,text='Marcações da página',style='Section.TLabel').pack(anchor='w')
        self.symbols=tk.Listbox(r,height=8,width=26,exportselection=False);self.symbols.pack(fill='both',expand=True);self.symbols.bind('<<ListboxSelect>>',self.select_symbol)
        self.selected=ttk.Label(r,text='Selecione uma marcação ou trace uma caixa na imagem.',wraplength=250);self.selected.pack(anchor='w',pady=5)
        self.decision=ttk.Combobox(r,state='readonly',values=('Aceitar marcação','Corrigir marcação','Indeterminado','Marcação ausente'));self.decision.set('Indeterminado');self.decision.pack(fill='x')
        self.note=tk.Text(r,height=3,width=28,wrap='word');self.note.pack(fill='x',pady=4)
        self.savebutton=ttk.Button(r,text='Registrar feedback',command=self.save,state='disabled');self.savebutton.pack(fill='x')
        self.history=ttk.Label(r,text='Sem revisão registrada',wraplength=250);self.history.pack(anchor='w',pady=6)
        self.histlist=tk.Listbox(r,height=4,width=25,exportselection=False);self.histlist.pack(fill='x');self.histlist.bind('<<ListboxSelect>>',self.show_event)
        if self.rows:self.pages.selection_set(0);self.select_page()
    def technical(self):
        if self.dirty():
            self.history.configure(text='Rascunho pendente. Registre o feedback ou limpe o texto antes de sair.');return
        if self.proj.ident=='@acervo' and not self.proj.book:
            messagebox.showinfo('Acervo','Acervo sem índice. Use a investigação somente quando desejar processar.',parent=self.app);return
        self.app._project_technical=True
        for w,opts in self.app._project_legacy_header_pack.items():w.pack(**opts)
        ident=self.proj.ident
        self.pack_forget()
        for w,opts in self.legacy.items():w.pack(**opts,before=self.app.status)
        self.app.b=ident if ident!='@acervo' else None
        self.app.refresh()
        if ident in self.app.ids:
            self.app.books.selection_clear(0,'end');self.app.books.selection_set(self.app.ids.index(ident));self.app.selbook()
    def row_text(self,row):
        n=len(self.ledger.list(self.proj.namespace,row['id'],row.get('sha',''))) if row.get('sha') else 0
        status=('Pendente' if 'Falta' in row['state'] or 'falta' in row['state'] else 'Marcações');return '['+status+'] '+row['name']+(f' • {n} feedback(s)' if n else '')
    def select_page(self,e=None):
        ix=self.pages.curselection()
        if not ix:return
        if self.dirty():
            self.pages.selection_clear(0,'end')
            if self.row in self.rows:self.pages.selection_set(self.rows.index(self.row))
            self.history.configure(text='Rascunho pendente. Registre ou limpe antes de trocar de página.');return
        self.row=self.rows[ix[0]];self.pick=None;self.start=None;self.source=None;self.raw=None;self.photo=None;self.canvas.delete('all');self.symbols.delete(0,'end');self.note.delete('1.0','end');self.selected.configure(text='Selecione uma marcação ou trace uma caixa na imagem.');self.history.configure(text='Sem revisão registrada');self.histlist.delete(0,'end');self.savebutton.configure(state='disabled')
        self.pagelabel.configure(text=self.row['name']+' — '+self.row['state'])
        try:
            self.source=self.proj.page(self.row)
            with Image.open(self.source['path']) as x:self.raw=ImageOps.exif_transpose(x).convert('RGB')
            for s in self.source['symbols']:self.symbols.insert('end',s['label']+' • '+s['status'])
            self.savebutton.configure(state='normal');self.render();self.history_update()
        except (ValueError,OSError,KeyError,TypeError) as e:
            self.source=None;self.raw=None;self.pagelabel.configure(text='Origem ou marcações indisponíveis — '+str(e))
    def resize(self,e=None):
        if getattr(self,'raw',None) is not None and self.source:self.render()
    def render(self):
        if not self.source or self.raw is None:return
        im=self.raw.copy();im.thumbnail((max(60,self.canvas.winfo_width()-12),max(60,self.canvas.winfo_height()-12)))
        self.photo=ImageTk.PhotoImage(im);self.canvas.delete('all');self.canvas.create_image(0,0,anchor='nw',image=self.photo)
        w,h=im.size
        for s in self.source['symbols']:
            if s['box']:
                b=s['box'];self.canvas.create_rectangle(b[0]*w,b[1]*h,b[2]*w,b[3]*h,outline='#00bfa0' if s['status']=='Candidato' else '#ef7564',width=2)
        if self.pick and self.pick.get('box'):
            b=self.pick['box'];self.canvas.create_rectangle(b[0]*w,b[1]*h,b[2]*w,b[3]*h,outline='#ffd24c',width=3)
    def select_symbol(self,e=None):
        ix=self.symbols.curselection()
        if not ix or not self.source:return
        self.pick=self.source['symbols'][ix[0]];self.selected.configure(text=self.pick['label']+' • '+self.pick['status']);self.render()
    def point(self,e):
        if not self.photo:return None
        x,y=e.x/self.photo.width(),e.y/self.photo.height()
        return (x,y) if 0<=x<=1 and 0<=y<=1 else None
    def down(self,e):self.start=self.point(e)
    def up(self,e):
        a=self.start;b=self.point(e);self.start=None
        if not a or not b or not self.source:return
        x1,y1=map(min,zip(a,b));x2,y2=map(max,zip(a,b));box=[x1,y1,x2,y2]
        if x2-x1>.012 and y2-y1>.012:
            self.pick={'id':'manual:'+uuid.uuid4().hex,'box':box,'label':'Caixa apontada manualmente','status':'Nova indicação na origem'}
            self.decision.set('Marcação ausente');self.symbols.selection_clear(0,'end');self.selected.configure(text=self.pick['label']);self.render();return
        matches=[(i,s) for i,s in enumerate(self.source['symbols']) if s['box'] and s['box'][0]<=b[0]<=s['box'][2] and s['box'][1]<=b[1]<=s['box'][3]]
        if matches:
            i,s=min(matches,key=lambda z:(z[1]['box'][2]-z[1]['box'][0])*(z[1]['box'][3]-z[1]['box'][1]))
            self.symbols.selection_clear(0,'end');self.symbols.selection_set(i);self.symbols.see(i);self.select_symbol()
    def save(self):
        if not self.source or not self.row:return
        try:
            self.ledger.save(self.proj.namespace,self.row['id'],self.source,self.pick,self.decision.get(),self.note.get('1.0','end').strip());self.note.delete('1.0','end');self.history_update()
        except (OSError,ValueError) as e:messagebox.showerror('Revisão',str(e),parent=self.app)
    def history_update(self):
        rows=self.ledger.list(self.proj.namespace,self.row['id'],self.source['sha'])
        self.events=rows;self.histlist.delete(0,'end')
        for r in rows:self.histlist.insert('end',r['decision']+' • '+str((r.get('symbol') or {}).get('label','Página')))
        self.history.configure(text=f'{len(rows)} feedback(s) preservados. '+(rows[-1]['decision'] if rows else 'Ainda sem revisão.'))
        i=self.rows.index(self.row);self.pages.delete(i);self.pages.insert(i,self.row_text(self.row));self.pages.selection_set(i)
    def show_event(self,e=None):
        ix=self.histlist.curselection()
        if ix:
            r=self.events[ix[0]];self.history.configure(text=r['decision']+' • '+r['note'])
