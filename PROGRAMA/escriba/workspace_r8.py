from .r19_flow import R19Flow
from .r19_hints import R19Hints
from .r19_book3d import R19Book3D
from .r18_views import R18Views
from .r15_views import R15Views
from .r15_page_metadata import PageMetadata
from .r13_views import R13Views
from .r13_project import ProjectState
"""Clara workspace, native Tk, backed by R7 review provenance.
The 16 labels follow the user's final PDF, not the conflicting reference numerals."""
import tkinter as tk
from tkinter import ttk,messagebox,simpledialog
from PIL import Image,ImageTk,ImageOps
from .projeto_revisao import ProjectPanel,validbox
from .r9_views import R9Views
from .r10_views import R10Views
from .r11_views import R11Views
BG='#f4f6fa'; CARD='#ffffff'; LINE='#d8dde6'; TEXT='#182336'; MUTED='#68758b'; BLUE='#2960db'; AMBER='#a76a20'; GREEN='#287a50'
MENU=(
 ('I. PREPARAÇÃO & ACERVO',('01 Documento & Acervo','02 Melhoria & Extração','03 Estrutura Diagramas & Blocos','04 Mesa de Ensino')),
 ('II. ANÁLISE & SÍMBOLOS',('05 Léxico & Grupos','06 Cruzamento Símbolo×Símbolo','07 Atlas Visual & Glifos','08 Composições & Raízes')),
 ('III. LINGUÍSTICA & PROBABILIDADE',('09 Repetições Espaçadas & Probabilidade','10 Base Línguas & Cruzamento','11 Língua Cantada','12 Decifração Experimental')),
 ('IV. INVESTIGAÇÃO & ENTREGA',('13 Tradução Probabilística & Transcrição','14 Memória / Grafo / Fila','15 Fábrica de Documentos','16 Digestor AI-ready')))
NATIVE={
 '02':('Mesa de imagens e extração preexistente','mesa_avulsa',False),
 '03':('Estrutura de página e evidências','estrutura',False),
 '06':('Atlas e comparação geométrica existentes','atlas_visual',False),
 '08':('Composições experimentais existentes','semantica',False),
 '09':('Recorrências entre páginas existentes','recorrencias',True),
 '10':('Biblioteca linguística existente','linguas',False),
 '11':('Morfologia e fonética existentes, não síntese cantada','morfologia',False),
 '12':('Decifração experimental existente','decifracao',False),
 '13':('Mesa de tradução existente, sem probabilidades fabricadas','mesa_traducao',True),
 '14':('Memória e grafo existentes','memoria',False),
 '15':('Fábrica dedicada não comprovada',None,False),
 '16':('Digestor dedicado AI-ready não comprovado',None,False)}
from .r21_design import R21Design
from .r21_prepare_art import R21PrepareArt
from .r21_image_art import R21ImageArt
from .r21_readers_art import R21ReadersArt
from .r21_guide import R21Guide
from .r21_library_art import R21LibraryArt
from .r21_hubs_art import R21HubsArt
from .r21_home_art import R21HomeArt
from .r21_profiles import R21Profiles
from .r21_mining import R21Mining
from .r21_colors import R21Colors
from .r21_tabs import R21Tabs
from .r21_documents import R21Documents
from .r21_analysis import R21Analysis
class Workspace(R21Documents,R21Mining,R21Analysis,R21Profiles,R21HomeArt,R21HubsArt,R21LibraryArt,R21Guide,R21ReadersArt,R21ImageArt,R21PrepareArt,R21Design,R21Colors,R21Tabs,R19Flow,R19Hints,R19Book3D,R18Views,R15Views,R13Views,R11Views,R10Views,R9Views,ProjectPanel):
    def __init__(self,app,legacy):
        super().__init__(app,legacy);self.pending_box=False;self.edit_mode='mark';self.active='01';self.current_view='home';self.filter='Todos';self.offset=0;self.zoom=1;self.thumbrefs=[];self.croprefs=[];self.show_boxes=True
        app.bind('<Control-k>',self.command_palette,add='+')
        self.style_setup();self.project_state=ProjectState(app.lab.base.parent);self.page_metadata=PageMetadata(app.lab.base.parent);self.r15_motion=True;self.book_index=0;self.book_play=False;self.book_animating=False;self.book_timer=None;self.book_anim_timer=None;self.flow_mode='Livro'
    def style_setup(self):
        s=ttk.Style(self.app)
        for name,bg in [('W.TFrame',BG),('WCard.TFrame',CARD),('WNav.TFrame',CARD),('WInner.TFrame',CARD)]:s.configure(name,background=bg)
        s.configure('WCard.TFrame',relief='solid',borderwidth=1,bordercolor=LINE)
        s.configure('WSelected.TFrame',background='#dce8ff',relief='solid',borderwidth=2,bordercolor=BLUE)
        s.configure('W.TLabel',background=BG,foreground=TEXT,font=('Segoe UI',10))
        s.configure('WCard.TLabel',background=CARD,foreground=TEXT,font=('Segoe UI',10))
        s.configure('WMuted.TLabel',background=CARD,foreground=MUTED,font=('Segoe UI',9))
        s.configure('WTitle.TLabel',background=BG,foreground=TEXT,font=('Segoe UI Semibold',14))
        s.configure('WHead.TLabel',background=CARD,foreground=TEXT,font=('Segoe UI Semibold',12))
        s.configure('WNav.TButton',background=CARD,foreground=TEXT,padding=(7,3),anchor='w',borderwidth=0)
        s.configure('WActive.TButton',background=BLUE,foreground='#fff',padding=(7,3),anchor='w',borderwidth=0)
        s.map('WActive.TButton',background=[('active','#2354c5')],foreground=[('active','#fff')])
        s.configure('WPrimary.TButton',background=BLUE,foreground='#fff',padding=(12,8),font=('Segoe UI Semibold',10))
        s.map('WPrimary.TButton',background=[('active','#2354c5'),('disabled','#c6cdd9')],foreground=[('active','#fff')])
        s.configure('WButton.TButton',background=CARD,foreground=TEXT,padding=(9,6),bordercolor=LINE,borderwidth=1,relief='flat')
        s.map('WButton.TButton',background=[('disabled','#f1f3f7'),('pressed','#dfe9fc'),('active','#edf3ff')],foreground=[('disabled','#8490a2'),('active','#1748a3')],bordercolor=[('focus',BLUE),('active','#a9bce3')])
        s.configure('W.TNotebook',background=BG,borderwidth=0)
        s.configure('W.TNotebook.Tab',background='#e9eef7',foreground=TEXT,padding=(14,8),bordercolor=LINE)
        s.map('W.TNotebook.Tab',background=[('selected',CARD),('active','#dce8ff')],foreground=[('selected',BLUE),('active','#1748a3')])
        s.configure('W.Treeview',background=CARD,fieldbackground=CARD,foreground=TEXT,rowheight=27,borderwidth=0,font=('Segoe UI',10))
        s.configure('W.Treeview.Heading',background='#e9eef7',foreground=TEXT,font=('Segoe UI Semibold',10),padding=(5,7))
        s.map('W.Treeview',background=[('selected','#dae7ff')],foreground=[('selected','#183b86')])
        s.map('W.Treeview.Heading',background=[('active','#dbe6f9')])
        s.configure('W.Vertical.TScrollbar',background='#ccd8e9',troughcolor='#edf1f7',bordercolor='#edf1f7',arrowcolor=MUTED)
        self.configure(style='W.TFrame',padding=0)
    def _base_modern_header(self):
        s=ttk.Style(self.app)
        s.configure('Mast.TFrame',background=CARD);s.configure('Mast.TLabel',background=CARD,foreground=TEXT,font=('Segoe UI Semibold',23));s.configure('MastSub.TLabel',background=CARD,foreground=MUTED,font=('Segoe UI',9))
        for b,t in zip(self.app._frame_controls.winfo_children(),('−','□','Sair')):b.configure(text=t,width=4 if t!='Sair' else 6,style='WButton.TButton')
        self.app.configure(bg=BG)
        # Existing native header, no extra Windows title strip. Reference geometric blue mark.
        head=self.app._frame_controls.master;brand=next(w for w in head.winfo_children() if isinstance(w,ttk.Frame) and w is not self.app._frame_controls)
        for w in brand.winfo_children():
            if isinstance(w,ttk.Label) and w.cget('text')=='ESCRIBA':w.configure(font=('Segoe UI Semibold',22),foreground=TEXT)
            elif isinstance(w,ttk.Label):
                self.brand_sub=w;w.pack_forget()
        self.app.status.configure(style='W.TLabel',text='ESCRIBA • '+(self.proj.name if self.proj else 'Biblioteca de projetos')+' | Hipóteses separadas da origem')
        if not getattr(self,'brandmark',None):
            logo=tk.Canvas(brand,width=36,height=40,bg=CARD,highlightthickness=0)
            from .runtime_paths import icone
            icon_path=icone()
            if icon_path:
                with Image.open(icon_path) as im:
                    icon=im.convert('RGBA').resize((32,32),Image.Resampling.LANCZOS)
                logo._photo=ImageTk.PhotoImage(icon);logo.create_image(18,20,image=logo._photo)
            else:
                logo.create_text(18,20,text='E',fill=BLUE,font=('Segoe UI Semibold',18))
            logo.pack(side='left',before=brand.winfo_children()[0],padx=(0,6));self.brandmark=logo
        elif not self.brandmark.winfo_manager():self.brandmark.pack(side='left',before=next(w for w in brand.winfo_children() if isinstance(w,ttk.Label) and w.cget('text')=='ESCRIBA'),padx=(0,6))
    def inspector(self,body,width=290,padding=12,padx=(12,0)):
        # Persistent explicit scrollbar on inspector; never hides overflow controls.
        outer=ttk.Frame(body,style='WCard.TFrame',width=width)
        sibling=next((w for w in body.winfo_children() if w is not outer and w.winfo_manager()=='pack'),None)
        options=dict(side='right',fill='y',padx=padx)
        if sibling is not None:options['before']=sibling
        outer.pack(**options);outer.pack_propagate(False)
        y=ttk.Scrollbar(outer,orient='vertical',style='W.Vertical.TScrollbar');y.pack(side='right',fill='y')
        canvas=tk.Canvas(outer,bg=CARD,highlightthickness=0,yscrollcommand=y.set);canvas.pack(side='left',fill='both',expand=True);y.configure(command=canvas.yview)
        inner=ttk.Frame(canvas,padding=padding,style='WInner.TFrame')
        win=canvas.create_window(0,0,anchor='nw',window=inner)
        inner.bind('<Configure>',lambda e:canvas.configure(scrollregion=canvas.bbox('all')))
        canvas.bind('<Configure>',lambda e:canvas.itemconfigure(win,width=e.width))
        def wheel(e):
            canvas.yview_scroll(-int(e.delta/120),'units');return 'break'
        canvas.bind('<MouseWheel>',wheel);inner.bind('<MouseWheel>',wheel)
        self.inspector_canvas=canvas
        return inner
    def _base_shell(self,title,active='01'):
        if self.current_view=='book':self.book_stop()
        if self.current_view=='writing' and getattr(self,'writing_request',None):self.writing_request.set();self.writing_request=None
        self.clear();self.active=active;self.configure(style='W.TFrame',padding=0);self.modern_header()
        outer=ttk.Frame(self,style='W.TFrame');outer.pack(fill='both',expand=True)
        nav=ttk.Frame(outer,padding=(10,12),style='WNav.TFrame',width=231);nav.pack(side='left',fill='y');nav.pack_propagate(False)
        ttk.Label(nav,text='MESAS DO PROJETO',style='WMuted.TLabel').pack(anchor='w',pady=(0,8))
        self.nav_buttons={}
        navview=tk.Canvas(nav,bg=CARD,highlightthickness=0,width=205);navview.pack(side='left',fill='both',expand=True)
        ns=ttk.Scrollbar(nav,orient='vertical',command=navview.yview);ns.pack(side='right',fill='y');navview.configure(yscrollcommand=ns.set)
        inside=ttk.Frame(navview,style='WNav.TFrame');win=navview.create_window(0,0,anchor='nw',window=inside)
        inside.bind('<Configure>',lambda e:navview.configure(scrollregion=navview.bbox('all')))
        navview.bind('<Configure>',lambda e:navview.itemconfigure(win,width=e.width))
        def wheel(e):navview.yview_scroll(-int(e.delta/120),'units');return 'break'
        navview.bind('<MouseWheel>',wheel)
        for group,items in MENU:
            ttk.Label(inside,text=group,style='WMuted.TLabel',wraplength=208).pack(anchor='w',pady=(4,1))
            for label in items:
                n=label[:2]
                import textwrap
                display='\n'.join(textwrap.wrap(label.replace('Símbolo×Símbolo','Símbolo× Símbolo'),width=24,break_long_words=True))
                b=ttk.Button(inside,text=display,style='WActive.TButton' if n==active else 'WNav.TButton',command=lambda n=n:self.route(n))
                b.pack(fill='x',pady=0);b.bind('<MouseWheel>',wheel);self.nav_buttons[n]=b
        ttk.Button(inside,text='Funções técnicas existentes',style='WButton.TButton',command=self.technical_from_menu).pack(fill='x',pady=(6,0))
        ttk.Label(inside,text='Ctrl+K  •  localizar mesa',style='WMuted.TLabel').pack(anchor='w',pady=8)
        if active in self.nav_buttons:
            # Keep the selected menu item visible after navigating at short height.
            def reveal():
                if not navview.winfo_exists():return
                b=self.nav_buttons.get(active)
                if not b or not b.winfo_exists():return
                height=max(1,inside.winfo_height());y=b.winfo_y();visible=navview.winfo_height()
                if y+b.winfo_height()>visible:navview.yview_moveto(max(0,(y+b.winfo_height()-visible+12)/height))
            navview.after_idle(reveal)
        nav.pack_forget()
        content=ttk.Frame(outer,style='W.TFrame',padding=(14,12));content.pack(side='left',fill='both',expand=True)
        self.modebar(content,'Extração' if active=='03' else self.flow_mode)
        top=ttk.Frame(content,style='W.TFrame');top.pack(fill='x',pady=(4,8))
        ttk.Label(top,text=title,style='WTitle.TLabel',font=('Segoe UI Semibold',14),wraplength=900).pack(side='left',anchor='w',fill='x',expand=True)
        ttk.Label(top,text=self.proj.name if self.proj else 'Documentos',style='W.TLabel',foreground=TEXT).pack(side='right',padx=(8,0))
        return content
    def clear(self):
        self.page_pulse_stop();self.page_meta_editing=False;super().clear()
    def dirty(self):
        if getattr(self,'current_view','')=='r21_book_create' and getattr(self,'r21_book_dirty',False):return True
        if getattr(self,'current_view','')=='hints19' and self.h19_dirty():return True
        if getattr(self,'current_view','')=='digitize' and self.d18_has_unsaved():return True
        if getattr(self,'page_meta_editing',False) and self.page_meta_dirty():return True
        if getattr(self,'current_view','')=='writing' and getattr(self,'writing_dirty',False):return True
        if getattr(self,'current_view','')=='translation' and getattr(self,'trans_hyp',None) and self.trans_hyp.winfo_exists() and self.trans_hyp.get('1.0','end').strip():return True
        if getattr(self,'current_view','')=='sung_language' and getattr(self,'phone_hyp',None) and self.phone_hyp.winfo_exists() and self.phone_hyp.get().strip():return True
        if getattr(self,'current_view','')=='factory' and getattr(self,'factory_dirty',False):return True
        if getattr(self,'current_view','')=='structure' and getattr(self,'struct_note',None) and self.struct_note.winfo_exists():
            if self.struct_note.get('1.0','end').strip() or self.struct_poly or (self.struct_pick and self.struct_pick.get('manual')):return True
        if getattr(self,'current_view','')=='teaching' and getattr(self,'teach_note',None) and self.teach_note.winfo_exists() and self.teach_note.get('1.0','end').strip():return True
        return bool(getattr(self,'pending_box',False)) or super().dirty()
    def safe_leave(self):
        if getattr(self,'current_view','')=='tabs3d' and not self.r21_tabs_can_leave():return False
        if self.dirty():
            target=next((w for w in (getattr(self,'struct_status',None),getattr(self,'teach_status',None),getattr(self,'factory_status',None),getattr(self,'trans_status',None),getattr(self,'phone_status',None),getattr(self,'writing_status',None),getattr(self,'page_preview_status',None),getattr(self,'history',None)) if w and w.winfo_exists()),None)
            if target:target.configure(text='Rascunho pendente. Registre ou limpe o texto antes de sair.')
            return False
        return True
    def home(self):
        return self.project_home()
    def legacy_home(self):
        if not self.safe_leave():return
        self.app._project_technical=False
        for w in self.app._project_legacy_header:w.pack_forget()
        for w in self.legacy:w.pack_forget()
        self.pack(fill='both',expand=True,before=self.app.status);self.current_view='home';self.proj=None
        c=self.shell('BIBLIOTECA DE PROJETOS',active='')
        ttk.Label(c,text='Abra seu livro e continue da etapa registrada. Sem duplicar o acervo ou reprocessar automaticamente.',style='W.TLabel',wraplength=720).pack(anchor='w',pady=(0,14))
        grid=ttk.Frame(c,style='W.TFrame');grid.pack(fill='both',expand=True)
        self.cards={}
        for i,(ident,pr) in enumerate(self.catalog.list().items()):
            card=ttk.Frame(grid,padding=18,style='WCard.TFrame');card.grid(row=i//3,column=i%3,sticky='nw',padx=6,pady=7)
            book=tk.Canvas(card,width=72,height=86,bg=CARD,highlightthickness=0);book.pack(side='left',padx=(0,12))
            book.create_rectangle(10,5,60,80,fill='#2853a5',outline='#142e67',width=2)
            book.create_rectangle(15,8,19,77,fill='#d6e6fa',outline='')
            book.create_line(27,22,48,22,fill='#d9e7fd',width=2);book.create_line(27,30,48,30,fill='#d9e7fd',width=2)
            info=ttk.Frame(card,style='WInner.TFrame');info.pack(side='left')
            ttk.Label(info,text=pr['name'],style='WHead.TLabel',wraplength=190).pack(anchor='w')
            ttk.Label(info,text='Índice existente' if pr['ready'] else 'Falta processar',style='WMuted.TLabel').pack(anchor='w',pady=6)
            b=ttk.Button(info,text='Abrir projeto',style='WPrimary.TButton',command=lambda k=ident:self.open(k));b.pack(anchor='w');self.cards[ident]=b
        ttk.Button(c,text='+ Novo livro',style='WButton.TButton',command=self.new).pack(anchor='w',pady=8)
        ttk.Button(c,text='Desenhar imagem avulsa',style='WButton.TButton',command=self.standalone_drawing).pack(anchor='w')
    def standalone_drawing(self):
        from .desenho_avulso import escolher
        self.app.safe(lambda:escolher(self.app,self.app.lab.base.parent/'mesas'/'desenho_manual'))
    def open(self,ident):
        if not self.safe_leave():return
        try:project=self.catalog.open(ident);rows=project.pages()
        except (ValueError,OSError,TypeError,KeyError) as e:messagebox.showerror('Projeto',str(e),parent=self.app);return
        self.proj=project;self.rows=[self.page_metadata.decorate(project.namespace,r) for r in rows];self.last_decipher=None
        state=self.project_state.load(project.namespace);self.book_index=next((i for i,r in enumerate(rows) if r['id']==state.get('page_id')),0)
        self.filter='Todos';self.offset=0;self.mode_book()
    def gallery(self):
        if not self.proj or not self.safe_leave():return
        self.current_view='gallery';self.thumbrefs=[]
        c=self.shell('DOCUMENTO & ACERVO — INDEXAÇÃO DE PÁGINAS',active='01')
        body=ttk.Frame(c,style='W.TFrame');body.pack(fill='both',expand=True)
        self.page_preview_panel(body,245)
        main=ttk.Frame(body,style='W.TFrame');main.pack(side='left',fill='both',expand=True)
        side=self.inspector(body,245,10,(8,0))
        ttk.Label(side,text='IMPORTAR & ACERVO',style='WHead.TLabel').pack(anchor='w')
        ttk.Label(side,text=self.proj.name,style='WCard.TLabel',wraplength=220).pack(anchor='w',pady=(10,8))
        pending=sum(self.pending(r) for r in self.rows)
        for t,v in [('Faces/páginas indexadas',len(self.rows)),('Com marcações',len(self.rows)-pending),('Para conferir',pending)]:
            ttk.Label(side,text=t,style='WMuted.TLabel').pack(anchor='w');ttk.Label(side,text=str(v),style='WHead.TLabel').pack(anchor='w',pady=(0,6))
        ttk.Separator(side).pack(fill='x',pady=10)
        ttk.Label(side,text='Ações técnicas existentes',style='WHead.TLabel',wraplength=210).pack(anchor='w')
        ttk.Button(side,text='Importar fotos (livro local)',style='WButton.TButton',command=lambda:self.native('importar',True)).pack(fill='x',pady=6)
        ttk.Button(side,text='Abrir investigação',style='WPrimary.TButton',command=lambda:self.native('retroativo',False)).pack(fill='x')
        ttk.Button(side,text='Mesas técnicas existentes',style='WButton.TButton',command=self.technical).pack(fill='x',pady=5)
        ttk.Label(side,text='Não iniciamos processamento sem pedido. Confira os candidatos e a origem antes de concluir.',style='WMuted.TLabel',wraplength=215).pack(anchor='w',pady=10)
        filters=ttk.Frame(main,style='W.TFrame');filters.pack(fill='x')
        for label in ('Todos','Marcações disponíveis','Pendentes'):
            ttk.Button(filters,text=label,style='WActive.TButton' if label==self.filter else 'WButton.TButton',command=lambda v=label:self.change_filter(v)).pack(side='left',padx=2)
        ttk.Label(main,text='Buscar fólio por ID ou número',style='W.TLabel').pack(anchor='w',pady=(5,0))
        self.query=tk.StringVar();e=ttk.Entry(main,textvariable=self.query);e.pack(fill='x',pady=8);e.bind('<KeyRelease>',lambda e:self.gallery_cards(reset=True))
        gridhost=ttk.Frame(main,style='W.TFrame');gridhost.pack(side='top',fill='both',expand=True)
        self.gallery_canvas=tk.Canvas(gridhost,bg=BG,highlightthickness=0);self.gallery_canvas.pack(side='left',fill='both',expand=True)
        sy=ttk.Scrollbar(gridhost,orient='vertical',command=self.gallery_canvas.yview);sy.pack(side='right',fill='y');self.gallery_canvas.configure(yscrollcommand=sy.set)
        self.grid_cards=ttk.Frame(self.gallery_canvas,style='W.TFrame');gw=self.gallery_canvas.create_window(0,0,anchor='nw',window=self.grid_cards)
        self.grid_cards.bind('<Configure>',lambda e:self.gallery_canvas.configure(scrollregion=self.gallery_canvas.bbox('all')))
        self.gallery_canvas.bind('<Configure>',lambda e:self.gallery_canvas.itemconfigure(gw,width=e.width))
        self.gallery_canvas.bind('<MouseWheel>',lambda e:self.gallery_canvas.yview_scroll(-int(e.delta/120),'units'))
        pagebar=ttk.Frame(main,style='W.TFrame');pagebar.pack(fill='x')
        ttk.Button(pagebar,text='‹ Anterior',style='WButton.TButton',command=lambda:self.change_offset(-12)).pack(side='left')
        self.gallery_status=ttk.Label(pagebar,style='W.TLabel');self.gallery_status.pack(side='left',padx=8)
        ttk.Button(pagebar,text='Próxima ›',style='WButton.TButton',command=lambda:self.change_offset(12)).pack(side='right')
        status=ttk.Frame(main,padding=12,style='WCard.TFrame');status.pack(fill='x',pady=(12,0))
        ttk.Label(status,text='VÍDEO & FOTOGRAFIAS — origem preservada',style='WHead.TLabel').pack(anchor='w')
        ttk.Label(status,text='Linha do tempo indispon\u00edvel neste \u00edndice.',style='WMuted.TLabel',wraplength=300).pack(anchor='w',pady=5)
        gridhost.pack_forget();pagebar.pack_configure(side='bottom');status.pack_configure(side='bottom');gridhost.pack(fill='both',expand=True)
        self.gallery_cards()
    @staticmethod
    def pending(row):return 'Falta' in row['state'] or 'falta' in row['state']
    def change_filter(self,v):self.filter=v;self.offset=0;self.gallery()
    def change_offset(self,d):self.offset=max(0,self.offset+d);self.gallery_cards()
    def gallery_cards(self,reset=False):
        if reset:self.offset=0
        self.thumbrefs=[]
        for w in self.grid_cards.winfo_children():w.destroy()
        query=self.query.get().casefold().strip();rows=[r for r in self.rows if query in (r['name']+' '+r['id']+' '+r.get('description','')).casefold() and (self.filter=='Todos' or self.pending(r)==(self.filter=='Pendentes'))]
        if self.offset>=len(rows):self.offset=max(0,((len(rows)-1)//12)*12)
        self.page_cards={};self.page_card_frames={}
        cols=3 if self.app.winfo_width()>=1600 else 2
        for col in range(cols):self.grid_cards.columnconfigure(col,weight=1,uniform='cards')
        for i,row in enumerate(rows[self.offset:self.offset+12]):
            card=ttk.Frame(self.grid_cards,padding=8,style='WCard.TFrame');card.grid(row=i//cols,column=i%cols,padx=5,pady=5,sticky='nsew');self.page_card_frames[row['id']]=card
            try:
                src=self.proj.page(row)
                with Image.open(src['path']) as picture:
                    im=ImageOps.exif_transpose(picture).convert('RGB');im.thumbnail((72,92));photo=ImageTk.PhotoImage(im)
                self.thumbrefs.append(photo);ttk.Label(card,image=photo,style='WCard.TLabel').pack(side='left',padx=(0,8))
            except (OSError,ValueError,TypeError,KeyError):ttk.Label(card,text='Sem imagem',style='WMuted.TLabel').pack(side='left')
            stack=ttk.Frame(card,style='WInner.TFrame');stack.pack(side='left',fill='both',expand=True)
            ttk.Label(stack,text=row['name'],style='WCard.TLabel',wraplength=132).pack(anchor='w')
            ttk.Label(stack,text='Pendente' if self.pending(row) else 'Marcações disponíveis',style='WMuted.TLabel',foreground=AMBER if self.pending(row) else GREEN,wraplength=130).pack(anchor='w',pady=4)
            b=ttk.Button(stack,text='Selecionar',style='WButton.TButton',command=lambda row=row:self.page_preview_select(row));b.pack(anchor='w');self.page_cards[row['id']]=b
            for w in (card,stack,*card.winfo_children(),*stack.winfo_children()):
                if w is b:continue
                w.bind('<Button-1>',lambda e,row=row:self.page_preview_select(row))
                w.bind('<Double-Button-1>',lambda e,row=row:self.page_edit(row))
        self.page_selection_style();self.gallery_canvas.yview_moveto(0)
        self.gallery_status.configure(text=f'{min(self.offset+1,len(rows))}–{min(self.offset+12,len(rows))} de {len(rows)}')
    def route(self,n):
        if not self.safe_leave():return
        if not self.proj:
            messagebox.showinfo('Projetos','Abra primeiro um projeto.',parent=self.app);return
        self.book_stop();self.flow_mode='Mineração' if n not in ('11','12','13') else 'Tradução'
        if n=='15':self.factory();return
        if n=='16':self.digestor();return
        if not self.proj:
            messagebox.showinfo('Projetos','Abra um projeto antes de escolher uma mesa.',parent=self.app);return
        if n=='01':self.gallery();return
        if n=='02':self.improve();return
        if n=='03':self.structure();return
        if n=='04':
            if self.rows:self.teaching();return
            messagebox.showinfo('Ensino','Nenhuma página indexada para revisar.',parent=self.app);return
        if n=='06':self.cross();return
        if n=='14':self.graph();return
        if n=='08':self.composition();return
        if n=='09':self.repetitions();return
        if n=='10':self.library_languages();return
        if n=='11':self.sung_language();return
        if n=='12':self.decipher();return
        if n=='13':self.translation();return
        if n in ('05','07'):self.atlas(n);return
        self.current_view='route'
        title=next(t for _,g in MENU for t in g if t[:2]==n)
        c=self.shell(title.upper(),n)
        info=ttk.Frame(c,padding=20,style='WCard.TFrame');info.pack(fill='x')
        label,method,local=NATIVE[n]
        ttk.Label(info,text=label,style='WHead.TLabel').pack(anchor='w')
        if method:
            ttk.Label(info,text='A função técnica já existe. A reprodução visual desta bancada ainda não foi homologada.',style='WMuted.TLabel',wraplength=720).pack(anchor='w',pady=8)
            ttk.Button(info,text='Abrir função existente',style='WPrimary.TButton',command=lambda:self.native(method,local)).pack(anchor='w')
        else:
            ttk.Label(info,text='Em desenvolvimento • motor e exportação ainda precisam de validação nativa.',style='WMuted.TLabel').pack(anchor='w',pady=8)
    def native(self,method,local=False):
        if not self.safe_leave():return
        if local and self.proj.ident=='@acervo':
            messagebox.showinfo('Contexto necessário','Esta função legada exige um livro local com páginas processadas. O acervo pesquisado não será convertido ou alterado automaticamente.',parent=self.app);return
        page=self.row
        self.technical()
        if not self.app._project_technical:return
        if page and self.app.b and page['id'] in getattr(self.app,'pids',[]):
            self.app.pages.selection_clear(0,'end');self.app.pages.selection_set(self.app.pids.index(page['id']));self.app.selpage()
        if page and self.app.modo_auto and 'index' in page and page['index']<self.app.pages.size():
            self.app.pages.selection_clear(0,'end');self.app.pages.selection_set(page['index']);self.app.selpage()
        getattr(self.app,method)()
    def technical_from_menu(self):
        if not self.proj:
            messagebox.showinfo('Projeto','Abra primeiro um projeto da biblioteca.',parent=self.app);return
        self.technical()
    def technical(self):
        if not self.safe_leave():return
        from .tema import aplicar
        aplicar(self.app)
        if getattr(self,'brandmark',None):self.brandmark.pack_forget()
        if getattr(self,'brand_sub',None):self.brand_sub.pack(anchor='w')
        self.app.status.configure(style='TLabel')
        for b,t in zip(self.app._frame_controls.winfo_children(),('Minimizar','Maximizar / restaurar','Sair do ESCRIBA')):b.configure(text=t,width=0,style='TButton')
        super().technical()
    def command_palette(self,e=None):
        if not self.winfo_ismapped():return
        w=tk.Toplevel(self.app);w.title('Localizar mesa');w.geometry('430x460');w.transient(self.app);head=ttk.Frame(w);head.pack(fill='x')
        lab=ttk.Label(head,text='Localizar mesa');lab.pack(side='left')
        from .frameless import install
        install(w,head,(lab,),compact=True)
        q=tk.StringVar();en=ttk.Entry(w,textvariable=q);en.pack(fill='x',padx=8,pady=8);box=tk.Listbox(w,exportselection=False);box.pack(fill='both',expand=True,padx=8)
        items=[t for _,group in MENU for t in group]
        def update(*_):
            box.delete(0,'end')
            for t in items:
                if q.get().casefold() in t.casefold():box.insert('end',t)
        def go(*_):
            if box.curselection():n=box.get(box.curselection()[0])[:2];w.destroy();self.route(n)
        q.trace_add('write',update);update();en.focus_set();box.bind('<Double-Button-1>',go);box.bind('<Return>',go);ttk.Button(w,text='Abrir',command=go).pack(pady=8)

    def review(self,row):
        if not self.safe_leave():return
        self.book_stop();self.flow_mode='Revisão';self.book_index=self.rows.index(row);self.remember_mode('Revisão')
        self.current_view='review';self.zoom=1;self.show_boxes=True;self.edit_mode='mark';self.pending_box=False
        c=self.shell('REVISÃO & AJUSTE FINO — MARCAÇÕES DA PÁGINA',active='04')
        body=ttk.Panedwindow(c,orient='horizontal');body.pack(fill='both',expand=True)
        # Four columns: canonical left nav plus list, document/crop, inspector.
        l=ttk.Frame(body,padding=10,style='WCard.TFrame');m=ttk.Frame(body,padding=8,style='WCard.TFrame');r_outer=ttk.Frame(body,style='WCard.TFrame',width=236)
        body.add(l,weight=2);body.add(m,weight=5);body.add(r_outer,weight=3)
        review_scroll=ttk.Scrollbar(r_outer,orient='vertical',style='W.Vertical.TScrollbar');review_scroll.pack(side='right',fill='y')
        self.review_inspector_canvas=tk.Canvas(r_outer,width=218,bg=CARD,highlightthickness=0,yscrollcommand=review_scroll.set);self.review_inspector_canvas.pack(side='left',fill='both',expand=True);review_scroll.configure(command=self.review_inspector_canvas.yview)
        r=ttk.Frame(self.review_inspector_canvas,padding=10,style='WInner.TFrame');rw=self.review_inspector_canvas.create_window(0,0,anchor='nw',window=r)
        r.bind('<Configure>',lambda e:self.review_inspector_canvas.configure(scrollregion=self.review_inspector_canvas.bbox('all')))
        def resize_review_inspector(e):
            self.review_inspector_canvas.itemconfigure(rw,width=e.width)
            for w in r.winfo_children():
                if isinstance(w,ttk.Label) and int(w.cget('wraplength') or 0)>0:w.configure(wraplength=max(80,e.width-24))
        self.review_inspector_canvas.bind('<Configure>',resize_review_inspector)
        def wheel_review(e):
            self.review_inspector_canvas.yview_scroll(-int(e.delta/120),'units');return 'break'
        self.review_inspector_canvas.bind('<MouseWheel>',wheel_review);r.bind('<MouseWheel>',wheel_review)
        ttk.Label(l,text='PÁGINAS',style='WHead.TLabel').pack(anchor='w')
        self.pages=tk.Listbox(l,width=20,height=5,exportselection=False,bg='#f5f7fb',fg=TEXT,selectbackground=BLUE);self.pages.pack(fill='x')
        page_scroll=ttk.Scrollbar(l,orient='horizontal',command=self.pages.xview);page_scroll.pack(fill='x');self.pages.configure(xscrollcommand=page_scroll.set)
        for p in self.rows:self.pages.insert('end',self.row_text(p))
        self.pages.bind('<<ListboxSelect>>',self.select_page)
        ttk.Button(l,text='‹ Acervo',style='WButton.TButton',command=self.gallery).pack(fill='x',pady=(4,12))
        self.symbol_count=ttk.Label(l,text='SINAIS DETECTADOS',style='WHead.TLabel',wraplength=155);self.symbol_count.pack(anchor='w',fill='x')
        self.symbols=tk.Listbox(l,height=10,width=20,exportselection=False,bg='#f5f7fb',fg=TEXT,selectbackground=BLUE);self.symbols.pack(fill='both',expand=True,pady=8);self.symbols.bind('<<ListboxSelect>>',self.select_symbol)
        ttk.Label(l,text='Candidatos não são significados verificados.',style='WMuted.TLabel',wraplength=170).pack(anchor='w')
        self.pagelabel=ttk.Label(m,text='Selecione uma página',style='WHead.TLabel',wraplength=360);self.pagelabel.pack(anchor='w',fill='x')
        toolbar=ttk.Frame(m,style='WInner.TFrame');toolbar.pack(fill='x',pady=6)
        ttk.Button(toolbar,text='−',style='WButton.TButton',width=3,command=lambda:self.adjust_zoom(.8)).pack(side='left')
        self.zoom_label=ttk.Label(toolbar,text='100%',style='WCard.TLabel',width=6,anchor='center');self.zoom_label.pack(side='left',padx=4)
        ttk.Button(toolbar,text='+',style='WButton.TButton',width=3,command=lambda:self.adjust_zoom(1.25)).pack(side='left')
        ttk.Button(toolbar,text='Enquadrar',style='WButton.TButton',command=self.fit).pack(side='left',padx=2)
        ttk.Button(toolbar,text='Caixas',style='WButton.TButton',command=self.toggle_boxes).pack(side='left',padx=2)
        ttk.Button(toolbar,text='Ajustar caixa',style='WButton.TButton',command=self.adjust_mode).pack(side='left',padx=2)
        ttk.Label(m,text='Clique em um sinal. Arraste sobre a origem para apontar marcação ausente.',style='WMuted.TLabel',wraplength=390).pack(anchor='w',pady=4)
        cf=ttk.Frame(m,style='WInner.TFrame');cf.pack(fill='both',expand=True)
        self.canvas=tk.Canvas(cf,bg='#e8edf4',highlightthickness=0);self.canvas.pack(side='left',fill='both',expand=True)
        v=ttk.Scrollbar(cf,orient='vertical',command=self.canvas.yview);v.pack(side='right',fill='y');self.canvas.configure(yscrollcommand=v.set)
        h=ttk.Scrollbar(m,orient='horizontal',command=self.canvas.xview);h.pack(fill='x');self.canvas.configure(xscrollcommand=h.set)
        self.canvas.bind('<ButtonPress-1>',self.down);self.canvas.bind('<ButtonRelease-1>',self.up);self.canvas.bind('<Configure>',self.resize)
        compare=ttk.Frame(m,style='WCard.TFrame');compare.pack(fill='x',pady=(8,0))
        ttk.Label(compare,text='RECORTE DA ORIGEM',style='WHead.TLabel').pack(anchor='w')
        self.crop_preview=ttk.Label(compare,text='Selecione um sinal',style='WMuted.TLabel');self.crop_preview.pack(side='left',padx=8)
        self.corrected_preview=ttk.Label(compare,text='',style='WMuted.TLabel');self.corrected_preview.pack(side='left',padx=8)
        self.crop_status=ttk.Label(compare,text='Sem refinamento automático aplicado.',style='WMuted.TLabel',wraplength=370);self.crop_status.pack(anchor='w')
        ttk.Label(r,text='AJUSTE FINO & ENSINO',style='WHead.TLabel',wraplength=215).pack(anchor='w')
        self.metadata=ttk.Label(r,text='Origem: não selecionada',style='WMuted.TLabel',wraplength=208);self.metadata.pack(anchor='w',pady=7)
        ttk.Separator(r).pack(fill='x',pady=6)
        self.selected=ttk.Label(r,text='Selecione uma marcação ou trace uma caixa na imagem.',style='WCard.TLabel',wraplength=208);self.selected.pack(anchor='w',pady=6)
        self.decision=ttk.Combobox(r,state='readonly',values=('Aceitar marcação','Corrigir marcação','Indeterminado','Marcação ausente'),width=24);self.decision.set('Indeterminado');self.decision.pack(fill='x')
        ttk.Label(r,text='Feedback da revisão',style='WMuted.TLabel').pack(anchor='w',pady=(8,2))
        self.note=tk.Text(r,height=3,width=25,wrap='word',bg='#f5f7fb',fg=TEXT,insertbackground=TEXT,highlightthickness=1,highlightbackground=LINE);self.note.pack(fill='x')
        self.savebutton=ttk.Button(r,text='Salvar feedback',style='WPrimary.TButton',command=self.save,state='disabled');self.savebutton.pack(fill='x',pady=(8,4))
        ttk.Button(r,text='Próximo símbolo pendente',style='WButton.TButton',command=self.next_symbol).pack(fill='x',pady=3)
        ttk.Button(r,text='Próxima página',style='WButton.TButton',command=self.next_page).pack(fill='x',pady=3)
        ttk.Button(r,text='Identificar página',style='WButton.TButton',command=self.label_page).pack(fill='x',pady=3)
        ttk.Button(r,text='Comparar exemplos',style='WButton.TButton',command=self.teaching).pack(fill='x',pady=3)
        ttk.Button(r,text='Limpar rascunho',style='WButton.TButton',command=self.clear_draft).pack(fill='x',pady=3)
        ttk.Separator(r).pack(fill='x',pady=8)
        self.history=ttk.Label(r,text='Sem revisão registrada',style='WCard.TLabel',wraplength=210);self.history.pack(anchor='w',pady=6)
        self.histlist=tk.Listbox(r,height=3,width=24,exportselection=False,bg='#f5f7fb',fg=TEXT,selectbackground=BLUE);self.histlist.pack(fill='both',expand=True);self.histlist.bind('<<ListboxSelect>>',self.show_event)
        ttk.Label(r,text='Aprendizado: feedback armazenado. Treino e reaplicação ainda não homologados.',style='WMuted.TLabel',wraplength=205).pack(anchor='w',pady=6)
        self.pages.selection_set(self.rows.index(row));self.select_page()
    def select_page(self,e=None):
        super().select_page(e)
        if getattr(self,'source',None):
            self.symbol_count.configure(text=f'SINAIS DETECTADOS ({len(self.source["symbols"])})')
            self.metadata.configure(text='Origem: fotografia preservada\nSHA: '+self.source['sha'][:12]+'…\nEstado: '+self.row['state'])
            self.crop_preview.configure(text='Selecione um sinal',image='');self.corrected_preview.configure(text='',image='');self.crop_status.configure(text='Sem refinamento automático aplicado.')
    def adjust_zoom(self,f):
        self.zoom=max(.5,min(4,self.zoom*f));self.zoom_label.configure(text=f'{round(self.zoom*100)}%');self.render()
    def fit(self):
        self.zoom=1;self.zoom_label.configure(text='100%');self.render()
    def toggle_boxes(self):
        self.show_boxes=not self.show_boxes;self.render()
    def render(self):
        if not self.source or self.raw is None:return
        cw=max(60,self.canvas.winfo_width());ch=max(60,self.canvas.winfo_height())
        w,h=self.raw.size;ratio=min((cw-12)/w,(ch-12)/h)*self.zoom
        ratio=min(ratio,5);im=self.raw.resize((max(1,int(w*ratio)),max(1,int(h*ratio))),Image.Resampling.LANCZOS)
        self.photo=ImageTk.PhotoImage(im);self.canvas.delete('all');w,h=im.size
        self.origin=(max(0,(cw-w)//2),max(0,(ch-h)//2));ox,oy=self.origin
        self.canvas.create_image(ox,oy,anchor='nw',image=self.photo);self.canvas.configure(scrollregion=(0,0,max(cw,w),max(ch,h)))
        if self.show_boxes:
            for s in self.source['symbols']:
                if s['box']:
                    b=s['box'];self.canvas.create_rectangle(ox+b[0]*w,oy+b[1]*h,ox+b[2]*w,oy+b[3]*h,outline='#159b82' if s['status']=='Candidato' else '#db784b',width=2)
        if self.pick and self.pick.get('box'):
            b=self.pick['box'];self.canvas.create_rectangle(ox+b[0]*w,oy+b[1]*h,ox+b[2]*w,oy+b[3]*h,outline=BLUE,width=3)
    def point(self,e):
        if not self.photo:return None
        ox,oy=self.origin
        x=(self.canvas.canvasx(e.x)-ox)/self.photo.width();y=(self.canvas.canvasy(e.y)-oy)/self.photo.height()
        return (x,y) if 0<=x<=1 and 0<=y<=1 else None
    def adjust_mode(self):
        if not self.pick or not validbox(self.pick.get('box')) or self.pick['id'].startswith('manual:'):
            self.selected.configure(text='Selecione primeiro uma caixa candidata.');return
        self.edit_mode='adjust';self.selected.configure(text='Ajustar caixa: arraste o novo contorno. A original será preservada.')
    def up(self,e):
        a=self.start;b=self.point(e)
        if self.edit_mode=='adjust' and a and b and self.pick and self.source:
            self.start=None;x1,y1=map(min,zip(a,b));x2,y2=map(max,zip(a,b))
            if x2-x1>.012 and y2-y1>.012:
                old=self.pick.get('original_box',self.pick['box'])
                self.pick={**self.pick,'original_box':old,'box':[x1,y1,x2,y2],'status':'Ajuste manual candidato'}
                self.pending_box=True;self.edit_mode='mark';self.decision.set('Corrigir marcação');self.selected.configure(text='Caixa ajustada • original preservada');self.render();self.update_crop();return
        super().up(e)
        if self.pick and self.pick.get('id','').startswith('manual:'):self.pending_box=True
        self.update_crop()
    def clear_draft(self):
        self.pending_box=False;self.edit_mode='mark';self.note.delete('1.0','end');self.pick=None;self.symbols.selection_clear(0,'end')
        self.selected.configure(text='Selecione uma marcação.');self.crop_preview.configure(image='',text='Selecione um sinal');self.corrected_preview.configure(image='',text='');self.render()
    def save(self):
        if not self.source or not self.row:return
        try:
            self.ledger.save(self.proj.namespace,self.row['id'],self.source,self.pick,self.decision.get(),self.note.get('1.0','end').strip())
            self.pending_box=False;self.note.delete('1.0','end');self.history_update()
        except (OSError,ValueError) as e:messagebox.showerror('Revisão',str(e),parent=self.app)
    def select_symbol(self,e=None):
        if self.pending_box:
            self.selected.configure(text='Registre ou limpe a caixa ajustada antes de trocar de sinal.');return
        super().select_symbol(e);self.update_crop()
    def update_crop(self):
        if not self.pick or not validbox(self.pick.get('box')) or self.raw is None:return
        w,h=self.raw.size;b=self.pick['box'];crop=self.raw.crop(tuple(round(v*(w if i%2==0 else h)) for i,v in enumerate(b)))
        crop.thumbnail((180,100));self.crop_img=ImageTk.PhotoImage(crop)
        self.crop_preview.configure(image=self.crop_img,text='')
        if validbox(self.pick.get('original_box')):
            b=self.pick['original_box'];before=self.raw.crop(tuple(round(v*(w if i%2==0 else h)) for i,v in enumerate(b)));before.thumbnail((145,100))
            self.before_img=ImageTk.PhotoImage(before);self.crop_preview.configure(image=self.before_img,text='');self.corrected_preview.configure(image=self.crop_img,text='')
            self.crop_status.configure(text='Esquerda: caixa original • direita: caixa ajustada. Sem alteração de pixels.')
        else:
            self.corrected_preview.configure(image='',text='');self.crop_status.configure(text='Recorte da caixa selecionada • origem intacta')
    def label_page(self):
        if not self.source or not self.row or not self.safe_leave():return
        val=simpledialog.askstring('Identificar página','Rótulo observado ou candidato. Não confirma nem mescla faces.',parent=self.app)
        if val and val.strip():
            try:self.ledger.save(self.proj.namespace,self.row['id'],self.source,None,'Rótulo de página',val.strip()[:100]);self.history_update()
            except (ValueError,OSError) as e:messagebox.showerror('Rótulo',str(e),parent=self.app)
    def next_symbol(self):
        if not self.safe_leave() or not self.source:return
        done={r.get('symbol',{}).get('id') for r in self.events if isinstance(r.get('symbol'),dict) and r.get('decision') in ('Aceitar marcação','Corrigir marcação')}
        for i,s in enumerate(self.source['symbols']):
            if s['id'] not in done:
                self.symbols.selection_clear(0,'end');self.symbols.selection_set(i);self.symbols.see(i);self.select_symbol();return
        self.history.configure(text='Não há outros candidatos sem feedback nesta página.')
    def next_page(self):
        if not self.safe_leave():return
        if self.row in self.rows and self.rows.index(self.row)+1<len(self.rows):
            self.pages.selection_clear(0,'end');self.pages.selection_set(self.rows.index(self.row)+1);self.select_page()
    def atlas_legacy(self,n='05'):
        if not self.safe_leave():return
        self.current_view='atlas';self.croprefs=[]
        c=self.shell('LÉXICO & GRUPOS — ATLAS VISUAL',active=n)
        book=getattr(self.proj,'book',None)
        if not book:
            ttk.Label(c,text='Atlas do livro local disponível na mesa técnica existente.',style='W.TLabel').pack(anchor='w')
            ttk.Button(c,text='Abrir atlas técnico',style='WPrimary.TButton',command=lambda:self.native('atlas_visual',False)).pack(anchor='w',pady=10);return
        body=ttk.Frame(c,style='W.TFrame');body.pack(fill='both',expand=True)
        side=ttk.Frame(body,padding=10,style='WCard.TFrame');side.pack(side='left',fill='y')
        main=ttk.Frame(body,style='W.TFrame',padding=10);main.pack(side='left',fill='both',expand=True)
        inspect=ttk.Frame(body,padding=12,style='WCard.TFrame',width=214);inspect.pack(side='right',fill='y');inspect.pack_propagate(False)
        ttk.Label(side,text='GRUPOS DE SÍMBOLOS',style='WHead.TLabel').pack(anchor='w')
        groups=sorted(book.ocorrencias,key=lambda k:(-len(book.ocorrencias[k]),k))
        self.atlas_list=tk.Listbox(side,width=21,exportselection=False,bg='#f5f7fb',fg=TEXT,selectbackground=BLUE);self.atlas_list.pack(fill='both',expand=True,pady=8)
        for g in groups:self.atlas_list.insert('end',f'{g} • {len(book.ocorrencias[g])} oc.')
        self.atlas_title=ttk.Label(main,text='Selecione um grupo',style='WTitle.TLabel');self.atlas_title.pack(anchor='w')
        self.atlas_grid=ttk.Frame(main,style='W.TFrame');self.atlas_grid.pack(fill='both',expand=True,pady=8)
        self.atlas_detail=ttk.Label(inspect,text='INSPEÇÃO DO GRUPO',style='WHead.TLabel',wraplength=190);self.atlas_detail.pack(anchor='w')
        ttk.Label(inspect,text='Ocorrências do índice existente. Similaridade/confiança não inferidas nesta visão.',style='WMuted.TLabel',wraplength=188).pack(anchor='w',pady=8)
        ttk.Button(inspect,text='Revisão por página',style='WPrimary.TButton',command=lambda:self.review(self.rows[0]) if self.rows else None).pack(fill='x',pady=6)
        self.atlas_offset=0;self.atlas_group=None;self.atlas_items={}
        pg=ttk.Frame(main,style='W.TFrame');pg.pack(fill='x')
        ttk.Button(pg,text='‹ Anterior',style='WButton.TButton',command=lambda:self.atlas_shift(-12)).pack(side='left')
        self.atlas_status=ttk.Label(pg,style='W.TLabel');self.atlas_status.pack(side='left',padx=6)
        ttk.Button(pg,text='Próxima ›',style='WButton.TButton',command=lambda:self.atlas_shift(12)).pack(side='right')
        def choose(_=None):
            ix=self.atlas_list.curselection()
            if ix:self.atlas_group=groups[ix[0]];self.atlas_offset=0;self.atlas_cards()
        self.atlas_list.bind('<<ListboxSelect>>',choose)
        self.choose_group=choose
        if groups:self.atlas_list.selection_set(0);choose()
    def atlas_shift(self,d):
        self.atlas_offset=max(0,self.atlas_offset+d);self.atlas_cards()
    def atlas_cards(self):
        if not self.atlas_group:return
        for w in self.atlas_grid.winfo_children():w.destroy()
        self.croprefs=[];self.atlas_items={}
        group=self.atlas_group;occ=self.proj.book.ocorrencias[group]
        self.atlas_title.configure(text=f'ATLAS DO GRUPO {group} — {len(occ)} ocorrências');self.atlas_detail.configure(text=f'INSPEÇÃO: {group}')
        if self.atlas_offset>=len(occ):self.atlas_offset=max(0,((len(occ)-1)//12)*12)
        chosen=occ[self.atlas_offset:self.atlas_offset+12]
        for col in range(4):self.atlas_grid.columnconfigure(col,weight=1,uniform='atlas')
        for i,(idx,line,k) in enumerate(chosen):
            if idx>=len(self.rows):continue
            r=self.rows[idx]
            try:
                src=self.proj.page(r);symbol=next(x for x in src['symbols'] if x['id']==f"{line['id']}:{k}")
                b=symbol['box']
                with Image.open(src['path']) as im:
                    im=ImageOps.exif_transpose(im).convert('RGB');w,h=im.size;im=im.crop(tuple(round(v*(w if j%2==0 else h)) for j,v in enumerate(b)));im.thumbnail((88,88));photo=ImageTk.PhotoImage(im)
            except (OSError,ValueError,KeyError,StopIteration,TypeError):continue
            self.croprefs.append(photo);card=ttk.Frame(self.atlas_grid,style='WCard.TFrame',padding=8);card.grid(row=i//4,column=i%4,sticky='nsew',padx=4,pady=4);self.atlas_grid.columnconfigure(i%4,weight=1)
            ttk.Label(card,image=photo,style='WCard.TLabel').pack()
            ttk.Label(card,text=r['name'],style='WMuted.TLabel',wraplength=105).pack()
            btt=ttk.Button(card,text='Revisar sinal',style='WButton.TButton',command=lambda r=r,s=symbol:self.atlas_review(r,s));btt.pack();self.atlas_items[symbol['id']]=btt
        self.atlas_status.configure(text=f'{self.atlas_offset+1}–{self.atlas_offset+len(chosen)} de {len(occ)}')
    def atlas_review(self,row,symbol):
        self.review(row)
        for i,s in enumerate(self.source.get('symbols',[])):
            if s['id']==symbol['id']:
                self.symbols.selection_clear(0,'end');self.symbols.selection_set(i);self.select_symbol();return
