"""Illustrated native ESCRIBA hubs using exact approved image crops."""
import base64
import io
import tkinter as tk
from tkinter import ttk,messagebox
from PIL import Image,ImageTk
from .r21_hubs_art_assets import ART

BG='#f8f4ee'; PAPER='#fffdf9'; NAVY='#102752'; SECOND='#354960'

class R21HubsArt:
    def _r21_hub_art(self,host,key):
        cv=tk.Canvas(host,bg=PAPER,highlightthickness=0,width=1,height=1,takefocus=False)
        im=Image.open(io.BytesIO(base64.b64decode(ART[key]))).convert('RGB')
        cv._original_art=im
        def draw(e):
            pic=im.copy();pic.thumbnail((max(1,e.width),max(1,e.height)),Image.Resampling.LANCZOS)
            cv._art_photo=ImageTk.PhotoImage(pic,master=cv)
            cv.delete('all');cv.create_image(e.width/2,e.height/2,image=cv._art_photo) if key in {'create','edit','convert','book','resume'} else cv.create_image(e.width/2,0,image=cv._art_photo,anchor='n')
        cv.bind('<Configure>',draw)
        return cv

    def _r21_hub_art_base(self,title,code,subtitle):
        host=self._r21_hub(title,code)
        if host is None:return None
        style=ttk.Style(self.app)
        style.configure('R21Hub.TFrame',background=BG)
        style.configure('R21HubCard.TFrame',background=PAPER,borderwidth=1,relief='solid',bordercolor='#85a6ce')
        style.configure('R21HubContent.TFrame',background=PAPER,borderwidth=0,relief='flat')
        style.configure('R21HubCTA.TButton',font=('Segoe UI Semibold',14),foreground='white',background='#064584',padding=(8,7))
        style.map('R21HubCTA.TButton',background=[('active','#0b589c'),('disabled','#7096bd')],foreground=[('disabled','#f1f4fa')])
        for child in host.winfo_children():
            if isinstance(child,ttk.Frame) and any(isinstance(x,ttk.Label) and x.cget('text')==title for x in child.winfo_children()):
                child.pack_forget();break
        body=ttk.Frame(host,style='R21Hub.TFrame',padding=(12,4));body.pack(fill='both',expand=True)
        head=ttk.Frame(body,style='R21Hub.TFrame');head.pack(fill='x',pady=(2,8))
        ttk.Button(head,text='‹ Menu principal',style='WButton.TButton',command=self.home).place(x=0,y=7)
        heading=tk.Label(head,text=title,bg=BG,fg=NAVY,font=('Segoe UI Semibold',30));heading.pack()
        subtitle_label=tk.Label(head,text=subtitle,bg=BG,fg=SECOND,font=('Segoe UI',16),wraplength=1000);subtitle_label.pack()
        tk.Label(body,text='ESCRIBA  •  Espaço de trabalho local',bg=BG,fg=SECOND,font=('Segoe UI',10)).pack(side='bottom',pady=(5,0))
        def resize(e):
            compact=e.width<1300
            heading.configure(font=('Segoe UI Semibold',25 if compact else 30))
            subtitle_label.configure(font=('Segoe UI',13 if compact else 16),wraplength=e.width-20)
        body.bind('<Configure>',resize)
        return body

    def _r21_hub_art_card(self,parent,key,title,desc,cta,callback,horizontal):
        card=ttk.Frame(parent,style='R21HubCard.TFrame',padding=7)
        art=self._r21_hub_art(card,key)
        labels=ttk.Frame(card,style='R21HubContent.TFrame',padding=(8,3))
        if horizontal:
            card.columnconfigure(0,weight=55,uniform='split')
            card.columnconfigure(1,weight=45,uniform='split')
            card.rowconfigure(0,weight=1)
            art.grid(row=0,column=0,sticky='nsew')
            labels.grid(row=0,column=1,sticky='nsew',padx=(6,0))
        else:
            card.columnconfigure(0,weight=1)
            card.rowconfigure(0,weight=3,uniform='vertical')
            card.rowconfigure(1,weight=2,uniform='vertical')
            art.grid(row=0,column=0,sticky='nsew')
            labels.grid(row=1,column=0,sticky='nsew')
        title_widget=tk.Label(labels,text=title,bg=PAPER,fg=NAVY,font=('Segoe UI Semibold',20),anchor='w',justify='left')
        title_widget.pack(fill='x',pady=(2,2))
        desc_widget=tk.Label(labels,text=desc,bg=PAPER,fg=SECOND,font=('Segoe UI',13),anchor='w',justify='left')
        desc_widget.pack(fill='x')
        button=ttk.Button(labels,text=cta,style='R21HubCTA.TButton',command=callback)
        button.pack(side='bottom',fill='x',pady=(6,3))
        def adjust(e):
            compact=self.app.winfo_width()<1300
            w=max(110,e.width-20)
            title_widget.configure(font=('Segoe UI Semibold',15 if compact else 20),wraplength=w)
            desc_widget.configure(font=('Segoe UI',10 if compact else 13),wraplength=w)
        labels.bind('<Configure>',adjust)
        return card,button

    def r21_creation(self):
        body=self._r21_hub_art_base('Criação e edição','creation','Crie documentos, transforme modelos ou monte livros.')
        if body is None:return
        self.proj=None
        strip=ttk.Frame(body,style='R21HubCard.TFrame',padding=8);strip.pack(side='bottom',fill='x',pady=(7,0))
        tk.Label(strip,text='Modelos disponíveis',bg=PAPER,fg=NAVY,font=('Segoe UI Semibold',16)).pack(side='left',padx=5)
        for title,cb in [('Currículos',self.r21_create_document),('Portfólios',self.r21_create_document),('Documentos',self.r21_create_document),('Livros',self.r21_book_create)]:
            ttk.Button(strip,text=title,style='WButton.TButton',command=cb).pack(side='left',padx=3)
        ttk.Button(strip,text='Ver modelos',style='R21HubCTA.TButton',command=self.r21_create_document).pack(side='right',padx=4)
        ttk.Button(strip,text='Digestor IA',style='WButton.TButton',command=self.digestor).pack(side='right',padx=3)
        grid=ttk.Frame(body,style='R21Hub.TFrame');grid.pack(fill='both',expand=True)
        for i in range(2):grid.columnconfigure(i,weight=1,uniform='hubcols');grid.rowconfigure(i,weight=1,uniform='hubrows')
        entries=[
            ('create','Criar documento','Comece do zero ou use um modelo.','Criar',self.r21_create_document),
            ('edit','Editar documento','Abra um arquivo e ajuste seu conteúdo.','Editar',self.r21_edit_document),
            ('convert','Converter documento','Reorganize as informações em outro modelo ou formato.','Converter',self.r21_convert),
            ('book','Criar livro','Monte páginas, capas e encadernação.','Montar livro',self.r21_book_create)]
        self.r21_hub_art_buttons={}
        for i,entry in enumerate(entries):
            card,button=self._r21_hub_art_card(grid,*entry,horizontal=True)
            card.grid(row=i//2,column=i%2,sticky='nsew',padx=5,pady=5)
            self.r21_hub_art_buttons[entry[0]]=button

    def r21_digitize(self):
        body=self._r21_hub_art_base('Digitalização e tradução','digitize_hub','Preserve a origem, extraia o conteúdo e investigue sua tradução.')
        if body is None:return
        bottom=ttk.Frame(body,style='R21Hub.TFrame');bottom.pack(side='bottom',fill='x',pady=(7,0))
        line=ttk.Frame(bottom,style='R21Hub.TFrame');line.pack(fill='x',pady=(0,4))
        tk.Label(line,text='Projetos de digitalização',bg=BG,fg=NAVY,font=('Segoe UI Semibold',19)).pack(side='left',padx=5)
        search=tk.StringVar();self.r21_hub_search=search
        ttk.Entry(line,textvariable=search,width=27).pack(side='right',padx=(3,5))
        ttk.Label(line,text='Buscar projeto:',style='WMuted.TLabel').pack(side='right')
        row=ttk.Frame(bottom,style='R21HubCard.TFrame',padding=5);row.pack(fill='x',padx=5)
        art=self._r21_hub_art(row,'resume');art.configure(width=180,height=52);art.pack(side='left',padx=(0,8))
        selected=tk.StringVar()
        combo=ttk.Combobox(row,state='readonly',textvariable=selected,width=26);combo.pack(side='left',fill='x',expand=True,padx=8)
        self.r21_hub_project_select=combo
        items=list(self.catalog.list().items())
        current=self.proj.ident if self.proj else None
        choices=[]
        def filter_projects(*args):
            previous=choices[combo.current()][0] if 0<=combo.current()<len(choices) else current
            q=search.get().strip().casefold()
            choices[:]=[(ident,p) for ident,p in items if q in str(p.get('name','')).casefold() or q in str(ident).casefold()]
            combo.configure(values=[p['name'] for _,p in choices])
            if choices:combo.current(next((i for i,(ident,_) in enumerate(choices) if ident==previous),0))
            else:selected.set('Nenhum projeto encontrado')
        def start(code):
            i=combo.current()
            if not 0<=i<len(choices):return messagebox.showinfo('Projeto','Crie ou selecione um projeto.',parent=self.app)
            self.r21_open_context(choices[i][0],code)
        ttk.Button(row,text='+ Novo projeto',style='WButton.TButton',command=self.new).pack(side='right',padx=4)
        resume=ttk.Button(row,text='Retomar projeto',style='R21HubCTA.TButton',command=lambda:start('01'));resume.pack(side='right',padx=4)
        search.trace_add('write',filter_projects)
        filter_projects()
        grid=ttk.Frame(body,style='R21Hub.TFrame');grid.pack(fill='both',expand=True)
        grid.rowconfigure(0,weight=1)
        entries=[
            ('digitize','Digitalizar e organizar','Importe páginas, prepare imagens, separe grupos/linhas e símbolos.','Digitalizar',lambda:start('01')),
            ('analyze','Analisar e traduzir','Cruze recorrências, dicas do autor e hipóteses linguísticas.','Analisar',lambda:start('profiles')),
            ('rebuild','Reconstruir livro','Reconstitua páginas e encadernação, gere PDF.','Reconstruir',lambda:start('book3d'))]
        self.r21_hub_art_buttons={'resume':resume}
        for i,entry in enumerate(entries):
            grid.columnconfigure(i,weight=1,uniform='hubcols')
            card,button=self._r21_hub_art_card(grid,*entry,horizontal=False)
            card.grid(row=0,column=i,sticky='nsew',padx=5,pady=5)
            self.r21_hub_art_buttons[entry[0]]=button
