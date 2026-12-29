"""R21 proposal 02: a real read-only catalogue with approved cover illustration."""
from pathlib import Path
import base64, io, json, unicodedata, hashlib
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk, ImageDraw, ImageFont, ImageOps
from .r10_docs import TEMPLATES, A4, lines, document, canonical, h
def digest(path):
    sha=hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):sha.update(block)
    return sha.hexdigest()

CREAM='#faf5ee'
PANEL='#fffaf4'
INK='#08265d'
BLUE='#064c91'
BORDER='#9bb6d4'
SELECTED='#dbeaff'
ASSET_KEYS={'card':'book_card','detail':'book_detail'}

def fold(value):
    return ''.join(c for c in unicodedata.normalize('NFKD',str(value).casefold()) if not unicodedata.combining(c))

def library_records(catalog, base):
    """Only live catalog entries and verified saved document packets."""
    try: books=catalog.list()
    except (OSError, ValueError, TypeError): books={}
    rows=[]
    for ident, rec in books.items():
        try: recent=Path(rec['base']).stat().st_mtime
        except (OSError, KeyError, TypeError): recent=0
        rows.append(dict(key='book:'+ident,kind='Livro',name=rec['name'],data=ident,
                         state='Indexado' if rec['ready'] else 'Pendente',recent=recent,
                         blue=ident=='@acervo' or fold(rec['name']) in ('caderno azul','livro azul')))
    for path in Path(base).glob('*.json'):
        try:
            packet=json.loads(path.read_text(encoding='utf8')); d=packet['document']
            if packet['sha256']!=h(canonical(d).encode()) or document(d['template'],d['fields'],d['settings'])!=d:continue
            name=str(d['fields'].get('Título','')).strip() or TEMPLATES[d['template']]['name']
            rows.append(dict(key='doc:'+path.stem,kind='Documento',name=name[:160],data=d,
                             state=TEMPLATES[d['template']]['name'],recent=path.stat().st_mtime,blue=False))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):continue
    return rows

def filter_records(records, query='', kind='Todos', order='Mais recentes'):
    kinds={'Livros':'Livro','Documentos':'Documento'}
    q=fold(query).strip()
    rows=[r for r in records if (kind=='Todos' or r['kind']==kinds.get(kind)) and
          q in fold(r['name']+' '+r['state'])]
    return sorted(rows,key=lambda r:(fold(r['name']),r['key']) if order=='Nome (A–Z)' else (-r['recent'],fold(r['name']),r['key']))

def artwork(key):
    try:
        from .r21_library_art_assets import ART
        value=ART[key]
        with Image.open(io.BytesIO(base64.b64decode(value))) as im:return im.convert('RGB').copy()
    except (ImportError, KeyError, ValueError, OSError, TypeError):return None

def doc_preview(doc):
    """Use the same layout rows as the actual native A4 preview/PDF."""
    w,ht=595,842;im=Image.new('RGB',(w,ht),'white');draw=ImageDraw.Draw(im)
    for row in lines(doc)[0]:
        size=row['size']
        for font_name in ('arial.ttf','DejaVuSans.ttf'):
            try:font=ImageFont.truetype(font_name,size);break
            except OSError:font=None
        if font is None:font=ImageFont.load_default()
        draw.text((row['x'],row['top']),row['text'],font=font,fill='#182336')
    return im

def neutral_book():
    """Generic illustration, no fabricated text or page art."""
    im=Image.new('RGB',(460,300),'#e4edf5')
    d=ImageDraw.Draw(im);d.rounded_rectangle((90,36,380,270),radius=13,fill='#9eb7ce')
    d.rounded_rectangle((70,24,365,256),radius=13,fill='#21487b')
    d.rectangle((91,24,105,256),fill='#396092');d.rounded_rectangle((153,94,295,175),radius=8,fill='#e5eaf1')
    return im

def fit_art(im,width,height,cover=False):
    width,height=max(1,int(width)),max(1,int(height))
    if cover:return ImageOps.fit(im,(width,height),method=Image.Resampling.LANCZOS)
    im=im.copy();im.thumbnail((width-12 if width>12 else width,height-12 if height>12 else height),Image.Resampling.LANCZOS)
    canvas=Image.new('RGB',(width,height),'#e6edf4');canvas.paste(im,((width-im.width)//2,(height-im.height)//2));return canvas

class R21LibraryArt:
    def r21_library(self):
        host=self._r21_hub('Biblioteca','library')
        if host is None:return
        self.proj=None
        records=library_records(self.catalog,self.app.lab.base.parent/'FABRICA_DOCUMENTOS')
        # The hub owns the real window header / global help and menu navigation.
        # Replace only its generated title row with the approved screen composition.
        head=host.winfo_children()[-1]
        if head.winfo_class()=='TFrame' and any(getattr(w,'cget',lambda *_:None)('text')=='Biblioteca' for w in head.winfo_children() if w.winfo_class() in ('TLabel','Label')):
            head.destroy()
        scene=tk.Frame(host,bg=CREAM);scene.pack(fill='both',expand=True)
        self.r21_library_scene=scene
        def label(parent,text='',size=12,bold=False,bg=CREAM,**kw):
            return tk.Label(parent,text=text,font=('Segoe UI',size,'bold' if bold else 'normal'),bg=bg,fg=INK,**kw)
        def btn(parent,text,cmd,active=False,**kw):
            return tk.Button(parent,text=text,command=cmd,font=('Segoe UI',12,'bold'),
                             bg=BLUE if active else PANEL,fg='white' if active else INK,
                             activebackground='#c9dff6',activeforeground=INK,relief='flat',
                             highlightthickness=1,highlightbackground=BLUE if active else BORDER,
                             borderwidth=0,padx=12,pady=6,cursor='hand2',**kw)
        def pressed(button,yes):
            button.configure(bg=BLUE if yes else PANEL,fg='white' if yes else INK,
                             highlightbackground=BLUE if yes else BORDER)
        header=tk.Frame(scene,bg=CREAM);header.pack(fill='x',pady=(4,10))
        btn(header,'‹ Menu principal',self.home).pack(side='left',padx=(0,20))
        tk.Frame(header,bg=BORDER,width=1).pack(side='left',fill='y',padx=(0,20),pady=6)
        headings=tk.Frame(header,bg=CREAM);headings.pack(side='left')
        label(headings,'Biblioteca',29,True).pack(anchor='w')
        label(headings,'Seu acervo de livros e documentos.',14).pack(anchor='w')
        ribbon=tk.Frame(scene,bg=PANEL,highlightbackground=BORDER,highlightthickness=1,padx=10,pady=8);ribbon.pack(fill='x',pady=(0,12))
        query=tk.StringVar();kind=tk.StringVar(value='Todos');order=tk.StringVar(value='Mais recentes');display=tk.StringVar(value='grade');choice=tk.StringVar(value='paginada')
        search=tk.Frame(ribbon,bg=PANEL,highlightbackground=BORDER,highlightthickness=1);search.pack(side='left',fill='x',expand=True,padx=(0,12))
        label(search,'⌕',20,bg=PANEL).pack(side='left',padx=(8,3))
        entry=tk.Entry(search,textvariable=query,font=('Segoe UI',13),bg=PANEL,fg=INK,relief='flat',insertbackground=INK);entry.pack(side='left',fill='x',expand=True,padx=(0,8),ipady=7)
        entry.insert(0,'Buscar no acervo')
        placeholder={'on':True}
        def focus_in(_):
            if placeholder['on']:placeholder['on']=False;query.set('')
        def focus_out(_):
            if not query.get():placeholder['on']=True;query.set('Buscar no acervo')
        entry.bind('<FocusIn>',focus_in);entry.bind('<FocusOut>',focus_out)
        sorter=ttk.Combobox(ribbon,textvariable=order,values=('Mais recentes','Nome (A–Z)'),state='readonly',width=16,font=('Segoe UI',11));sorter.pack(side='left',padx=(0,12),ipady=4)
        gb=btn(ribbon,'▦',lambda:display.set('grade'),True);gb.pack(side='left')
        lb=btn(ribbon,'☰',lambda:display.set('lista'));lb.pack(side='left',padx=(3,12))
        def import_menu():
            menu=tk.Menu(ribbon,tearoff=0)
            def do_doc():
                self.factory()
                if self.current_view=='factory':self.factory_import()
            menu.add_command(label='Importar documento',command=do_doc)
            menu.add_command(label='Novo livro / importar páginas',command=self.new)
            menu.add_command(label='Criar documento',command=self.factory)
            menu.tk_popup(import_btn.winfo_rootx(),import_btn.winfo_rooty()+import_btn.winfo_height())
        import_btn=btn(ribbon,'＋ Importar arquivo',import_menu,True);import_btn.pack(side='right')
        body=tk.Frame(scene,bg=CREAM);body.pack(fill='both',expand=True)
        body.columnconfigure(0,weight=73,uniform='r21-library-body');body.columnconfigure(1,weight=27,uniform='r21-library-body');body.rowconfigure(0,weight=1)
        left=tk.Frame(body,bg=CREAM);left.grid(row=0,column=0,sticky='nsew',padx=(0,10))
        right=tk.Frame(body,bg=PANEL,highlightbackground=BORDER,highlightthickness=1,padx=12,pady=10);right.grid(row=0,column=1,sticky='nsew',padx=(4,0))
        tabs=tk.Frame(left,bg=CREAM);tabs.pack(fill='x',pady=(0,10))
        category_buttons={}
        for cat in ('Todos','Livros','Documentos'):
            b=btn(tabs,cat,lambda c=cat:kind.set(c),cat=='Todos');b.pack(side='left',padx=(0,10));category_buttons[cat]=b
        count=label(tabs,'',10);count.pack(side='right')
        preview=tk.Canvas(right,bg='#e6edf4',height=165,highlightthickness=0)
        title=label(right,'Selecione um item',19,True,bg=PANEL,justify='left',anchor='w')
        badge=label(right,'',11,True,bg='#d6e9fa',padx=8,pady=3)
        status=label(right,'',9,bg=PANEL,justify='left',anchor='w')
        opts=tk.Frame(right,bg=PANEL)
        pag=btn(opts,'◫ Leitura paginada',lambda:choice.set('paginada'),True);pag.configure(font=('Segoe UI',10,'bold'),padx=5);pag.pack(side='left',fill='x',expand=True)
        dim=btn(opts,'◇ Livro 3D',lambda:choice.set('3d'));dim.configure(font=('Segoe UI',10,'bold'),padx=5);dim.pack(side='left',fill='x',expand=True,padx=(5,0))
        active={'key':None};visible=[];bykey={r['key']:r for r in records};card_widgets={};cache={};photos=[]
        def selected():return bykey.get(active['key'])
        def open_selected():
            rec=selected()
            if not rec:return
            if rec['kind']=='Livro':self.r21_open_context(rec['data'],'reader3d' if choice.get()=='3d' else 'book')
            else:
                d=rec['data'];self.factory()
                if self.current_view=='factory':
                    if hasattr(self,'factory_list') and hasattr(self,'factory_keys'):
                        self.factory_list.selection_clear(0,'end');self.factory_list.selection_set(self.factory_keys.index(d['template']))
                    self.factory_set(d['template'],d['fields'],d['settings'])
        open_btn=btn(right,'Abrir',open_selected,True)
        edit_btn=btn(right,'Editar / importar páginas',lambda:self.r21_open_context(selected()['data'],'01') if selected() and selected()['kind']=='Livro' else None)
        open_btn.pack(side='bottom',fill='x',pady=(5,0));edit_btn.pack(side='bottom',fill='x',pady=(4,0))
        opts.pack(side='bottom',fill='x',pady=(8,2))
        status.pack(side='bottom',fill='x',pady=3)
        badge.pack(side='bottom',anchor='w',pady=3)
        title.pack(side='bottom',fill='x',pady=(5,0))
        preview.pack(side='top',fill='both',expand=True)
        # Scrolling card grid and a genuine list representation.
        area=tk.Frame(left,bg=CREAM);area.pack(fill='both',expand=True)
        canvas=tk.Canvas(area,bg=CREAM,highlightthickness=0)
        scroll=ttk.Scrollbar(area,orient='vertical',command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        grid=tk.Frame(canvas,bg=CREAM);window=canvas.create_window(0,0,window=grid,anchor='nw')
        grid.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        def wheel(e):canvas.yview_scroll(-1 if e.delta>0 else 1,'units')
        canvas.bind('<MouseWheel>',wheel);grid.bind('<MouseWheel>',wheel)
        listing=tk.Frame(area,bg=CREAM)
        tree=ttk.Treeview(listing,columns=('tipo','estado'),show='tree headings',style='W.Treeview');tree.heading('#0',text='Título');tree.heading('tipo',text='Tipo');tree.heading('estado',text='Estado')
        tree.column('#0',width=240);tree.column('tipo',width=90,stretch=False);tree.column('estado',width=190)
        sb=ttk.Scrollbar(listing,orient='vertical',command=tree.yview);tree.configure(yscrollcommand=sb.set);sb.pack(side='right',fill='y');tree.pack(fill='both',expand=True)
        def source_image(rec,which):
            key=(rec['key'],which)
            if key in cache:return cache[key]
            note='Prévia do documento salvo'
            if rec['kind']=='Documento':im=doc_preview(rec['data'])
            else:
                im=artwork(ASSET_KEYS[which]) if rec['blue'] else None
                if im is not None:note='Ilustração aprovada da capa • não é a página original'
                else:
                    note='Ilustração genérica • ainda sem prévia disponível'
                    try:
                        project=self.catalog.open(rec['data']);rows=project.pages()
                        info=project.page(rows[0]);path=Path(info['path'])
                        if info['sha'] and path.stat().st_size<128*1024*1024 and digest(path)==info['sha']:
                            with Image.open(path) as raw:
                                raw.thumbnail((650,850));im=ImageOps.exif_transpose(raw).convert('RGB').copy()
                            note='Primeira página original verificada'
                    except (ValueError, OSError, KeyError, TypeError, IndexError):pass
                    if im is None:im=neutral_book()
            cache[key]=(im,note);return im,note
        def draw_preview(e=None):
            preview.delete('all');rec=selected()
            if not rec:return
            width=max(1,preview.winfo_width());height=max(1,preview.winfo_height())
            if width<5 or height<5:return
            im,note=source_image(rec,'detail');ph=ImageTk.PhotoImage(fit_art(im,width,height,'Ilustração' in note));preview.create_image(0,0,anchor='nw',image=ph);preview._photo=ph
        def select(key,reset=True):
            if key not in bykey or key not in {r['key'] for r in visible}:key=None
            prev=active['key'];active['key']=key;rec=selected()
            if reset and prev!=key:choice.set('paginada')
            for k,b in card_widgets.items():
                b.configure(bg=SELECTED if k==key else PANEL,highlightbackground=BLUE if k==key else BORDER,highlightthickness=3 if k==key else 1)
            if key and tree.exists(key) and tree.selection()!=(key,):tree.selection_set(key);tree.see(key)
            title.configure(text=rec['name'] if rec else 'Nenhum item encontrado')
            badge.configure(text=rec['kind'] if rec else 'Acervo')
            if rec:
                _,note=source_image(rec,'detail');status.configure(text=rec['state']+' • '+note)
            else:status.configure(text='Importe um arquivo ou altere a busca.')
            opstate='normal' if rec else 'disabled';open_btn.configure(state=opstate)
            if rec and rec['kind']=='Livro':opts.pack(side='bottom',fill='x',before=status,pady=(8,2));edit_btn.pack(side='bottom',fill='x',before=opts,pady=(4,0))
            else:opts.pack_forget();edit_btn.pack_forget()
            draw_preview()
        def set_choice(*_):pressed(pag,choice.get()=='paginada');pressed(dim,choice.get()=='3d')
        rendered={'signature':None}
        def render_grid(width=None,height=None,force=False):
            if not canvas.winfo_exists():return
            width=canvas.winfo_width() if width is None else width
            height=canvas.winfo_height() if height is None else height
            if width<50:return
            signature=(width,height,tuple(r['key'] for r in visible))
            if not force and rendered['signature']==signature:return
            rendered['signature']=signature
            for w in grid.winfo_children():w.destroy()
            photos.clear();card_widgets.clear()
            cols=3 if width>=630 else 2 if width>=370 else 1
            cardw=max(100,(width-10*(cols-1)-10)//cols)
            # Image tiles fill the viewport height without covering text or lower rows.
            imageh=max(100,min(250,int(cardw*.70),max(100,height-75)))
            for i in range(3):grid.columnconfigure(i,weight=1 if i<cols else 0,uniform='library' if i<cols else '')
            if not visible:label(grid,'Nenhum item encontrado. Importe um arquivo ou altere os filtros.',12,wraplength=max(160,width-40)).grid(row=0,column=0,pady=30)
            for i,rec in enumerate(visible):
                im,note=source_image(rec,'card');ph=ImageTk.PhotoImage(fit_art(im,cardw-16,imageh,'Ilustração' in note));photos.append(ph)
                text=rec['name']
                b=tk.Button(grid,image=ph,compound='top',text=text,wraplength=cardw-18,
                            command=lambda k=rec['key']:select(k),font=('Segoe UI',15,'bold'),
                            fg=INK,bg=SELECTED if rec['key']==active['key'] else PANEL,activebackground=SELECTED,activeforeground=INK,
                            relief='flat',borderwidth=0,padx=6,pady=8,anchor='w',justify='left',
                            highlightbackground=BLUE if rec['key']==active['key'] else BORDER,
                            highlightthickness=3 if rec['key']==active['key'] else 1,cursor='hand2')
                b.grid(row=i//cols,column=i%cols,sticky='nsew',padx=4,pady=5);b.bind('<Double-1>',lambda e,k=rec['key']:(select(k),open_selected()));b.bind('<MouseWheel>',wheel);card_widgets[rec['key']]=b
            canvas.configure(scrollregion=canvas.bbox('all'))
        def resize(e):
            canvas.itemconfigure(window,width=e.width)
            render_grid(e.width,e.height)
        def refresh(*_):
            visible[:]=filter_records(records,'' if placeholder['on'] and query.get()=='Buscar no acervo' else query.get(),kind.get(),order.get())
            count.configure(text=f'{len(visible)} '+('item' if len(visible)==1 else 'itens'))
            for cat,b in category_buttons.items():pressed(b,cat==kind.get())
            tree.delete(*tree.get_children())
            for rec in visible:tree.insert('','end',iid=rec['key'],text=rec['name'],values=(rec['kind'],rec['state']))
            key=active['key'] if any(r['key']==active['key'] for r in visible) else visible[0]['key'] if visible else None
            if display.get()=='grade':
                listing.pack_forget();scroll.pack(side='right',fill='y');canvas.pack(side='left',fill='both',expand=True);render_grid(force=True)
            else:
                canvas.pack_forget();scroll.pack_forget();listing.pack(fill='both',expand=True)
            pressed(gb,display.get()=='grade');pressed(lb,display.get()=='lista')
            select(key)
        def fit_right(e):
            width=max(160,e.width-25);title.configure(wraplength=width);status.configure(wraplength=width)
        canvas.bind('<Configure>',resize);preview.bind('<Configure>',draw_preview);right.bind('<Configure>',fit_right)
        tree.bind('<<TreeviewSelect>>',lambda e:select(tree.selection()[0]) if tree.selection() else None)
        tree.bind('<Double-1>',lambda e:open_selected())
        self.r21_library_tree=tree
        self.r21_library_controls=dict(query=query,entry=entry,kind=kind,order=order,display=display,choice=choice,tree=tree,grid=grid,canvas=canvas,preview=preview,
                                       open=open_btn,edit=edit_btn,pag=pag,three=dim,import_button=import_btn,select=select,selected=selected,
                                       records=records,visible=visible,cards=card_widgets,source_image=source_image)
        for var in (query,kind,order,display):var.trace_add('write',refresh)
        choice.trace_add('write',set_choice)
        refresh()
