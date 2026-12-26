"""Fábrica/ Digestor clear UI with actual local file operations and honest availability."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import json,shutil
from pathlib import Path
from .r10_docs import TEMPLATES,A4,document,lines,canonical,h,version_doc,export_doc,read_text,digest_text,export_digest
CARD='#fff';TEXT='#182336';BLUE='#2960db';MUTED='#68758b';BG='#f4f6fa'
class R10Views:
    def factory(self):
        if not self.safe_leave():return
        c=self.shell('FÁBRICA DE DOCUMENTOS — MODELOS & PÁGINA A4','15');self.current_view='factory';self.factory_dirty=False;self.factory_loading=False
        body=ttk.Frame(c,style='W.TFrame');body.pack(fill='both',expand=True)
        l=ttk.Frame(body,style='WCard.TFrame',padding=10,width=220);l.pack(side='left',fill='y');l.pack_propagate(False)
        m=ttk.Frame(body,style='WCard.TFrame',padding=10);m.pack(side='left',fill='both',expand=True,padx=8)
        r=ttk.Frame(body,style='WCard.TFrame',padding=10,width=312);r.pack(side='right',fill='y');r.pack_propagate(False)
        ttk.Label(l,text='MODELOS LOCAIS',style='WHead.TLabel',font=('Segoe UI Semibold',12)).pack(anchor='w')
        self.factory_keys=list(TEMPLATES);self.factory_list=tk.Listbox(l,height=10,width=22,exportselection=False,bg='#f5f7fb',fg=TEXT,selectbackground=BLUE);self.factory_list.pack(fill='both',expand=True,pady=7)
        for key in self.factory_keys:self.factory_list.insert('end',TEMPLATES[key]['name'])
        ttk.Button(l,text='Importar texto',style='WButton.TButton',command=self.factory_import).pack(fill='x',pady=5)
        ttk.Button(l,text='Abrir versão salva',style='WButton.TButton',command=self.factory_open_version).pack(fill='x',pady=5)
        ttk.Label(l,text='Modelos neutros, sem certificação ATS/ABNT ou oficial.',style='WMuted.TLabel',wraplength=190).pack(anchor='w',pady=8)
        head=ttk.Frame(m,style='WInner.TFrame');head.pack(fill='x')
        ttk.Label(head,text='PRÉVIA A4 • CONTEÚDO DO DOCUMENTO',style='WHead.TLabel',font=('Segoe UI Semibold',12)).pack(side='left')
        ttk.Button(head,text='‹',style='WButton.TButton',command=lambda:self.factory_turn(-1)).pack(side='right');ttk.Button(head,text='›',style='WButton.TButton',command=lambda:self.factory_turn(1)).pack(side='right')
        self.factory_canvas=tk.Canvas(m,bg='#e8edf4',highlightthickness=0);self.factory_canvas.pack(fill='both',expand=True,pady=6);self.factory_canvas.bind('<Configure>',lambda e:self.factory_preview())
        self.factory_pages=ttk.Label(m,text='Página 1/1',style='WMuted.TLabel');self.factory_pages.pack(anchor='w')
        ttk.Label(r,text='CAMPOS & METADADOS',style='WHead.TLabel',font=('Segoe UI Semibold',12)).pack(anchor='w')
        sf=ttk.Frame(r,style='WInner.TFrame');sf.pack(fill='both',expand=True,pady=5)
        self.factory_sc=tk.Canvas(sf,bg=CARD,highlightthickness=0);self.factory_sc.pack(side='left',fill='both',expand=True)
        v=ttk.Scrollbar(sf,orient='vertical',command=self.factory_sc.yview);v.pack(side='right',fill='y');self.factory_sc.configure(yscrollcommand=v.set)
        self.factory_fields_root=ttk.Frame(self.factory_sc,style='WInner.TFrame');win=self.factory_sc.create_window(0,0,anchor='nw',window=self.factory_fields_root)
        self.factory_fields_root.bind('<Configure>',lambda e:self.factory_sc.configure(scrollregion=self.factory_sc.bbox('all')));self.factory_sc.bind('<Configure>',lambda e:self.factory_sc.itemconfigure(win,width=e.width))
        self.factory_settings={'margin_x':tk.DoubleVar(value=48),'margin_y':tk.DoubleVar(value=48),'line':tk.DoubleVar(value=17)}
        ttk.Label(r,text='CONFIGURAÇÃO DA PÁGINA',style='WHead.TLabel').pack(anchor='w')
        for title,key,lo,hi in [('Margens laterais','margin_x',24,96),('Margens superior/inferior','margin_y',24,96),('Espaçamento entre linhas','line',13,26)]:
            ttk.Label(r,text=title,style='WMuted.TLabel').pack(anchor='w');ttk.Scale(r,from_=lo,to=hi,variable=self.factory_settings[key],command=lambda e:self.factory_changed()).pack(fill='x')
        exports=ttk.Frame(r,style='WInner.TFrame');exports.pack(fill='x',pady=5)
        self.factory_export_buttons={}
        for i,(name,kind) in enumerate([('PDF','pdf'),('DOCX','docx'),('Markdown','md'),('LaTeX','tex')]):
            b=ttk.Button(exports,text=name,style='WButton.TButton',command=lambda k=kind:self.factory_export(k));b.grid(row=i//2,column=i%2,sticky='ew',padx=2,pady=2);exports.columnconfigure(i%2,weight=1);self.factory_export_buttons[kind]=b
        ttk.Button(r,text='Salvar versão',style='WPrimary.TButton',command=self.factory_save_version).pack(fill='x',pady=3)
        ttk.Button(r,text='Limpar rascunho',style='WButton.TButton',command=self.factory_clear).pack(fill='x',pady=3)
        self.factory_status=ttk.Label(r,text='Nenhum dado pessoal carregado.',style='WMuted.TLabel',wraplength=286);self.factory_status.pack(anchor='w',pady=6)
        self.factory_vars={};self.factory_key=None;self.factory_index=0
        self.factory_list.bind('<<ListboxSelect>>',lambda e:self.factory_choose())
        self.factory_list.selection_set(0);self.factory_choose()
    def factory_choose(self):
        ix=self.factory_list.curselection()
        if not ix:return
        key=self.factory_keys[ix[0]]
        if self.factory_dirty:
            if self.factory_key:self.factory_list.selection_clear(0,'end');self.factory_list.selection_set(self.factory_keys.index(self.factory_key))
            self.factory_status.configure(text='Salve ou limpe o rascunho antes de trocar de modelo.');return
        self.factory_set(key,{})
    def factory_set(self,key,values,settings=None):
        self.factory_loading=True
        for w in self.factory_fields_root.winfo_children():w.destroy()
        self.factory_key=key;self.factory_vars={};self.factory_index=0
        if settings:
            for k,v in settings.items():self.factory_settings[k].set(v)
        for f in TEMPLATES[key]['fields']:
            ttk.Label(self.factory_fields_root,text=f,style='WCard.TLabel').pack(anchor='w',pady=(5,2))
            w=tk.Text(self.factory_fields_root,height=1 if f in ('Título','Responsável','Data','Assunto','Destinatário') else 3,wrap='word',bg='#f6f8fc',fg=TEXT,highlightthickness=1,highlightbackground='#d8dde6')
            w.pack(fill='x');w.insert('1.0',values.get(f,''));w.edit_modified(False);w.bind('<<Modified>>',lambda e:self.factory_text_changed(e.widget));self.factory_vars[f]=w
        self.factory_loading=False;self.factory_dirty=False;self.factory_preview()
    def factory_text_changed(self,w):
        if w.edit_modified():w.edit_modified(False);self.factory_changed()
    def factory_changed(self):
        if getattr(self,'factory_loading',True) or not getattr(self,'factory_vars',{}):return
        self.factory_dirty=True;self.factory_status.configure(text='Rascunho em memória • salve uma versão.');self.factory_preview()
    def factory_doc(self):
        if not self.factory_key:raise ValueError('Selecione um modelo')
        return document(self.factory_key,{k:w.get('1.0','end').rstrip('\n') for k,w in self.factory_vars.items()},{k:v.get() for k,v in self.factory_settings.items()})
    def factory_preview(self):
        if not getattr(self,'factory_key',None):return
        try:doc=self.factory_doc();pages=lines(doc)
        except (ValueError,TypeError):return
        self.factory_index=max(0,min(self.factory_index,len(pages)-1))
        c=self.factory_canvas;w=max(80,c.winfo_width());hh=max(80,c.winfo_height());ratio=min((w-50)/A4[0],(hh-35)/A4[1]);ratio=max(.1,ratio)
        W=A4[0]*ratio;H=A4[1]*ratio;ox=(w-W)/2;oy=(hh-H)/2;c.delete('all');c.create_rectangle(ox+4,oy+4,ox+W+4,oy+H+4,fill='#c6ccd5',outline='')
        c.create_rectangle(ox,oy,ox+W,oy+H,fill='#fff',outline='#d1d7e1')
        mx=doc['settings']['margin_x']*ratio;my=doc['settings']['margin_y']*ratio;c.create_rectangle(ox+mx,oy+my,ox+W-mx,oy+H-my,outline='#e4e9f1',dash=(3,3))
        for row in pages[self.factory_index]:
            c.create_text(ox+row['x']*ratio,oy+row['top']*ratio,text=row['text'],anchor='nw',fill=TEXT,font=('Arial',-max(6,round(row['size']*ratio))))
        self.factory_pages.configure(text=f'Página {self.factory_index+1}/{len(pages)} • A4 • margem {round(doc["settings"]["margin_x"])} pt')
    def factory_turn(self,d):self.factory_index+=d;self.factory_preview()
    def factory_clear(self):
        self.factory_dirty=False;self.factory_set(self.factory_key,{})
        self.factory_status.configure(text='Rascunho limpo.')
    def factory_save_version(self):
        try:
            packet=version_doc(self.app.lab.base.parent/'FABRICA_DOCUMENTOS',self.factory_doc());self.factory_last=packet;self.factory_dirty=False;self.factory_status.configure(text='Versão preservada • '+packet['id'][:10])
        except (OSError,ValueError) as e:self.r9_error(e)
    def factory_open_version(self):
        if self.factory_dirty:self.factory_status.configure(text='Salve ou limpe antes de abrir outra versão.');return
        f=filedialog.askopenfilename(parent=self.app,title='Abrir versão de documento',filetypes=[('Versões JSON','*.json')])
        if not f:return
        try:
            d=json.loads(Path(f).read_text(encoding='utf8'));doc=d['document']
            if d['sha256']!=h(canonical(doc).encode()):raise ValueError('Versão adulterada')
            normalized=document(doc['template'],doc['fields'],doc['settings'])
            if normalized!=doc:raise ValueError('Versão de modelo incompatível')
            self.factory_list.selection_clear(0,'end');self.factory_list.selection_set(self.factory_keys.index(doc['template']));self.factory_set(doc['template'],doc['fields'],doc['settings']);self.factory_status.configure(text='Versão verificada e recuperada.')
        except (OSError,ValueError,KeyError,TypeError) as e:self.r9_error(e)
    def factory_import(self):
        f=filedialog.askopenfilename(parent=self.app,title='Importar texto para documento',filetypes=[('Documentos textuais','*.txt *.md *.docx *.pdf *.epub')])
        if not f:return
        try:
            src=read_text(f);key=list(self.factory_vars)[-1];w=self.factory_vars[key]
            if len(src['text'])+len(w.get('1.0','end'))>20000:raise ValueError('Texto não cabe no campo; divida em partes')
            w.insert('end','\n'+src['text']);self.factory_changed();self.factory_status.configure(text='Texto anexado ao último campo, origem '+src['source_sha256'][:12]+'…')
        except (OSError,ValueError,TypeError,KeyError) as e:self.r9_error(e)
    def factory_export(self,kind):
        path=filedialog.asksaveasfilename(parent=self.app,title='Exportar documento '+kind.upper(),defaultextension='.'+kind,filetypes=[(kind.upper(),'*.'+kind)])
        if not path:return
        try:self.factory_last_export=export_doc(self.factory_doc(),path,kind);self.factory_status.configure(text=f'{kind.upper()} exportado • SHA {self.factory_last_export["sha256"][:12]}…')
        except (OSError,ValueError,UnicodeError) as e:self.r9_error('Formato não preservaria o texto: '+str(e))
    def digestor(self):
        if not self.safe_leave():return
        c=self.shell('DIGESTOR — DOCUMENTOS AI-READY','16');self.current_view='digestor'
        pipeline=ttk.Frame(c,style='W.TFrame');pipeline.pack(fill='x',pady=5)
        self.digest_steps=[]
        for t in ('01 Importar','02 Hierarquia','03 Chunks & campos','04 Exportar'):
            box=ttk.Label(pipeline,text=t,style='WCard.TLabel',font=('Segoe UI Semibold',11),padding=10);box.pack(side='left',fill='x',expand=True,padx=3);self.digest_steps.append(box)
        body=ttk.Frame(c,style='W.TFrame');body.pack(fill='both',expand=True,pady=6)
        main=ttk.Frame(body,style='W.TFrame');main.pack(side='left',fill='both',expand=True)
        r=ttk.Frame(body,padding=13,style='WCard.TFrame',width=320);r.pack(side='right',fill='y',padx=(12,0));r.pack_propagate(False)
        top=ttk.Frame(main,style='WInner.TFrame');top.pack(fill='x')
        ttk.Button(top,text='Importar documento',style='WPrimary.TButton',command=self.digest_import).pack(side='left')
        self.digest_name=ttk.Label(top,text='Nenhum documento selecionado',style='WCard.TLabel',wraplength=420);self.digest_name.pack(side='left',padx=10)
        ttk.Label(top,text='Tamanho do trecho',style='WCard.TLabel').pack(side='left')
        self.digest_size=ttk.Combobox(top,state='readonly',values=('250','500','750','1000','1500','2000'),width=7);self.digest_size.current(2);self.digest_size.pack(side='left',padx=3)
        ttk.Button(top,text='Processar',style='WPrimary.TButton',command=self.digest_run).pack(side='right')
        self.digest_query=tk.StringVar();ttk.Label(main,text='Buscar nos trechos',style='W.TLabel').pack(anchor='w',pady=6)
        e=ttk.Entry(main,textvariable=self.digest_query);e.pack(fill='x');e.bind('<KeyRelease>',lambda e:self.digest_show(reset=True))
        self.digest_cards=ttk.Frame(main,style='W.TFrame');self.digest_cards.pack(fill='both',expand=True,pady=8)
        pager=ttk.Frame(main,style='W.TFrame');pager.pack(fill='x')
        ttk.Button(pager,text='‹ Anterior',style='WButton.TButton',command=lambda:self.digest_shift(-5)).pack(side='left')
        self.digest_page_label=ttk.Label(pager,text='Sem trechos',style='W.TLabel');self.digest_page_label.pack(side='left',padx=6)
        ttk.Button(pager,text='Próxima ›',style='WButton.TButton',command=lambda:self.digest_shift(5)).pack(side='right')
        ttk.Label(r,text='METADADOS & EXPORTAÇÃO',style='WHead.TLabel',font=('Segoe UI Semibold',12),wraplength=280).pack(anchor='w')
        self.digest_summary=ttk.Label(r,text='Importe um arquivo textual; não lê automaticamente o livro atual.',style='WMuted.TLabel',wraplength=280);self.digest_summary.pack(anchor='w',pady=8)
        self.digest_detail=tk.Text(r,height=12,width=30,wrap='word',bg='#f5f7fb');self.digest_detail.pack(fill='both',expand=True)
        ttk.Label(r,text='FORMATOS DISPONÍVEIS',style='WHead.TLabel').pack(anchor='w',pady=8)
        self.digest_export_buttons={}
        for name,k in [('JSONL de chunks','jsonl'),('GraphML hierárquico','graphml'),('Metadados JSON','json'),('Pacote ZIP','zip')]:
            b=ttk.Button(r,text=name,style='WButton.TButton',command=lambda k=k:self.digest_export(k),state='disabled');b.pack(fill='x',pady=3);self.digest_export_buttons[k]=b
        ttk.Label(r,text='Parquet / Vector DB / embeddings: não conectados nesta versão. Campos e Q&A são literais do arquivo, sem inferência generativa.',style='WMuted.TLabel',wraplength=280).pack(anchor='w',pady=7)
        self.digest_status=ttk.Label(r,text='Aguardando arquivo',style='WMuted.TLabel',wraplength=280);self.digest_status.pack(anchor='w')
        self.digest_source=None;self.digest_result=None;self.digest_offset=0
    def digest_import(self):
        f=filedialog.askopenfilename(parent=self.app,title='Importar documento para digestão',filetypes=[('Documentos','*.txt *.md *.docx *.pdf *.epub *.csv *.jsonl')])
        if f:self.digest_load(f)
    def digest_load(self,f):
        self.digest_source=None;self.digest_result=None;self.digest_offset=0
        for b in self.digest_export_buttons.values():b.configure(state='disabled')
        for w in self.digest_cards.winfo_children():w.destroy()
        self.digest_name.configure(text='Nenhum documento válido selecionado')
        self.digest_detail.delete('1.0','end');self.digest_page_label.configure(text='Sem trechos')
        try:
            self.digest_source=read_text(f);self.digest_result=None;self.digest_name.configure(text=self.digest_source['source_name']);self.digest_offset=0
            for b in self.digest_export_buttons.values():b.configure(state='disabled')
            self.digest_steps[0].configure(foreground=BLUE);self.digest_status.configure(text='Texto carregado • SHA '+self.digest_source['source_sha256'][:12]+'…')
            self.digest_summary.configure(text=f'{len(self.digest_source["text"])} caracteres extraídos. Processe para separar os trechos.')
        except (OSError,ValueError,TypeError,KeyError) as e:self.r9_error(e)
    def digest_run(self):
        if not self.digest_source:return
        try:
            self.digest_result=digest_text(self.digest_source,int(self.digest_size.get()));d=self.digest_result;self.digest_offset=0
            for b in self.digest_export_buttons.values():b.configure(state='normal')
            for s in self.digest_steps[:3]:s.configure(foreground=BLUE)
            self.digest_summary.configure(text=f'{len(d["sections"])} seções • {len(d["chunks"])} trechos\n{len(d["explicit_fields"])} campos literais • {len(d["explicit_qa"])} Q&A explícitos\nOrigem: {d["source_sha256"][:12]}…')
            self.digest_status.configure(text='Digestão determinística concluída; nenhum embedding executado.');self.digest_show()
            self.digest_detail.delete('1.0','end');self.digest_detail.insert('end',json.dumps({'campos':d['explicit_fields'],'Q&A':d['explicit_qa']},ensure_ascii=False,indent=2))
        except (OSError,ValueError) as e:self.r9_error(e)
    def digest_shift(self,d):self.digest_offset=max(0,self.digest_offset+d);self.digest_show()
    def digest_show(self,reset=False):
        if not self.digest_result:return
        if reset:self.digest_offset=0
        for w in self.digest_cards.winfo_children():w.destroy()
        q=self.digest_query.get().casefold();chunks=[x for x in self.digest_result['chunks'] if q in (x['section']+' '+x['text']).casefold()]
        if self.digest_offset>=len(chunks):self.digest_offset=max(0,((len(chunks)-1)//5)*5)
        self.digest_card_buttons=[]
        for x in chunks[self.digest_offset:self.digest_offset+5]:
            card=ttk.Frame(self.digest_cards,padding=9,style='WCard.TFrame');card.pack(fill='x',pady=4)
            ttk.Label(card,text=x['section']+' • '+x['id'][:10],style='WHead.TLabel').pack(anchor='w')
            ttk.Label(card,text=x['text'].strip()[:180],style='WCard.TLabel',wraplength=700).pack(anchor='w',pady=3)
            b=ttk.Button(card,text='Inspecionar trecho',style='WButton.TButton',command=lambda x=x:self.digest_inspect(x));b.pack(anchor='e');self.digest_card_buttons.append(b)
        self.digest_page_label.configure(text=f'{min(self.digest_offset+1,len(chunks))}–{min(self.digest_offset+5,len(chunks))} de {len(chunks)}')
    def digest_inspect(self,x):
        self.digest_selected=x;self.digest_detail.delete('1.0','end');self.digest_detail.insert('end',json.dumps(x,ensure_ascii=False,indent=2))
    def digest_export(self,kind):
        if not self.digest_result:return
        f=filedialog.asksaveasfilename(parent=self.app,title='Exportar digestão '+kind.upper(),defaultextension='.'+kind,filetypes=[(kind.upper(),'*.'+kind)])
        if not f:return
        try:self.digest_last_export=export_digest(self.digest_result,f,kind);self.digest_steps[3].configure(foreground=BLUE);self.digest_status.configure(text=kind.upper()+' exportado • SHA '+self.digest_last_export['sha256'][:12]+'…')
        except (OSError,ValueError) as e:self.r9_error(e)
