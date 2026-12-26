"""R21 approved hierarchy; original workspaces remain mounted behind contextual menus."""
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from pathlib import Path
import json, uuid, copy
from PIL import Image,ImageTk,ImageDraw
from .r21_paper import R21Store,ink_and_ruling,extract_texture,adjust_texture
from .projeto_revisao import digest
from .r10_docs import TEMPLATES,document,h,canonical
from .r19_book3d import BookScene

GROUPS={
 'Mineração':[('Vídeo/Fotos','miningvideo'),('Acervo','01'),('Melhoria de imagem','02'),('Fundo da página','paper'),('Perfis de escrita','profiles'),('Imagem avulsa','image'),('Desenho avulso','drawing'),('Ferramentas técnicas','technical')],
 'Decifração':[('Grupos e linhas','03'),('Símbolos e traço','symbol'),('Dicas & ML','hints'),('Revisão','review'),('Léxico','05'),('Cruzamento','06'),('Atlas','07'),('Composições','08'),('Repetições','09'),('Línguas','10'),('Língua cantada','11'),('Decifração','12'),('Tradução','13')],
 'Livro 3D & Cursiva':[('Escrita cursiva','writing'),('Leitura paginada','book'),('Leitura 3D','reader3d'),('Estúdio 3D','book3d'),('Livro com abas 3D','tabs3d'),('Construir livro','createbook')],
 'Documentos':[('Importar e editar','15'),('Modelos e conversão','convert')],
 'Digestor IA':[('Digestor','16')],
 'Grafo & ML':[('Ensino','04'),('Memória e grafo','14'),('Perfis de escrita','profiles')]
}

STEP={'01':('02','Melhoria de imagem'),'02':('paper','Extração do fundo'),'paper':('03','Grupos e linhas'),'03':('symbol','Símbolos e traço'),'symbol':('hints','Dicas do autor'),'hints':('05','Análise de símbolos'),'05':('06','Cruzamento'),'06':('12','Decifração'),'12':('13','Tradução'),'13':('book3d','Reconstrução do livro')}
PREV={v[0]:k for k,v in STEP.items()}
LABELS={k:n for entries in GROUPS.values() for n,k in entries}
class R21Design:
    def modern_header(self):
        self._base_modern_header()
        from .r21_style import apply_r21
        apply_r21(self.app)
        controls=self.app._frame_controls;head=controls.master
        if not getattr(self,'r21_help_button',None) or not self.r21_help_button.winfo_exists():
            self.r21_help_button=ttk.Button(head,text=' Como usar ',style='WButton.TButton',command=self.r21_help)
        if not self.r21_help_button.winfo_manager():
            self.r21_help_button.pack(side='right',after=controls,padx=(0,10))
        if not getattr(self,'r21_global',None) or not self.r21_global.winfo_exists():
            self.r21_global=ttk.Frame(head,style='WInner.TFrame')
            self.r21_global_buttons={}
            inner=ttk.Frame(self.r21_global,style='WInner.TFrame');inner.pack(anchor='center')
            style=ttk.Style(self.app);style.configure('R21Global.TButton',font=('Segoe UI Semibold',9),padding=(6,7),background='#edf2f9',foreground='#182336');style.configure('R21GlobalActive.TButton',font=('Segoe UI Semibold',9),padding=(6,7),background='#2960db',foreground='#fff');style.map('R21GlobalActive.TButton',foreground=[('active','#fff')],background=[('active','#2354c5')])
            for name in GROUPS:
                b=ttk.Button(inner,text=name,style='R21Global.TButton',command=lambda n=name:self.r21_pick_module(n));b.pack(side='left',padx=2,pady=2);self.r21_global_buttons[name]=b
        if not self.r21_global.winfo_manager():self.r21_global.pack(side='left',fill='x',expand=True,padx=(16,8))
        self.r21_categories=self.r21_global_buttons
        def responsive(e=None):
            width=max(1200,self.app.winfo_width());compact=width<1370
            if getattr(self,'_r21_header_compact',None)==compact:return
            self._r21_header_compact=compact;style=ttk.Style(self.app)
            for k in ('R21Global.TButton','R21GlobalActive.TButton'):style.configure(k,font=('Segoe UI Semibold',8 if compact else 10),padding=(3,5) if compact else (7,7))
            for b in controls.winfo_children():
                if isinstance(b,ttk.Button):b.configure(width=6 if b.cget('text')=='Sair' else 2 if compact else 4)
            brand=next((w for w in head.winfo_children() if isinstance(w,ttk.Frame) and w not in (controls,self.r21_global)),None)
            if brand:
                for w in brand.winfo_children():
                    if isinstance(w,ttk.Label) and w.cget('text')=='ESCRIBA':w.configure(font=('Segoe UI Semibold',18 if compact else 22))
        if not getattr(self,'r21_header_bound',False):head.bind('<Configure>',responsive,add='+');self.r21_header_bound=True
        self._r21_header_compact=None;responsive()
    def r21_help(self):
        title=getattr(self,'r21_title','Menu principal')
        w=tk.Toplevel(self.app);w.title('Como usar');w.transient(self.app);w.geometry('540x380')
        ttk.Label(w,text='Como usar • '+title,style='WHead.TLabel',wraplength=510).pack(padx=14,pady=12,anchor='w')
        steps={'paper':['Selecione a página e extraia a máscara.','Corrija com pincel/borracha e compare a textura.','Salve a cópia; retorne ou avance para grupos.'],
        'profiles':['Selecione as páginas.','Crie um perfil independente e salve.','Use apenas o escopo escolhido; revise resultados após processamento.'],
        '03':['Selecione a página e marque grupos e linhas.','Confira os recortes e registre as regiões.','Abra o grupo, separe símbolos e refine os traços.'],
        '13':['Escolha a ocorrência e consulte fontes.','Registre hipóteses sem convertê-las em tradução certa.','Confirme somente com evidências ou mantenha desconhecido.']}
        code=getattr(self,'r21_code','')
        for i,t in enumerate(steps.get(code,['Escolha uma área pelo menu contextual.','Use as ferramentas da bancada selecionada.','Registre o trabalho antes de avançar ou retornar.']),1):
            ttk.Label(w,text=f'{i}. {t}',wraplength=490,style='W.TLabel').pack(anchor='w',padx=14,pady=9)
        ttk.Button(w,text='Fechar',command=w.destroy).pack(pady=12)
    def shell(self,title,active='01'):
        self.r21_title=title
        c=self._base_shell(title,active)
        return c
    def technical(self):
        # Legacy screens remain available, but must not present a clipped, misleading active module bar.
        super().technical()
        if not getattr(self.app,'_project_technical',False):return
        if getattr(self,'r21_global',None):self.r21_global.pack_forget()
        if getattr(self,'r21_help_button',None):self.r21_help_button.pack_forget()
        head=self.app._frame_controls.master
        brand=next((x for x in head.winfo_children() if isinstance(x,ttk.Frame) and x is not self.app._frame_controls and x is not getattr(self,'r21_global',None)),None)
        if brand:
            for w in brand.winfo_children():
                if isinstance(w,ttk.Label) and w.cget('text')=='ESCRIBA':w.configure(foreground='#ffffff')
        shorts={'Dados locais':'Dados locais','Retomar mesa':'Retomar','Imagem avulsa':'Imagem avulsa','Mesa de tradução':'Tradução'}
        for w in self.app._project_legacy_header:
            text=str(w.cget('text'));w.configure(text=shorts.get(text,text),padding=(5,4))
        self.app.status.configure(text='Ferramentas técnicas existentes | Menu principal para retornar | Sair encerra o programa.')
    def r21_pick_module(self,name):
        if not self.safe_leave():return
        if name=='Documentos':self.r21_action('15')
        elif name=='Digestor IA':self.digestor()
        elif self.proj:
            self.r21_action(GROUPS[name][0][1])
        else:self.r21_digitize()
    def modebar(self,content,active):
        code=str(getattr(self,'active',''))
        title=getattr(self,'r21_title','').casefold()
        if ('símbolo' in title and ('traço' in title or 'refino' in title)) or 'vetorização' in title:code='symbol'
        if 'dicas' in title:code='hints'
        if 'livro 3d' in title or 'reconstrução' in title:code='book3d'
        if 'escrita cursiva' in title:code='writing'
        if getattr(self,'r21_next_code',None):code=self.r21_next_code;self.r21_next_code=None
        self.r21_code=code
        bar=ttk.Frame(content,style='WInner.TFrame',padding=(2,3));bar.pack(fill='x',pady=(0,5))
        ttk.Button(bar,text='‹ Menu principal',style='WButton.TButton',command=self.home).pack(side='right',padx=2)
        ttk.Button(bar,text='Biblioteca',style='WButton.TButton',command=self.r21_library).pack(side='right',padx=2)
        self.r21_subbar=ttk.Frame(bar,style='WInner.TFrame');self.r21_subbar.pack(side='left',fill='x',expand=True)
        preferred=getattr(self,'r21_module',None)
        selected=preferred if preferred in GROUPS and any(k==code for _,k in GROUPS[preferred]) else next((g for g,v in GROUPS.items() if any(k==code for _,k in v)),'Mineração' if self.proj else 'Documentos')
        self.r21_expose(selected)
        self.r21_footer_parent=content
        self.r21_build_footer(code)
    def r21_build_footer(self,code):
        old=getattr(self,'r21_footer',None)
        if old is not None and old.winfo_exists():old.destroy()
        if self.proj and (code in STEP or code in PREV):
            foot=ttk.Frame(self.r21_footer_parent,style='WInner.TFrame',padding=3);foot.pack(side='bottom',fill='x',pady=(3,0));self.r21_footer=foot
            if code in PREV:
                k=PREV[code];ttk.Button(foot,text='‹ Voltar: '+LABELS.get(k,k),style='WButton.TButton',command=lambda:self.r21_action(k)).pack(side='left')
            ttk.Label(foot,text='Confira e registre as alterações antes de prosseguir.',style='WMuted.TLabel').pack(side='left',expand=True)
            if code in STEP:
                k,n=STEP[code];ttk.Button(foot,text='Salvar e avançar para '+n+' ›',style='WPrimary.TButton',command=lambda:self.r21_advance(k)).pack(side='right')
    def d18_show(self,stage):
        result=super().d18_show(stage)
        if getattr(self,'current_view','')=='digitize' and getattr(self,'d18_stage',None)==stage and getattr(self,'r21_subbar',None) and self.r21_subbar.winfo_exists():
            code='03' if stage=='Linhas' else 'symbol'
            if code!=getattr(self,'r21_code',None):
                self.r21_code=code;self.r21_expose('Decifração');self.r21_build_footer(code)
        return result
    def r21_expose(self,name):
        sub=self.r21_subbar
        for w in sub.winfo_children():w.destroy()
        self.r20_nav_buttons={};self.r21_menus={};self.r19_menu_routes={k:n for _,entries in GROUPS.items() for n,k in entries};self.r19_menu_widgets=[]
        for g,b in self.r21_global_buttons.items():b.configure(style='R21GlobalActive.TButton' if g==name else 'R21Global.TButton')
        self.r21_module=name
        entries=list(GROUPS[name])
        def submenu(title,items):
            b=ttk.Menubutton(sub,text=title+' ▾',style='WButton.TButton');menu=tk.Menu(b,tearoff=False);b.configure(menu=menu)
            for label,k in items:
                menu.add_command(label=label,command=lambda k=k:self.r21_action(k));self.r21_menus[k]=(b,menu,menu.index('end'))
            b.pack(side='left',padx=2)
        if name=='Mineração':
            direct=entries[:5];more=entries[5:]
        elif name=='Decifração':
            direct=entries[:4];more=entries[4:]
        else:direct=entries;more=[]
        for label,k in direct:
            b=ttk.Button(sub,text=label,style='WActive.TButton' if k==self.r21_code else 'WButton.TButton',command=lambda k=k:self.r21_action(k));b.pack(side='left',padx=2,pady=2);self.r20_nav_buttons[k]=b;self.r19_menu_widgets.append(b)
        if more:submenu('Análise e tradução' if name=='Decifração' else 'Ferramentas',more)
        if self.proj and name in ('Decifração','Grafo & ML','Livro 3D & Cursiva'):
            profiles=self.r21_store().profiles()['profiles']
            if profiles:
                scope=ttk.Combobox(sub,state='readonly',width=18,values=[p['name'] for p in profiles]+['Cruzar perfis (explícito)']);scope.pack(side='right',padx=3)
                current=getattr(self,'r21_scope_id',None);index=next((i for i,p in enumerate(profiles) if p['id']==current),0)
                if current=='*':index=len(profiles)
                scope.current(index)
                def choose(e=None):
                    if not self.safe_leave():return
                    ix=scope.current();self.r21_scope_id=profiles[ix]['id'] if ix<len(profiles) else '*';self.last_decipher=None
                    self.r21_action(self.r21_code)
                scope.bind('<<ComboboxSelected>>',choose)
    def r21_scope_pages(self):
        if not self.proj:return None
        profiles=self.r21_store().profiles()['profiles'];current=getattr(self,'r21_scope_id',None)
        if not profiles or current=='*':return None
        return set(next((p['pages'] for p in profiles if p['id']==current),profiles[0]['pages']))

    def r21_advance(self,k):
        view=getattr(self,'current_view','')
        if view=='paper':
            self.r21_save_paper()
            if not getattr(self,'r21_texture_state',{}).get('saved'):return
        elif view=='improve' and getattr(self,'improve_source',None):self.improve_save()
        elif self.dirty():
            if view=='hints19':self.h19_save()
            elif view=='translation':self.trans_save()
            elif view=='writing':self.writing_save()
            elif view=='factory':self.factory_save_version()
            # Approval of a symbol, page or translation is never implied by advancing.
        if self.dirty():
            messagebox.showinfo('Registro pendente','Registre a proposta ou mantenha a dúvida na bancada antes de avançar. Nenhum símbolo será aprovado automaticamente.',parent=self.app);return
        self.r21_action(k)
    def r21_action(self,code):
        if not self.safe_leave():return
        if not self.proj and code not in ('15','16','convert','createbook','image','drawing'):
            self.r21_digitize();return
        if code=='miningvideo':
            if hasattr(self,'r21_mining'):self.r21_mining();return
            self.r21_digitize();return
        if code=='tabs3d':
            self.r21_next_code='tabs3d';self.r21_tabs_studio();return
        if code=='createbook':
            if hasattr(self,'r21_book_create'):self.r21_book_create();return
            self.new();return
        if code=='15':self.factory();return
        if code=='16':self.digestor();return
        if code=='convert':self.r21_convert();return
        if code=='paper':self.r21_paper();return
        if code=='profiles':self.r21_profiles();return
        if code=='reader3d':self.r21_reader3d();return
        if code=='book':self.r21_paginated();return
        if code=='image':self.r21_image_studio();return
        if code in ('symbol','hints','book3d','writing','review','drawing','technical','book'):
            self.r21_next_code=code
        self.r19_menu_action(code)
    def _r21_hub(self,title,view):
        if not self.safe_leave():return None
        self.book_stop()
        if getattr(self,'writing_request',None):self.writing_request.set();self.writing_request=None
        self.app._project_technical=False
        for w in self.app._project_legacy_header:w.pack_forget()
        for w in self.legacy:w.pack_forget()
        self.pack(fill='both',expand=True,before=self.app.status);self.clear();self.current_view=view;self.r21_title=title;self.r21_code=view;self.active=''
        self.configure(style='W.TFrame',padding=18);self.modern_header()
        line=ttk.Frame(self,style='W.TFrame');line.pack(fill='x',pady=(0,12))
        if view!='home':ttk.Button(line,text='‹ Menu principal',style='WButton.TButton',command=self.home).pack(side='left',padx=(0,10))
        ttk.Label(line,text=title,style='WTitle.TLabel',font=('Segoe UI Semibold',21)).pack(side='left')
        return self
    def _r21_cards(self,parent,entries):
        row=ttk.Frame(parent,style='W.TFrame');row.pack(fill='both',expand=True,pady=(10,16))
        cols=min(3,len(entries));nr=(len(entries)+cols-1)//cols
        for col in range(cols):row.columnconfigure(col,weight=1,uniform='cards')
        for r in range(nr):row.rowconfigure(r,weight=1,uniform='cardrows')
        def draw_icon(cv,title):
            cv.delete('all');w=max(120,cv.winfo_width());h=max(80,cv.winfo_height());cx=w/2;cy=h/2
            rad=min(w,h)*.32
            cv.create_oval(cx-rad*1.25,cy-rad*1.0,cx+rad*1.25,cy+rad*1.0,fill='#e7f0ff',outline='')
            blue='#2b60dc';deep='#17499d';light='#c8dcff';paper='#ffffff'
            a=min(58,w*.17,h*.24);b=min(72,h*.32);kind=title.casefold()
            if 'biblioteca' in kind or 'livro' in kind:
                cv.create_polygon(cx-a*1.2,cy-b*.65,cx-a*.95,cy-b*.8,cx,cy-b*.48,cx+a*.95,cy-b*.8,cx+a*1.2,cy-b*.65,cx+a*1.2,cy+b*.7,cx,cy+b*.94,cx-a*1.2,cy+b*.7,fill=blue,outline=deep,width=2)
                cv.create_polygon(cx-a,cy-b*.78,cx,cy-b*.48,cx,cy+b*.72,cx-a,cy+b*.47,fill=paper,outline=deep,width=2)
                cv.create_polygon(cx,cy-b*.48,cx+a,cy-b*.78,cx+a,cy+b*.47,cx,cy+b*.72,fill='#f5f8ff',outline=deep,width=2)
                for t in (-.28,0,.28):cv.create_line(cx-a*.78,cy+b*t,cx-a*.22,cy+b*(t+.12),fill=blue,width=2);cv.create_line(cx+a*.22,cy+b*(t+.12),cx+a*.78,cy+b*t,fill=blue,width=2)
            elif any(k in kind for k in ('digital','traduz','analisar','reconstr')):
                cv.create_rectangle(cx-a,cy-b,cx+a,cy+b,fill=paper,outline=blue,width=2)
                for x,y,sgx,sgy in [(cx-a-10,cy-b-9,1,1),(cx+a+10,cy-b-9,-1,1),(cx-a-10,cy+b+9,1,-1),(cx+a+10,cy+b+9,-1,-1)]:
                    cv.create_line(x+sgx*20,y,x,y,x,y+sgy*20,fill=deep,width=3)
                for y in (cy-b*.55,cy-b*.22,cy+b*.11,cy+b*.44):cv.create_line(cx-a*.65,y,cx+a*.65,y,fill='#85a9e3',width=2)
                cv.create_line(cx-a*.9,cy,cx+a*.9,cy,fill=blue,width=3)
            else:
                cv.create_rectangle(cx-a*.77,cy-b,cx+a*.77,cy+b,fill=paper,outline=deep,width=2)
                for y in (cy-b*.6,cy-b*.26,cy+b*.08,cy+b*.42):cv.create_line(cx-a*.5,y,cx+a*.5,y,fill='#86a8e2',width=3)
                cv.create_polygon(cx+a*.6,cy-b*.1,cx+a*1.13,cy-b*.68,cx+a*1.37,cy-b*.42,cx+a*.85,cy+b*.13,cx+a*.4,cy+b*.35,fill=blue,outline=deep,width=1)
        for i,(title,desc,cmd) in enumerate(entries):
            c=ttk.Frame(row,style='WCard.TFrame',padding=(20,18));c.grid(row=i//cols,column=i%cols,padx=10,pady=10,sticky='nsew')
            cv=tk.Canvas(c,bg='white',height=145 if nr==1 else 95,highlightthickness=0);cv.pack(fill='both',expand=True,pady=(0,6));cv.bind('<Configure>',lambda e,v=cv,t=title:draw_icon(v,t))
            ttk.Label(c,text=title,style='WHead.TLabel',font=('Segoe UI Semibold',18 if nr==1 else 15),wraplength=300,justify='center').pack(pady=(5,7))
            ttk.Label(c,text=desc,style='WCard.TLabel',wraplength=300,justify='center').pack(pady=(0,12))
            ttk.Button(c,text='Abrir ›',style='WPrimary.TButton',command=cmd).pack(fill='x',side='bottom',pady=(10,0))
        return row

    def project_home(self):
        host=self._r21_hub('ESCRIBA — Menu principal','home')
        if host is None:return
        self.proj=None;self.cards={}
        ttk.Label(host,text='O que você deseja fazer?',style='WTitle.TLabel',font=('Segoe UI Semibold',25)).pack(pady=(22,4))
        ttk.Label(host,text='Livros, documentos e manuscritos em um único ambiente.',style='W.TLabel').pack(pady=(0,9))
        self._r21_cards(host,[('Biblioteca','Consulte livros e documentos preservados.',self.r21_library),('Criação e edição','Crie, edite e converta documentos; construa livros.',self.r21_creation),('Digitalização e tradução','Digitalize manuscritos, analise símbolos e reconstrua livros.',self.r21_digitize)])
        history=self.project_state.history()
        if history:
            rec=history[0];ident=next((k for k in self.catalog.list() if self.catalog.open(k).namespace==rec['namespace']),None)
            if ident:ttk.Button(host,text='Continuar: '+rec.get('name','Projeto'),style='WButton.TButton',command=lambda:self.r21_open_context(ident,'01')).pack(anchor='w')
    def r21_library(self):
        host=self._r21_hub('Biblioteca','library')
        if host is None:return
        self.proj=None
        bar=ttk.Frame(host,style='WInner.TFrame',padding=8);bar.pack(fill='x')
        query=tk.StringVar();kind=tk.StringVar(value='Todos');viewmode=tk.StringVar(value='Grade')
        for label in ('Todos','Livros','Documentos'):
            ttk.Radiobutton(bar,text=label,variable=kind,value=label).pack(side='left',padx=8)
        ttk.Label(bar,text='Pesquisar',style='WCard.TLabel').pack(side='left',padx=8)
        ttk.Entry(bar,textvariable=query).pack(side='left',fill='x',expand=True)
        for m in ('Grade','Lista'):ttk.Radiobutton(bar,text=m,variable=viewmode,value=m).pack(side='right',padx=4)
        body=ttk.Panedwindow(host,orient='horizontal');body.pack(fill='both',expand=True,pady=10)
        left=ttk.Frame(body,style='W.TFrame',padding=8);right=ttk.Frame(body,style='WCard.TFrame',padding=18);body.add(left,weight=3);body.add(right,weight=1)
        cv=tk.Canvas(left,bg='#f4f6fa',highlightthickness=0);cv.pack(side='left',fill='both',expand=True);sc=ttk.Scrollbar(left,orient='vertical',command=cv.yview);sc.pack(side='right',fill='y');cv.configure(yscrollcommand=sc.set)
        cards=ttk.Frame(cv,style='W.TFrame');win=cv.create_window(0,0,window=cards,anchor='nw');cards.bind('<Configure>',lambda e:cv.configure(scrollregion=cv.bbox('all')));cv.bind('<Configure>',lambda e:cv.itemconfigure(win,width=e.width));cv.bind('<MouseWheel>',lambda e:cv.yview_scroll(-int(e.delta/120),'units'))
        choice=tk.StringVar(value='paginada');title=ttk.Label(right,text='Selecione um item',style='WHead.TLabel',font=('Segoe UI Semibold',16),wraplength=260);title.pack(anchor='w',pady=(0,6))
        category=ttk.Label(right,text='',style='WMuted.TLabel');category.pack(anchor='w')
        cover=tk.Canvas(right,bg='#eef3f9',height=215,highlightthickness=0);cover.pack(fill='x',pady=12)
        readbar=ttk.Frame(right,style='WInner.TFrame');readbar.pack(fill='x')
        ttk.Radiobutton(readbar,text='Leitura paginada',variable=choice,value='paginada').pack(anchor='w',pady=8)
        ttk.Radiobutton(readbar,text='Leitura do livro 3D',variable=choice,value='3d').pack(anchor='w',pady=8)
        items=[];selected=[None];cardwidgets=[]
        def icon(canvas,typ):
            canvas.delete('all');w=max(canvas.winfo_width(),170);h=max(canvas.winfo_height(),110);x,y=w/2,h/2
            if typ in ('book','free'):
                a=min(56,w/5);b=min(78,h/2-10);canvas.create_rectangle(x-a+7,y-b+8,x+a+9,y+b+10,fill='#c9d5e6',outline='');canvas.create_rectangle(x-a,y-b,x+a,y+b,fill='#2354a1',outline='#173b73',width=2);canvas.create_rectangle(x-a+7,y-b+2,x-a+12,y+b-2,fill='#7498cd',outline='');canvas.create_line(x-a/2,y-16,x+a/2,y-16,fill='#f1f4ff',width=2);canvas.create_line(x-a/2,y-7,x+a/2,y-7,fill='#dbe8ff',width=2)
            else:
                a=min(45,w/5);b=min(62,h/2-10);canvas.create_rectangle(x-a+5,y-b+6,x+a+5,y+b+6,fill='#ced7e5',outline='');canvas.create_rectangle(x-a,y-b,x+a,y+b,fill='#fff',outline='#c5d1e2',width=1)
                for y1 in range(int(y-b+20),int(y+b-8),11):canvas.create_line(x-a+12,y1,x+a-12,y1,fill='#91a4bb',width=2)
        def select(rec):
            selected[0]=rec;title.configure(text=rec[2]);category.configure(text=rec[3]);choice.set('paginada');cover.bind('<Configure>',lambda e:icon(cover,rec[0]));icon(cover,rec[0])
            if rec[0] in ('book','free'):readbar.pack(fill='x',before=op)
            else:readbar.pack_forget()
            if rec[0]=='free':editfree.pack(fill='x',after=op,pady=4)
            else:editfree.pack_forget()
            for w,r in cardwidgets:w.configure(style='WSelected.TFrame' if r==rec else 'WCard.TFrame')
        def open_selected():
            rec=selected[0]
            if not rec:return
            typ,data,_,_=rec
            if typ=='book':self.r21_open_context(data,'reader3d' if choice.get()=='3d' else 'book')
            elif typ=='free':self.r21_read_free(data,choice.get()=='3d')
            else:self.factory();self.factory_open_version(data)
        op=ttk.Button(right,text='Abrir',style='WPrimary.TButton',command=open_selected);op.pack(fill='x',pady=12)
        editfree=ttk.Button(right,text='Editar livro',style='WButton.TButton',command=lambda:self.r21_book_create(selected[0][1]))
        ttk.Button(right,text='Importar documento',style='WButton.TButton',command=lambda:(self.factory(),self.factory_import())).pack(fill='x')
        def refresh(*_):
            for w in cards.winfo_children():w.destroy()
            items.clear();cardwidgets.clear();selected[0]=None;q=query.get().casefold()
            from .r21_documents import list_free_books,read_version
            if kind.get()!='Documentos':
                for ident,pr in self.catalog.list().items():
                    if q in pr['name'].casefold():items.append(('book',ident,pr['name'],'Livro • '+('Indexado' if pr['ready'] else 'Pendente')))
                for b in list_free_books(self.app.lab.base.parent/'LIVROS_LIVRES_R21'):
                    if q in b['name'].casefold():items.append(('free',b['path'],b['name'],f'Livro criado • {b["pages"]} páginas'))
            if kind.get()!='Livros':
                for path in sorted((self.app.lab.base.parent/'FABRICA_DOCUMENTOS').glob('*.json')):
                    try:
                        packet=read_version(path);d=packet['document'];name=next((str(v) for v in d['fields'].values() if str(v).strip()),path.stem)[:70]
                        if q in name.casefold():items.append(('doc',str(path),name,TEMPLATES[d['template']]['name']))
                    except (OSError,ValueError,KeyError):continue
            cols=3 if viewmode.get()=='Grade' else 1
            for col in range(3):cards.columnconfigure(col,weight=1 if col<cols else 0,uniform='library')
            for i,rec in enumerate(items):
                item=ttk.Frame(cards,style='WCard.TFrame',padding=10);item.grid(row=i//cols,column=i%cols,sticky='nsew',padx=6,pady=6);cardwidgets.append((item,rec))
                preview=tk.Canvas(item,bg='#edf2f9',height=150 if cols>1 else 82,width=130,highlightthickness=0)
                preview.pack(fill='x' if cols>1 else 'y',side='top' if cols>1 else 'left',padx=4,pady=4);preview.bind('<Configure>',lambda e,w=preview,t=rec[0]:icon(w,t));preview.bind('<Button-1>',lambda e,r=rec:select(r))
                ttk.Label(item,text=rec[2],style='WHead.TLabel',wraplength=220).pack(anchor='w',pady=3);ttk.Label(item,text=rec[3],style='WMuted.TLabel',wraplength=230).pack(anchor='w')
                ttk.Button(item,text='Selecionar',style='WButton.TButton',command=lambda r=rec:select(r)).pack(anchor='w',pady=5)
            if items:select(items[0])
            else:title.configure(text='Nenhum item encontrado');category.configure(text='');cover.delete('all');readbar.pack_forget();editfree.pack_forget()
        query.trace_add('write',refresh);kind.trace_add('write',refresh);viewmode.trace_add('write',refresh);refresh()
    def r21_read_free(self,path,three=False):
        from .r21_documents import read_free_book,render_book_page
        try:data=read_free_book(path)
        except (ValueError,OSError,KeyError) as e:return self.r9_error(e)
        host=self._r21_hub(data['title']+' • Leitura '+('3D' if three else 'paginada'),'free_reader')
        if host is None:return
        tools=ttk.Frame(host,style='WInner.TFrame');tools.pack(fill='x');canvas=tk.Canvas(host,bg='#edf1f7',highlightthickness=0);canvas.pack(fill='both',expand=True,pady=8)
        footer=ttk.Frame(host,style='WInner.TFrame');footer.pack(fill='x');index=[0];scene=BookScene();root=self.app.lab.base.parent/'LIVROS_LIVRES_R21';state={'zoom':1.,'auto':False}
        label=ttk.Label(footer,text='',style='WCard.TLabel');label.pack(side='left',padx=10)
        def page(i):
            if i<0 or i>=len(data['pages']):return Image.new('RGB',(420,600),'#f8f5ef')
            return render_book_page(data['pages'][i],root,data['format'],dpi=96)
        def draw(e=None):
            if not canvas.winfo_exists():return
            i=index[0];label.configure(text=f'Página {i+1} / {len(data["pages"])}')
            try:
                if three:
                    im=scene.render(max(300,canvas.winfo_width()),max(240,canvas.winfo_height()),page(i-1),page(i));ph=ImageTk.PhotoImage(im);canvas.delete('all');canvas.create_image(0,0,image=ph,anchor='nw');canvas._photo=ph
                else:
                    im=page(i);self.r9_canvas_image(canvas,im,limit=(int(1200*state['zoom']),int(1200*state['zoom'])))
            except (OSError,ValueError) as err:self.r9_error(err)
        def move(d):index[0]=max(0,min(len(data['pages'])-1,index[0]+d));draw()
        def auto():
            if not canvas.winfo_exists() or not state['auto']:return
            if index[0]+1>=len(data['pages']):state['auto']=False;return
            move(1);canvas.after(2200,auto)
        ttk.Button(footer,text='‹ Anterior',command=lambda:move(-1)).pack(side='left')
        ttk.Button(footer,text='Próxima ›',command=lambda:move(1)).pack(side='left')
        ttk.Button(tools,text='Biblioteca',command=self.r21_library).pack(side='left')
        ttk.Button(tools,text='Folhear / pausar',command=lambda:(state.update(auto=not state['auto']),auto())).pack(side='left')
        ttk.Button(tools,text='Livro 3D' if not three else 'Leitura paginada',command=lambda:self.r21_read_free(path,not three)).pack(side='left')
        if three:
            for n,k in [('Frente','Frente'),('Lado','Lado'),('Topo','Topo'),('Perspectiva','Obliqua')]:ttk.Button(tools,text=n,command=lambda k=k:(scene.preset(k),draw())).pack(side='left')
        canvas.bind('<Configure>',draw);canvas.after_idle(draw)

    def r21_creation(self):
        host=self._r21_hub('Criação e edição','creation')
        if host is None:return
        self.proj=None
        self._r21_cards(host,[('Criar documento','Selecione um modelo ou escreva conteúdo novo.',self.r21_create_document),('Editar documento','Abra uma versão ou importe texto.',self.r21_edit_document),('Converter documento','Preserve o conteúdo e troque os campos de modelo.',self.r21_convert),('Criar livro','Crie um livro e importe suas páginas.',self.r21_book_create),('Digestor','Estruture documentos para outros programas.',self.digestor)])
    def r21_convert(self):
        self.factory()
        if self.current_view!='factory':return
        root=self.factory_fields_root.master
        ttk.Button(root,text='Converter modelo (preservar texto)',style='WPrimary.TButton',command=self.r21_convert_model).pack(fill='x',pady=4)
    def r21_convert_model(self):
        if not self.factory_key:return
        original=self.factory_doc()
        choices=list(TEMPLATES)
        w=tk.Toplevel(self.app);w.title('Mapear campos de documento');w.transient(self.app);w.geometry('550x400')
        ttk.Label(w,text='Modelo de destino',style='WHead.TLabel').pack(anchor='w',padx=10,pady=10)
        cb=ttk.Combobox(w,values=[TEMPLATES[k]['name'] for k in choices],state='readonly');cb.pack(fill='x',padx=10);cb.current(0)
        status=ttk.Label(w,text='Campos sem correspondência serão preservados em um campo de texto, sem omissão.',wraplength=510);status.pack(pady=12)
        def apply():
            target=choices[cb.current()];fields=TEMPLATES[target]['fields']
            mapped={f:original['fields'].get(f,'') for f in fields}
            extra=[f'{k}: {v}' for k,v in original['fields'].items() if k not in fields and v]
            if extra:mapped[fields[-1]]+='\n'+'\n'.join(extra)
            document(target,mapped,original['settings'])
            self.factory_set(target,mapped,original['settings']);self.factory_changed();w.destroy()
        ttk.Button(w,text='Gerar prévia de destino',command=apply,style='WPrimary.TButton').pack(pady=12)
    def r21_digitize(self):
        host=self._r21_hub('Digitalização e tradução','digitize_hub')
        if host is None:return
        bar=ttk.Frame(host,style='WInner.TFrame',padding=10);bar.pack(fill='x')
        items=list(self.catalog.list().items())
        cb=ttk.Combobox(bar,state='readonly',values=[pr['name'] for _,pr in items]);cb.pack(side='left',fill='x',expand=True)
        if items:cb.current(next((i for i,(k,_) in enumerate(items) if self.proj and k==self.proj.ident),0))
        ttk.Button(bar,text='Novo projeto',style='WButton.TButton',command=self.new).pack(side='left',padx=8)
        def start(code):
            if cb.current()<0:return messagebox.showinfo('Projeto','Crie ou selecione um projeto.',parent=self.app)
            self.r21_open_context(items[cb.current()][0],code)
        self._r21_cards(host,[('Digitalizar e organizar','Acervo, fundo, grupos e símbolos.',lambda:start('01')),('Analisar e traduzir','Perfis, cruzamentos, hipóteses e revisão.',lambda:start('profiles')),('Reconstruir livro','Formato, textura, revisão e exportação.',lambda:start('book3d'))])
    def r21_open_context(self,ident,code):
        if not self.safe_leave():return
        try:self.catalog.list();project=self.catalog.open(ident);rows=project.pages()
        except (ValueError,OSError,TypeError,KeyError) as e:return self.r9_error(e)
        self.proj=project;self.rows=[self.page_metadata.decorate(project.namespace,r) for r in rows];self.last_decipher=None;self.r21_scope_id=None
        state=self.project_state.load(project.namespace);self.book_index=next((i for i,r in enumerate(self.rows) if r['id']==state.get('page_id')),0)
        self.filter='Todos';self.offset=0
        self.r21_action(code)
    def r21_paginated(self):
        if not self.proj or not self.rows or not self.safe_leave():return
        self.book_stop();self.flow_mode='Livro';self.remember_mode('Livro')
        self.r21_next_code='book';c=self.shell('Leitura paginada — '+self.proj.name,'01');self.current_view='reader_paginated'
        toolbar=ttk.Frame(c,style='WInner.TFrame',padding=3);toolbar.pack(fill='x',pady=5)
        mode=tk.StringVar(value='Original');double=tk.BooleanVar(value=True);zoom=tk.DoubleVar(value=1.)
        body=ttk.Panedwindow(c,orient='horizontal');body.pack(fill='both',expand=True)
        thumb=ttk.Frame(body,style='WCard.TFrame',width=175,padding=8);canvasbox=ttk.Frame(body,style='WCard.TFrame',padding=6);body.add(thumb,weight=1);body.add(canvasbox,weight=6)
        ttk.Label(thumb,text='Páginas',style='WHead.TLabel').pack(anchor='w')
        listing=tk.Listbox(thumb,exportselection=False,width=22);listing.pack(fill='both',expand=True)
        for r in self.rows:listing.insert('end',r['name'])
        cv=tk.Canvas(canvasbox,bg='#e9eef6',highlightthickness=0);cv.pack(fill='both',expand=True)
        footer=ttk.Frame(c,style='WInner.TFrame',padding=6);footer.pack(fill='x')
        page=tk.Label(footer,bg='white',fg='#182336');page.pack(side='left',padx=15)
        from .r19_book3d import BookReview
        review=BookReview(self);state={'pan':(0,0),'photo':[],'busy':False}
        def get_image(i):
            if not 0<=i<len(self.rows):return None
            row=self.rows[i]
            if mode.get()=='Reconstruído':
                im,_=review.page_seal(row,True);return im
            if mode.get()=='Tradução':return None
            _,im=self.r9_open_image(row);return im
        def draw(e=None):
            if state['busy'] or not cv.winfo_exists():return
            state['busy']=True
            try:
                cv.delete('all');state['photo']=[];idx=self.book_index
                listing.selection_clear(0,'end');listing.selection_set(idx);listing.see(idx)
                page.configure(text=f'Página {idx+1} de {len(self.rows)} • {mode.get()}')
                if mode.get()=='Tradução':
                    cv.create_text(max(200,cv.winfo_width()/2),max(80,cv.winfo_height()/2),text='Nenhuma tradução confirmada desta página.',fill='#5d6c81',font=('Segoe UI',14));return
                results=[]
                for j in ([idx,idx+1] if double.get() else [idx]):
                    try:im=get_image(j)
                    except (OSError,ValueError,KeyError):im=None
                    if im is not None:results.append(im)
                if not results:
                    cv.create_text(max(200,cv.winfo_width()/2),max(80,cv.winfo_height()/2),text='Reconstrução ainda não homologada.',fill='#5d6c81',font=('Segoe UI',14));return
                cw=max(200,cv.winfo_width());ch=max(140,cv.winfo_height());gap=12
                targetw=(cw-42-gap*(len(results)-1))/len(results)
                scaled=[]
                for im in results:
                    factor=min(targetw/im.width,(ch-30)/im.height)*zoom.get();scaled.append(im.resize((max(1,int(im.width*factor)),max(1,int(im.height*factor))),Image.Resampling.LANCZOS))
                offset=(cw-sum(im.width for im in scaled)-gap*(len(scaled)-1))/2+state['pan'][0]
                for im in scaled:
                    y=(ch-im.height)/2+state['pan'][1]
                    cv.create_rectangle(offset+4,y+5,offset+im.width+5,y+im.height+5,fill='#bac7d6',outline='')
                    ph=ImageTk.PhotoImage(im);state['photo'].append(ph);cv.create_image(offset,y,image=ph,anchor='nw');offset+=im.width+gap
            finally:state['busy']=False
        def turn(delta):
            self.book_index=max(0,min(len(self.rows)-1,self.book_index+delta));state['pan']=(0,0);self.remember_mode('Livro');draw()
        def jump(e=None):
            if listing.curselection() and listing.curselection()[0]!=self.book_index:
                self.book_index=listing.curselection()[0];state['pan']=(0,0);draw()
        def fit():zoom.set(1.);state['pan']=(0,0);draw()
        def select_mode(name):mode.set(name);draw()
        for n in ('Original','Reconstruído','Tradução'):
            ttk.Button(toolbar,text=n,style='WActive.TButton' if n=='Original' else 'WButton.TButton',command=lambda n=n:select_mode(n)).pack(side='left',padx=3)
        ttk.Checkbutton(toolbar,text='Duas páginas',variable=double,command=draw).pack(side='left',padx=6)
        ttk.Button(toolbar,text='−',command=lambda:(zoom.set(max(.5,zoom.get()*.9)),draw())).pack(side='left')
        ttk.Button(toolbar,text='+',command=lambda:(zoom.set(min(3.,zoom.get()*1.1)),draw())).pack(side='left')
        ttk.Button(toolbar,text='Enquadrar',command=fit).pack(side='left')
        ttk.Button(toolbar,text='Livro 3D',style='WPrimary.TButton',command=self.r21_reader3d).pack(side='right')
        ttk.Button(footer,text='‹ Anterior',command=lambda:turn(-1)).pack(side='left')
        ttk.Button(footer,text='Próxima ›',command=lambda:turn(1)).pack(side='left')
        ttk.Button(footer,text='Marcar página',command=lambda:(self.remember_mode('Livro'),page.configure(text=f'Página {self.book_index+1} marcada'))).pack(side='right')
        jumpentry=ttk.Entry(footer,width=6);jumpentry.pack(side='right',padx=4);jumpentry.insert(0,str(self.book_index+1))
        def seek():
            try:self.book_index=max(0,min(len(self.rows)-1,int(jumpentry.get())-1));draw()
            except ValueError:return
        ttk.Button(footer,text='Ir à página',command=seek).pack(side='right')
        listing.bind('<<ListboxSelect>>',jump);cv.bind('<Configure>',draw)
        cv.bind('<MouseWheel>',lambda e:(zoom.set(max(.5,min(3.,zoom.get()*(1.1 if e.delta>0 else .9)))),draw()))
        def down(e):state['drag']=(e.x,e.y)
        def drag(e):
            if 'drag' not in state:return
            x,y=state['drag'];state['pan']=(state['pan'][0]+e.x-x,state['pan'][1]+e.y-y);state['drag']=(e.x,e.y);draw()
        cv.bind('<ButtonPress-1>',down);cv.bind('<B1-Motion>',drag);cv.after_idle(draw)

    def r21_reader3d(self):
        if not self.proj:return
        self.r21_next_code='reader3d';c=self.shell('Leitura do livro 3D','01');self.current_view='reader3d'
        scene=BookScene();self.r21_scene=scene
        tools=ttk.Frame(c,style='WInner.TFrame');tools.pack(fill='x')
        canvas=tk.Canvas(c,bg='#edf1f7',highlightthickness=0);canvas.pack(fill='both',expand=True)
        b=ttk.Frame(c,style='WInner.TFrame');b.pack(fill='x')
        page=ttk.Label(b,text='',style='WCard.TLabel');page.pack(side='left',padx=8)
        def draw(e=None):
            from PIL import Image
            idx=self.book_index
            images=[]
            for i in (idx-1,idx):
                try:_,im=self.r9_open_image(self.rows[i]);assert i>=0;im.thumbnail((700,900));images.append(im)
                except (IndexError,OSError,ValueError,AssertionError):images.append(Image.new('RGB',(400,600),'#f7f5ef'))
            out=scene.render(max(100,canvas.winfo_width()),max(100,canvas.winfo_height()),*images)
            photo=ImageTk.PhotoImage(out);canvas.delete('all');canvas.create_image(0,0,image=photo,anchor='nw');canvas._photo=photo
            page.configure(text=f'Página {idx+1} de {len(self.rows)} • Original')
        def turn(d):self.book_index=max(0,min(len(self.rows)-1,self.book_index+d));draw()
        for label,name in [('Frente','Frente'),('Lado','Lado'),('Topo','Topo'),('Perspectiva','Obliqua')]:
            ttk.Button(tools,text=label,command=lambda n=name:(scene.preset(n),draw())).pack(side='left',padx=3)
        ttk.Button(tools,text='Enquadrar',command=lambda:(scene.reset(),draw())).pack(side='left')
        ttk.Button(b,text='‹ Anterior',command=lambda:turn(-1)).pack(side='left');ttk.Button(b,text='Próxima ›',command=lambda:turn(1)).pack(side='left')
        ttk.Button(b,text='Leitura paginada',command=self.r21_paginated).pack(side='right')
        canvas.bind('<Configure>',draw);canvas.bind('<MouseWheel>',lambda e:(setattr(scene,'zoom',max(.5,min(2.8,scene.zoom*(1.1 if e.delta>0 else .9)))),draw()))
        canvas.after_idle(draw)

    def r21_image_studio(self):
        from .r9_engines import enhance
        if not self.safe_leave():return
        self.r21_next_code='image';c=self.shell('Preparação técnica e desenho • imagem avulsa','02');self.current_view='image_studio'
        t=ttk.Frame(c,style='WInner.TFrame',padding=4);t.pack(fill='x')
        body=ttk.Panedwindow(c,orient='horizontal');body.pack(fill='both',expand=True)
        left=ttk.Frame(body,style='WCard.TFrame',padding=8);mid=ttk.Frame(body,style='WCard.TFrame',padding=8);right=ttk.Frame(body,style='WCard.TFrame',padding=10)
        body.add(left,weight=3);body.add(mid,weight=3);body.add(right,weight=2)
        ttk.Label(left,text='Imagem original',style='WHead.TLabel').pack(anchor='w')
        orig=tk.Canvas(left,bg='#edf1f7',highlightthickness=0);orig.pack(fill='both',expand=True)
        ttk.Label(mid,text='Prévia do recorte tratado',style='WHead.TLabel').pack(anchor='w')
        prev=tk.Canvas(mid,bg='#edf1f7',highlightthickness=0);prev.pack(fill='both',expand=True)
        ttk.Label(right,text='Melhoria técnica',style='WHead.TLabel').pack(anchor='w')
        state={'history':[],'future':[],'angle':0,'crop':None,'zoom':1.}
        values={k:tk.DoubleVar(value=v) for k,v in [('contrast',1.),('sharpness',1.),('k',.2)]}
        flags={k:tk.BooleanVar(value=False) for k in ('shadow','binary','invert')};denoise=tk.IntVar(value=1)
        def image_params():return {**{k:v.get() for k,v in values.items()},**{k:v.get() for k,v in flags.items()},'denoise':denoise.get()}
        def sync():
            if 'raw' not in state:return
            base=state['raw'];state['viewbox']=self.r9_canvas_image(orig,base)
            if state['crop']:
                x,y,w,h=state['viewbox'];a,b,A,B=state['crop'];orig.create_rectangle(x+a*w,y+b*h,x+A*w,y+B*h,outline='#235fda',width=2)
                raw=base.crop(tuple(round(v*(base.width if i%2==0 else base.height)) for i,v in enumerate(state['crop'])))
            else:raw=base
            raw=raw.rotate(state['angle'],expand=True);small=raw.copy();small.thumbnail((1600,1600))
            try:
                state['result']=enhance(small,image_params())
                self.r9_canvas_image(prev,state['result'],limit=(round(1100*state['zoom']),round(1100*state['zoom'])))
                status.configure(text=f'Prévia: {state["result"].width} × {state["result"].height} • origem preservada')
            except (ValueError,OSError) as e:status.configure(text=str(e))
        def open_image():
            path=filedialog.askopenfilename(parent=self.app,filetypes=[('Imagens','*.png *.jpg *.jpeg *.webp *.tif *.bmp')])
            if not path:return
            try:
                from PIL import ImageOps
                with Image.open(path) as im:
                    if im.width*im.height>25_000_000:raise ValueError('Imagem excede limite de prévia.')
                    raw=ImageOps.exif_transpose(im).convert('RGB')
                state.update(raw=raw,path=Path(path),sha=digest(path),crop=None,angle=0,history=[],future=[]);sync()
            except (OSError,ValueError) as e:self.r9_error(e)
        def snapshot():return (state['crop'],state['angle'])
        def save_undo():state['history'].append(snapshot());state['future']=[]
        def undo():
            if state['history']:state['future'].append(snapshot());state['crop'],state['angle']=state['history'].pop();sync()
        def redo():
            if state['future']:state['history'].append(snapshot());state['crop'],state['angle']=state['future'].pop();sync()
        def coord(e):
            if 'viewbox' not in state:return None
            x,y,w,h=state['viewbox'];return (max(0,min(1,(e.x-x)/w)),max(0,min(1,(e.y-y)/h)))
        def press(e):state['start']=coord(e)
        def release(e):
            end=coord(e);start=state.pop('start',None)
            if not start or not end:return
            a,b=start;A,B=end;box=(min(a,A),min(b,B),max(a,A),max(b,B))
            if box[2]-box[0]<.01 or box[3]-box[1]<.01:return
            save_undo();state['crop']=box;sync()
        def rotate():
            if 'raw' not in state:return
            save_undo();state['angle']=(state['angle']+90)%360;sync()
        def clear_crop():
            if 'raw' in state:save_undo();state['crop']=None;sync()
        def save():
            if 'result' not in state:return
            if digest(state['path'])!=state['sha']:return self.r9_error('Origem alterada.')
            path=filedialog.asksaveasfilename(parent=self.app,defaultextension='.png',filetypes=[('PNG','*.png')])
            if not path:return
            if Path(path).resolve()==state['path'].resolve() or Path(path).exists():return self.r9_error('Escolha novo arquivo para preservar origem e versões.')
            state['result'].save(path);status.configure(text='Cópia tratada salva. SHA '+digest(path)[:12])
        for n,cmd in [('Importar imagem',open_image),('Recortar: arraste na origem',lambda:status.configure(text='Arraste para selecionar o recorte.')),('Restaurar recorte',clear_crop),('Girar 90°',rotate),('Desfazer',undo),('Refazer',redo)]:ttk.Button(t,text=n,style='WPrimary.TButton' if n=='Importar imagem' else 'WButton.TButton',command=cmd).pack(side='left',padx=3)
        for name,k,lo,hi in [('Contraste','contrast',.5,3.),('Nitidez','sharpness',.5,3.),('Limiar adaptativo k','k',.05,.6)]:
            ttk.Label(right,text=name,style='WCard.TLabel').pack(anchor='w',pady=(8,1));ttk.Scale(right,from_=lo,to=hi,variable=values[k],command=lambda e:sync()).pack(fill='x')
        for label,key in [('Suavizar sombra','shadow'),('Binarizar Sauvola','binary'),('Inverter','invert')]:ttk.Checkbutton(right,text=label,variable=flags[key],command=sync).pack(anchor='w',pady=3)
        cb=ttk.Combobox(right,state='readonly',values=(1,3,5),textvariable=denoise);cb.pack(fill='x',pady=3);cb.bind('<<ComboboxSelected>>',lambda e:sync())
        ttk.Button(right,text='Salvar cópia tratada',style='WPrimary.TButton',command=save).pack(fill='x',pady=8)
        ttk.Button(right,text='Abrir desenho avulso',command=self.standalone_drawing).pack(fill='x',pady=3)
        if self.proj:ttk.Button(right,text='Enviar à mesa de símbolo',command=lambda:self.native('mesa_avulsa')).pack(fill='x',pady=3)
        status=ttk.Label(right,text='Escolha uma imagem. Nenhuma alteração na origem.',style='WMuted.TLabel',wraplength=280);status.pack(anchor='w',pady=8)
        orig.bind('<Configure>',lambda e:sync());prev.bind('<Configure>',lambda e:sync());orig.bind('<Button-1>',press);orig.bind('<ButtonRelease-1>',release);prev.bind('<MouseWheel>',lambda e:(state.update(zoom=max(.5,min(3.,state['zoom']*(1.1 if e.delta>0 else .9)))),sync()))

    def r21_store(self):return R21Store(self.app.lab.base.parent,self.proj.namespace)
    def r21_paper(self):
        if not self.proj or not self.rows or not self.safe_leave():return
        self.r21_next_code='paper';c=self.shell('Extração e edição do fundo da página','02');self.current_view='paper'
        top=ttk.Frame(c,style='WInner.TFrame');top.pack(fill='x')
        body=ttk.Panedwindow(c,orient='horizontal');body.pack(fill='both',expand=True,pady=6)
        left=ttk.Frame(body,style='WCard.TFrame',padding=8);mid=ttk.Frame(body,style='WCard.TFrame',padding=8);side=ttk.Frame(body,style='WCard.TFrame',padding=8)
        body.add(left,weight=3);body.add(mid,weight=3);body.add(side,weight=2)
        ttk.Label(left,text='Original + máscara de tinta',style='WHead.TLabel').pack(anchor='w')
        cb=ttk.Combobox(left,state='readonly',values=[r['name'] for r in self.rows]);cb.current(self.book_index);cb.pack(fill='x',pady=5)
        cv=tk.Canvas(left,bg='#edf1f7',highlightthickness=0);cv.pack(fill='both',expand=True)
        ttk.Label(mid,text='Fundo extraído • prévia',style='WHead.TLabel').pack(anchor='w')
        compare=tk.DoubleVar(value=100.);ttk.Label(mid,text='Antes / Depois',style='WMuted.TLabel').pack(anchor='w')
        cv2=tk.Canvas(mid,bg='#edf1f7',highlightthickness=0);cv2.pack(fill='both',expand=True)
        scroll=ttk.Scrollbar(side,orient='vertical');scroll.pack(side='right',fill='y')
        rc=tk.Canvas(side,bg='white',highlightthickness=0,yscrollcommand=scroll.set);rc.pack(side='left',fill='both',expand=True);scroll.configure(command=rc.yview)
        right=ttk.Frame(rc,style='WInner.TFrame',padding=5);wid=rc.create_window(0,0,window=right,anchor='nw')
        right.bind('<Configure>',lambda e:rc.configure(scrollregion=rc.bbox('all')));rc.bind('<Configure>',lambda e:rc.itemconfigure(wid,width=e.width));rc.bind('<MouseWheel>',lambda e:rc.yview_scroll(-int(e.delta/120),'units'))
        ttk.Label(right,text='Edição da textura',style='WHead.TLabel').pack(anchor='w')
        self.r21_texture_state={};state=self.r21_texture_state
        maskshow=tk.BooleanVar(value=True);preserve=tk.BooleanVar(value=True);remove_shadow=tk.BooleanVar(value=False);show_ruling=tk.BooleanVar(value=False)
        threshold=tk.IntVar(value=20); mode=tk.StringVar(value='Pincel de máscara')
        vars={k:tk.DoubleVar(value=v) for k,v in [('brightness',1.),('contrast',1.),('saturation',1.),('temperature',0.),('noise',0.)]}
        brush=tk.DoubleVar(value=12);sample_color=tk.StringVar(value='—')
        palette=ttk.Frame(right,style='WInner.TFrame');palette.pack(fill='x',pady=6)
        def update_palette():
            for w in palette.winfo_children():w.destroy()
            if 'result' not in state:return
            im=state['result'].copy();im.thumbnail((80,80));q=im.quantize(colors=4);p=q.getpalette();counts=sorted(q.getcolors() or [],reverse=True)
            for count,idx in counts:
                col='#'+''.join(f'{v:02x}' for v in p[idx*3:idx*3+3])
                capp=ttk.Frame(palette,style='WInner.TFrame');capp.pack(side='left',expand=True)
                tk.Label(capp,bg=col,width=3,height=1).pack();ttk.Label(capp,text=col,style='WMuted.TLabel',font=('Segoe UI',8)).pack()
        def transform(im,ops):
            from PIL import ImageFilter
            import numpy as np
            im=adjust_texture(im,**{k:v.get() for k,v in vars.items()})
            if remove_shadow.get():
                arr=np.array(im,dtype=np.float32);smooth=np.array(im.filter(ImageFilter.GaussianBlur(max(4,min(im.size)/18))),dtype=np.float32)
                mean=np.median(smooth.reshape(-1,3),axis=0);im=Image.fromarray(np.clip(arr*mean/np.maximum(smooth,1),0,255).astype('uint8'))
            for sx,sy,tx,ty,r in ops:
                w,h=im.size;rad=max(2,round(r*min(w,h)));a=(round(sx*w),round(sy*h));b=(round(tx*w),round(ty*h))
                if min(a[0],a[1],b[0],b[1])<rad or a[0]+rad>w or b[0]+rad>w or a[1]+rad>h or b[1]+rad>h:continue
                patch=im.crop((a[0]-rad,a[1]-rad,a[0]+rad,a[1]+rad));alpha=Image.new('L',patch.size,0);ImageDraw.Draw(alpha).ellipse((1,1,2*rad-2,2*rad-2),fill=255);im.paste(patch,(b[0]-rad,b[1]-rad),alpha)
            return im
        def redraw():
            if 'raw' not in state or not cv.winfo_exists():return
            raw=state['preview'];m=state['mask'];shown=raw.copy()
            if maskshow.get():
                overlay=Image.new('RGB',raw.size,'#e83eb7');shown.paste(overlay,(0,0),m.point(lambda a:int(a*.58)))
            if show_ruling.get():
                shown.paste(Image.new('RGB',raw.size,'#36a8db'),(0,0),state['ruling'].point(lambda a:int(a*.55)))
            state['box']=self.r9_canvas_image(cv,shown);result=state.get('result',raw).copy()
            cut=round(result.width*(100-compare.get())/100)
            if cut>0:result.paste(raw.crop((0,0,cut,raw.height)),(0,0))
            self.r9_canvas_image(cv2,result)
        ttk.Scale(mid,from_=0,to=100,variable=compare,command=lambda e:redraw()).pack(fill='x')
        def recalc():
            try:
                out,used=extract_texture(state['preview'],state['mask'],state['ruling'],preserve.get())
                state['result']=transform(out,state.get('clones',[]));state['used']=used
                state.pop('saved',None);status.configure(text='Prévia local; pixels sob tinta são estimados.');redraw();update_palette()
            except (KeyError,ValueError,OSError) as e:status.configure(text=str(e))
        def load():
            try:
                row=self.rows[cb.current()];src,raw=self.r9_open_image(row);state.clear();small=raw.copy();small.thumbnail((1400,1400))
                state.update(row=row,source=src,raw=raw,preview=small);reset()
            except (ValueError,OSError,KeyError) as e:self.r9_error(e)
        def reset():
            if 'preview' not in state:return
            mask,ruling=ink_and_ruling(state['preview'],threshold.get())
            state.update(mask=mask,ruling=ruling,undo=[],redo=[],clones=[],lasso=[],clone_source=None);recalc()
        def snapshot():return (state['mask'].copy(),list(state.get('clones',[])))
        def snap():state['undo'].append(snapshot());state['undo']=state['undo'][-20:];state['redo']=[]
        def restore(rec):state['mask'],state['clones']=rec
        def undo():
            if state.get('undo'):state['redo'].append(snapshot());restore(state['undo'].pop());recalc()
        def redo():
            if state.get('redo'):state['undo'].append(snapshot());restore(state['redo'].pop());recalc()
        def xy(e):
            if 'box' not in state:return None
            x,y,w,h=state['box']
            return ((e.x-x)/w,(e.y-y)/h) if x<=e.x<=x+w and y<=e.y<=y+h else None
        def paint(e):
            xy1=xy(e)
            if not xy1:return
            fx,fy=xy1;im=state['mask'];px=fx*im.width;py=fy*im.height;rad=brush.get()*im.width/max(1,state['box'][2]);kind=mode.get()
            if kind=='Laço':state['lasso'].append((px,py));return
            if kind not in ('Pincel de máscara','Borracha','Restaurar área'):return
            ImageDraw.Draw(im).ellipse((px-rad,py-rad,px+rad,py+rad),fill=255 if kind=='Pincel de máscara' else 0)
            if kind=='Restaurar área':state['clones']=[op for op in state['clones'] if (op[2]-fx)**2+(op[3]-fy)**2>0.03**2]
            redraw()
        def begin(e):
            point=xy(e)
            if point is None:return
            fx,fy=point;kind=mode.get()
            if kind=='Conta-gotas':
                im=state.get('result',state['preview']);v=im.getpixel((min(im.width-1,int(fx*im.width)),min(im.height-1,int(fy*im.height))));sample_color.set('#'+''.join(f'{n:02x}' for n in v));return
            if kind=='Clonar amostra':
                if state.get('clone_source') is None:state['clone_source']=point;status.configure(text='Amostra escolhida; clique no destino.');return
                sx,sy=state['clone_source'];snap();state['clones'].append((sx,sy,fx,fy,brush.get()/max(1,state['box'][2])));state['clone_source']=None;recalc();return
            snap();state['lasso']=[];paint(e)
        def release(e):
            if mode.get()=='Laço' and len(state.get('lasso',[]))>2:ImageDraw.Draw(state['mask']).polygon(state['lasso'],fill=255);state['lasso']=[]
            if mode.get() not in ('Conta-gotas','Clonar amostra'):recalc()
        def save():
            try:
                raw=state['raw'];mask=state['mask'].resize(raw.size,Image.Resampling.NEAREST);ruling=state['ruling'].resize(raw.size,Image.Resampling.NEAREST)
                out,used=extract_texture(raw,mask,ruling,preserve.get());out=transform(out,state['clones'])
                params={k:v.get() for k,v in vars.items()}
                dst,record=self.r21_store().save_texture(state['row']['id'],state['source'],out,used,ruling,{**params,'preserve_ruling':preserve.get(),'remove_shadow':remove_shadow.get(),'threshold':threshold.get(),'clone_ops':state['clones']})
                status.configure(text=f'Textura salva; {record["estimated_pixels"]} pixels estimados.');state['saved']=dst
            except (OSError,ValueError,KeyError) as e:self.r9_error(e)
        def interval():
            ask=simpledialog.askstring('Aplicar parâmetros','Intervalo de páginas, exemplo 1-3. Cada página terá sua própria textura.',parent=self.app)
            if not ask:return
            try:
                lo,hi=map(int,ask.split('-'));assert 1<=lo<=hi<=len(self.rows) and hi-lo<20
                if not messagebox.askyesno('Processar intervalo',f'Extrair a textura individual de {hi-lo+1} páginas? Não copiar marcações/clonagens de uma para outra.',parent=self.app):return
                for row in self.rows[lo-1:hi]:
                    src,raw=self.r9_open_image(row);mask,ruling=ink_and_ruling(raw,threshold.get());out,used=extract_texture(raw,mask,ruling,preserve.get())
                    self.r21_store().save_texture(row['id'],src,transform(out,[]),used,ruling,{**{k:v.get() for k,v in vars.items()},'preserve_ruling':preserve.get(),'threshold':threshold.get(),'remove_shadow':remove_shadow.get(),'batch':True})
                status.configure(text=f'{hi-lo+1} texturas individuais preparadas; conferir antes de reconstruir.')
            except (AssertionError,ValueError,OSError) as e:self.r9_error('Intervalo inválido/erro na extração: '+str(e))
        ttk.Button(top,text='Extrair fundo',style='WPrimary.TButton',command=reset).pack(side='left',padx=3)
        for n in ('Conta-gotas','Pincel de máscara','Borracha','Laço','Clonar amostra','Restaurar área'):ttk.Radiobutton(top,text=n,variable=mode,value=n).pack(side='left',padx=3)
        for n,cmd in [('Desfazer',undo),('Refazer',redo)]:ttk.Button(top,text=n,command=cmd).pack(side='left',padx=2)
        ttk.Checkbutton(left,text='Mostrar máscara',variable=maskshow,command=redraw).pack(anchor='w')
        ttk.Label(right,text='Amostra selecionada',style='WCard.TLabel').pack(anchor='w');ttk.Label(right,textvariable=sample_color,style='WMuted.TLabel').pack(anchor='w')
        for n,v,cmd in [('Preservar pauta',preserve,recalc),('Mostrar camada de pauta',show_ruling,redraw),('Remover sombra de captura',remove_shadow,recalc)]:ttk.Checkbutton(right,text=n,variable=v,command=cmd).pack(anchor='w',pady=3)
        ttk.Label(right,text='Tamanho do pincel',style='WCard.TLabel').pack(anchor='w');ttk.Scale(right,from_=3,to=50,variable=brush).pack(fill='x')
        ttk.Label(right,text='Limiar de tinta',style='WCard.TLabel').pack(anchor='w');ttk.Scale(right,from_=4,to=65,variable=threshold,command=lambda e:reset()).pack(fill='x')
        for name,k,lo,hi in [('Brilho','brightness',.5,1.5),('Contraste / manchas','contrast',.5,1.5),('Saturação','saturation',0,2),('Temperatura','temperature',-40,40),('Redução de ruído','noise',0,1)]:
            ttk.Label(right,text=name,style='WCard.TLabel').pack(anchor='w',pady=(6,1));ttk.Scale(right,from_=lo,to=hi,variable=vars[k],command=lambda e:recalc()).pack(fill='x')
        ttk.Button(side,text='Salvar textura da página',style='WPrimary.TButton',command=save).pack(side='bottom',before=rc,fill='x',pady=3)
        ttk.Button(right,text='Aplicar parâmetros ao intervalo…',style='WButton.TButton',command=interval).pack(fill='x',pady=3)
        ttk.Button(right,text='Restaurar original / máscara',command=reset).pack(fill='x')
        ttk.Button(right,text='Usar na reconstrução 3D',command=lambda:(save(),self.r21_action('book3d'))).pack(fill='x',pady=5)
        status=ttk.Label(right,text='Aguardando extração',style='WMuted.TLabel',wraplength=270);status.pack(anchor='w',pady=8)
        cv.bind('<Configure>',lambda e:redraw());cv2.bind('<Configure>',lambda e:redraw())
        cv.bind('<Button-1>',begin);cv.bind('<B1-Motion>',paint);cv.bind('<ButtonRelease-1>',release)
        cb.bind('<<ComboboxSelected>>',lambda e:load());load();self.r21_save_paper=save

    def r21_profiles(self):
        if not self.proj or not self.safe_leave():return
        self.r21_next_code='profiles';c=self.shell('Perfis de escrita e processamento','01');self.current_view='profiles'
        store=self.r21_store();data=store.profiles();profiles=copy.deepcopy(data['profiles']);ids=[r['id'] for r in self.rows]
        body=ttk.Panedwindow(c,orient='horizontal');body.pack(fill='both',expand=True)
        left=ttk.Frame(body,style='WCard.TFrame',padding=10);mid=ttk.Frame(body,style='WCard.TFrame',padding=10);right=ttk.Frame(body,style='WCard.TFrame',padding=10);body.add(left,weight=2);body.add(mid,weight=3);body.add(right,weight=2)
        ttk.Label(left,text='Páginas • seleção múltipla',style='WHead.TLabel').pack(anchor='w')
        box=tk.Listbox(left,selectmode='extended',exportselection=False);box.pack(fill='both',expand=True,pady=6)
        for r in self.rows:box.insert('end',r['name'])
        ttk.Label(mid,text='Grupos de análise independentes',style='WHead.TLabel').pack(anchor='w')
        lb=tk.Listbox(mid,selectmode='extended',exportselection=False);lb.pack(fill='both',expand=True,pady=6)
        def refresh():
            lb.delete(0,'end')
            for p in profiles:lb.insert('end',f'{p["name"]} • {len(p["pages"])} páginas')
        def select(e=None):
            if not lb.curselection():return
            p=profiles[lb.curselection()[0]];box.selection_clear(0,'end')
            for i,ident in enumerate(ids):
                if ident in p['pages']:box.selection_set(i)
        def set_profile(new=True):
            pids=[ids[i] for i in box.curselection()]
            if not pids:return messagebox.showinfo('Perfis','Selecione as páginas.',parent=self.app)
            old=profiles[lb.curselection()[0]] if not new and lb.curselection() else None
            name=simpledialog.askstring('Perfil','Nome do perfil:',initialvalue=old['name'] if old else '',parent=self.app)
            if not name:return
            note=simpledialog.askstring('Perfil','Observações sobre a escrita:',initialvalue=old.get('note','') if old else '',parent=self.app)
            if note is None:return
            candidate=[p for p in profiles if p is not old]
            candidate.append({'id':old['id'] if old else uuid.uuid4().hex,'name':name,'note':note,'pages':pids})
            try:store.set_profiles(candidate,ids,cross.get());profiles[:]=candidate;refresh();status.configure(text='Perfis salvos.')
            except ValueError as e:self.r9_error(e)
        def remove():
            if not lb.curselection():return
            p=profiles[lb.curselection()[0]]
            if not messagebox.askyesno('Perfil','Remover apenas o agrupamento, mantendo páginas e dados?',parent=self.app):return
            candidate=[x for x in profiles if x is not p];store.set_profiles(candidate,ids,cross.get());profiles[:]=candidate;refresh()
        def combine():
            chosen=[profiles[i] for i in lb.curselection()]
            if len(chosen)<2:return messagebox.showinfo('Perfis','Selecione dois perfis com Ctrl.',parent=self.app)
            name=simpledialog.askstring('Combinar','Nome do novo perfil:',parent=self.app)
            if not name:return
            joined=set(x for p in chosen for x in p['pages']);candidate=[p for p in profiles if p not in chosen]+[{'id':uuid.uuid4().hex,'name':name,'note':'Combinação explicitamente confirmada.','pages':[x for x in ids if x in joined]}]
            store.set_profiles(candidate,ids,cross.get());profiles[:]=candidate;refresh()
        def split():
            if len(lb.curselection())!=1:return messagebox.showinfo('Perfis','Selecione um perfil e depois as páginas a separar.',parent=self.app)
            old=profiles[lb.curselection()[0]];take={ids[i] for i in box.curselection()}
            if not take or not take<set(old['pages']):return messagebox.showinfo('Perfis','Selecione um subconjunto do perfil original.',parent=self.app)
            name=simpledialog.askstring('Dividir','Nome do novo perfil:',parent=self.app)
            if not name:return
            candidate=[p for p in profiles if p is not old]+[{**old,'pages':[i for i in old['pages'] if i not in take]},{'id':uuid.uuid4().hex,'name':name,'note':'Separado por revisão humana.','pages':[i for i in ids if i in take]}]
            store.set_profiles(candidate,ids,cross.get());profiles[:]=candidate;refresh()
        def detect():
            import numpy as np,cv2
            chosen=[self.rows[i] for i in box.curselection()] or list(self.rows)
            if len(chosen)>200:return messagebox.showinfo('Perfis','Selecione até 200 páginas por análise.',parent=self.app)
            descriptors=[];sources=[]
            for row in chosen:
                try:
                    source,im=self.r9_open_image(row);im.thumbnail((480,640));mask,_=ink_and_ruling(im,20,False);a=np.array(mask)
                    n,_,stats,_=cv2.connectedComponentsWithStats((a>0).astype('uint8'));areas=stats[1:,4];sizes=areas[areas>3]
                    descriptors.append([float((a>0).mean()),float(len(sizes)/max(1,a.size)*1000),float(np.median(sizes)/a.size*1000) if len(sizes) else 0.,float((a>0).mean(axis=1).std())])
                    sources.append({'page':row['id'],'sha':source['sha']})
                except (OSError,ValueError):continue
            if len(descriptors)<3:return messagebox.showinfo('Perfis','Amostra insuficiente.',parent=self.app)
            arr=np.array(descriptors);med=np.median(arr,axis=0);mad=np.median(abs(arr-med),axis=0);norm=(arr-med)/np.maximum(mad,1e-5);delta=np.linalg.norm(np.diff(norm,axis=0),axis=1);cut=float(np.median(delta)+3*np.median(abs(delta-np.median(delta))))
            boundaries=[{'previous':sources[i],'next':sources[i+1],'distance':float(d)} for i,d in enumerate(delta) if d>max(2.,cut)]
            write_new(store.root/'profile-proposals'/(uuid.uuid4().hex+'.json'),{'created':now(),'sources':sources,'method':'optical descriptor change candidate','boundaries':boundaries,'threshold':cut,'human_confirmed':False})
            status.configure(text=f'{len(boundaries)} transições candidatas em {len(sources)} páginas; nenhum perfil alterado.')
            msg='\n'.join(x['previous']['page']+' → '+x['next']['page'] for x in boundaries[:15]) or 'Nenhuma transição forte encontrada.'
            messagebox.showinfo('Mudança de padrão • candidatos',msg,parent=self.app)

        lb.bind('<<ListboxSelect>>',select)
        for text,cmd in [('Novo perfil',lambda:set_profile(True)),('Editar perfil / páginas',lambda:set_profile(False)),('Combinar perfis',combine),('Dividir perfil',split),('Detectar mudança de padrão',detect),('Remover agrupamento',remove)]:
            ttk.Button(mid,text=text,style='WButton.TButton',command=cmd).pack(fill='x',pady=3)
        ttk.Label(right,text='Escopo automático',style='WHead.TLabel').pack(anchor='w')
        cross=tk.BooleanVar(value=data.get('cross_profiles',False))
        ttk.Label(right,text='Analisar separadamente é o padrão. Cruzamentos entre perfis são opcionais.',style='WMuted.TLabel',wraplength=260).pack(anchor='w',pady=8)
        ttk.Checkbutton(right,text='Cruzar entre perfis',variable=cross,command=lambda:store.set_profiles(profiles,ids,cross.get())).pack(anchor='w')
        status=ttk.Label(right,text='Aguardando análise.',style='WMuted.TLabel',wraplength=260);status.pack(anchor='w',pady=10)
        # A real automatic profile-bounded optical analysis; no unsupported semantic inference.
        from .r13_project import write_new,now
        work={'cancel':False,'pause':False,'results':[]}
        def run():
            if work.get('running'):return
            if not profiles:return messagebox.showinfo('Análise','Crie perfis primeiro.',parent=self.app)
            tasks=[(p['id'],p['name'],r) for p in profiles for r in self.rows if r['id'] in p['pages']]
            work.update(running=True,pause=False,cancel=False,results=[],tasks=tasks,total=len(tasks));tick()
        def tick():
            if not c.winfo_exists() or work['cancel']:work['running']=False;return
            if work['pause']:c.after(250,tick);return
            if not work['tasks']:
                work['running']=False
                out={'created':now(),'profiles':copy.deepcopy(profiles),'cross_profiles_requested':cross.get(),'results':work['results'],'scope':'análise óptica inicial; sem tradução automática'}
                write_new(store.root/'analysis'/(uuid.uuid4().hex+'.json'),out)
                status.configure(text=f'{len(work["results"])} páginas analisadas. Revisão disponível; tradução ainda requer cruzamento.');return
            pid,name,row=work['tasks'].pop(0)
            try:
                source,im=self.r9_open_image(row);im.thumbnail((1200,1200));mask,ruling=ink_and_ruling(im)
                import numpy as np
                a=np.array(mask)
                # contiguous line bands are candidates, not verified characters
                occupied=np.flatnonzero((a>0).mean(axis=1)>.04)
                intervals=[]
                for y in occupied:
                    if intervals and int(y)==intervals[-1][-1]+1:intervals[-1][-1]=int(y)
                    else:intervals.append([int(y),int(y)])
                work['results'].append({'profile_id':pid,'page':row['id'],'source_sha256':source['sha'],'ink_fraction':float((a>0).mean()),'line_candidates':intervals,'state':'a_revisar'})
            except (ValueError,OSError,KeyError) as e:work['results'].append({'profile_id':pid,'page':row['id'],'error':str(e),'state':'falha'})
            status.configure(text=f'{len(work["results"])}/{work["total"]} páginas • {name}');c.after(20,tick)
        for text,cmd in [('Iniciar análise óptica',run),('Pausar',lambda:work.update(pause=True)),('Retomar',lambda:work.update(pause=False)),('Abrir revisão',lambda:self.r21_action('review'))]:
            ttk.Button(right,text=text,style='WButton.TButton',command=cmd).pack(fill='x',pady=4)
        refresh()

