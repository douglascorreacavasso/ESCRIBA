"""Four-stage workspace; source-linked guides and editable vectors."""
import tkinter as tk
from tkinter import ttk,messagebox,filedialog
from PIL import Image,ImageFilter,ImageChops
import copy,math,uuid
from .r18_digitization import ink_mask,apply_brush,trace_rgba,line_crop,intervals
from .r19_trace import GuideStore,paths_from_mask,rasterize_paths,resolve_regions,curve_points,svg_paths
BLUE='#2960db';CARD='#ffffff';MUTED='#68758b';AMBER='#c47728'
class R19Flow:
    def modebar(self,content,active):
        if not self.proj:return
        bar=ttk.Frame(content,style='WInner.TFrame',padding=(5,3));bar.pack(fill='x',pady=(0,6));self.r19_menu_routes={};self.r19_menu_widgets=[];self.r20_nav_buttons={}
        style=ttk.Style(self.app);style.configure('R20Nav.TButton',padding=(5,3),background='#f5f7fb',foreground='#182336',borderwidth=1,bordercolor='#d8dde6',font=('Segoe UI',9));style.map('R20Nav.TButton',background=[('active','#e2ebff')],foreground=[('active','#1748a3')]);style.configure('R20Selected.TButton',padding=(5,3),background=BLUE,foreground='white',font=('Segoe UI Semibold',9));style.map('R20Selected.TButton',background=[('active','#2354c5')],foreground=[('active','white')])
        # All work areas are visible, without a forced four-stage wizard or hidden 16-mesa list.
        rows=[ [('Projetos','home'),('Livro','book'),('Minera\u00e7\u00e3o','mining'),('S\u00edmbolo & tra\u00e7o','symbol'),('Revis\u00e3o','review'),('Escrita cursiva','writing'),('Dicas & ML','hints'),('Livro 3D','book3d'),('Desenho avulso','drawing'),('Ferramentas','technical')], [('Acervo','01'),('Melhoria','02'),('Grupos & linhas','03'),('Ensino','04'),('L\u00e9xico','05'),('Cruzamento','06'),('Atlas','07'),('Composi\u00e7\u00f5es','08')], [('Repeti\u00e7\u00f5es','09'),('L\u00ednguas','10'),('L\u00edngua cantada','11'),('Decifra\u00e7\u00e3o','12'),('Tradu\u00e7\u00e3o','13'),('Mem\u00f3ria / grafo','14'),('Documentos / PDF','15'),('Digestor','16')]]
        current=getattr(self,'current_view','');active_code='symbol' if current=='digitize' else 'hints' if current=='hints19' else 'book3d' if current=='r19_book3d' else str(active)
        for ri,entries in enumerate(rows):
            row=ttk.Frame(bar,style='WInner.TFrame');row.pack(fill='x',pady=1)
            for i,(name,key) in enumerate(entries):
                button=ttk.Button(row,text=name,style='R20Selected.TButton' if key==active_code or key==getattr(self,'active','') else 'R20Nav.TButton',command=lambda k=key:self.r19_menu_action(k));button.grid(row=0,column=i,sticky='ew',padx=2);row.columnconfigure(i,weight=1,uniform='nav');self.r19_menu_routes[key]=name;self.r19_menu_widgets.append(button);self.r20_nav_buttons[key]=button
        self.r19_menu_routes['all']='Todas as mesas / Ctrl+K'
    def r19_highlight(self):
        # The program is not a four-step wizard. The active operation is named in the workspace title.
        return None
    def r19_menu_action(self,code):
        if not self.safe_leave():return
        if code.isdigit():self.r19_stage=1 if code=='03' else 0;self.route(code);return
        if code=='symbol':self.r19_go(2);return
        if code=='hints':self.r19_go(3);return
        if code=='book3d':self.r19_go(4);return
        self.r19_stage=0
        dispatch={'mining':self.mode_mining,'book':self.mode_book,'writing':self.mode_writing,'review':self.mode_review,'home':self.home,'drawing':self.standalone_drawing,'technical':self.technical_from_menu,'all':self.command_palette}
        if code in dispatch:dispatch[code]()
    def r19_home(self):
        if self.safe_leave():self.r19_stage=0;self.home()
    def r19_go(self,stage):
        if not self.safe_leave():return
        self.r19_stage=stage
        if stage==1:
            if getattr(self,'current_view','')=='digitize':self.d18_back()
            else:self.structure()
        elif stage==2:
            if getattr(self,'current_view','')=='digitize':self.d18_show('Refino')
            elif getattr(self,'current_view','')=='structure' and self.struct_pick and not self.struct_pick.get('manual'):
                self.detail_group();self.d18_show('Refino')
            else:
                self.structure();self.struct_status.configure(text='Selecione um grupo e abra a etapa 2.');self.r19_stage=1;self.r19_highlight()
        elif stage==3:self.r19_hints()
        elif stage==4:self.r19_book()
    def structure(self):
        self.r19_stage=1;self.r19_guide_mode=None;self.r19_guide_store=None;self.r19_guides=None;self.r19_guide_redo=[];self.r19_snap=tk.BooleanVar(value=True);self.r19_page_grid=tk.BooleanVar(value=False);self.r19_lasso=[];self.r19_marked={};self.r19_marked_page=None;super().structure()
        if not getattr(self,'struct_canvas',None) or not self.struct_canvas.winfo_exists():return
        main=self.struct_canvas.master;style=ttk.Style(self.app);style.configure('R20Tool.TButton',padding=(3,3),font=('Segoe UI',9),background='#f4f7fb',foreground='#182336',borderwidth=1,bordercolor='#d9e0ec')
        tools=ttk.Frame(main,style='WInner.TFrame');tools.pack(fill='x',before=self.struct_canvas,pady=1)
        for txt,k in [('Horizontal','h'),('Vertical','v'),('Diagonal','free'),('Mover n\u00f3','move'),('La\u00e7o livre','lasso')]:ttk.Button(tools,text=txt,style='R20Tool.TButton',command=lambda mode=k:self.r19_guide_select(mode)).pack(side='left',expand=True,fill='x',padx=1)
        ttk.Checkbutton(tools,text='Im\u00e3',variable=self.r19_snap).pack(side='left',padx=2);ttk.Checkbutton(tools,text='Grade',variable=self.r19_page_grid,command=self.struct_draw).pack(side='left',padx=2);self.struct_canvas.bind('<B1-Motion>',self.r19_lasso_motion)
        ops=ttk.Frame(main,style='WInner.TFrame');ops.pack(fill='x',before=self.struct_canvas,pady=1)
        for txt,cmd in [('Desfazer',self.r19_undo_guide),('Refazer',self.r19_redo_guide),('Unir marcados',self.r19_merge),('Dividir bloco',self.r19_split),('Desfazer grupo',self.r19_undo_group),('Auto-separar',self.r19_group_lines)]:ttk.Button(ops,text=txt,style='R20Tool.TButton',command=cmd).pack(side='left',expand=True,fill='x',padx=1)
        self.r19_load_guides();self.struct_draw()
    def struct_load(self):
        super().struct_load()
        if getattr(self,'struct_raw',None) is not None:
            if self.struct_poly or (self.struct_pick and self.struct_pick.get('manual')) or self.struct_note.get('1.0','end').strip():return
            if self.r19_marked_page!=self.struct_row['id']:self.r19_marked={};self.r19_marked_page=self.struct_row['id']
            index=[];book=getattr(self.proj,'book',None)
            if book and 'index' in self.struct_row:
                from .projeto_revisao import validbox
                f=book.faces[self.struct_row['index']]
                for line in book.linhas.get(f['id'],[]):
                    if line.get('captura','').split(':')[1:2]==[self.struct_source['sha']] and validbox(line.get('faixa')):index.append({'id':line['id'],'box':line['faixa'],'label':'Faixa candidata','type':'Texto','manual':False})
            self.struct_regions=resolve_regions(index,self.ledger.list(self.proj.namespace,self.struct_row['id'],self.struct_source['sha']));self.struct_pick=None;self.struct_list.delete(0,'end')
            for r in self.struct_regions:self.struct_list.insert('end',r.get('label','Grupo')+' | '+r['id'])
            self.struct_cards_refresh();self.r19_load_guides();self.struct_draw()
    def struct_cards_refresh(self):
        super().struct_cards_refresh()
        if not getattr(self,'struct_crop_cards',None):return
        for ident,card in self.struct_crop_cards.items():
            if ident not in self.r19_marked:self.r19_marked[ident]=tk.BooleanVar(value=False)
            ttk.Checkbutton(card,text='Marcar',variable=self.r19_marked[ident]).pack(anchor='w')
    def r19_commit_group_op(self,kind,parents,children,explicit):
        if explicit is not True:return False
        symbol=dict(id='op:'+uuid.uuid4().hex,operation=kind,parents=copy.deepcopy(parents),supersedes=[r['id'] for r in parents],children=copy.deepcopy(children),box=[min(r['box'][0] for r in parents),min(r['box'][1] for r in parents),max(r['box'][2] for r in parents),max(r['box'][3] for r in parents)],type='Operacao',label='Revisao: operacao')
        self.ledger.save(self.proj.namespace,self.struct_row['id'],self.struct_source,symbol,'Regi\u00e3o estrutural','Operacao geometrica manual; filhos candidatos, originais no historico.');self.struct_pick=None;self.struct_poly=[];self.struct_note.delete('1.0','end');self.r19_marked={};self.struct_load();self.struct_status.configure(text='Operacao registrada; grupos anteriores preservados no historico.');return True
    def r19_merge(self,explicit=None):
        if not self.safe_leave():return False
        selected=[r for r in self.struct_regions if self.r19_marked.get(r['id']) is not None and self.r19_marked[r['id']].get()]
        if len(selected)<2:self.struct_status.configure(text='Marque ao menos dois grupos.');return False
        if explicit is None:explicit=messagebox.askyesno('Unir grupos','Substituir os grupos marcados por um candidato que cobre a area conjunta? O historico sera preservado.',parent=self.app)
        child={'id':'region:'+uuid.uuid4().hex,'box':[min(r['box'][0] for r in selected),min(r['box'][1] for r in selected),max(r['box'][2] for r in selected),max(r['box'][3] for r in selected)],'type':'Indeterminado','label':'Revisao: uniao candidata','manual':False}
        return self.r19_commit_group_op('merge',selected,[child],explicit)
    def r19_split(self,explicit=None):
        if not self.safe_leave():return False
        r=self.struct_pick
        if not r or r.get('polygon'):self.struct_status.configure(text='Selecione um grupo retangular; para poligonos irregulares, use laco livre.');return False
        b=r['box'];g=next((g for g in reversed(self.r19_guides.get('guides',[])) if (g['kind']=='h' and b[1]+.01<g['points'][0][1]<b[3]-.01) or (g['kind']=='v' and b[0]+.01<g['points'][0][0]<b[2]-.01)),None)
        if not g:self.struct_status.configure(text='Trace uma guia horizontal ou vertical dentro do bloco.');return False
        if explicit is None:explicit=messagebox.askyesno('Dividir bloco','Criar dois grupos candidatos a partir da guia, mantendo o bloco anterior no historico?',parent=self.app)
        a,x,B,y=b;v=g['points'][0][1 if g['kind']=='h' else 0];boxes=[[a,x,B,v],[a,v,B,y]] if g['kind']=='h' else [[a,x,v,y],[v,x,B,y]];children=[{'id':'region:'+uuid.uuid4().hex,'box':q,'type':r['type'],'label':'Revisao: divisao candidata','manual':False} for q in boxes]
        return self.r19_commit_group_op('split',[r],children,explicit)
    def r19_undo_group(self,explicit=None):
        if not self.safe_leave():return False
        events=self.ledger.list(self.proj.namespace,self.struct_row['id'],self.struct_source['sha']);ops=[e['symbol'] for e in events if e.get('symbol') and e['symbol'].get('operation') in ('merge','split')];active={r['id']:r for r in self.struct_regions};op=next((v for v in reversed(ops) if all(c['id'] in active for c in v['children'])),None)
        if not op:self.struct_status.configure(text='Nao ha operacao ativa para desfazer.');return False
        if explicit is None:explicit=messagebox.askyesno('Desfazer operacao','Restaurar os grupos originais e preservar todas as revisoes?',parent=self.app)
        return self.r19_commit_group_op('undo',[active[x['id']] for x in op['children']],op['parents'],explicit)
    def r19_load_guides(self):
        if not getattr(self,'struct_source',None):return
        self.r19_guide_store=GuideStore(self.app.lab.base.parent/'GUIAS_DE_DIVISAO',self.proj.namespace,self.struct_row['id'],self.struct_source);self.r19_guides=self.r19_guide_store.read()
    def r19_guide_select(self,k):
        if self.struct_poly or (self.struct_pick and self.struct_pick.get('manual')):self.struct_status.configure(text='Registre ou cancele o recorte antes de editar guias.');return
        self.r19_guide_mode=k;self.struct_status.configure(text='Arraste para criar uma guia ou selecionar por laco livre; Mover ponto ajusta as extremidades.')
    def struct_mode_set(self,m):self.r19_guide_mode=None;return super().struct_mode_set(m)
    def struct_down(self,e):
        if not getattr(self,'r19_guide_mode',None):return super().struct_down(e)
        self.r19_guide_start=self.r19_snap_point(self.struct_coord(e));self.r19_guide_move=None
        if self.r19_guide_mode=='lasso':self.r19_lasso=[self.r19_guide_start] if self.r19_guide_start else [];return
        if self.r19_guide_mode=='move' and self.r19_guide_start:
            choices=[(math.dist(self.r19_guide_start,p),i,j) for i,g in enumerate(self.r19_guides['guides']) for j,p in enumerate(g['points'])]
            if choices:
                d,i,j=min(choices)
                if d<.035:self.r19_guide_move=(i,j)
    def struct_up(self,e):
        if not getattr(self,'r19_guide_mode',None):return super().struct_up(e)
        a=getattr(self,'r19_guide_start',None);b=self.r19_snap_point(self.struct_coord(e))
        if self.r19_guide_mode=='lasso':
            if b:self.r19_lasso.append(b)
            pts=self.r19_lasso;self.r19_lasso=[]
            if len(pts)>=3:
                xs,ys=zip(*pts);box=[min(xs),min(ys),max(xs),max(ys)]
                if box[2]-box[0]>.01 and box[3]-box[1]>.01:self.struct_pick={'id':'region:'+uuid.uuid4().hex,'box':box,'polygon':[list(p) for p in pts],'label':'Laco manual','manual':True};self.struct_draw();self.struct_status.configure(text='Recorte manual pronto; classifique e registre.')
            return
        if not a or not b or math.dist(a,b)<.01:return
        state=copy.deepcopy(self.r19_guides);mode=self.r19_guide_mode
        if mode=='move':
            if self.r19_guide_move is None:return
            i,j=self.r19_guide_move;g=state['guides'][i];g['points'][j]=list(b)
            if g['kind']=='h':g['points'][1-j][1]=b[1]
            if g['kind']=='v':g['points'][1-j][0]=b[0]
        else:
            b=(b[0],a[1]) if mode=='h' else (a[0],b[1]) if mode=='v' else b
            if math.dist(a,b)<.01:return
            state['guides'].append(dict(id=uuid.uuid4().hex,kind=mode,points=[list(a),list(b)]))
        try:self.r19_guide_redo=[];self.r19_guides=self.r19_guide_store.write(state);self.struct_draw();self.struct_status.configure(text='Guia registrada na origem; nao e um recorte confirmado.')
        except (ValueError,OSError) as exc:self.struct_status.configure(text=str(exc))
    def r19_undo_guide(self):
        if not self.r19_guides or not self.r19_guides['guides']:return
        st=copy.deepcopy(self.r19_guides);self.r19_guide_redo.append(st['guides'].pop());self.r19_guides=self.r19_guide_store.write(st);self.struct_draw()
    def r19_redo_guide(self):
        if not getattr(self,'r19_guide_redo',[]):return
        st=copy.deepcopy(self.r19_guides);st['guides'].append(self.r19_guide_redo.pop());self.r19_guides=self.r19_guide_store.write(st);self.struct_draw()
    def r19_snap_point(self,p):
        if not p or not self.r19_snap.get():return p
        return tuple(0.0 if v<.015 else 1.0 if v>.985 else v for v in p)
    def r19_lasso_motion(self,e):
        if self.r19_guide_mode!='lasso':return
        p=self.struct_coord(e)
        if p and (not self.r19_lasso or math.dist(self.r19_lasso[-1],p)>.005):self.r19_lasso.append(p);self.struct_draw()
    def struct_draw(self):
        super().struct_draw()
        if not getattr(self,'r19_guides',None) or not getattr(self,'struct_origin',None):return
        if self.r19_guides['source_sha']!=self.struct_source['sha']:return
        ox,oy,w,h=self.struct_origin
        if getattr(self,'r19_page_grid',None) and self.r19_page_grid.get():
            for v in [i/10 for i in range(1,10)]:
                self.struct_canvas.create_line(ox+v*w,oy,ox+v*w,oy+h,fill='#b8c8dd',dash=(2,5));self.struct_canvas.create_line(ox,oy+v*h,ox+w,oy+v*h,fill='#b8c8dd',dash=(2,5))
        for i,region in enumerate(self.struct_regions):
            reviewed=region['label'].startswith('Revis');mode=self.struct_filter.get()
            if (mode=='Registrados' and not reviewed) or (mode=='Candidatos' and reviewed):continue
            b=region['box'];x=ox+b[0]*w+8;y=oy+b[1]*h+9;color=AMBER if 'Diagrama' in region.get('type','') or 'composto' in region.get('type','') else BLUE
            self.struct_canvas.create_oval(x-8,y-8,x+8,y+8,fill=color,outline='white');self.struct_canvas.create_text(x,y,text=str(i+1),fill='white',font=('Segoe UI',8,'bold'))
        if len(getattr(self,'r19_lasso',[]))>1:self.struct_canvas.create_line(*[v for x,y in self.r19_lasso for v in (ox+x*w,oy+y*h)],fill=BLUE,width=2)
        for i,g in enumerate(self.r19_guides['guides']):
            p=[(ox+x*w,oy+y*h) for x,y in g['points']];color=BLUE if g['kind']=='v' else AMBER;self.struct_canvas.create_line(*p[0],*p[1],fill=color,width=2,dash=(7,3))
            for x,y in p:self.struct_canvas.create_oval(x-4,y-4,x+4,y+4,outline=color,fill='white',width=2)
            self.struct_canvas.create_text(p[1][0],p[1][1]-8,text=f'Divisao {i+1:02d}',fill=color,anchor='e')
    def r19_group_lines(self):
        if not self.struct_pick or self.struct_pick.get('manual'):self.struct_status.configure(text='Selecione um grupo do acervo primeiro.');return
        self.detail_group();self.d18_propose()
    def detail_group(self):self.r19_stage=1;return super().detail_group()
    def d18_show(self,stage):
        if getattr(self,'d18_stage','')=='Refino' and self.d18_has_unsaved():return super().d18_show(stage)
        self.r19_stage=1 if stage=='Linhas' else 2;self.r19_highlight();return super().d18_show(stage)
    def d18_has_unsaved(self):
        base=super().d18_has_unsaved()
        return base or bool(getattr(self,'d18_stage','')=='Refino' and getattr(self,'r19_vector_canvas',None) and self.r19_vector_canvas.winfo_exists() and self.r19_snapshot()!=getattr(self,'r19_initial',None))
    def r19_snapshot(self):return (copy.deepcopy(getattr(self,'r19_paths',[])),bool(getattr(self,'r19_apply',False)),int(self.r19_width.get()) if getattr(self,'r19_width',None) else 1,float(self.r19_curve.get()) if getattr(self,'r19_curve',None) else 0.0,copy.deepcopy(getattr(self,'r20_lasso',[])),copy.deepcopy(getattr(self,'r20_seed',None)))
    def r19_save_undo(self):self.r19_history.append(self.r19_snapshot());self.r19_history=self.r19_history[-20:];self.r19_redo_history=[]
    def r19_reset_vector(self):
        self.r19_save_undo();self.r19_paths,width,trunc=paths_from_mask(self.r19_base_mask());self.r19_width.set(width);self.r19_apply=False;self.r19_selected=None;self.d18_status.set('Caminhos geometricos propostos; ordem de escrita nao inferida.'+(' Limite de caminhos atingido.' if trunc else ''));self.d18_refine_draw()
    def r19_base_mask(self):return self.r20_apply_selection(ink_mask(self.d18_symbol_im,self.d18_threshold.get(),self.d18_rules.get(),self.d18_connected.get()))
    def d18_refine(self):
        occ=self.d18_pick_occ();self.d18_occ=occ;self.d18_symbol_im=self.d18_group.crop(occ['local_box']);rec=self.d18_state['symbols'].get(occ['id']);params=rec['params'] if rec else {};self.d18_ops=list(rec.get('ops',[])) if rec else [];self.d18_threshold.set(params.get('threshold',15));self.d18_rules.set(params.get('remove_rules',False));self.d18_connected.set(params.get('connected_only',False));self.r20_lasso=copy.deepcopy(params.get('lasso',[]));self.r20_seed=copy.deepcopy(params.get('component_seed'));self.r20_pen=None;self.r20_lasso_draft=None;paths,width,trunc=paths_from_mask(self.r19_base_mask());self.r19_paths=copy.deepcopy(params.get('vector_paths',paths));self.r19_width=tk.IntVar(value=params.get('vector_width',width));self.r19_curve=tk.DoubleVar(value=params.get('vector_curve',0.0));self.r19_apply=bool(params.get('vector_applied',False));self.r19_history=[];self.r19_selected=None;self.r19_drag=None;self.r19_mode=tk.StringVar(value='Mover no');self.r19_learn=tk.BooleanVar(value=params.get('learning_eligible',True));self.r19_filter=tk.StringVar(value='Todos');self.r19_overlay=tk.BooleanVar(value=True);self.r19_grid=tk.BooleanVar(value=True);self.r19_mirror=tk.BooleanVar(value=False);self.r19_opacity=tk.DoubleVar(value=.25);self.r19_zoom=tk.DoubleVar(value=1.0);self.r19_pan=(0,0);self.r19_redo_history=[];self.d18_radius=tk.DoubleVar(value=.035);self.d18_brush=tk.StringVar(value='Reforcar');self.r20_boxes=tk.BooleanVar(value=True);self.r20_numbers=tk.BooleanVar(value=True);self.r19_initial=self.r19_snapshot()
        style=ttk.Style(self.app);style.configure('R20Tool.TButton',padding=(3,3),font=('Segoe UI',9),background='#f4f7fb',foreground='#182336',borderwidth=1,bordercolor='#d9e0ec');style.map('R20Tool.TButton',background=[('active','#e2ebff')]);style.configure('R20ToolActive.TButton',padding=(3,3),font=('Segoe UI Semibold',9),background='#dce8ff',foreground='#2455ba',borderwidth=1,bordercolor=BLUE)
        panels=ttk.Frame(self.d18_body,style='W.TFrame');panels.pack(fill='both',expand=True);panels.rowconfigure(0,weight=1)
        for i,weight in enumerate((4,4,3)):panels.columnconfigure(i,weight=weight)
        left=ttk.Frame(panels,style='WCard.TFrame',padding=8);left.grid(row=0,column=0,sticky='nsew',padx=3);ttk.Label(left,text='LINHA EXTRA\u00cdDA',style='WHead.TLabel').pack(anchor='w');ttk.Label(left,text=f"Linha {occ['line']:02d} | origem e ordem revis\u00e1veis",style='WMuted.TLabel').pack(anchor='w',pady=3)
        self.r20_filters={};filt=ttk.Frame(left,style='WInner.TFrame');filt.pack(fill='x',pady=4)
        for i,(label,key) in enumerate([('Todos','Todos'),('Pendentes','Pendentes'),('Revisados','Revisados'),('D\u00favida','Duvida'),('Recorrentes','Recorrentes')]):
            b=ttk.Button(filt,text=label,style='R20ToolActive.TButton' if key=='Todos' else 'R20Tool.TButton',command=lambda k=key:self.r20_set_filter(k));b.grid(row=i//3,column=i%3,sticky='ew',padx=2,pady=1);filt.columnconfigure(i%3,weight=1);self.r20_filters[key]=b
        self.r19_filter_count=ttk.Label(left,text='',style='WMuted.TLabel');self.r19_filter_count.pack(anchor='w');self.r19_line_canvas=tk.Canvas(left,bg='#edf1f7',highlightthickness=0,width=200,height=70);self.r19_line_canvas.pack(fill='both',expand=True,pady=5);self.r19_line_canvas.bind('<Configure>',lambda e:self.r19_draw_line());self.r19_line_canvas.bind('<Button-1>',self.r19_select_symbol)
        nav=ttk.Frame(left,style='WInner.TFrame');nav.pack(fill='x',pady=3);ttk.Button(nav,text='\u2039 Anterior',style='R20Tool.TButton',command=lambda:self.d18_step_symbol(-1)).pack(side='left');ttk.Button(nav,text='Pr\u00f3ximo \u203a',style='R20Tool.TButton',command=lambda:self.d18_step_symbol(1)).pack(side='right');ttk.Button(nav,text='Revisar divis\u00f5es',style='R20Tool.TButton',command=lambda:self.d18_show('Simbolos')).pack(side='left',expand=True)
        f=ttk.Frame(left,style='WInner.TFrame');f.pack(fill='x');ttk.Checkbutton(f,text='Caixas',variable=self.r20_boxes,command=self.r19_draw_line).pack(side='left');ttk.Checkbutton(f,text='N\u00fameros',variable=self.r20_numbers,command=self.r19_draw_line).pack(side='left')
        center=ttk.Frame(panels,style='WCard.TFrame',padding=8);center.grid(row=0,column=1,sticky='nsew',padx=3);ttk.Label(center,text=f"S\u00cdMBOLO L{occ['line']:02d}-S{occ['ordinal']:02d}",style='WHead.TLabel').pack(anchor='w')
        top=ttk.Frame(center,style='WInner.TFrame');top.pack(fill='x',pady=2);ttk.Button(top,text='Desfazer',style='R20Tool.TButton',command=self.r19_undo_vector).pack(side='left',padx=1);ttk.Button(top,text='Refazer',style='R20Tool.TButton',command=self.r19_redo_vector).pack(side='left',padx=1);ttk.Label(top,text='Original/vetor',style='WMuted.TLabel').pack(side='left',padx=3);ttk.Scale(top,from_=0,to=1,variable=self.r19_opacity,command=lambda e:self.d18_refine_draw()).pack(side='left',fill='x',expand=True)
        top2=ttk.Frame(center,style='WInner.TFrame');top2.pack(fill='x',pady=2);ttk.Checkbutton(top2,text='Pauta',variable=self.d18_rules,command=self.d18_refine_draw).pack(side='left');ttk.Checkbutton(top2,text='Espelhar',variable=self.r19_mirror,command=self.d18_refine_draw).pack(side='left');ttk.Checkbutton(top2,text='Grade',variable=self.r19_grid,command=self.d18_refine_draw).pack(side='left');ttk.Checkbutton(top2,text='Vetores',variable=self.r19_overlay,command=self.d18_refine_draw).pack(side='left')
        edit=ttk.Frame(center,style='WInner.TFrame');edit.pack(fill='both',expand=True,pady=3);rail=ttk.Frame(edit,style='WInner.TFrame',padding=(0,0,4,0));rail.pack(side='left',fill='y');self.r20_tools={}
        for label,key in [('Caneta B\u00e9zier','Caneta'),('Pincel','Reforcar'),('Borracha','Apagar'),('La\u00e7o magn\u00e9tico','Laco'),('Varinha tinta','Varinha'),('Mover n\u00f3s','Mover no'),('Lupa','Lupa'),('Mover imagem','Mover imagem')]:
            b=ttk.Button(rail,text=label,style='R20ToolActive.TButton' if key=='Mover no' else 'R20Tool.TButton',command=lambda k=key:self.r20_tool(k));b.pack(fill='x',pady=1);self.r20_tools[key]=b
        self.r19_vector_canvas=tk.Canvas(edit,bg='#edf1f7',highlightthickness=0,width=100,height=50);self.r19_vector_canvas.pack(side='left',fill='both',expand=True);self.r19_vector_canvas.bind('<Configure>',lambda e:self.d18_refine_draw());self.r19_vector_canvas.bind('<ButtonPress-1>',self.r19_vector_down);self.r19_vector_canvas.bind('<B1-Motion>',self.r19_vector_motion);self.r19_vector_canvas.bind('<ButtonRelease-1>',self.r19_vector_up);self.r19_vector_canvas.bind('<space>',lambda e:self.r20_approve_next());self.r19_vector_canvas.bind('<Control-z>',lambda e:self.r19_undo_vector());self.r19_vector_canvas.bind('<Control-y>',lambda e:self.r19_redo_vector())
        row=ttk.Frame(center,style='WInner.TFrame');row.pack(fill='x');ttk.Button(row,text='+ N\u00f3',style='R20Tool.TButton',command=lambda:self.r20_tool('Inserir no')).pack(side='left',expand=True,fill='x');ttk.Button(row,text='- N\u00f3',style='R20Tool.TButton',command=lambda:self.r20_tool('Excluir no')).pack(side='left',expand=True,fill='x');ttk.Button(row,text='Inverter seta',style='R20Tool.TButton',command=self.r19_reverse).pack(side='left',expand=True,fill='x');ttk.Button(row,text='Finalizar caneta',style='R20Tool.TButton',command=self.r20_finish_pen).pack(side='left',expand=True,fill='x')
        row=ttk.Frame(center,style='WInner.TFrame');row.pack(fill='x',pady=1);ttk.Button(row,text='Refazer caminho',style='R20Tool.TButton',command=self.r19_reset_vector).pack(side='left',expand=True,fill='x');ttk.Button(row,text='Aplicar vetor',style='R20Tool.TButton',command=self.r19_apply_vector).pack(side='left',expand=True,fill='x');ttk.Button(row,text='Limpar sele\u00e7\u00e3o',style='R20Tool.TButton',command=self.r20_clear_selection).pack(side='left',expand=True,fill='x');ttk.Button(row,text='Tra\u00e7o original',style='R20Tool.TButton',command=self.r19_restore_trace).pack(side='left',expand=True,fill='x')
        row=ttk.Frame(center,style='WInner.TFrame');row.pack(fill='x',pady=1);ttk.Label(row,text='Espessura',style='WMuted.TLabel').pack(side='left');ttk.Spinbox(row,from_=1,to=64,textvariable=self.r19_width,width=4,command=self.d18_refine_draw).pack(side='left');ttk.Label(row,text='Limiar',style='WMuted.TLabel').pack(side='left',padx=3);ttk.Scale(row,from_=4,to=40,variable=self.d18_threshold,command=lambda v:self.d18_refine_draw()).pack(side='left',fill='x',expand=True);ttk.Label(row,text='Curva',style='WMuted.TLabel').pack(side='left',padx=3);ttk.Scale(row,from_=0,to=1,variable=self.r19_curve,command=lambda v:self.d18_refine_draw()).pack(side='left',fill='x',expand=True)
        row=ttk.Frame(center,style='WInner.TFrame');row.pack(fill='x');ttk.Label(row,text='Pincel',style='WMuted.TLabel').pack(side='left');ttk.Scale(row,from_=.008,to=.12,variable=self.d18_radius).pack(side='left',fill='x',expand=True);ttk.Button(row,text='Desfazer pincel',style='R20Tool.TButton',command=self.d18_undo_brush).pack(side='left');ttk.Checkbutton(row,text='Conectado',variable=self.d18_connected,command=self.d18_refine_draw).pack(side='right');ttk.Button(row,text='SVG',style='R20Tool.TButton',command=self.r19_export_svg).pack(side='right')
        row=ttk.Frame(center,style='WInner.TFrame');row.pack(fill='x');ttk.Label(row,text='Zoom',style='WMuted.TLabel').pack(side='left');ttk.Scale(row,from_=1,to=4,variable=self.r19_zoom,command=lambda v:self.d18_refine_draw()).pack(side='left',fill='x',expand=True);ttk.Button(row,text='Enquadrar',style='R20Tool.TButton',command=self.r19_fit).pack(side='right');self.r19_vector_count=ttk.Label(center,text='',style='WMuted.TLabel',wraplength=340);self.r19_vector_count.pack(anchor='w')
        right=ttk.Frame(panels,style='WCard.TFrame',padding=8);right.grid(row=0,column=2,sticky='nsew',padx=3);ttk.Label(right,text='PROGRESS\u00c3O DO S\u00cdMBOLO',style='WHead.TLabel').pack(anchor='w');self.d18_refine_canvases=[]
        bottom=ttk.Frame(right,style='WInner.TFrame');bottom.pack(side='bottom',fill='x',pady=3);ttk.Checkbutton(bottom,text='Acervo de aprendizado',variable=self.r19_learn).pack(anchor='w');self.d18_note=tk.Text(bottom,height=1,width=15,wrap='word',bg='#f5f7fb');self.d18_note.pack(fill='x');self.d18_note_initial=rec.get('note','') if rec else '';self.d18_note.insert('1.0',self.d18_note_initial);self.d18_initial_ops=copy.deepcopy(self.d18_ops);self.d18_initial_params=(self.d18_threshold.get(),self.d18_rules.get(),self.d18_connected.get());acts=ttk.Frame(bottom,style='WInner.TFrame');acts.pack(fill='x');ttk.Button(acts,text='Descartar',style='R20Tool.TButton',command=self.d18_discard).pack(side='left',expand=True,fill='x');ttk.Button(acts,text='D\u00favida',style='R20Tool.TButton',command=self.r19_alert).pack(side='left',expand=True,fill='x');self.d18_confirm_button=ttk.Button(acts,text='Aprovar',style='R20Tool.TButton',command=self.d18_confirm_symbol);self.d18_confirm_button.pack(side='left',expand=True,fill='x');ttk.Button(bottom,text='Aprovar e pr\u00f3ximo  \u2192',style='WPrimary.TButton',command=self.r20_approve_next).pack(fill='x',pady=3)
        pr=ttk.Frame(right,style='WInner.TFrame');pr.pack(fill='both',expand=True);pr.columnconfigure(0,weight=1)
        for i,title in enumerate(('1. Recorte justo','2. Tra\u00e7o refor\u00e7ado','3. S\u00edmbolo limpo')):
            pr.rowconfigure(i,weight=1,uniform='progress');card=ttk.Frame(pr,style='WCard.TFrame',padding=4);card.grid(row=i,column=0,sticky='nsew',pady=2);ttk.Label(card,text=title,style='WHead.TLabel',font=('Segoe UI Semibold',10)).pack(anchor='w');can=tk.Canvas(card,bg='#edf1f7',height=8,width=70,highlightthickness=0);can.pack(fill='both',expand=True);can.bind('<Configure>',lambda e:self.d18_refine_draw());self.d18_refine_canvases.append(can)
        self.d18_refine_draw();self.r19_draw_line()
    def r20_set_filter(self,key):
        self.r19_filter.set(key)
        for k,w in self.r20_filters.items():w.configure(style='R20ToolActive.TButton' if k==key else 'R20Tool.TButton')
        self.r19_draw_line()
    def r20_tool(self,key):
        self.r19_mode.set(key)
        if key!='Caneta':self.r20_finish_pen()
        for k,w in self.r20_tools.items():w.configure(style='R20ToolActive.TButton' if k==key else 'R20Tool.TButton')
    def r20_finish_pen(self):
        if getattr(self,'r20_pen',None) is not None:
            if len(self.r19_paths[self.r20_pen])<2:self.r19_paths.pop(self.r20_pen)
            self.r20_pen=None
            if getattr(self,'r19_vector_canvas',None) and self.r19_vector_canvas.winfo_exists():self.d18_refine_draw()
    def r20_snap_ink(self,p):
        import numpy as np
        mask=ink_mask(self.d18_symbol_im,self.d18_threshold.get(),self.d18_rules.get(),self.d18_connected.get());m=np.asarray(mask);h,w=m.shape;x=round(p[0]*(w-1));y=round(p[1]*(h-1));r=max(2,min(12,round(min(w,h)*.04)));x0=max(0,x-r);y0=max(0,y-r);pts=np.argwhere(m[y0:min(h,y+r+1),x0:min(w,x+r+1)]>127)
        if len(pts):v=min(pts,key=lambda v:(int(v[0])+y0-y)**2+(int(v[1])+x0-x)**2);return ((int(v[1])+x0)/max(1,w-1),(int(v[0])+y0)/max(1,h-1))
        return p
    def r20_apply_selection(self,mask):
        from PIL import ImageDraw
        import numpy as np,cv2
        if getattr(self,'r20_lasso',[]):
            keep=Image.new('L',mask.size,0);ImageDraw.Draw(keep).polygon([(round(x*(mask.width-1)),round(y*(mask.height-1))) for x,y in self.r20_lasso],fill=255);mask=ImageChops.multiply(mask,keep)
        seed=getattr(self,'r20_seed',None)
        if seed is not None:
            arr=(np.asarray(mask)>127).astype(np.uint8);n,labels=cv2.connectedComponents(arr,connectivity=8);x=round(seed[0]*(mask.width-1));y=round(seed[1]*(mask.height-1));ident=int(labels[y,x]) if 0<=x<mask.width and 0<=y<mask.height else 0
            if ident>0:mask=Image.fromarray((labels==ident).astype(np.uint8)*255,'L')
            else:mask=Image.new('L',mask.size,0)
        return mask
    def r20_clear_selection(self):
        self.r19_save_undo();self.r20_lasso=[];self.r20_seed=None;self.d18_refine_draw()
    def r20_approve_next(self):
        ident=self.d18_occ['id'];self.r20_finish_pen();self.d18_confirm_symbol()
        if ident in self.d18_state['symbols'] and not self.d18_has_unsaved():self.d18_step_symbol(1)
    def r19_draw_line(self):
        if not getattr(self,'r19_line_canvas',None) or not self.r19_line_canvas.winfo_exists():return
        im,(a,b)=line_crop(self.d18_group,self.d18_state['line_cuts'],self.d18_line);x,y,w,h=self.d18_display(self.r19_line_canvas,im);self.r19_line_disp=(x,y,w,h,im.width,round(a*self.d18_group.height),im.height)
        self.r19_line_items=[v for v in self.d18_items() if v['line']==self.d18_line+1];visible=0;self.r19_item_status={}
        for i,r in enumerate(self.r19_line_items):
            status='Duvida' if r['id'] in self.d18_state.get('alerts',{}) else 'Revisados' if r['id'] in self.d18_state['symbols'] else 'Pendentes';self.r19_item_status[i]=status
            if self.r19_filter.get()=='Recorrentes':
                rec=self.d18_state['symbols'].get(r['id']);match=self.d18_store.compare(self.d18_store.mask(rec),exclude=r['id'],limit=1) if rec else [];
                if not match or match[0]['score']<.85:continue
            elif self.r19_filter.get() not in ('Todos',status):continue
            visible+=1;ax,ay,bx,by=r['local_box'];color=BLUE if i==self.d18_symbol else AMBER if status=='Duvida' else '#8a97ac';u=x+ax/im.width*w;v=x+bx/im.width*w;
            if self.r20_boxes.get():self.r19_line_canvas.create_rectangle(u,y,v,y+h,outline=color,width=3 if i==self.d18_symbol else 1,dash=() if i==self.d18_symbol else (3,3))
            if self.r20_numbers.get():self.r19_line_canvas.create_text((u+v)/2,y+8,text=f"S{r['ordinal']:02d}",fill=color,anchor='s')
        self.r19_filter_count.configure(text=f'{visible}/{len(self.r19_line_items)}')
    def r19_select_symbol(self,e):
        if self.d18_has_unsaved():self.d18_status.set('Confirme ou descarte os ajustes primeiro.');return
        x,y,w,h,iw,_,_=self.r19_line_disp
        if not x<=e.x<=x+w or not y<=e.y<=y+h:return
        vx=(e.x-x)/w*iw
        i=next((i for i,r in enumerate(self.r19_line_items) if r['local_box'][0]<=vx<=r['local_box'][2]),None)
        if i is not None and self.r19_filter.get() in ('Todos','Recorrentes',self.r19_item_status.get(i)):self.d18_symbol=i;self.d18_show('Refino')
    def d18_refine_draw(self):
        if not getattr(self,'d18_refine_canvases',None) or len(self.d18_refine_canvases)!=3 or not all(c.winfo_exists() for c in self.d18_refine_canvases):return
        base=rasterize_paths(self.r19_paths,self.d18_symbol_im.size,self.r19_width.get(),self.r19_curve.get()) if self.r19_apply else self.r19_base_mask();self.d18_mask=apply_brush(base,self.d18_ops);tight=self.d18_symbol_im.copy()
        if self.d18_mask.getbbox():
            halo=self.d18_mask.filter(ImageFilter.MaxFilter(9));tight.putalpha(ImageChops.multiply(halo,tight.getchannel('A')));tight=tight.crop(halo.getbbox())
        self.d18_display(self.d18_refine_canvases[0],self.d18_symbol_im);self.d18_display(self.d18_refine_canvases[1],tight);self.d18_display(self.d18_refine_canvases[2],trace_rgba(self.d18_mask));self.d18_trace_disp=self.r19_draw_center();x,y,w,h=self.d18_trace_disp
        if self.r19_overlay.get():
            for i,path in enumerate(self.r19_paths):
                p=[(x+(1-a if self.r19_mirror.get() else a)*w,y+b*h) for a,b in path];color='#e38328' if self.r19_selected and self.r19_selected[0]==i else BLUE
                curve=[(x+(1-a if self.r19_mirror.get() else a)*w,y+b*h) for a,b in curve_points(path,self.r19_curve.get())]
                if len(curve)>=2:self.r19_vector_canvas.create_line(*[z for point in curve for z in point],fill=color,width=2,arrow='last')
                for j,(a,b) in enumerate(p):self.r19_vector_canvas.create_oval(a-3,b-3,a+3,b+3,outline=color,width=1,fill='white')
        if getattr(self,'r20_lasso_draft',None) and len(self.r20_lasso_draft)>1:self.r19_vector_canvas.create_line(*[v for a,b in self.r20_lasso_draft for v in (x+(1-a if self.r19_mirror.get() else a)*w,y+b*h)],fill=AMBER,width=2,dash=(4,2))
        self.r19_vector_count.configure(text=f'{sum(len(p) for p in self.r19_paths)} nos / {len(self.r19_paths)} caminhos · setas de edicao, nao ordem historica')
    def r19_fit(self):self.r19_zoom.set(1);self.r19_pan=(0,0);self.d18_refine_draw()
    def r19_draw_center(self):
        from PIL import ImageTk,ImageOps
        can=self.r19_vector_canvas;orig=self.d18_white(self.d18_symbol_im);tr=self.d18_white(trace_rgba(self.d18_mask));im=Image.blend(tr,orig,self.r19_opacity.get())
        if self.r19_mirror.get():im=ImageOps.mirror(im)
        cw,ch=max(24,can.winfo_width()),max(24,can.winfo_height());scale=min((cw-12)/im.width,(ch-12)/im.height)*self.r19_zoom.get();im=im.resize((max(1,int(im.width*scale)),max(1,int(im.height*scale))),Image.Resampling.LANCZOS);x=int((cw-im.width)/2+self.r19_pan[0]);y=int((ch-im.height)/2+self.r19_pan[1]);ph=ImageTk.PhotoImage(im);can.delete('all');can.create_image(x,y,image=ph,anchor='nw');can._photo=ph
        if self.r19_grid.get() and scale*10>=6:
            for px in range(0,self.d18_symbol_im.width,10):can.create_line(x+px*scale,y,x+px*scale,y+im.height,fill='#d0d8e4',dash=(2,3))
            for py in range(0,self.d18_symbol_im.height,10):can.create_line(x,y+py*scale,x+im.width,y+py*scale,fill='#d0d8e4',dash=(2,3))
        return x,y,im.width,im.height
    def r19_redo_vector(self):
        if self.r19_redo_history:
            self.r19_history.append(self.r19_snapshot());paths,applied,w,c,l,seed=self.r19_redo_history.pop();self.r19_paths=paths;self.r19_apply=applied;self.r19_width.set(w);self.r19_curve.set(c);self.r20_lasso=l;self.r20_seed=seed;self.r19_selected=None;self.d18_refine_draw()
    def d18_brush_event(self,e):
        p=self.r19_point(e)
        if p is not None:self.d18_ops.append([p[0],p[1],self.d18_radius.get(),self.d18_brush.get()=='Reforcar']);self.d18_refine_draw()
    def r19_nearest(self,pt):
        allnodes=[(math.dist(pt,p),i,j) for i,path in enumerate(self.r19_paths) for j,p in enumerate(path)];return min(allnodes) if allnodes else None
    def r19_point(self,e):
        x,y,w,h=self.d18_trace_disp
        if x<=e.x<=x+w and y<=e.y<=y+h:return ((1-(e.x-x)/w if self.r19_mirror.get() else (e.x-x)/w),(e.y-y)/h)
    def r19_vector_down(self,e):
        mode=self.r19_mode.get();self.r19_vector_canvas.focus_set()
        if mode=='Mover imagem':self.r19_pan_start=(e.x,e.y,*self.r19_pan);return
        p=self.r19_point(e)
        if p is None:return
        if mode=='Caneta':
            self.r19_save_undo()
            if self.r20_pen is None:self.r19_paths.append([list(p)]);self.r20_pen=len(self.r19_paths)-1
            else:self.r19_paths[self.r20_pen].append(list(p))
            self.r19_apply=False;self.d18_refine_draw();return
        if mode=='Laco':self.r20_lasso_draft=[self.r20_snap_ink(p)];return
        if mode=='Varinha':self.r19_save_undo();self.r20_seed=list(self.r20_snap_ink(p));self.r19_apply=False;self.d18_refine_draw();return
        if mode=='Lupa':
            x,y,w,h=self.d18_trace_disp;cw,ch=self.r19_vector_canvas.winfo_width(),self.r19_vector_canvas.winfo_height();self.r19_zoom.set(min(4,self.r19_zoom.get()*1.3));self.r19_pan=(self.r19_pan[0]+cw/2-e.x,self.r19_pan[1]+ch/2-e.y);self.d18_refine_draw();return
        if mode in ('Reforcar','Apagar'):
            self.d18_brush.set(mode);self.d18_brush_event(e);return
        hit=self.r19_nearest(p)
        if not hit:return
        _,i,j=hit;self.r19_selected=(i,j)
        if mode=='Mover no':self.r19_save_undo();self.r19_drag=(i,j)
        elif mode=='Inserir no':self.r19_save_undo();self.r19_paths[i].insert(j+1,list(p));self.r19_selected=(i,j+1)
        elif mode=='Excluir no' and len(self.r19_paths[i])>2:self.r19_save_undo();self.r19_paths[i].pop(j);self.r19_selected=None
        self.d18_refine_draw()
    def r19_vector_motion(self,e):
        if self.r19_mode.get()=='Mover imagem' and getattr(self,'r19_pan_start',None):
            x,y,px,py=self.r19_pan_start;self.r19_pan=(px+e.x-x,py+e.y-y);self.d18_refine_draw();return
        p=self.r19_point(e)
        if p is None:return
        if self.r19_mode.get()=='Laco' and self.r20_lasso_draft is not None:
            if not self.r20_lasso_draft or math.dist(p,self.r20_lasso_draft[-1])>.008:self.r20_lasso_draft.append(self.r20_snap_ink(p));self.d18_refine_draw()
            return
        if self.r19_mode.get() in ('Reforcar','Apagar'):self.d18_brush_event(e);return
        if self.r19_drag:
            i,j=self.r19_drag;self.r19_paths[i][j]=list(p);self.d18_refine_draw()
    def r19_vector_up(self,e):
        if self.r19_mode.get()=='Laco' and self.r20_lasso_draft is not None:
            if len(self.r20_lasso_draft)>=3:self.r19_save_undo();self.r20_lasso=[list(x) for x in self.r20_lasso_draft];self.r19_apply=False
            self.r20_lasso_draft=None;self.d18_refine_draw()
        elif self.r19_drag:self.r19_vector_motion(e)
        self.r19_drag=None;self.r19_pan_start=None
    def r19_undo_vector(self):
        if self.r19_history:
            self.r19_redo_history.append(self.r19_snapshot());paths,applied,w,c,l,seed=self.r19_history.pop();self.r19_paths=paths;self.r19_apply=applied;self.r19_width.set(w);self.r19_curve.set(c);self.r20_lasso=l;self.r20_seed=seed;self.r19_selected=None;self.d18_refine_draw()
    def r19_reverse(self):
        if self.r19_selected:self.r19_save_undo();self.r19_paths[self.r19_selected[0]].reverse();self.r19_selected=None;self.d18_refine_draw()
    def r19_smooth(self):
        if self.r19_selected:
            self.r19_save_undo();i=self.r19_selected[0];p=self.r19_paths[i];self.r19_paths[i]=[p[0]]+[[sum(z[k] for z in p[j-1:j+2])/3 for k in range(2)] for j in range(1,len(p)-1)]+[p[-1]];self.d18_refine_draw()
    def r19_apply_vector(self):self.r19_save_undo();self.r19_apply=True;self.d18_refine_draw();self.d18_status.set('Versao vetorial aplicada como proposta; confira o resultado antes de aprovar.')
    def r19_restore_trace(self):self.r19_save_undo();self.r19_apply=False;self.d18_refine_draw()
    def d18_discard(self):
        paths,applied,w,c,l,seed=copy.deepcopy(self.r19_initial);self.r19_paths=paths;self.r19_apply=applied;self.r19_width.set(w);self.r19_curve.set(c);self.r20_lasso=l;self.r20_seed=seed;self.r19_history=[];self.r19_selected=None;super().d18_discard()
    def r19_export_svg(self):
        path=filedialog.asksaveasfilename(parent=self.app,defaultextension='.svg',filetypes=[('SVG','*.svg')],title='Exportar traco vetorial candidato')
        if path:
            from .r18_digitization import atomic
            atomic(path,svg_paths(self.r19_paths,self.d18_symbol_im.size,self.r19_width.get(),self.r19_curve.get()));self.d18_status.set('SVG geometrico exportado; ordem historica nao inferida.')
    def r19_alert(self):
        try:
            note=self.d18_note.get('1.0','end-1c');self.d18_state=self.d18_store.mark_alert(self.d18_state,self.d18_occ,note);self.d18_note_initial=note;self.r19_initial=self.r19_snapshot();self.d18_initial_ops=copy.deepcopy(self.d18_ops);self.d18_initial_params=(self.d18_threshold.get(),self.d18_rules.get(),self.d18_connected.get());self.d18_status.set('Simbolo marcado como duvida; nao conta como aprovado.');self.r19_draw_line()
        except (ValueError,OSError) as e:self.d18_status.set(str(e))
    def d18_confirm_symbol(self):
        try:
            note=self.d18_note.get('1.0','end-1c');params=dict(threshold=self.d18_threshold.get(),remove_rules=self.d18_rules.get(),connected_only=self.d18_connected.get(),vector_paths=copy.deepcopy(self.r19_paths),vector_width=self.r19_width.get(),vector_curve=self.r19_curve.get(),lasso=copy.deepcopy(self.r20_lasso),component_seed=copy.deepcopy(self.r20_seed),vector_applied=self.r19_apply,writing_direction_inferred=False,learning_eligible=self.r19_learn.get())
            self.d18_state=self.d18_store.confirm_symbol(self.d18_state,self.d18_occ,self.d18_mask,params,list(self.d18_ops),note);self.d18_note_initial=note;self.d18_initial_ops=copy.deepcopy(self.d18_ops);self.d18_initial_params=(self.d18_threshold.get(),self.d18_rules.get(),self.d18_connected.get());self.r19_initial=self.r19_snapshot();self.d18_status.set(f"Simbolo conferido; {len(self.d18_state['symbols'])}/{len(self.d18_items())} neste grupo. Origem preservada.")
        except (ValueError,OSError) as e:self.d18_status.set(str(e))
