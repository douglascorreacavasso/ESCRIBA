"""Interactive extraction pipeline: groups, lines, symbols, review and comparison."""
import tkinter as tk
from tkinter import ttk,messagebox
from PIL import Image,ImageTk
from .r17_group_crops import group_crop
from .r18_digitization import GroupStore,ink_mask,propose_divisions,intervals,line_crop,occurrences,apply_brush,trace_rgba
BG='#f4f6fa';CARD='#ffffff';BLUE='#2960db';AMBER='#a76a20';MUTED='#68758b'
class R18Views:
    def detail_group(self):
        if not self.struct_pick or self.struct_pick.get('manual') or self.struct_poly:
            self.struct_status.configure(text='Selecione um grupo registrado ou candidato. Salve a selecao manual primeiro.');return
        if not self.safe_leave():return
        region=dict(self.struct_pick);row=self.struct_row;source=self.struct_source;raw=self.struct_raw
        group,origin=group_crop(raw,region);order=next((i+1 for i,x in enumerate(self.struct_regions) if x['id']==region['id']),1)
        self.d18_store=GroupStore(self.app.lab.base.parent/'DIGITALIZACAO_GRUPOS',self.proj.namespace,row['id'],source,region,raw.size,origin,order)
        self.d18_state=self.d18_store.load();self.d18_group=group;self.d18_origin=origin;self.d18_page_size=raw.size;self.d18_row=row;self.d18_line=0;self.d18_symbol=0;self.d18_ops=[];self.d18_threshold=tk.IntVar(value=15);self.d18_rules=tk.BooleanVar(value=False);self.d18_connected=tk.BooleanVar(value=False);self.d18_brush=tk.StringVar(value='Reforcar');self.d18_status=tk.StringVar(value='Selecione a etapa. Propostas de corte exigem conferencia.');self.d18_stage='Linhas'
        self.flow_mode='Minera\u00e7\u00e3o';self.current_view='digitize';c=self.shell('EXTRA\u00c7\u00c3O / DIGITALIZA\u00c7\u00c3O DE GRUPO','03')
        self.current_view='digitize';bar=ttk.Frame(c,style='WInner.TFrame',padding=6);bar.pack(fill='x',pady=(0,8));ttk.Button(bar,text='\u2039 Grupos',style='WButton.TButton',command=self.d18_back).pack(side='left')
        ttk.Label(bar,text=row['name']+'  |  Grupo '+str(order),style='WMuted.TLabel',wraplength=440).pack(side='left',padx=12)
        self.d18_steps={}
        for stage in ('Linhas','Simbolos','Refino','Comparar'):
            txt={'Simbolos':'S\u00edmbolos'}.get(stage,stage);button=ttk.Button(bar,text=txt,style='WButton.TButton',command=lambda s=stage:self.d18_show(s));button.pack(side='left',padx=2);self.d18_steps[stage]=button
        ttk.Button(bar,text='Conferir grupo',style='WPrimary.TButton',command=self.d18_confirm_group).pack(side='right')
        ttk.Button(bar,text='Identificar / ordenar',style='WButton.TButton',command=self.d18_edit_order).pack(side='right',padx=4)
        self.d18_body=ttk.Frame(c,style='W.TFrame');self.d18_body.pack(fill='both',expand=True)
        self.d18_footer=ttk.Label(c,textvariable=self.d18_status,style='W.TLabel',wraplength=1100);self.d18_footer.pack(side='bottom',fill='x',pady=7,before=self.d18_body)
        self.d18_show('Linhas')
    def d18_edit_order(self):
        win=tk.Toplevel(self.app);win.title('Identificacao da ocorrencia');win.transient(self.app);f=ttk.Frame(win,padding=16);f.pack(fill='both',expand=True);ttk.Label(f,text='Rotulo da pagina (conferido pelo usuario)').pack(anchor='w');page=ttk.Entry(f,width=38);page.pack(fill='x',pady=4);page.insert(0,self.d18_state['page_label']);ttk.Label(f,text='Ordem do grupo nesta pagina').pack(anchor='w');order=ttk.Spinbox(f,from_=1,to=10000,width=10);order.pack(anchor='w');order.set(str(self.d18_state['group_order']))
        def save():
            try:self.d18_state=self.d18_store.set_order(self.d18_state,page.get(),order.get());self.d18_status.set('Identificacao e ordem guardadas, sem mudar a origem.');win.destroy()
            except (ValueError,OSError) as e:self.d18_status.set(str(e))
        ttk.Button(f,text='Salvar',style='WPrimary.TButton',command=save).pack(anchor='e',pady=8)
    def d18_back(self):
        if not self.safe_leave():return
        self.row=self.d18_row;self.structure()
    def d18_items(self):return occurrences(self.d18_group,self.d18_origin,self.d18_page_size,self.d18_state)
    def d18_has_unsaved(self):
        return bool(getattr(self,'d18_stage','')=='Refino' and getattr(self,'d18_note',None) and self.d18_note.winfo_exists() and (self.d18_note.get('1.0','end-1c')!=getattr(self,'d18_note_initial','') or self.d18_ops!=getattr(self,'d18_initial_ops',[]) or (self.d18_threshold.get(),self.d18_rules.get(),self.d18_connected.get())!=getattr(self,'d18_initial_params',(15,False,False))))
    def d18_discard(self):
        self.d18_ops=[list(v) for v in self.d18_initial_ops];self.d18_threshold.set(self.d18_initial_params[0]);self.d18_rules.set(self.d18_initial_params[1]);self.d18_connected.set(self.d18_initial_params[2]);self.d18_note.delete('1.0','end');self.d18_note.insert('1.0',self.d18_note_initial);self.d18_refine_draw();self.d18_status.set('Ajustes nao confirmados descartados.')
    def d18_show(self,stage):
        if self.d18_has_unsaved():
            self.d18_status.set('Confirme o refino ou descarte os ajustes antes de mudar de etapa.');return
        for w in self.d18_body.winfo_children():w.destroy()
        self.d18_stage=stage;self.d18_note=None
        for k,b in self.d18_steps.items():b.configure(style='WActive.TButton' if k==stage else 'WButton.TButton')
        if stage in ('Linhas','Simbolos'):self.d18_segmentation(stage)
        elif stage=='Refino':self.d18_refine()
        else:self.d18_compare()
    def d18_display(self,canvas,im):
        from math import floor
        raw=im.convert('RGB') if im.mode!='RGBA' else self.d18_white(im);cw=max(24,canvas.winfo_width());ch=max(24,canvas.winfo_height());scale=min((cw-12)/raw.width,(ch-12)/raw.height,4.0);scale=max(.01,scale);raw=raw.resize((max(1,floor(raw.width*scale)),max(1,floor(raw.height*scale))),Image.Resampling.LANCZOS);px=(cw-raw.width)//2;py=(ch-raw.height)//2
        ph=ImageTk.PhotoImage(raw);canvas.delete('all');canvas.create_image(px,py,image=ph,anchor='nw');canvas._photo=ph;return px,py,raw.width,raw.height
    def d18_white(self,im):
        base=Image.new('RGBA',im.size,'white');base.alpha_composite(im.convert('RGBA'));return base.convert('RGB')
    def d18_segmentation(self,stage):
        left=ttk.Frame(self.d18_body,style='WCard.TFrame',padding=12);left.pack(side='left',fill='both',expand=True)
        right=ttk.Frame(self.d18_body,style='WCard.TFrame',padding=12,width=400);right.pack(side='right',fill='y',padx=(10,0));right.pack_propagate(False)
        title='DIVIDIR EM LINHAS' if stage=='Linhas' else 'DIVIDIR LINHA EM S\u00cdMBOLOS';ttk.Label(left,text=title,style='WHead.TLabel').pack(anchor='w')
        tools=ttk.Frame(left,style='WInner.TFrame');tools.pack(fill='x',pady=5)
        ttk.Button(tools,text='Propor divis\u00f5es',style='WPrimary.TButton',command=self.d18_propose).pack(side='left');ttk.Button(tools,text='Limpar divis\u00f5es',style='WButton.TButton',command=lambda:self.d18_set_cuts([])).pack(side='left',padx=6)
        if stage=='Simbolos':
            lines=intervals(self.d18_state['line_cuts']);self.d18_line=min(self.d18_line,len(lines)-1);box=ttk.Combobox(tools,state='readonly',values=[f'Linha {i+1}' for i in range(len(lines))],width=12);box.current(self.d18_line);box.pack(side='left');box.bind('<<ComboboxSelected>>',lambda e:self.d18_select_line(box.current()))
        ttk.Label(left,text='Clique ou arraste na imagem para marcar uma divis\u00e3o. Clique perto da marca para remover.',style='WMuted.TLabel',wraplength=650).pack(anchor='w',pady=4)
        self.d18_canvas=tk.Canvas(left,bg='#e8edf4',highlightthickness=0);self.d18_canvas.pack(fill='both',expand=True);self.d18_canvas.bind('<Configure>',lambda e:self.d18_redraw());self.d18_canvas.bind('<ButtonRelease-1>',self.d18_click_cut)
        ttk.Label(right,text='LINHAS' if stage=='Linhas' else 'S\u00cdMBOLOS E ORDEM',style='WHead.TLabel').pack(anchor='w')
        self.d18_items_box=tk.Listbox(right,exportselection=False,bg='#f5f7fb',fg='#182336',height=12);self.d18_items_box.pack(fill='both',expand=True,pady=8)
        self.d18_items_box.bind('<<ListboxSelect>>',self.d18_select_item)
        self.d18_item_canvas=tk.Canvas(right,bg='#e8edf4',height=175,highlightthickness=0);self.d18_item_canvas.pack(fill='x',pady=6);self.d18_item_canvas.bind('<Configure>',lambda e:self.d18_preview())
        ttk.Button(right,text='Conferir divis\u00f5es de linhas' if stage=='Linhas' else 'Conferir s\u00edmbolos desta linha',style='WButton.TButton',command=self.d18_confirm_partition).pack(fill='x',pady=3)
        ttk.Button(right,text='Abrir etapa S\u00edmbolos' if stage=='Linhas' else 'Refinar s\u00edmbolo selecionado',style='WPrimary.TButton',command=lambda:self.d18_show('Simbolos' if stage=='Linhas' else 'Refino')).pack(fill='x',pady=4)
        self.d18_redraw();self.d18_list_refresh()
    def d18_confirm_partition(self):
        try:
            self.d18_state=self.d18_store.confirm_partition(self.d18_state,None if self.d18_stage=='Linhas' else self.d18_line);self.d18_status.set('Divisoes conferidas manualmente; origem e ordem registradas.')
        except (ValueError,OSError) as e:self.d18_status.set(str(e))
    def d18_select_line(self,i):self.d18_line=i;self.d18_symbol=0;self.d18_redraw();self.d18_list_refresh()
    def d18_current_image(self):
        if self.d18_stage=='Linhas':return self.d18_group
        return line_crop(self.d18_group,self.d18_state['line_cuts'],self.d18_line)[0]
    def d18_current_cuts(self):return self.d18_state['line_cuts'] if self.d18_stage=='Linhas' else self.d18_state['symbol_cuts'].get(str(self.d18_line),[])
    def d18_set_cuts(self,v):
        try:
            self.d18_state=self.d18_store.update_cuts(self.d18_state,None if self.d18_stage=='Linhas' else self.d18_line,v);self.d18_symbol=0;self.d18_line=min(self.d18_line,len(intervals(self.d18_state['line_cuts']))-1);self.d18_status.set('Divisoes registradas; confirmacoes anteriores invalidadas se a geometria mudou.');self.d18_redraw();self.d18_list_refresh()
        except (ValueError,OSError) as e:self.d18_status.set(str(e))
    def d18_propose(self):
        m=ink_mask(self.d18_current_image(),self.d18_threshold.get(),self.d18_rules.get());v=propose_divisions(m,0 if self.d18_stage=='Linhas' else 1);self.d18_set_cuts(v);self.d18_status.set(f'{len(v)} divisoes propostas. Confira os limites; nenhuma leitura inferida.')
    def d18_redraw(self):
        if not getattr(self,'d18_canvas',None) or not self.d18_canvas.winfo_exists():return
        im=self.d18_current_image();self.d18_disp=self.d18_display(self.d18_canvas,im);x,y,w,h=self.d18_disp
        for v in self.d18_current_cuts():
            if self.d18_stage=='Linhas':self.d18_canvas.create_line(x,y+h*v,x+w,y+h*v,fill=BLUE,width=2,dash=(5,3))
            else:self.d18_canvas.create_line(x+w*v,y,x+w*v,y+h,fill=BLUE,width=2,dash=(5,3))
    def d18_click_cut(self,e):
        x,y,w,h=self.d18_disp
        if not x<=e.x<=x+w or not y<=e.y<=y+h:return
        v=(e.y-y)/h if self.d18_stage=='Linhas' else (e.x-x)/w;old=list(self.d18_current_cuts());near=next((z for z in old if abs(z-v)<.015),None)
        if near is not None:old.remove(near)
        else:old.append(v)
        self.d18_set_cuts(old)
    def d18_list_refresh(self):
        self.d18_items_box.delete(0,'end');self.d18_display_items=[]
        if self.d18_stage=='Linhas':
            for i,(a,b) in enumerate(intervals(self.d18_state['line_cuts'])):self.d18_items_box.insert('end',f'Linha {i+1:02d}  |  {a:.3f} - {b:.3f}');self.d18_display_items.append(i)
            self.d18_items_box.selection_set(self.d18_line)
        else:
            for x in self.d18_items():
                if x['line']==self.d18_line+1:self.d18_items_box.insert('end',f"L{x['line']:02d} / S{x['ordinal']:02d}  |  "+('Conferido' if x['id'] in self.d18_state['symbols'] else 'Pendente'));self.d18_display_items.append(x)
            self.d18_symbol=min(self.d18_symbol,max(0,len(self.d18_display_items)-1));self.d18_items_box.selection_set(self.d18_symbol)
        self.d18_preview()
    def d18_select_item(self,e=None):
        if not self.d18_items_box.curselection():return
        i=self.d18_items_box.curselection()[0]
        if self.d18_stage=='Linhas':self.d18_line=i
        else:self.d18_symbol=i
        self.d18_preview()
    def d18_preview(self):
        if not getattr(self,'d18_item_canvas',None) or not self.d18_item_canvas.winfo_exists():return
        if self.d18_stage=='Linhas':img=line_crop(self.d18_group,self.d18_state['line_cuts'],self.d18_line)[0]
        else:
            occ=self.d18_pick_occ();img=self.d18_group.crop(occ['local_box'])
        self.d18_display(self.d18_item_canvas,img)
    def d18_pick_occ(self):
        items=[x for x in self.d18_items() if x['line']==self.d18_line+1];self.d18_symbol=min(self.d18_symbol,len(items)-1);return items[self.d18_symbol]
    def d18_refine(self):
        occ=self.d18_pick_occ();self.d18_occ=occ;self.d18_symbol_im=self.d18_group.crop(occ['local_box']);rec=self.d18_state['symbols'].get(occ['id']);self.d18_ops=list(rec.get('ops',[])) if rec else [];self.d18_threshold.set(rec['params'].get('threshold',15) if rec else 15);self.d18_rules.set(rec['params'].get('remove_rules',False) if rec else False);self.d18_connected.set(rec['params'].get('connected_only',False) if rec else False)
        controls=ttk.Frame(self.d18_body,style='WInner.TFrame',padding=8);controls.pack(fill='x');ttk.Label(controls,text=f"Linha {occ['line']:02d} / Simbolo {occ['ordinal']:02d}",style='WHead.TLabel').pack(side='left')
        ttk.Button(controls,text='Anterior',style='WButton.TButton',command=lambda:self.d18_step_symbol(-1)).pack(side='left',padx=5);ttk.Button(controls,text='Pr\u00f3ximo',style='WButton.TButton',command=lambda:self.d18_step_symbol(1)).pack(side='left',padx=5)
        ttk.Label(controls,text='Sensibilidade',style='WMuted.TLabel').pack(side='left',padx=5);scale=ttk.Scale(controls,from_=4,to=40,variable=self.d18_threshold,command=lambda v:self.d18_refine_draw());scale.pack(side='left',fill='x',expand=True,padx=4)
        ttk.Checkbutton(controls,text='Remover pautas',variable=self.d18_rules,command=self.d18_refine_draw).pack(side='right');ttk.Checkbutton(controls,text='Traco conectado',variable=self.d18_connected,command=self.d18_refine_draw).pack(side='right',padx=5)
        panels=ttk.Frame(self.d18_body,style='W.TFrame');panels.pack(fill='both',expand=True,pady=8);self.d18_refine_canvases=[]
        for i,title in enumerate(('1. Original do s\u00edmbolo','2. Recorte aproximado','3. Tra\u00e7o refor\u00e7ado')):
            panels.columnconfigure(i,weight=1,uniform='refine');panels.rowconfigure(0,weight=1);f=ttk.Frame(panels,style='WCard.TFrame',padding=10);f.grid(row=0,column=i,sticky='nsew',padx=4);ttk.Label(f,text=title,style='WHead.TLabel').pack(anchor='w');can=tk.Canvas(f,bg='#edf1f7',highlightthickness=0);can.pack(fill='both',expand=True,pady=6);can.bind('<Configure>',lambda e:self.d18_refine_draw());self.d18_refine_canvases.append(can)
        self.d18_refine_canvases[-1].bind('<Button-1>',self.d18_brush_event);self.d18_refine_canvases[-1].bind('<B1-Motion>',self.d18_brush_event)
        bottom=ttk.Frame(self.d18_body,style='WCard.TFrame',padding=10);bottom.pack(side='bottom',fill='x',before=panels);tools=ttk.Frame(bottom,style='WInner.TFrame');tools.pack(fill='x')
        for v in ('Reforcar','Apagar'):ttk.Radiobutton(tools,text=v,variable=self.d18_brush,value=v).pack(side='left',padx=4)
        self.d18_radius=tk.DoubleVar(value=.035);ttk.Scale(tools,from_=.008,to=.12,variable=self.d18_radius).pack(side='left',padx=6);ttk.Button(tools,text='Desfazer pincel',style='WButton.TButton',command=self.d18_undo_brush).pack(side='left',padx=4);ttk.Button(tools,text='Restaurar proposta',style='WButton.TButton',command=self.d18_reset_brush).pack(side='left',padx=4)
        ttk.Label(bottom,text='Dica / observa\u00e7\u00e3o (n\u00e3o \u00e9 tradu\u00e7\u00e3o confirmada)',style='WMuted.TLabel').pack(anchor='w',pady=(8,2));self.d18_note=tk.Text(bottom,height=2,wrap='word',bg='#f5f7fb');self.d18_note.pack(fill='x');self.d18_note_initial=rec.get('note','') if rec else '';self.d18_note.insert('1.0',self.d18_note_initial);self.d18_initial_ops=[list(x) for x in self.d18_ops];self.d18_initial_params=(self.d18_threshold.get(),self.d18_rules.get(),self.d18_connected.get())
        ttk.Button(bottom,text='Descartar ajustes',style='WButton.TButton',command=self.d18_discard).pack(side='left',pady=5)
        self.d18_confirm_button=ttk.Button(bottom,text='Confirmar s\u00edmbolo e guardar origem',style='WPrimary.TButton',command=self.d18_confirm_symbol);self.d18_confirm_button.pack(anchor='e',pady=5);self.d18_refine_draw()
    def d18_refine_draw(self):
        if not getattr(self,'d18_refine_canvases',None) or len(self.d18_refine_canvases)!=3 or not all(c.winfo_exists() for c in self.d18_refine_canvases):return
        from PIL import ImageFilter,ImageChops
        self.d18_mask=apply_brush(ink_mask(self.d18_symbol_im,self.d18_threshold.get(),self.d18_rules.get(),self.d18_connected.get()),self.d18_ops);box=self.d18_mask.getbbox();tight=self.d18_symbol_im.copy()
        if box:
            halo=self.d18_mask.filter(ImageFilter.MaxFilter(9));tight.putalpha(ImageChops.multiply(halo,tight.getchannel('A')));tight=tight.crop(halo.getbbox())
        self.d18_display(self.d18_refine_canvases[0],self.d18_symbol_im);self.d18_display(self.d18_refine_canvases[1],tight);self.d18_trace_disp=self.d18_display(self.d18_refine_canvases[2],trace_rgba(self.d18_mask))
    def d18_brush_event(self,e):
        x,y,w,h=self.d18_trace_disp
        if x<=e.x<=x+w and y<=e.y<=y+h:self.d18_ops.append([(e.x-x)/w,(e.y-y)/h,self.d18_radius.get(),self.d18_brush.get()=='Reforcar']);self.d18_refine_draw()
    def d18_undo_brush(self):
        if self.d18_ops:self.d18_ops.pop();self.d18_refine_draw()
    def d18_reset_brush(self):self.d18_ops=[];self.d18_refine_draw()
    def d18_step_symbol(self,direction):
        if self.d18_has_unsaved():self.d18_status.set('Confirme ou descarte os ajustes antes de trocar.');return
        items=self.d18_items();i=next(i for i,x in enumerate(items) if x['id']==self.d18_occ['id']);x=items[max(0,min(len(items)-1,i+direction))];self.d18_line=x['line']-1;self.d18_symbol=x['ordinal']-1;self.d18_show('Refino')
    def d18_confirm_symbol(self):
        try:
            note=self.d18_note.get('1.0','end-1c');self.d18_state=self.d18_store.confirm_symbol(self.d18_state,self.d18_occ,self.d18_mask,{'threshold':self.d18_threshold.get(),'remove_rules':self.d18_rules.get(),'connected_only':self.d18_connected.get()},list(self.d18_ops),note);self.d18_note_initial=note;self.d18_initial_ops=[list(x) for x in self.d18_ops];self.d18_initial_params=(self.d18_threshold.get(),self.d18_rules.get(),self.d18_connected.get());self.d18_status.set(f"Simbolo conferido; {len(self.d18_state['symbols'])}/{len(self.d18_items())} neste grupo. Origem preservada.")
        except (ValueError,OSError) as e:self.d18_status.set(str(e))
    def d18_confirm_group(self):
        try:
            self.d18_state=self.d18_store.confirm_group(self.d18_state,self.d18_items());self.d18_status.set('Grupo conferido; a reconstrucao do livro ainda exige todas as paginas confirmadas.')
        except (ValueError,OSError) as e:self.d18_status.set(str(e))
    def d18_compare(self):
        area=ttk.Frame(self.d18_body,style='WCard.TFrame',padding=16);area.pack(fill='both',expand=True);ttk.Label(area,text='COMPARA\u00c7\u00c3O DE TRA\u00c7OS E CONTEXTO',style='WHead.TLabel').pack(anchor='w');ttk.Label(area,text='Similaridade visual e vizinhan\u00e7a s\u00e3o pistas, n\u00e3o tradu\u00e7\u00e3o.',style='WMuted.TLabel',wraplength=900).pack(anchor='w',pady=6)
        occ=self.d18_pick_occ();r=self.d18_state['symbols'].get(occ['id']);tree=ttk.Treeview(area,columns=('pagina','linha','symbol','score','contexto'),show='headings',style='W.Treeview');tree.pack(fill='both',expand=True)
        for key,label,width in [('pagina','P\u00e1gina de origem',230),('linha','Linha',80),('symbol','Ordem',80),('score','Forma',80),('contexto','Vizinhos / dica',350)]:tree.heading(key,text=label);tree.column(key,width=width,stretch=True)
        if r:
            for x in self.d18_store.compare(self.d18_store.mask(r),exclude=occ['id']):tree.insert('','end',values=(x['page_label'],x['line'],x['ordinal'],f"{100*x['score']:.1f}%",x['note'] or f"{x['prev'] or '-'} / {x['next'] or '-'}"))
        else:self.d18_status.set('Confirme este simbolo antes da comparacao por ocorrencias.')
        from .pistas_contextuais import TEMAS
        ttk.Label(area,text=f'{len(TEMAS)} pistas historicas preservadas; significados devem ser avaliados separadamente.',style='WMuted.TLabel').pack(anchor='w',pady=6)
        ttk.Button(area,text='Consultar pistas existentes',style='WButton.TButton',command=self.d18_show_hints).pack(anchor='w')
        ttk.Label(area,text='Livro reconstruido / PDF: bloqueado ate todas as paginas e grupos serem conferidos; nenhuma pagina e declarada completa automaticamente.',style='WMuted.TLabel',wraplength=900).pack(anchor='w',pady=4)
    def d18_show_hints(self):
        from .pistas_contextuais import TEMAS
        w=tk.Toplevel(self.app);w.title('Dicas historicas - nao sao traducoes');w.geometry('700x460');text=tk.Text(w,wrap='word',padx=14,pady=14);text.pack(fill='both',expand=True)
        for t in TEMAS:text.insert('end',f"Pagina candidata {t['rotulo'] or '?'}: {t['tema']}\n\n")
        text.configure(state='disabled')
