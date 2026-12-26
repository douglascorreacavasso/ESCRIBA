"""R9 dedicated views over existing R8 project navigation. No fabricated scores."""
import tkinter as tk
from tkinter import ttk,messagebox
from PIL import Image,ImageTk,ImageOps
from .projeto_revisao import digest,validbox
from .r9_engines import enhance,save_preview,crop_at,crossing,indexed_graph
import json,uuid
from .r17_group_crops import group_crop
BG='#f4f6fa';CARD='#fff';TEXT='#182336';MUTED='#68758b';BLUE='#2960db';AMBER='#a76a20';GREEN='#287a50'
class R9Views:
    def r9_pick_row(self,cb):
        i=cb.current()
        if i<0 or i>=len(self.rows):raise ValueError('Escolha uma página indexada')
        return self.rows[i]
    def r9_open_image(self,row):
        source=self.proj.page(row)
        if digest(source['path'])!=source['sha']:raise ValueError('Origem alterada — conferir o índice')
        with Image.open(source['path']) as im:
            if im.width*im.height>25_000_000:raise ValueError('Prévia limitada a 25 MP')
            raw=ImageOps.exif_transpose(im).convert('RGB')
        return source,raw
    def r9_page_combo(self,parent,active=None):
        combo=ttk.Combobox(parent,state='readonly',values=[x['name'] for x in self.rows])
        combo.pack(fill='x',pady=5)
        if self.rows:combo.current(self.rows.index(active) if active in self.rows else 0)
        return combo
    def r9_canvas_image(self,canvas,im,limit=(700,760)):
        cw=max(80,canvas.winfo_width());ch=max(80,canvas.winfo_height());raw=im.copy()
        raw.thumbnail((min(cw-8,limit[0]),min(ch-8,limit[1])))
        photo=ImageTk.PhotoImage(raw);canvas.delete('all');ox=max(0,(cw-raw.width)//2);oy=max(0,(ch-raw.height)//2)
        canvas.create_image(ox,oy,image=photo,anchor='nw')
        canvas._photo=photo
        return ox,oy,raw.width,raw.height
    def r9_error(self,e):messagebox.showerror('ESCRIBA',str(e),parent=self.app)
    def improve(self):
        if not self.safe_leave():return
        active=self.row;c=self.shell('MELHORIA & EXTRAÇÃO — ORIGINAL × TRATADO','02');self.current_view='improve'
        body=ttk.Frame(c,style='W.TFrame');body.pack(fill='both',expand=True)
        main=ttk.Frame(body,style='W.TFrame');main.pack(side='left',fill='both',expand=True)
        r=self.inspector(body,265,12)
        ttk.Label(main,text='Escolher página • prévia local, sem substituir imagem',style='W.TLabel').pack(anchor='w')
        self.improve_page=self.r9_page_combo(main,active)
        pair=ttk.Panedwindow(main,orient='horizontal');pair.pack(fill='both',expand=True,pady=5)
        left=ttk.Frame(pair,padding=8,style='WCard.TFrame');right=ttk.Frame(pair,padding=8,style='WCard.TFrame');pair.add(left,weight=1);pair.add(right,weight=1)
        ttk.Label(left,text='ORIGINAL',style='WHead.TLabel',font=('Segoe UI Semibold',12)).pack(anchor='w');ttk.Label(right,text='PRÉVIA TRATADA',style='WHead.TLabel',font=('Segoe UI Semibold',12)).pack(anchor='w')
        self.improve_left=tk.Canvas(left,bg='#e8edf4',highlightthickness=0);self.improve_left.pack(fill='both',expand=True)
        self.improve_right=tk.Canvas(right,bg='#e8edf4',highlightthickness=0);self.improve_right.pack(fill='both',expand=True)
        ttk.Label(r,text='CONTROLES DE TRATAMENTO',style='WHead.TLabel',wraplength=230).pack(anchor='w')
        self.var_shadow=tk.BooleanVar(value=False);self.var_binary=tk.BooleanVar(value=False);self.var_invert=tk.BooleanVar(value=False)
        for text,var in [('Suavizar sombra de fundo',self.var_shadow),('Binarização Sauvola',self.var_binary),('Inverter cores',self.var_invert)]:ttk.Checkbutton(r,text=text,variable=var,command=self.improve_update).pack(anchor='w',pady=5)
        self.var_contrast=tk.DoubleVar(value=1.);self.var_sharp=tk.DoubleVar(value=1.);self.var_k=tk.DoubleVar(value=.2)
        for title,var,a,b in [('Contraste',self.var_contrast,.5,3.),('Nitidez',self.var_sharp,.5,3.),('Limiar adaptativo k',self.var_k,.05,.6)]:
            ttk.Label(r,text=title,style='WCard.TLabel').pack(anchor='w',pady=(7,1));ttk.Scale(r,from_=a,to=b,variable=var,command=lambda e:self.improve_update()).pack(fill='x')
        ttk.Label(r,text='Ruído (filtro mediano)',style='WCard.TLabel').pack(anchor='w',pady=(8,2));self.var_noise=ttk.Combobox(r,state='readonly',values=('1','3','5'));self.var_noise.current(0);self.var_noise.pack(fill='x');self.var_noise.bind('<<ComboboxSelected>>',lambda e:self.improve_update())
        ttk.Button(r,text='Salvar prévia separada',style='WPrimary.TButton',command=self.improve_save).pack(fill='x',pady=(12,3))
        ttk.Button(r,text='Preparação técnica existente',style='WButton.TButton',command=lambda:self.native('mesa_avulsa')).pack(fill='x',pady=3)
        self.improve_status=ttk.Label(r,text='Prévia em memória. Não é extração confirmada.',style='WMuted.TLabel',wraplength=230);self.improve_status.pack(anchor='w',pady=8)
        self.improve_source=None;self.improve_raw=None;self.improve_result=None;self.improve_timer=None
        self.improve_page.bind('<<ComboboxSelected>>',lambda e:self.improve_load())
        for canvas in (self.improve_left,self.improve_right):canvas.bind('<Configure>',lambda e:self.improve_draw())
        if self.rows:self.improve_load()
    def improve_params(self):
        return {'shadow':self.var_shadow.get(),'binary':self.var_binary.get(),'invert':self.var_invert.get(),'contrast':round(self.var_contrast.get(),3),'sharpness':round(self.var_sharp.get(),3),'k':round(self.var_k.get(),3),'denoise':int(self.var_noise.get())}
    def improve_load(self):
        try:
            self.improve_row=self.r9_pick_row(self.improve_page);self.improve_source,self.improve_raw=self.r9_open_image(self.improve_row)
            self.improve_update()
        except (OSError,ValueError,KeyError,TypeError) as e:self.improve_status.configure(text=str(e))
    def improve_update(self):
        if not getattr(self,'improve_raw',None):return
        # Preview on bounded display copy; exact original-resolution processing only on explicit save.
        try:
            raw=self.improve_raw.copy();raw.thumbnail((1400,1400));self.improve_result=enhance(raw,self.improve_params())
            self.improve_status.configure(text='Prévia local atualizada • origem preservada');self.improve_draw()
        except (ValueError,OSError) as e:self.improve_status.configure(text=str(e))
    def improve_draw(self):
        if getattr(self,'improve_raw',None) is not None and getattr(self,'improve_result',None) is not None:
            self.r9_canvas_image(self.improve_left,self.improve_raw);self.r9_canvas_image(self.improve_right,self.improve_result)
    def improve_save(self):
        if not self.improve_source:return
        try:
            dst,receipt=save_preview(self.app.lab.base.parent/'PREVIAS_TRATADAS',self.proj.namespace,self.improve_row['id'],self.improve_source,self.improve_raw,self.improve_params())
            self.last_preview=(dst,receipt);self.improve_status.configure(text='Prévia e parâmetros preservados ('+str(receipt['preview_dimensions'][0])+'×'+str(receipt['preview_dimensions'][1])+'). SHA '+receipt['preview_sha256'][:12]+'…')
        except (OSError,ValueError) as e:self.r9_error(e)
    def structure(self):
        if not self.safe_leave():return
        active=self.row;c=self.shell('GRUPOS E LINHAS DA P\u00c1GINA','03');self.current_view='structure'
        body=ttk.Frame(c,style='W.TFrame');body.pack(fill='both',expand=True)
        main=ttk.Frame(body,style='WCard.TFrame',padding=10);main.pack(side='left',fill='both',expand=True)
        outer=ttk.Frame(body,style='WCard.TFrame',width=460,padding=10);outer.pack(side='right',fill='y',padx=(12,0),before=main);outer.pack_propagate(False)
        body.bind('<Configure>',lambda e:outer.configure(width=max(385,int(e.width*0.51))))
        ttk.Label(main,text='P\u00c1GINA ORIGINAL',style='WHead.TLabel').pack(anchor='w')
        ttk.Label(outer,text='GRUPOS EXTRA\u00cdDOS',style='WHead.TLabel').pack(anchor='w')
        self.struct_filter=tk.StringVar(value='Todos');filters=ttk.Frame(outer,style='WInner.TFrame');filters.pack(fill='x',pady=(6,3))
        ttk.Label(filters,text='Exibir:',style='WMuted.TLabel').pack(side='left')
        combo=ttk.Combobox(filters,state='readonly',width=15,textvariable=self.struct_filter,values=('Todos','Registrados','Candidatos'));combo.pack(side='left',padx=6);combo.bind('<<ComboboxSelected>>',lambda e:(self.struct_cards_refresh(),self.struct_draw()))
        self.struct_count=ttk.Label(filters,text='',style='WMuted.TLabel');self.struct_count.pack(side='right')
        gridframe=ttk.Frame(outer,style='WInner.TFrame');gridframe.pack(fill='both',expand=True)
        self.struct_crop_canvas=tk.Canvas(gridframe,bg='#edf1f7',highlightthickness=0)
        ys=ttk.Scrollbar(gridframe,orient='vertical',command=self.struct_crop_canvas.yview,style='W.Vertical.TScrollbar');ys.pack(side='right',fill='y');self.struct_crop_canvas.pack(side='left',fill='both',expand=True);self.struct_crop_canvas.configure(yscrollcommand=ys.set)
        self.struct_crop_grid=ttk.Frame(self.struct_crop_canvas,style='W.TFrame');grwin=self.struct_crop_canvas.create_window(0,0,anchor='nw',window=self.struct_crop_grid)
        self.struct_crop_grid.bind('<Configure>',lambda e:self.struct_crop_canvas.configure(scrollregion=self.struct_crop_canvas.bbox('all')))
        def group_size(e):
            self.struct_crop_canvas.itemconfigure(grwin,width=e.width)
            columns=3 if e.width>=610 else 2
            if getattr(self,'struct_crop_columns',None)!=columns:
                self.struct_crop_columns=columns;self.struct_crop_canvas.after_idle(self.struct_cards_refresh)
        self.struct_crop_canvas.bind('<Configure>',group_size)
        self.struct_crop_canvas.bind('<MouseWheel>',self.struct_crop_wheel)
        r=ttk.Frame(outer,style='WInner.TFrame');r.pack(side='bottom',fill='x',pady=(8,0),before=gridframe)
        self.struct_page=self.r9_page_combo(main,active)
        tool=ttk.Frame(main,style='WInner.TFrame');tool.pack(fill='x')
        for t,mode in [('Selecionar / caixa','box'),('Polígono','poly')]:ttk.Button(tool,text=t,style='R20Tool.TButton',command=lambda m=mode:self.struct_mode_set(m)).pack(side='left',padx=3)
        ttk.Button(tool,text='Finalizar polígono',style='R20Tool.TButton',command=self.struct_finish).pack(side='left',padx=3)
        self.struct_canvas=tk.Canvas(main,bg='#e8edf4',highlightthickness=0);self.struct_canvas.pack(fill='both',expand=True,pady=6)
        ttk.Label(r,text='REVISAR GRUPO',style='WHead.TLabel').pack(anchor='w')
        self.struct_list=tk.Listbox(r,height=10,width=24,exportselection=False,bg='#f5f7fb',fg=TEXT,selectbackground=BLUE);self.struct_list.pack_forget()
        self.struct_type=ttk.Combobox(r,state='readonly',values=('Texto','Diagrama','Legenda','Indeterminado','Bloco de texto','Linha isolada','S\u00edmbolo composto','Numera\u00e7\u00e3o','Margem'));self.struct_type.current(3);self.struct_type.pack(fill='x')
        self.struct_note=tk.Text(r,height=1,width=25,wrap='word',bg='#f5f7fb');self.struct_note.pack(fill='x',pady=4)
        actions=ttk.Frame(r,style='WInner.TFrame');actions.pack(fill='x',pady=2)
        ttk.Button(actions,text='Registrar regi\u00e3o',style='WPrimary.TButton',command=self.struct_save).pack(side='left',fill='x',expand=True,padx=2)
        ttk.Button(actions,text='Cancelar',style='R20Tool.TButton',command=self.struct_cancel).pack(side='left',fill='x',expand=True,padx=2)
        ttk.Button(actions,text='Detalhar grupo',style='WPrimary.TButton',command=self.detail_group).pack(side='left',fill='x',expand=True,padx=2)
        self.struct_status=ttk.Label(r,text='Caixas do índice são candidatos. Desenho manual separado.',style='WMuted.TLabel',wraplength=740);self.struct_status.pack(anchor='w',pady=2)
        self.struct_mode='box';self.struct_raw=None;self.struct_source=None;self.struct_regions=[];self.struct_pick=None;self.struct_start=None;self.struct_poly=[];self.struct_crop_refs=[];self.struct_crop_cards={}
        self.struct_page.bind('<<ComboboxSelected>>',lambda e:self.struct_load())
        self.struct_canvas.bind('<Configure>',lambda e:self.struct_draw());self.struct_canvas.bind('<ButtonPress-1>',self.struct_down);self.struct_canvas.bind('<ButtonRelease-1>',self.struct_up)
        self.struct_list.bind('<<ListboxSelect>>',lambda e:self.struct_select())
        if self.rows:self.struct_load()
    def struct_load(self):
        if self.struct_poly or (self.struct_pick and self.struct_pick.get('manual')) or self.struct_note.get('1.0','end').strip():
            if getattr(self,'struct_row',None) in self.rows:self.struct_page.current(self.rows.index(self.struct_row))
            self.struct_status.configure(text='Registre ou cancele a seleção antes de trocar.');return
        try:
            self.struct_row=self.r9_pick_row(self.struct_page);self.struct_source,self.struct_raw=self.r9_open_image(self.struct_row)
            self.struct_regions=[];self.struct_pick=None;self.struct_poly=[];self.struct_note.delete('1.0','end')
            book=getattr(self.proj,'book',None)
            if book and 'index' in self.struct_row:
                f=book.faces[self.struct_row['index']]
                for line in book.linhas.get(f['id'],[]):
                    if line.get('captura','').split(':')[1:2]==[self.struct_source['sha']] and validbox(line.get('faixa')):
                        self.struct_regions.append({'id':line['id'],'box':line['faixa'],'label':'Faixa candidata','type':'Texto','manual':False})
            events=self.ledger.list(self.proj.namespace,self.struct_row['id'],self.struct_source['sha'])
            latest={}
            for event in events:
                if event['decision']=='Região estrutural' and event.get('symbol'):latest[event['symbol']['id']]=event['symbol']
            for ident,saved in latest.items():
                self.struct_regions=[r for r in self.struct_regions if r['id']!=ident]
                self.struct_regions.append({**saved,'manual':False,'label':'Revisão: '+saved.get('type','Indeterminado')})
            self.struct_list.delete(0,'end')
            for s in self.struct_regions:self.struct_list.insert('end',s['label']+' • '+s['id'])
            n=sum(x['label'].startswith('Revis') for x in self.struct_regions);self.struct_status.configure(text=f'{n} grupos registrados, {len(self.struct_regions)-n} candidatos do \u00edndice. Origem preservada.')
            self.struct_cards_refresh();self.struct_draw()
        except (OSError,ValueError,KeyError,TypeError) as e:self.struct_status.configure(text=str(e))
    def struct_crop_wheel(self,e):
        self.struct_crop_canvas.yview_scroll(-int(e.delta/120),'units');return 'break'
    def struct_cards_refresh(self):
        if not getattr(self,'struct_crop_grid',None) or not self.struct_crop_grid.winfo_exists():return
        for child in self.struct_crop_grid.winfo_children():child.destroy()
        self.struct_crop_refs=[];self.struct_crop_cards={};self.struct_crop_details={}
        if self.struct_raw is None:return
        cols=3 if self.struct_crop_canvas.winfo_width()>=610 else 2
        for col in range(3):self.struct_crop_grid.columnconfigure(col,weight=int(col<cols),uniform='groups' if col<cols else '')
        ordered=[];mode=self.struct_filter.get()
        for i,item in enumerate(self.struct_regions):
            reviewed=item['label'].startswith('Revis')
            if mode=='Registrados' and not reviewed or mode=='Candidatos' and reviewed:continue
            ordered.append((i,item,reviewed))
        self.struct_count.configure(text=f'{len(ordered)} de {len(self.struct_regions)}')
        for pos,(i,item,reviewed) in enumerate(ordered):
            try:crop,coords=group_crop(self.struct_raw,item)
            except ValueError:continue
            self.struct_crop_details[item['id']]={'coords':coords,'size':crop.size,'source_sha':self.struct_source['sha'],'polygon':bool(item.get('polygon'))}
            crop.thumbnail((185,96),Image.Resampling.LANCZOS);preview=Image.new('RGBA',crop.size,'white');preview.alpha_composite(crop);photo=ImageTk.PhotoImage(preview.convert('RGB'));self.struct_crop_refs.append(photo)
            card=ttk.Frame(self.struct_crop_grid,style='WCard.TFrame',padding=4);card.grid(row=pos//cols,column=pos%cols,sticky='nsew',padx=4,pady=4)
            title=ttk.Label(card,text=f'Grupo {i+1:02d}  |  '+item.get('type','Indeterminado'),style='WCard.TLabel',wraplength=170);title.pack(anchor='w')
            pic=ttk.Label(card,image=photo,style='WCard.TLabel');pic.pack(fill='x',pady=2)
            info=ttk.Label(card,text='Registro manual' if reviewed else 'Candidato do indice',style='WMuted.TLabel');info.pack(anchor='w')
            button=ttk.Button(card,text='Selecionar',style='R20Tool.TButton',command=lambda j=i:self.struct_choose_card(j));button.pack(fill='x')
            for w in [card,title,pic,info]:w.bind('<Button-1>',lambda e,j=i:self.struct_choose_card(j));w.bind('<MouseWheel>',self.struct_crop_wheel)
            self.struct_crop_cards[item['id']]=card
        self.struct_cards_highlight()
    def struct_choose_card(self,i):
        if self.struct_poly or (self.struct_pick and self.struct_pick.get('manual')):
            self.struct_status.configure(text='Registre ou cancele a selecao atual.');return
        self.struct_list.selection_clear(0,'end');self.struct_list.selection_set(i);self.struct_select()
    def struct_cards_highlight(self):
        for ident,card in getattr(self,'struct_crop_cards',{}).items():
            if card.winfo_exists():card.configure(style='WSelected.TFrame' if self.struct_pick and self.struct_pick['id']==ident else 'WCard.TFrame')
    def struct_draw(self):
        if self.struct_raw is None:return
        self.struct_origin=self.r9_canvas_image(self.struct_canvas,self.struct_raw);ox,oy,w,h=self.struct_origin
        for item in self.struct_regions:
            reviewed=item['label'].startswith('Revis');mode=self.struct_filter.get()
            if (mode=='Registrados' and not reviewed) or (mode=='Candidatos' and reviewed):continue
            b=item['box'];color={'Diagrama':AMBER,'Legenda':'#16978a','Texto':BLUE}.get(item.get('type'),'#888')
            if item.get('polygon'):
                pts=[v for x,y in item['polygon'] for v in (ox+x*w,oy+y*h)];self.struct_canvas.create_polygon(*pts,outline=color,fill='',width=2)
            else:self.struct_canvas.create_rectangle(ox+b[0]*w,oy+b[1]*h,ox+b[2]*w,oy+b[3]*h,outline=color,width=2)
        if self.struct_pick:
            if self.struct_pick.get('polygon'):
                pts=[v for x,y in self.struct_pick['polygon'] for v in (ox+x*w,oy+y*h)];self.struct_canvas.create_polygon(*pts,outline=AMBER,fill='',width=3)
            else:
                b=self.struct_pick['box'];self.struct_canvas.create_rectangle(ox+b[0]*w,oy+b[1]*h,ox+b[2]*w,oy+b[3]*h,outline=AMBER,width=3)
        if self.struct_poly:
            pts=[v for x,y in self.struct_poly for v in (ox+x*w,oy+y*h)]
            if len(pts)>=4:self.struct_canvas.create_line(*pts,fill=AMBER,width=2)
    def struct_coord(self,e):
        if not getattr(self,'struct_origin',None):return None
        ox,oy,w,h=self.struct_origin;x=(e.x-ox)/w;y=(e.y-oy)/h
        return (x,y) if 0<=x<=1 and 0<=y<=1 else None
    def struct_mode_set(self,m):
        self.struct_mode=m;self.struct_poly=[];self.struct_status.configure(text='Clique os vértices e finalize.' if m=='poly' else 'Arraste uma caixa.');self.struct_draw()
    def struct_down(self,e):self.struct_start=self.struct_coord(e)
    def struct_up(self,e):
        a=self.struct_start;b=self.struct_coord(e);self.struct_start=None
        if not a or not b:return
        if self.struct_mode=='poly':
            self.struct_poly.append(b);self.struct_draw();return
        box=[min(a[0],b[0]),min(a[1],b[1]),max(a[0],b[0]),max(a[1],b[1])]
        if validbox(box) and box[2]-box[0]>.01 and box[3]-box[1]>.01:
            self.struct_pick={'id':'region:'+uuid.uuid4().hex,'box':box,'label':'Região manual','manual':True};self.struct_draw();return
        candidates=[(i,s) for i,s in enumerate(self.struct_regions) if s['box'][0]<=b[0]<=s['box'][2] and s['box'][1]<=b[1]<=s['box'][3]]
        if candidates:
            i,s=candidates[0];self.struct_list.selection_clear(0,'end');self.struct_list.selection_set(i);self.struct_select()
    def struct_finish(self):
        if len(self.struct_poly)<3:self.struct_status.configure(text='Polígono exige ao menos 3 vértices.');return
        xs=[x for x,y in self.struct_poly];ys=[y for x,y in self.struct_poly];box=[min(xs),min(ys),max(xs),max(ys)]
        if not validbox(box):self.struct_status.configure(text='Polígono sem área.');return
        self.struct_pick={'id':'region:'+uuid.uuid4().hex,'box':box,'polygon':[list(p) for p in self.struct_poly],'label':'Polígono manual','manual':True};self.struct_poly=[];self.struct_draw()
    def struct_cancel(self):
        self.struct_pick=None;self.struct_poly=[];self.struct_note.delete('1.0','end');self.struct_draw();self.struct_cards_highlight()
    def struct_select(self):
        if self.struct_poly or (self.struct_pick and self.struct_pick.get('manual')):
            self.struct_status.configure(text='Finalize ou cancele a seleção manual antes de mudar.');return
        ix=self.struct_list.curselection()
        if ix:
            self.struct_pick=self.struct_regions[ix[0]].copy();self.struct_type.set(self.struct_pick['type']);self.struct_draw();self.struct_cards_highlight()
    def struct_save(self):
        if not self.struct_pick:return
        symbol={**self.struct_pick,'type':self.struct_type.get()}
        note=self.struct_note.get('1.0','end').strip()
        if not note:note='Classificação manual candidata: '+self.struct_type.get()
        try:
            event=self.ledger.save(self.proj.namespace,self.struct_row['id'],self.struct_source,symbol,'Região estrutural',note)
            self.last_region=event;self.struct_cancel();self.struct_load();self.struct_status.configure(text='Região candidata registrada • original intacto')
        except (ValueError,OSError) as e:self.r9_error(e)

    def r9_occurrences(self,group=None):
        book=getattr(self.proj,'book',None)
        if not book:return []
        groups=[group] if group in book.ocorrencias else sorted(book.ocorrencias)
        result=[]
        for g in groups:
            for i,line,k in book.ocorrencias[g]:
                if not 0<=i<len(self.rows):continue
                row=self.rows[i]
                scope=self.r21_scope_pages() if hasattr(self,'r21_scope_pages') else None
                if scope is not None and row['id'] not in scope:continue
                if line.get('captura','').split(':')[1:2]!=[row.get('sha')] or k>=len(line.get('caixas',[])):continue
                box=line['caixas'][k]
                if validbox(box):
                    result.append((g,row,{'id':f"{line['id']}:{k}",'box':box,'label':g,'status':'Candidato'}))
        return result
    def r9_occ_crop(self,occ):
        group,row,symbol=occ;src,im=self.r9_open_image(row);return src,crop_at(im,symbol['box'])
    def cross(self):
        if not self.safe_leave():return
        c=self.shell('CRUZAMENTO SÍMBOLO × SÍMBOLO — TRANSFORMAÇÕES','06');self.current_view='cross'
        self.cross_occ=self.r9_occurrences()
        if not self.cross_occ:
            ttk.Label(c,text='Nenhuma ocorrência de caixa vinculada. Use o atlas técnico ou marque a origem.',style='W.TLabel').pack(anchor='w');ttk.Button(c,text='Atlas técnico',command=lambda:self.native('atlas_visual')).pack(anchor='w');return
        controls=ttk.Frame(c,padding=10,style='WCard.TFrame');controls.pack(fill='x')
        vals=[f'{g} • {row["name"]} • {s["id"]}' for g,row,s in self.cross_occ]
        self.cross_a=ttk.Combobox(controls,state='readonly',values=vals,width=37);self.cross_a.current(0);self.cross_a.pack(side='left',padx=4)
        self.cross_b=ttk.Combobox(controls,state='readonly',values=vals,width=37);self.cross_b.current(min(1,len(vals)-1));self.cross_b.pack(side='left',padx=4)
        self.cross_inverse=tk.BooleanVar(value=False);ttk.Checkbutton(controls,text='Inverter cor A',variable=self.cross_inverse).pack(side='left',padx=4)
        ttk.Button(controls,text='Comparar',style='WPrimary.TButton',command=self.cross_compute).pack(side='right')
        body=ttk.Frame(c,style='W.TFrame');body.pack(fill='both',expand=True,pady=8)
        main=ttk.Frame(body,style='W.TFrame');main.pack(side='left',fill='both',expand=True)
        insp=ttk.Frame(body,padding=12,style='WCard.TFrame',width=250);insp.pack(side='right',fill='y',padx=(12,0));insp.pack_propagate(False)
        self.cross_cards=ttk.Frame(main,style='W.TFrame');self.cross_cards.pack(fill='x')
        table=ttk.Frame(main,padding=10,style='WCard.TFrame');table.pack(fill='both',expand=True,pady=8)
        ttk.Label(table,text='MATRIZ DE DISTÂNCIA GEOMÉTRICA — 8 × 8',style='WHead.TLabel',font=('Segoe UI Semibold',12)).pack(anchor='w')
        self.cross_matrix=tk.Canvas(table,bg=CARD,highlightthickness=0);self.cross_matrix.pack(fill='both',expand=True)
        ttk.Label(insp,text='INSPEÇÃO DA COMPARAÇÃO',style='WHead.TLabel',wraplength=210).pack(anchor='w')
        self.cross_detail=ttk.Label(insp,text='Escolha A e B e compare.',style='WCard.TLabel',wraplength=225);self.cross_detail.pack(anchor='w',pady=10)
        ttk.Label(insp,text='Distância (menor = mais próximo no descritor geométrico). Incompatível = topologia diferente. Não é confiança, leitura ou probabilidade.',style='WMuted.TLabel',wraplength=225).pack(anchor='w',pady=6)
        self.cross_photos=[];self.cross_cells=None;self.cross_matrix.bind('<Configure>',lambda e:self.cross_draw())
    def cross_compute(self):
        try:
            a=self.cross_occ[self.cross_a.current()];b=self.cross_occ[self.cross_b.current()]
            sa,ia=self.r9_occ_crop(a);sb,ib=self.r9_occ_crop(b)
            ta,tb,cells=crossing(ia,ib,self.cross_inverse.get())
            self.cross_data=(a,b,ta,tb,cells);self.cross_cells=cells
            for w in self.cross_cards.winfo_children():w.destroy()
            self.cross_photos=[]
            for i,(n,im) in enumerate(ta.items()):
                card=ttk.Frame(self.cross_cards,padding=5,style='WCard.TFrame');card.grid(row=i//4,column=i%4,sticky='nsew',padx=3,pady=3);self.cross_cards.columnconfigure(i%4,weight=1,uniform='t')
                im=im.copy();im.thumbnail((100,74));ph=ImageTk.PhotoImage(im);self.cross_photos.append(ph)
                ttk.Label(card,text=n,image=ph,compound='top',style='WCard.TLabel').pack()
            valid=[(v,k) for k,v in cells.items() if v is not None]
            best=min(valid,default=None)
            self.cross_detail.configure(text=f'A: {a[0]} • {a[1]["name"]}\nB: {b[0]} • {b[1]["name"]}\n'+(f'Menor distância {best[0]:.3f}: {best[1][0]} × {best[1][1]}' if best else 'Nenhuma geometria compatível.')+f'\n{len(valid)}/64 comparações compatíveis.')
            self.cross_draw()
        except (OSError,ValueError,KeyError,TypeError) as e:self.r9_error(e)
    def cross_draw(self):
        if not self.cross_cells:return
        c=self.cross_matrix;c.delete('all');w=max(400,c.winfo_width());h=max(260,c.winfo_height())
        _,_,ta,tb,cells=self.cross_data;names=list(ta);cols=list(tb)
        sx=(w-130)/8;sy=(h-38)/8
        for i,n in enumerate(names):c.create_text(4,35+(i+.5)*sy,anchor='w',text=n,fill=TEXT,font=('Segoe UI',8))
        for j,n in enumerate(cols):c.create_text(130+(j+.5)*sx,15,text=n,fill=TEXT,font=('Segoe UI',8))
        vals=[v for v in cells.values() if v is not None];hi=max(vals,default=1) or 1
        for i,n in enumerate(names):
            for j,m in enumerate(cols):
                v=cells[n,m];t=0 if v is None else min(1,v/hi)
                color='#e1e5eb' if v is None else f'#{int(185+60*t):02x}{int(235-85*t):02x}{int(218-80*t):02x}'
                x=130+j*sx;y=35+i*sy;c.create_rectangle(x,y,x+sx-2,y+sy-2,fill=color,outline='')
                c.create_text(x+sx/2,y+sy/2,text='—' if v is None else f'{v:.2f}',fill=TEXT,font=('Segoe UI',8))
    def graph(self):
        if not self.safe_leave():return
        c=self.shell('MEMÓRIA / GRAFO / FILA — OCORRÊNCIAS DO ÍNDICE','14');self.current_view='graph'
        body=ttk.Frame(c,style='W.TFrame');body.pack(fill='both',expand=True)
        main=ttk.Frame(body,style='WCard.TFrame',padding=8);main.pack(side='left',fill='both',expand=True)
        r=self.inspector(body,265,12)
        bar=ttk.Frame(main,style='WInner.TFrame');bar.pack(fill='x',pady=4)
        book=getattr(self.proj,'book',None);groups=sorted(book.ocorrencias) if book else []
        self.graph_group=ttk.Combobox(bar,state='readonly',values=['Primeiros grupos (até 15)']+groups,width=32);self.graph_group.current(0);self.graph_group.pack(side='left')
        self.graph_offset=0;self.graph_group.bind('<<ComboboxSelected>>',lambda e:self.graph_reset())
        ttk.Button(bar,text='−',style='WButton.TButton',command=lambda:self.graph_zoom(.8)).pack(side='left')
        ttk.Button(bar,text='+',style='WButton.TButton',command=lambda:self.graph_zoom(1.25)).pack(side='left')
        ttk.Button(bar,text='Centralizar',style='WButton.TButton',command=self.graph_load).pack(side='left')
        ttk.Button(bar,text='‹ Pág.',style='WButton.TButton',command=lambda:self.graph_shift(-50)).pack(side='left')
        ttk.Button(bar,text='Pág. ›',style='WButton.TButton',command=lambda:self.graph_shift(50)).pack(side='left')
        ttk.Button(bar,text='Exportar vista JSON',style='WButton.TButton',command=self.graph_export).pack(side='right')
        self.graph_json_flag=tk.BooleanVar(value=False);ttk.Checkbutton(bar,text='JSON',variable=self.graph_json_flag,command=self.graph_toggle).pack(side='right')
        frame=ttk.Frame(main,style='WInner.TFrame');frame.pack(fill='both',expand=True)
        self.graph_canvas=tk.Canvas(frame,bg='#f9fbfe',highlightthickness=0);self.graph_canvas.pack(side='left',fill='both',expand=True)
        ys=ttk.Scrollbar(frame,orient='vertical',command=self.graph_canvas.yview);ys.pack(side='right',fill='y');self.graph_canvas.configure(yscrollcommand=ys.set)
        xs=ttk.Scrollbar(main,orient='horizontal',command=self.graph_canvas.xview);xs.pack(fill='x');self.graph_canvas.configure(xscrollcommand=xs.set)
        self.graph_text=tk.Text(main,wrap='word',width=40,height=8)
        ttk.Label(r,text='INSPEÇÃO DO NÓ',style='WHead.TLabel').pack(anchor='w')
        self.graph_detail=ttk.Label(r,text='Selecione um nó.',style='WCard.TLabel',wraplength=235);self.graph_detail.pack(anchor='w',pady=8)
        self.graph_stats=ttk.Label(r,text='',style='WMuted.TLabel',wraplength=235);self.graph_stats.pack(anchor='w',pady=4)
        ttk.Label(r,text='Relações são ocorrências candidatas já indexadas. Não significam tradução confirmada, inferência semântica ou fila executada.',style='WMuted.TLabel',wraplength=235).pack(anchor='w',pady=8)
        ttk.Button(r,text='Grafo e fila técnicos',style='WButton.TButton',command=lambda:self.native('grafo_investigativo',True)).pack(fill='x',pady=4)
        ttk.Button(r,text='Memória técnica',style='WButton.TButton',command=lambda:self.native('memoria')).pack(fill='x',pady=4)
        ttk.Button(r,text='Exportar índice completo',style='WButton.TButton',command=lambda:self.graph_export(complete=True)).pack(fill='x',pady=4)
        self.graph_data=None;self.graph_canvas.bind('<Configure>',lambda e:self.graph_draw() if self.graph_data else None);self.graph_load()
    def graph_reset(self):
        self.graph_offset=0;self.graph_load()
    def graph_shift(self,d):
        n=self.graph_data.get('related_pages',0) if self.graph_data else 0
        self.graph_offset=max(0,min(max(0,((n-1)//50)*50),self.graph_offset+d));self.graph_load()
    def graph_load(self):
        group=self.graph_group.get() if self.graph_group.current()>0 else None
        self.graph_data=indexed_graph(self.proj,group,offset_pages=self.graph_offset,page_ids=self.r21_scope_pages() if hasattr(self,'r21_scope_pages') else None)
        d=self.graph_data;self.graph_stats.configure(text=f'{len(d["nodes"])} nós • {len(d["edges"])} relações nesta vista\nTotal indexado: {d["total_pages"]} páginas / {d["total_groups"]} grupos\nUse filtro e páginas para consultar todas as relações.')
        self.graph_draw()
        if self.graph_json_flag.get():self.graph_toggle()
    def graph_draw(self):
        c=self.graph_canvas;c.delete('all');d=self.graph_data
        pages=[n for n in d['nodes'] if n['type']=='página candidata'];groups=[n for n in d['nodes'] if n['type']=='grupo candidato']
        height=max(420,max(len(pages),len(groups))*49+65);width=max(620,c.winfo_width())
        for x in range(0,width,28):
            for y in range(0,height,28):c.create_oval(x,y,x+1,y+1,fill='#cdd6e4',outline='')
        pos={}
        for series,x in ((pages,130),(groups,width-145)):
            for i,n in enumerate(series):
                y=35+i*49;pos[n['id']]=(x,y)
        for e in d['edges']:
            if e['source'] in pos and e['target'] in pos:
                x,y=pos[e['source']];X,Y=pos[e['target']];c.create_line(x+78,y,X-75,Y,fill='#a9b7cf',width=1)
        for i,n in enumerate(d['nodes']):
            x,y=pos[n['id']];tag=f'node{i}';col='#e5f0ff' if n['type']=='página candidata' else '#fbedce'
            c.create_rectangle(x-76,y-17,x+76,y+17,fill=col,outline='#a7b5ca',tags=(tag,))
            c.create_text(x,y,text=n['label'][:24],fill=TEXT,font=('Segoe UI',8),tags=(tag,))
            c.tag_bind(tag,'<Button-1>',lambda e,n=n:self.graph_select(n))
        c.configure(scrollregion=(0,0,width,height));c.xview_moveto(0);c.yview_moveto(0)
    def graph_select(self,node):
        edges=[e for e in self.graph_data['edges'] if node['id'] in (e['source'],e['target'])]
        self.graph_selected=node
        self.graph_detail.configure(text=node['type']+'\n'+node['label']+'\n'+str(len(edges))+' relações; '+str(sum(e['count'] for e in edges))+' ocorrências candidatas')
    def graph_zoom(self,f):
        c=self.graph_canvas;c.scale('all',0,0,f,f);c.configure(scrollregion=c.bbox('all'))
    def graph_export(self,complete=False):
        from tkinter import filedialog
        from pathlib import Path
        if not self.graph_data:return
        f=filedialog.asksaveasfilename(parent=self.app,title='Exportar relações candidatas',defaultextension='.json',filetypes=[('JSON','*.json')])
        if not f:return
        try:
            data=indexed_graph(self.proj,limit_pages=None,limit_groups=None,page_ids=self.r21_scope_pages() if hasattr(self,'r21_scope_pages') else None) if complete else self.graph_data
            target=Path(f);tmp=target.with_name(target.name+'.tmp-'+uuid.uuid4().hex);tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8');tmp.replace(target)
            self.graph_stats.configure(text='JSON exportado: '+target.name+' • '+str(len(data['edges']))+' relações')
        except OSError as e:self.r9_error(e)
    def graph_toggle(self):
        if self.graph_json_flag.get():
            self.graph_text.pack(fill='x',pady=5);self.graph_text.configure(state='normal');self.graph_text.delete('1.0','end');self.graph_text.insert('1.0',json.dumps(self.graph_data,ensure_ascii=False,indent=2));self.graph_text.configure(state='disabled')
        else:self.graph_text.pack_forget()

    def teaching(self):
        if not self.safe_leave():return
        active=self.row;sel=self.pick;c=self.shell('MESA DE ENSINO — EXEMPLO E OCORRÊNCIAS','04');self.current_view='teaching'
        body=ttk.Frame(c,style='W.TFrame');body.pack(fill='both',expand=True)
        main=ttk.Frame(body,style='WCard.TFrame',padding=10);main.pack(side='left',fill='both',expand=True)
        r=self.inspector(body,325,12)
        self.teach_page=self.r9_page_combo(main,active)
        controls=ttk.Frame(main,style='WInner.TFrame');controls.pack(fill='x')
        self.teach_symbols=ttk.Combobox(controls,state='readonly',width=36);self.teach_symbols.pack(side='left')
        ttk.Button(controls,text='Buscar ocorrências do grupo',style='WPrimary.TButton',command=self.teach_find).pack(side='left',padx=5)
        ttk.Button(controls,text='Revisão/ajuste fino',style='WButton.TButton',command=lambda:self.review(self.teach_row)).pack(side='right')
        self.teach_canvas=tk.Canvas(main,bg='#e8edf4',highlightthickness=0);self.teach_canvas.pack(fill='both',expand=True,pady=6)
        ttk.Label(r,text='APRENDIZADO POR MARCAÇÃO',style='WHead.TLabel',font=('Segoe UI Semibold',12),wraplength=290).pack(anchor='w')
        self.teach_status=ttk.Label(r,text='Selecione uma marcação candidata.',style='WMuted.TLabel',wraplength=290);self.teach_status.pack(anchor='w',pady=8)
        self.teach_list=tk.Listbox(r,height=10,width=32,exportselection=False,bg='#f5f7fb',fg=TEXT,selectbackground=BLUE);self.teach_list.pack(fill='both',expand=True)
        self.teach_crop=ttk.Label(r,text='Recorte de origem',style='WMuted.TLabel');self.teach_crop.pack(pady=5)
        buttons=ttk.Frame(r,style='WInner.TFrame');buttons.pack(fill='x')
        ttk.Button(buttons,text='Confirmar candidato',style='WPrimary.TButton',command=lambda:self.teach_record(True)).pack(side='left',fill='x',expand=True,padx=(0,3))
        ttk.Button(buttons,text='Rejeitar',style='WButton.TButton',command=lambda:self.teach_record(False)).pack(side='right')
        self.teach_note=tk.Text(r,height=2,width=30,wrap='word',bg='#f5f7fb');self.teach_note.pack(fill='x',pady=6)
        ttk.Label(r,text='Feedback supervisionado separado. Confirmação não treina nem altera grupo automaticamente.',style='WMuted.TLabel',wraplength=285).pack(anchor='w')
        self.teach_raw=None;self.teach_source=None;self.teach_results=[];self.teach_selected=None;self.teach_seed=None
        self.teach_page.bind('<<ComboboxSelected>>',lambda e:self.teach_load())
        self.teach_symbols.bind('<<ComboboxSelected>>',lambda e:self.teach_choose_seed())
        self.teach_list.bind('<<ListboxSelect>>',lambda e:self.teach_select())
        self.teach_canvas.bind('<Configure>',lambda e:self.teach_draw());self.teach_canvas.bind('<Button-1>',self.teach_canvas_choose)
        if self.rows:
            self.teach_load()
            if sel:
                for i,s in enumerate(self.teach_source['symbols']):
                    if s['id']==sel.get('id'):self.teach_symbols.current(i);self.teach_choose_seed();break
    def teach_load(self):
        if self.teach_note.get('1.0','end').strip():
            if getattr(self,'teach_row',None) in self.rows:self.teach_page.current(self.rows.index(self.teach_row))
            self.teach_status.configure(text='Registre ou limpe o comentário antes de trocar a página.');return
        try:
            self.teach_row=self.r9_pick_row(self.teach_page);self.teach_source,self.teach_raw=self.r9_open_image(self.teach_row)
            arr=self.teach_source['symbols'];self.teach_symbols['values']=[s['label']+' • '+s['id'] for s in arr]
            self.teach_results=[];self.teach_seed=None;self.teach_selected=None;self.teach_list.delete(0,'end');self.teach_crop.configure(text='Recorte de origem',image='')
            if arr:self.teach_symbols.current(0);self.teach_choose_seed()
            else:self.teach_status.configure(text='Sem candidatos. Use revisão e marque uma região na origem.')
            self.teach_draw()
        except (ValueError,OSError,KeyError,TypeError) as e:self.teach_status.configure(text=str(e))
    def teach_choose_seed(self):
        if self.teach_note.get('1.0','end').strip():
            if self.teach_seed in self.teach_source['symbols']:self.teach_symbols.current(self.teach_source['symbols'].index(self.teach_seed))
            self.teach_status.configure(text='Registre ou limpe o comentário antes de trocar o exemplo.');return
        i=self.teach_symbols.current()
        if self.teach_source and i>=0:
            self.teach_seed=self.teach_source['symbols'][i];self.teach_draw()
            self.teach_results=[];self.teach_list.delete(0,'end');self.teach_selected=None
    def teach_draw(self):
        if self.teach_raw is None:return
        ox,oy,w,h=self.r9_canvas_image(self.teach_canvas,self.teach_raw);self.teach_origin=(ox,oy,w,h)
        if self.teach_seed and validbox(self.teach_seed.get('box')):
            b=self.teach_seed['box'];self.teach_canvas.create_rectangle(ox+b[0]*w,oy+b[1]*h,ox+b[2]*w,oy+b[3]*h,outline=AMBER,width=4)
    def teach_canvas_choose(self,e):
        if not getattr(self,'teach_origin',None) or not self.teach_source:return
        ox,oy,w,h=self.teach_origin;x=(e.x-ox)/w;y=(e.y-oy)/h
        found=[(i,s) for i,s in enumerate(self.teach_source['symbols']) if validbox(s.get('box')) and s['box'][0]<=x<=s['box'][2] and s['box'][1]<=y<=s['box'][3]]
        if found:
            i,s=min(found,key=lambda z:(z[1]['box'][2]-z[1]['box'][0])*(z[1]['box'][3]-z[1]['box'][1]));self.teach_symbols.current(i);self.teach_choose_seed()
    def teach_find(self):
        if not self.teach_seed or not validbox(self.teach_seed.get('box')):self.teach_status.configure(text='Selecione uma caixa candidata da origem.');return
        group=self.teach_seed['label'];seed=(self.teach_row['id'],self.teach_seed['id'])
        occ=[x for x in self.r9_occurrences(group) if x[0]==group and (x[1]['id'],x[2]['id'])!=seed]
        self.teach_results=occ;self.teach_list.delete(0,'end')
        for g,row,s in occ:
            state=self.teach_feedback_state(row,s)
            self.teach_list.insert('end',row['name']+' • '+s['id']+((' • '+state) if state else ''))
        self.teach_status.configure(text=f'{len(occ)} ocorrências candidatas no mesmo grupo. Sem avaliação de similaridade automática nesta busca.')
        if occ:self.teach_list.selection_set(0);self.teach_select()
    def teach_feedback_state(self,row,s):
        for e in reversed(self.ledger.list(self.proj.namespace,row['id'],row['sha'])):
            x=e.get('symbol') or {};ex=x.get('exemplo') or {}
            if x.get('id')==s['id'] and ex.get('symbol_id')==self.teach_seed['id'] and ex.get('source_sha256')==self.teach_source['sha']:
                return 'Confirmado' if e['decision']=='Confirmar correspondência' else 'Rejeitado' if e['decision']=='Rejeitar correspondência' else ''
        return ''
    def teach_select(self):
        if self.teach_note.get('1.0','end').strip():
            if self.teach_selected in self.teach_results:
                self.teach_list.selection_clear(0,'end');self.teach_list.selection_set(self.teach_results.index(self.teach_selected))
            self.teach_status.configure(text='Registre ou limpe o comentário antes de trocar o candidato.');return
        ix=self.teach_list.curselection()
        if not ix:return
        self.teach_selected=self.teach_results[ix[0]]
        try:
            _,crop=self.r9_occ_crop(self.teach_selected);crop.thumbnail((145,105));self.teach_photo=ImageTk.PhotoImage(crop);self.teach_crop.configure(image=self.teach_photo,text='')
        except (OSError,ValueError,KeyError):self.teach_crop.configure(image='',text='Origem indisponível')
    def teach_record(self,yes):
        if not self.teach_selected or not self.teach_seed:return
        try:
            g,row,s=self.teach_selected;src,_=self.r9_occ_crop(self.teach_selected)
            if digest(self.teach_source['path'])!=self.teach_source['sha']:raise ValueError('Exemplo de origem alterado')
            symbol={**s,'exemplo':{'page':self.teach_row['id'],'source_sha256':self.teach_source['sha'],'symbol_id':self.teach_seed['id'],'box':self.teach_seed['box']},'relacao':'correspondencia_candidata'}
            dec='Confirmar correspondência' if yes else 'Rejeitar correspondência'
            note=self.teach_note.get('1.0','end').strip() or 'Feedback supervisionado explícito do usuário.'
            self.last_teach=self.ledger.save(self.proj.namespace,row['id'],src,symbol,dec,note)
            self.teach_note.delete('1.0','end')
            i=self.teach_results.index(self.teach_selected);self.teach_list.delete(i);self.teach_list.insert(i,row['name']+' • '+s['id']+' • '+('Confirmado' if yes else 'Rejeitado'));self.teach_list.selection_set(i)
            self.teach_status.configure(text='Feedback salvo. Nenhum grupo ou peso foi alterado.')
        except (OSError,ValueError,KeyError) as e:self.r9_error(e)
