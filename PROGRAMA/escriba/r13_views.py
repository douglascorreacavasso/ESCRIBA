"""Projeto e livro: navegação separada, sem processamento implícito."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from PIL import Image,ImageTk
import threading,queue
from .r13_project import ProjectState,dictionary,suggest,crop_fingerprint
from .projeto_revisao import validbox
from .r14_ptbr import review as ptbr_review,available as ptbr_available
BG='#f2f5fa';CARD='#ffffff';BLUE='#2a60db';MUTED='#68758b';TEXT='#182336'
class R13Views:
    def project_home(self):
        if not self.safe_leave():return
        self.book_stop()
        if getattr(self,'writing_request',None):self.writing_request.set();self.writing_request=None
        self.app._project_technical=False
        for w in self.app._project_legacy_header:w.pack_forget()
        for w in self.legacy:w.pack_forget()
        self.pack(fill='both',expand=True,before=self.app.status);self.clear();self.proj=None;self.current_view='home';self.configure(style='W.TFrame',padding=18);self.modern_header();self.active=''
        self.nav_buttons={};self.cards={}
        ttk.Label(self,text='PROJETOS / LIVROS',style='WTitle.TLabel',font=('Segoe UI Semibold',20)).pack(anchor='w')
        ttk.Label(self,text='Escolha um projeto. Nenhum livro é aberto automaticamente.',style='W.TLabel').pack(anchor='w',pady=8)
        toolbar=ttk.Frame(self,style='WInner.TFrame',padding=12);toolbar.pack(fill='x',pady=(6,18))
        ttk.Button(toolbar,text='+ Novo projeto',style='WPrimary.TButton',command=self.new).pack(side='left')
        self.home_tab=tk.StringVar(value='Projetos');self.home_query=tk.StringVar()
        ttk.Button(toolbar,text='Projetos',style='WButton.TButton',command=lambda:self.home_tab.set('Projetos')).pack(side='left',padx=8)
        ttk.Button(toolbar,text='Histórico',style='WButton.TButton',command=lambda:self.home_tab.set('Histórico')).pack(side='left')
        ttk.Label(toolbar,text='Buscar projeto',style='WCard.TLabel').pack(side='right',padx=8)
        ttk.Entry(toolbar,textvariable=self.home_query,width=32).pack(side='right')
        body=ttk.Frame(self,style='W.TFrame');body.pack(fill='both',expand=True)
        cv=tk.Canvas(body,bg=BG,highlightthickness=0);cv.pack(side='left',fill='both',expand=True)
        sy=ttk.Scrollbar(body,orient='vertical',command=cv.yview);sy.pack(side='right',fill='y');cv.configure(yscrollcommand=sy.set)
        grid=ttk.Frame(cv,style='W.TFrame');w=cv.create_window(0,0,window=grid,anchor='nw');grid.bind('<Configure>',lambda e:cv.configure(scrollregion=cv.bbox('all')));cv.bind('<Configure>',lambda e:cv.itemconfigure(w,width=e.width))
        self.home_grid=grid
        self.home_projects=self.catalog.list()
        self.home_tab.trace_add('write',lambda *_:self.home_cards());self.home_query.trace_add('write',lambda *_:self.home_cards());self.home_cards()
    def home_cards(self):
        grid=self.home_grid
        for w in grid.winfo_children():w.destroy()
        self.cards={}
        query=self.home_query.get().strip().casefold()
        if self.home_tab.get()=='Histórico':
            for i,h in enumerate(x for x in self.project_state.history() if query in x.get('name','').casefold()):
                row=ttk.Frame(grid,style='WCard.TFrame',padding=18);row.grid(row=i,column=0,sticky='ew',padx=8,pady=6);grid.columnconfigure(0,weight=1)
                ttk.Label(row,text=h.get('name','Projeto'),style='WHead.TLabel').pack(side='left');ttk.Label(row,text=h.get('mode','Livro')+' • '+str(h.get('at',''))[:10],style='WMuted.TLabel').pack(side='right')
            return
        for col in range(3):grid.columnconfigure(col,weight=1,uniform='project-card')
        for i,(ident,pr) in enumerate((k,v) for k,v in self.home_projects.items() if query in v['name'].casefold()):
            c=ttk.Frame(grid,style='WCard.TFrame',padding=20);c.grid(row=i//3,column=i%3,padx=12,pady=12,sticky='nsew')
            book=tk.Canvas(c,width=280,height=175,bg='#e9effa',highlightthickness=0);book.pack(fill='x',pady=(0,12))
            def cover(ev=None,book=book):
                book.delete('all');w=book.winfo_width();h=book.winfo_height();cx=w/2;cy=h/2
                book.create_rectangle(cx-49,cy-62,cx+57,cy+68,fill='#b9c9e8',outline='')
                book.create_rectangle(cx-57,cy-68,cx+49,cy+62,fill='#2853a5',outline='#142e67',width=2)
                book.create_rectangle(cx-51,cy-65,cx-45,cy+59,fill='#d6e6fa',outline='')
                book.create_line(cx-26,cy-36,cx+27,cy-36,fill='#d9e7fd',width=2)
                book.create_line(cx-26,cy-28,cx+12,cy-28,fill='#d9e7fd',width=2)
            book.bind('<Configure>',cover);book.bind('<Button-1>',lambda e,k=ident:self.open(k))
            ttk.Label(c,text=pr['name'],style='WHead.TLabel',font=('Segoe UI Semibold',14),wraplength=265).pack(anchor='w')
            ttk.Label(c,text='● Índice existente' if pr['ready'] else '● Falta processar',style='WMuted.TLabel').pack(anchor='w',pady=8)
            b=ttk.Button(c,text='Abrir projeto ›',style='WPrimary.TButton',command=lambda k=ident:self.open(k));b.pack(fill='x',pady=(6,0));self.cards[ident]=b
    def remember_mode(self,mode):
        if not self.proj:return
        row=self.rows[self.book_index] if self.rows and 0<=self.book_index<len(self.rows) else None
        self.project_state.remember(self.proj.namespace,self.proj.name,row['id'] if row else None,mode)
    def modebar(self,content,active):
        if not self.proj:return
        bar=ttk.Frame(content,style='WInner.TFrame');bar.pack(fill='x',pady=(0,10))
        ttk.Button(bar,text='‹ Projetos',style='WButton.TButton',command=self.home).pack(side='left',padx=(0,8))
        for name,fn in [('Livro',self.mode_book),('Tradução',self.mode_translation),('Mineração',self.mode_mining),('Extração',lambda:self.route('03')),('Revisão',self.mode_review),('Escrita cursiva',self.mode_writing)]:
            ttk.Button(bar,text=name,style='WActive.TButton' if active==name else 'WButton.TButton',command=fn).pack(side='left',padx=2)
        ttk.Button(bar,text='Mesas ▾',style='WButton.TButton',command=self.command_palette).pack(side='left',padx=2)
        ttk.Label(bar,text='Projeto: '+self.proj.name,style='WMuted.TLabel',wraplength=230).pack(side='right')
    def book_stop(self):
        self.book_play=False
        if getattr(self,'book_timer',None) is not None:
            try:self.app.after_cancel(self.book_timer)
            except tk.TclError:pass
            self.book_timer=None
        if getattr(self,'book_anim_timer',None) is not None:
            try:self.app.after_cancel(self.book_anim_timer)
            except tk.TclError:pass
            self.book_anim_timer=None
        self.book_animating=False
    def mode_book(self):
        if not self.proj or not self.safe_leave():return
        self.book_stop();self.flow_mode='Livro';self.remember_mode('Livro')
        c=self.shell('LIVRO — LEITURA E FOLHEAR','01');self.current_view='book'
        ctl=ttk.Frame(c,style='WInner.TFrame');ctl.pack(fill='x',pady=4)
        ttk.Button(ctl,text='‹ Página anterior',style='WButton.TButton',command=lambda:self.book_turn(-1)).pack(side='left')
        ttk.Button(ctl,text='Próxima página ›',style='WPrimary.TButton',command=lambda:self.book_turn(1)).pack(side='left',padx=6)
        self.book_motion=tk.BooleanVar(value=True);ttk.Checkbutton(ctl,text='Transição animada',variable=self.book_motion).pack(side='left',padx=8)
        self.book_play_button=ttk.Button(ctl,text='Reproduzir',style='WButton.TButton',command=self.book_toggle);self.book_play_button.pack(side='left')
        self.book_label=ttk.Label(ctl,text='',style='WCard.TLabel');self.book_label.pack(side='right')
        self.book_canvas=tk.Canvas(c,bg='#e8edf4',highlightthickness=1,highlightbackground='#d8dde6');self.book_canvas.pack(fill='both',expand=True)
        self.book_canvas.bind('<Configure>',lambda e:self.book_draw() if not self.book_animating else None)
        self.book_canvas.bind('<Left>',lambda e:self.book_turn(-1));self.book_canvas.bind('<Right>',lambda e:self.book_turn(1));self.book_canvas.bind('<space>',lambda e:self.book_toggle())
        self.book_canvas.bind('<Button-1>',lambda e:self.book_canvas.focus_set())
        ttk.Label(c,text='← → navegam • Espaço reproduz/pausa • imagens de origem, nenhuma reconstrução inferida.',style='W.TLabel').pack(anchor='w',pady=5)
        self.book_draw()
    def book_image(self,index,pil=False):
        if not self.rows:return None
        row=self.rows[index];source,im=self.r9_open_image(row)
        w=max(180,self.book_canvas.winfo_width()-70);h=max(120,self.book_canvas.winfo_height()-35)
        im.thumbnail((w,h));return im if pil else ImageTk.PhotoImage(im)
    def book_draw(self):
        c=self.book_canvas
        if not c.winfo_exists():return
        c.delete('all')
        if not self.rows:
            self.book_label.configure(text='Sem páginas indexadas');c.create_text(20,20,text='Falta processar / importar páginas.',anchor='nw',fill=TEXT);return
        try:
            self.book_photo=self.book_image(self.book_index);cx=c.winfo_width()/2;cy=c.winfo_height()/2;ww=self.book_photo.width();hh=self.book_photo.height();c.create_rectangle(cx-ww/2+8,cy-hh/2+7,cx+ww/2+10,cy+hh/2+10,fill='#b8c3d4',outline='');c.create_rectangle(cx-ww/2-5,cy-hh/2-3,cx+ww/2+5,cy+hh/2+3,fill='#faf6e9',outline='#c3cad4');c.create_image(cx,cy,image=self.book_photo);c.create_line(cx-ww/2-2,cy-hh/2,cx-ww/2-2,cy+hh/2,fill='#a2afbf',width=2)
            self.book_label.configure(text=f'{self.book_index+1}/{len(self.rows)} • '+self.rows[self.book_index]['name'])
        except (ValueError,OSError,KeyError) as e:c.create_text(20,20,text='Origem indisponível: '+str(e),anchor='nw',fill=TEXT,width=max(180,c.winfo_width()-40))
    def book_turn(self,delta):
        if not self.rows or self.book_animating:return
        nxt=max(0,min(len(self.rows)-1,self.book_index+delta))
        if nxt==self.book_index:return
        if not self.book_motion.get():
            self.book_index=nxt;self.remember_mode('Livro');self.book_draw();return
        c=self.book_canvas
        try:old=self.book_image(self.book_index,True);new=self.book_image(nxt,True)
        except (ValueError,OSError,KeyError):self.book_index=nxt;self.book_draw();return
        self.book_frames=(old,new);self.book_animating=True;self.book_frame_count=0;w=c.winfo_width();h=c.winfo_height();direction=1 if delta>0 else -1
        def frame(k=0):
            if not c.winfo_exists():self.book_animating=False;return
            # Perspective-like leaf fold: actual source compressed then next expanded.
            c.delete('all');t=k/12;leaf=old if t<.5 else new;fraction=abs(1-2*t)
            fraction=max(.012,fraction);ww=max(2,round(leaf.width*fraction));hh=leaf.height
            strip=leaf.resize((ww,hh),Image.Resampling.BILINEAR);self.book_anim_photo=ImageTk.PhotoImage(strip)
            hinge=w/2-direction*leaf.width/2;cx=hinge+direction*ww/2
            c.create_rectangle(w/2-leaf.width/2+6,h/2-hh/2+6,w/2+leaf.width/2+9,h/2+hh/2+9,fill='#bac3d1',outline='')
            c.create_rectangle(w/2-leaf.width/2,h/2-hh/2,w/2+leaf.width/2,h/2+hh/2,fill='#f6f0df',outline='#c9d0dd')
            c.create_image(cx,h/2,image=self.book_anim_photo);c.create_line(cx+direction*ww/2,h/2-hh/2,cx+direction*ww/2,h/2+hh/2,fill='#969da8',width=2);self.book_frame_count+=1
            if k<12:self.book_anim_timer=self.app.after(18,lambda:frame(k+1))
            else:
                self.book_animating=False;self.book_anim_timer=None;self.book_index=nxt;self.remember_mode('Livro');self.book_draw()
        frame()
    def book_toggle(self):
        if self.book_play:
            self.book_stop();self.book_play_button.configure(text='Reproduzir');self.book_draw();return
        self.book_play=True;self.book_play_button.configure(text='Pausar')
        def tick():
            if not self.book_play or not self.book_canvas.winfo_exists():return
            if self.book_index>=len(self.rows)-1:self.book_stop();self.book_play_button.configure(text='Reproduzir');return
            self.book_turn(1);self.book_timer=self.app.after(2200,tick)
        tick()
    def mode_translation(self):
        if not self.proj or not self.safe_leave():return
        self.book_stop();self.flow_mode='Tradução';self.remember_mode('Tradução');self.translation()
    def mode_review(self):
        if not self.proj or not self.safe_leave():return
        self.book_stop();self.flow_mode='Revisão';self.remember_mode('Revisão')
        if self.rows:self.review(self.rows[self.book_index])
        else:self.gallery()
    def mode_mining(self):
        if not self.proj or not self.safe_leave():return
        self.book_stop();self.flow_mode='Mineração';self.remember_mode('Mineração');c=self.shell('MINERAÇÃO — ETAPAS DO PROJETO','01');self.current_view='mining'
        body=ttk.Frame(c,style='W.TFrame');body.pack(fill='both',expand=True);self.page_preview_panel(body,245)
        tabs=ttk.Notebook(body,style='W.TNotebook');tabs.pack(fill='both',expand=True);self.mining_tabs={};self.mining_tables={}
        for label in ('1 • Páginas','2 • Símbolos','3 • Organização das páginas'):
            f=ttk.Frame(tabs,padding=10,style='WCard.TFrame');tabs.add(f,text=label);self.mining_tabs[label]=f
            ttk.Label(f,text='Estado do índice existente • nenhuma mineração é iniciada ao abrir.',style='WHead.TLabel').pack(anchor='w',pady=5)
            table=self.r11_table(f,('page','state','detail'),('Página / face','Estado registrado','Evidência'),[220,260,280])
            for ix,row in enumerate(self.rows):
                if label.startswith('1'):state=row['state'];detail='SHA '+row.get('sha','')[:12]
                elif label.startswith('2'):
                    try:source=self.proj.page(row);sy=source['symbols'];state=f'{len(sy)} marcações indexadas' if sy else 'Falta processar / validar';detail=f'{sum(x.get("label")=="Sem grupo" for x in sy)} sem grupo • revisão pendente'
                    except (OSError,KeyError,ValueError):state='Origem/índice indisponível';detail='Sem inferência'
                else:state=f'Ordem candidata {ix+1}';detail='Não confirma a página física'
                table.insert('','end',iid=str(ix),values=(row['name'],state,detail))
            self.mining_tables[label]=table
            def select(e=None,t=table):
                if t.selection():self.page_preview_select(self.rows[int(t.selection()[0])])
            def edit(e=None,t=table):
                if t.selection():self.page_edit(self.rows[int(t.selection()[0])])
            table.bind('<<TreeviewSelect>>',select);table.bind('<Double-Button-1>',edit)
            def inspect(t=table):
                if t.selection() and self.page_preview_select(self.rows[int(t.selection()[0])],pulse=False):self.review_selected_page()
            ttk.Button(f,text='Revisar página / sinais selecionados',style='WPrimary.TButton',command=inspect).pack(anchor='e',pady=8)
        ttk.Button(c,text='Detalhes do acervo e importação',style='WButton.TButton',command=self.gallery).pack(anchor='w',pady=6)
    def mode_writing(self):
        if not self.proj or not self.safe_leave():return
        self.book_stop();self.flow_mode='Escrita cursiva';self.remember_mode('Escrita cursiva');c=self.shell('ESCRITA CURSIVA — PORTUGUÊS / REVISÃO HUMANA','04');self.current_view='writing';self.writing_dirty=False;self.writing_dict=None;self.writing_associations=[];self.writing_decisions=[];self.writing_request=None;self.writing_queue=None
        left,side=self.r11_split(c,width=315)
        self.writing_canvas=tk.Canvas(left,bg='#e8edf4',height=220,highlightthickness=0);self.writing_canvas.pack(fill='both',expand=True)
        self.writing_canvas.bind('<Configure>',lambda e:self.writing_draw())
        self.writing_text=tk.Text(left,height=7,wrap='word',bg='white',fg=TEXT);self.writing_text.pack(fill='x',pady=6);self.writing_text.bind('<<Modified>>',self.writing_change);self.writing_text.edit_modified(False)
        footer=ttk.Frame(left,style='WInner.TFrame');footer.pack(fill='x',pady=4)
        ttk.Button(footer,text='Salvar versão separada',style='WPrimary.TButton',command=self.writing_save).pack(side='left',padx=4)
        ttk.Button(footer,text='Restaurar última versão',style='WButton.TButton',command=self.writing_restore).pack(side='left',padx=4)
        ttk.Button(footer,text='Descartar rascunho',style='WButton.TButton',command=self.writing_discard).pack(side='left',padx=4)
        self.writing_status=ttk.Label(side,text='Ortografia VERO PT-BR disponível offline; regras de concordância limitadas. HTR não disponível. Imagem original preservada.',style='WMuted.TLabel',wraplength=260);self.writing_status.pack(anchor='w',pady=6)
        ttk.Label(side,text='ORDEM DE SÍMBOLOS / MARCAÇÕES',style='WHead.TLabel',wraplength=260).pack(anchor='w',pady=(5,3))
        self.writing_list=tk.Listbox(side,height=5,exportselection=False,bg='#f5f7fb',fg=TEXT,selectbackground=BLUE);self.writing_list.pack(fill='x')
        self.writing_list.bind('<<ListboxSelect>>',lambda e:self.writing_draw())
        row=ttk.Frame(side,style='WInner.TFrame');row.pack(fill='x')
        ttk.Button(row,text='↑',style='WButton.TButton',command=lambda:self.writing_move(-1)).pack(side='left');ttk.Button(row,text='↓',style='WButton.TButton',command=lambda:self.writing_move(1)).pack(side='left')
        self.writing_assoc=ttk.Entry(side);self.writing_assoc.pack(fill='x',pady=5)
        ttk.Button(side,text='Homologar associação do sinal',style='WButton.TButton',command=self.writing_associate).pack(fill='x')
        ttk.Button(side,text='Consultar associação exata',style='WButton.TButton',command=self.writing_lookup).pack(fill='x')
        ttk.Button(side,text='Importar lista de palavras UTF-8',style='WButton.TButton',command=self.writing_dictionary).pack(fill='x',pady=5)
        ttk.Button(side,text='Revisar ortografia e gramática',style='WButton.TButton',command=self.writing_suggest).pack(fill='x')
        self.writing_suggestions=tk.Listbox(side,exportselection=False,height=3,bg='#f5f7fb',fg=TEXT,selectbackground=BLUE);self.writing_suggestions.pack(fill='x',pady=5)
        self.writing_suggestions.bind('<<ListboxSelect>>',lambda e:self.writing_explain())
        ttk.Button(side,text='Aceitar sugestão selecionada',style='WButton.TButton',command=self.writing_apply).pack(fill='x')
        ttk.Button(side,text='Rejeitar sugestão selecionada',style='WButton.TButton',command=self.writing_reject).pack(fill='x')
        self.writing_source=None;self.writing_raw=None;self.writing_order=[];self.writing_marks={};self.writing_options=[];self.writing_events=[]
        if self.rows:
            try:
                self.writing_row=self.rows[self.book_index];self.writing_source,self.writing_raw=self.r9_open_image(self.writing_row)
                sy=self.proj.page(self.writing_row)['symbols'];self.writing_marks={x['id']:x for x in sy};self.writing_order=list(self.writing_marks);self.writing_render_order();self.writing_restore()
            except (ValueError,OSError,KeyError) as e:self.writing_status.configure(text=str(e))
    def writing_change(self,e=None):
        if self.writing_text.edit_modified():self.writing_dirty=True;self.writing_text.edit_modified(False)
    def writing_render_order(self):
        self.writing_list.delete(0,'end')
        for k in self.writing_order:self.writing_list.insert('end',k+' • '+self.writing_marks[k]['label'])
    def writing_draw(self):
        if getattr(self,'writing_raw',None) is None:return
        c=self.writing_canvas;ox,oy,w,h=self.r9_canvas_image(c,self.writing_raw)
        ix=self.writing_list.curselection()
        if ix:
            b=self.writing_marks[self.writing_order[ix[0]]].get('box')
            if validbox(b):c.create_rectangle(ox+w*b[0],oy+h*b[1],ox+w*b[2],oy+h*b[3],outline=BLUE,width=3)
    def writing_move(self,d):
        ix=self.writing_list.curselection()
        if not ix:return
        i=ix[0];j=max(0,min(len(self.writing_order)-1,i+d))
        if i!=j:self.writing_order[i],self.writing_order[j]=self.writing_order[j],self.writing_order[i];self.writing_render_order();self.writing_list.selection_set(j);self.writing_dirty=True
    def writing_associate(self):
        ix=self.writing_list.curselection();v=self.writing_assoc.get().strip()
        if not ix or not v:return
        k=self.writing_order[ix[0]]
        self.writing_associations.append({'symbol':k,'box':self.writing_marks[k]['box'],'text':v,'human_confirmed':True,'crop_sha256':crop_fingerprint(self.writing_raw,self.writing_marks[k]['box'])});self.writing_assoc.delete(0,'end');self.writing_dirty=True
        self.writing_status.configure(text=f'{len(self.writing_associations)} associação(ões) homologadas pelo usuário, ainda não treinadas.')
    def writing_lookup(self):
        ix=self.writing_list.curselection()
        if not ix:return
        k=self.writing_order[ix[0]];fingerprint=crop_fingerprint(self.writing_raw,self.writing_marks[k].get('box'))
        self.writing_matches=self.project_state.approved_exact(self.proj.namespace,fingerprint) if fingerprint else []
        self.writing_status.configure(text=('Associação(ões) humana(s) de recorte idêntico: '+' / '.join(self.writing_matches)+'. Confira antes de usar. Nenhuma inferência HTR.') if self.writing_matches else 'Nenhuma associação homologada para recorte idêntico.')
    def writing_dictionary(self):
        f=filedialog.askopenfilename(parent=self.app,title='Importar lista autorizada de palavras',filetypes=[('Texto UTF-8','*.txt')])
        if f:
            try:self.writing_dict=dictionary(f);self.writing_status.configure(text=f'Lista local: {len(self.writing_dict["words"])} palavras • SHA {self.writing_dict["sha"][:12]}. Sem gramática.')
            except (ValueError,OSError) as e:self.writing_dict=None;self.writing_status.configure(text=str(e))
    def writing_suggest(self):
        if getattr(self,'writing_request',None):self.writing_request.set()
        self.writing_suggestions.delete(0,'end');self.writing_options=[]
        self.writing_snapshot=self.writing_text.get('1.0','end-1c')
        if self.writing_dict:
            rows=suggest(self.writing_snapshot,self.writing_dict)
            for r in rows:r.update(kind='ortografia',rule='LISTA-LOCAL',explanation='Distância de edição na lista fornecida pelo usuário; confira a leitura.')
            self.writing_show(rows);return
        if not ptbr_available():self.writing_status.configure(text='Recurso VERO indisponível; importe lista local.');return
        snapshot=self.writing_snapshot;cancel=threading.Event();out=queue.Queue();self.writing_request=cancel;self.writing_queue=out
        self.writing_status.configure(text='Revisando offline com VERO e regras PT-BR. As sugestões precisam de aprovação.')
        def work():
            try:out.put(('ok',ptbr_review(snapshot,cancel.is_set)))
            except (ValueError,OSError,ImportError,RuntimeError) as e:out.put(('error',str(e)))
        threading.Thread(target=work,daemon=True,name='escriba-ptbr-review').start()
        self.app.after(80,lambda:self.writing_poll(out,cancel,snapshot))
    def writing_poll(self,out,cancel,snapshot):
        if cancel.is_set() or self.current_view!='writing' or not self.writing_text.winfo_exists() or self.writing_request is not cancel:return
        try:kind,value=out.get_nowait()
        except queue.Empty:self.app.after(80,lambda:self.writing_poll(out,cancel,snapshot));return
        self.writing_request=None
        if kind=='error':self.writing_status.configure(text='Motor local indisponível: '+value);return
        if snapshot!=self.writing_text.get('1.0','end-1c'):self.writing_status.configure(text='Texto alterado durante a revisão; recalcule.');return
        self.writing_show(value or [])
    def writing_show(self,rows):
        self.writing_options=[];self.writing_suggestions.delete(0,'end')
        for r in rows:
            for a in r['alternatives']:
                self.writing_options.append((r,a));self.writing_suggestions.insert('end',r['kind']+' • '+r['original']+' → '+a)
        self.writing_status.configure(text=f'{len(rows)} apontamento(s) e {len(self.writing_options)} alternativas. Nenhuma mudança automática.')
    def writing_explain(self):
        ix=self.writing_suggestions.curselection()
        if ix:
            r,a=self.writing_options[ix[0]];self.writing_status.configure(text=r['rule']+' • '+r['explanation'])
    def writing_reject(self):
        ix=self.writing_suggestions.curselection()
        if not ix:return
        i=ix[0];r,v=self.writing_options[i]
        self.writing_decisions.append({'review':r,'alternative':v,'decision':'rejeitar'});self.writing_options.pop(i);self.writing_suggestions.delete(i);self.writing_dirty=True;self.writing_status.configure(text='Sugestão rejeitada; texto original mantido.')
    def writing_apply(self):
        ix=self.writing_suggestions.curselection()
        if not ix:return
        actual=self.writing_text.get('1.0','end-1c')
        if actual!=self.writing_snapshot:self.writing_status.configure(text='O texto mudou; recalcule sugestões.');return
        r,v=self.writing_options[ix[0]];a,b=r['span'];self.writing_text.delete('1.0','end');self.writing_text.insert('1.0',actual[:a]+v+actual[b:]);self.writing_decisions.append({'review':r,'alternative':v,'decision':'aceitar'});self.writing_dirty=True;self.writing_options=[];self.writing_suggestions.delete(0,'end');self.writing_status.configure(text='Sugestão aceita; revise novamente se desejar. Origem preservada.')
    def writing_save(self):
        if not self.writing_source:return
        try:
            self.writing_last=self.project_state.save_writing(self.proj.namespace,self.writing_row['id'],self.writing_source,self.writing_text.get('1.0','end-1c'),self.writing_order,self.writing_associations,self.writing_decisions);self.writing_text.edit_modified(False);self.writing_dirty=False;self.writing_status.configure(text='Versão salva separadamente. Origem e feedback preservados; nenhum HTR treinado.')
        except (ValueError,OSError) as e:self.writing_status.configure(text=str(e))
    def writing_discard(self):
        if not messagebox.askyesno('Rascunho','Descartar somente o rascunho não salvo? Versões anteriores serão preservadas.',parent=self.app):return
        self.writing_text.delete('1.0','end');self.writing_text.edit_modified(False);self.writing_dirty=False;self.writing_order=list(self.writing_marks);self.writing_associations=[];self.writing_decisions=[];self.writing_render_order();self.writing_restore()
    def writing_restore(self):
        if not self.writing_source:return
        if self.writing_dirty:self.writing_status.configure(text='Salve ou limpe o rascunho antes de restaurar.');return
        self.writing_events=self.project_state.writing(self.proj.namespace,self.writing_row['id'],self.writing_source['sha'])
        if not self.writing_events:return
        r=self.writing_events[-1];self.writing_text.delete('1.0','end');self.writing_text.insert('1.0',r['text'])
        if set(r['order'])==set(self.writing_marks):self.writing_order=list(r['order']);self.writing_render_order()
        self.writing_associations=list(r['associations']);self.writing_decisions=list(r.get('language_review',[]));self.writing_text.edit_modified(False);self.writing_dirty=False;self.writing_status.configure(text=f'{len(self.writing_events)} versão(ões) preservada(s), {len(self.writing_associations)} associação(ões).')
