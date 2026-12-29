"""R19 author annotations. Immutable revisions; visual evidence, never translation."""
import json, math, os, uuid, hashlib
from pathlib import Path
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
from .r18_digitization import stable, jsonbytes, trace_rgba, similarity
from .projeto_revisao import digest
from .pistas_contextuais import TEMAS

BLUE='#2960db'; MUTED='#68758b'; BG='#f4f6fa'; CARD='#ffffff'; ORANGE='#c27929'
MARK_COLORS={'Azul':BLUE,'Laranja':ORANGE,'Verde':'#168568','Violeta':'#8253aa'}

def point_ok(p):
    return isinstance(p,(list,tuple)) and len(p)==2 and all(isinstance(x,(float,int)) and math.isfinite(x) and 0<=x<=1 for x in p)

def box_ok(b):
    return isinstance(b,(list,tuple)) and len(b)==4 and point_ok(b[:2]) and point_ok(b[2:]) and b[0]<b[2] and b[1]<b[3]

class HintStore:
    def __init__(self,base,project,page,source):
        self.origin={'project':project,'page':page,'source_sha':source['sha']};self.source=source
        self.root=Path(base)/stable(project)/stable([page,source['sha']]);self.revs=self.root/'revisions'
    def history(self):
        old='';out=[]
        for index,f in enumerate(sorted(self.revs.glob('*.json')),1):
            raw=f.read_bytes();d=json.loads(raw);h=hashlib.sha256(raw).hexdigest()
            if f.name!=f'{index:06d}-{h[:16]}.json' or d.get('origin')!=self.origin or d.get('revision')!=index or d.get('parent')!=old:raise ValueError('Histórico de dicas inconsistente')
            out.append((h,d));old=h
        return out
    def load(self):
        if digest(self.source['path'])!=self.source['sha']:raise ValueError('Origem alterada')
        hs=self.history();return hs[-1][1] if hs else dict(origin=self.origin,revision=0,notes=[])
    def commit(self,notes,revision,action):
        if digest(self.source['path'])!=self.source['sha']:raise ValueError('Origem alterada')
        hs=self.history();n=len(hs)
        if revision!=n:raise ValueError('Revisão mudou; recarregue')
        ids=set()
        for note in notes:
            if not isinstance(note['id'],str) or note['id'] in ids or note['kind'] not in ('Dica autoral','Hipótese do usuário'):raise ValueError('Dica inválida')
            ids.add(note['id'])
            if 'number' in note and (not isinstance(note['number'],int) or isinstance(note['number'],bool) or note['number']<1):raise ValueError('Numero de dica invalido')
            if len(note['text'])>4000 or not (note['text'].strip() or note['marks'] or note['refs']):raise ValueError('Dica vazia ou extensa')
            if any(not isinstance(v,str) or len(v)>100 for v in note['refs']):raise ValueError('Referência inválida')
            for mark in note['marks']:
                pts=mark['points'];kind=mark['kind']
                if kind not in ('Círculo','Seta','Conexão','Região','Pino') or mark['direction'] not in ('Fim','Início','Ambos','Sem seta') or not ((len(pts)==1) if kind=='Pino' else (2<=len(pts)<=40)) or not all(point_ok(p) for p in pts):raise ValueError('Marcação inválida')
                if mark.get('color','Laranja') not in MARK_COLORS or not isinstance(mark.get('label',''),str) or len(mark.get('label',''))>45:raise ValueError('Cor ou rotulo invalido')
                if 'refs_by_point' in mark and (len(mark['refs_by_point'])!=len(pts) or any(v is not None and (not isinstance(v,str) or len(v)>100) for v in mark['refs_by_point'])):raise ValueError('Vinculo de ponto invalido')
                if kind in ('Círculo','Região') and (len(pts)!=2 or pts[0][0]==pts[1][0] or pts[0][1]==pts[1][1]):raise ValueError('Contorno sem área')
        state=dict(origin=self.origin,revision=n+1,parent=hs[-1][0] if hs else '',action=action,notes=notes)
        raw=jsonbytes(state);h=hashlib.sha256(raw).hexdigest();self.revs.mkdir(parents=True,exist_ok=True)
        path=self.revs/f'{n+1:06d}-{h[:16]}.json'
        with path.open('xb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        return state
    def undo(self,revision):
        hs=self.history()
        if not hs:return self.load()
        return self.commit(hs[-2][1]['notes'] if len(hs)>1 else [],revision,'undo')

def confirmed_items(base,project,page=None,sha=None):
    """Current R18 reviewed symbols only; validate geometry/identity and mask receipt."""
    out=[];seen={}
    for path in (Path(base)/stable(project)).glob('*/current.json'):
        try:
            st=json.loads(path.read_text(encoding='utf8'))
            if st['project']!=project or (page is not None and st['page']!=page) or (sha is not None and st['source_sha']!=sha):continue
            if path.parent.name!=stable([project,st['page'],st['source_sha'],st['group'],st['group_box'],st.get('polygon')]):continue
            for rec in st['symbols'].values():
                if rec.get('confirmed') is not True or not box_ok(rec['page_box']) or not isinstance(rec['line'],int) or not isinstance(rec['ordinal'],int) or rec['line']<1 or rec['ordinal']<1:continue
                ident=stable([project,st['page'],st['source_sha'],st['group'],rec['line']-1,rec['ordinal']-1,rec['page_box']])[:24]
                if ident!=rec['id']:continue
                mask_sha=rec['mask_sha']
                if len(mask_sha)!=64 or any(c not in '0123456789abcdef' for c in mask_sha):continue
                f=path.parent/'masks'/(mask_sha+'.png')
                if digest(f)!=mask_sha:continue
                with Image.open(f) as im:
                    mask=im.convert('L')
                    if not mask.getbbox():continue
                key=(st['page'],st['source_sha'],st['group_order'],rec['line'],rec['ordinal'])
                item=dict(id=ident,page=st['page'],page_label=st['page_label'],source_sha=st['source_sha'],group=st['group'],order=st['group_order'],line=rec['line'],ordinal=rec['ordinal'],box=rec['page_box'],mask=mask,mask_sha=mask_sha,note=rec.get('note',''),group_confirmed=bool(st.get('group_confirmed')),order_ambiguous=False)
                out.append(item);seen.setdefault(key,[]).append(item)
        except (OSError,KeyError,ValueError,TypeError):continue
    for items in seen.values():
        if len(items)>1:
            for i in items:i['order_ambiguous']=True
    return sorted(out,key=lambda x:(x['page'],x['order'],x['line'],x['ordinal'],x['id']))

class R19Hints:
    def r19_hints(self):
        if not self.safe_leave():return
        if not self.proj or not self.rows:return
        row=next((x for x in (getattr(self,'row',None),getattr(self,'d18_row',None),getattr(self,'struct_row',None)) if x in self.rows),self.rows[0])
        self.current_view='hints19';self.flow_mode='Minera\u00e7\u00e3o';c=self.shell('DICAS DO AUTOR E COMPARA\u00c7\u00c3O VISUAL','05');self.current_view='hints19'
        top=ttk.Frame(c,style='WCard.TFrame',padding=8);top.pack(fill='x',pady=(0,7));ttk.Label(top,text='P\u00e1gina',style='WMuted.TLabel').pack(side='left');self.h19_page=ttk.Combobox(top,state='readonly',values=[v['name'] for v in self.rows],width=49);self.h19_page.pack(side='left',padx=6);self.h19_page.current(self.rows.index(row));self.h19_page.bind('<<ComboboxSelected>>',lambda e:self.h19_change())
        self.h19_status=tk.StringVar();ttk.Label(top,textvariable=self.h19_status,style='WMuted.TLabel',wraplength=520).pack(side='left',padx=8)
        body=ttk.Panedwindow(c,orient='horizontal');body.pack(fill='both',expand=True)
        left=ttk.Frame(body,style='WCard.TFrame',padding=8);right=ttk.Frame(body,style='WCard.TFrame',padding=8);body.add(left,weight=52);body.add(right,weight=48);body.bind('<Configure>',lambda e:body.sashpos(0,int(e.width*.52)) if e.width>900 else None)
        self.h19_tool=tk.StringVar(value='Seta');self.h19_dir=tk.StringVar(value='Fim');self.h19_zoom=tk.DoubleVar(value=1);self.h19_color=tk.StringVar(value='Azul');self.h19_mode=tk.StringVar(value='Página');self.h19_marks_layer=tk.BooleanVar(value=True);self.h19_symbols_layer=tk.BooleanVar(value=True);self.h19_all_layer=tk.BooleanVar(value=False);self.h19_pin_label=tk.StringVar()
        self.h20_tool_buttons={};self.h20_color_buttons={};self.h20_direction_buttons={};self.h20_mode_buttons={}
        ttk.Label(left,text='MAPEAMENTO VISUAL DA PÁGINA',style='WHead.TLabel').pack(anchor='w',pady=(0,4))
        tool=ttk.Frame(left,style='WInner.TFrame');tool.pack(fill='x',pady=(0,4))
        tools=[('○  Circular','Círculo'),('→  Seta','Seta'),('A→B→C  Cadeia','Conexão'),('◆  Pino','Pino'),('▣  Região','Região'),('⊕  Vincular na dica','Vincular'),('↖  Selecionar dica','Selecionar'),('✓  Concluir cadeia',None)]
        for i,(lab,value) in enumerate(tools):
            button=self.h20_button(tool,lab,(lambda v=value:self.h20_set_tool(v)) if value else self.h19_finish);button.grid(row=i//4,column=i%4,sticky='ew',padx=(0,3),pady=2);tool.columnconfigure(i%4,weight=1);self.h20_tool_buttons[value]=button
        detail=ttk.Frame(left,style='WInner.TFrame');detail.pack(fill='x',pady=(0,3));ttk.Label(detail,text='Cor',style='WMuted.TLabel').pack(side='left');
        for name,color in MARK_COLORS.items():
            b=tk.Button(detail,text='●',fg=color,bg=CARD,activeforeground=color,activebackground='#e6edf8',font=('Segoe UI',13,'bold'),width=2,pady=0,bd=1,relief='flat',cursor='hand2',command=lambda v=name:self.h20_set_color(v));b.pack(side='left',padx=1);self.h20_color_buttons[name]=b
        ttk.Label(detail,text='Rótulo do pino',style='WMuted.TLabel').pack(side='left',padx=(7,2));ttk.Entry(detail,textvariable=self.h19_pin_label,width=14).pack(side='left',fill='x',expand=True,padx=2);self.h20_button(detail,'↶  Marca',self.h19_undo_mark).pack(side='right',padx=(2,0))
        direction=ttk.Frame(left,style='WInner.TFrame');direction.pack(fill='x',pady=(0,3));ttk.Label(direction,text='Direção',style='WMuted.TLabel').pack(side='left',padx=(0,5))
        for value,label in [('Fim','→'),('Início','←'),('Ambos','↔'),('Sem seta','—')]:
            b=self.h20_button(direction,label,lambda v=value:self.h20_set_direction(v),width=4);b.pack(side='left',padx=1);self.h20_direction_buttons[value]=b
        self.h20_button(direction,'Página',lambda:self.h20_set_mode('Página')).pack(side='left',padx=(9,2));self.h20_mode_buttons['Página']=direction.winfo_children()[-1];self.h20_button(direction,'Símbolos isolados',lambda:self.h20_set_mode('Sequência')).pack(side='left',padx=2);self.h20_mode_buttons['Sequência']=direction.winfo_children()[-1]
        self.h19_help=tk.StringVar(value='Marque os pontos; vincule os símbolos conferidos à dica.');hint=ttk.Label(left,textvariable=self.h19_help,style='WMuted.TLabel',wraplength=550);hint.pack(fill='x',pady=1);left.bind('<Configure>',lambda e:hint.configure(wraplength=max(220,e.width-20)),add='+')
        self.h19_canvas=tk.Canvas(left,bg='#e8edf4',highlightthickness=0,height=300);self.h19_canvas.bind('<Configure>',lambda e:self.h19_draw());self.h19_canvas.bind('<Button-1>',self.h19_click);self.h19_canvas.bind('<ButtonPress-3>',lambda e:self.h19_canvas.scan_mark(e.x,e.y));self.h19_canvas.bind('<B3-Motion>',lambda e:self.h19_canvas.scan_dragto(e.x,e.y,gain=1));self.h19_canvas.bind('<MouseWheel>',lambda e:self.h19_canvas.yview_scroll(int(-e.delta/120),'units'))
        floor=ttk.Frame(left,style='WInner.TFrame');floor.pack(side='bottom',fill='x',pady=(5,0));ttk.Label(floor,text='Zoom',style='WMuted.TLabel').pack(side='left');ttk.Scale(floor,from_=1,to=2.5,variable=self.h19_zoom,command=lambda v:self.h19_draw()).pack(side='left',fill='x',expand=True,padx=4);self.h20_button(floor,'Enquadrar',self.h19_reset_zoom).pack(side='left',padx=2)
        for lab,axis,v in [('←','x',-1),('↑','y',-1),('↓','y',1),('→','x',1)]:self.h20_button(floor,lab,lambda a=axis,z=v:self.h20_pan(a,z),width=2).pack(side='left',padx=1)
        layer=ttk.Frame(left,style='WInner.TFrame');layer.pack(side='bottom',fill='x',pady=(3,0));ttk.Label(layer,text='Camadas',style='WMuted.TLabel').pack(side='left',padx=(0,4));ttk.Checkbutton(layer,text='Marcas',variable=self.h19_marks_layer,command=self.h19_draw).pack(side='left');ttk.Checkbutton(layer,text='Símbolos',variable=self.h19_symbols_layer,command=self.h19_draw).pack(side='left');ttk.Checkbutton(layer,text='Todas as dicas',variable=self.h19_all_layer,command=self.h19_draw).pack(side='left')
        self.h19_count=tk.StringVar();count=ttk.Label(left,textvariable=self.h19_count,style='WMuted.TLabel');sf=ttk.Frame(left,style='WInner.TFrame');count.pack(side='bottom',fill='x',pady=(2,1));self.h19_canvas.pack(fill='both',expand=True);self.h19_seq=tk.Canvas(sf,height=83,bg=CARD,highlightthickness=0);self.h19_seq.pack(fill='x');scroll=ttk.Scrollbar(sf,orient='horizontal',command=self.h19_seq.xview);scroll.pack(fill='x');self.h19_seq.configure(xscrollcommand=scroll.set);self.h19_seq_inner=ttk.Frame(self.h19_seq,style='WInner.TFrame');self.h19_seq.create_window(0,0,window=self.h19_seq_inner,anchor='nw');self.h19_seq_inner.bind('<Configure>',lambda e:self.h19_seq.configure(scrollregion=self.h19_seq.bbox('all')))
        head=ttk.Frame(right,style='WInner.TFrame');head.pack(fill='x');ttk.Label(head,text='DICAS DO AUTOR',style='WHead.TLabel').pack(side='left');self.h20_button(head,'+ Nova dica',self.h19_new,primary=True).pack(side='right');ttk.Label(right,text='Contexto informado pelo autor, não tradução confirmada.',style='WMuted.TLabel',wraplength=400).pack(fill='x',pady=(0,3))
        self.h19_note_canvas,self.h19_note_cards=self.h20_scroll_cards(right,height=92,expand=True)
        editor=ttk.Frame(right,style='WCard.TFrame',padding=6);editor.pack(fill='x',pady=(5,0));self.h20_edit_title=tk.StringVar(value='NOVA DICA');ttk.Label(editor,textvariable=self.h20_edit_title,style='WHead.TLabel').pack(anchor='w')
        kbar=ttk.Frame(editor,style='WInner.TFrame');kbar.pack(fill='x',pady=2);self.h19_kind=tk.StringVar(value='Dica autoral');ttk.Radiobutton(kbar,text='Dica autoral',variable=self.h19_kind,value='Dica autoral').pack(side='left');ttk.Radiobutton(kbar,text='Hipótese do usuário',variable=self.h19_kind,value='Hipótese do usuário').pack(side='left')
        self.h19_text=tk.Text(editor,height=3,wrap='word',font=('Segoe UI',10),undo=True,relief='solid',bd=1,bg='white',fg='#172238',insertbackground=BLUE);self.h19_text.pack(fill='x',pady=(2,3));self.h19_links=tk.StringVar();ttk.Label(editor,textvariable=self.h19_links,style='WMuted.TLabel',wraplength=400).pack(fill='x')
        actions=ttk.Frame(editor,style='WInner.TFrame');actions.pack(fill='x',pady=3)
        for i,(lab,cmd) in enumerate([('Salvar dica',self.h19_save),('Desfazer revisão',self.h19_undo),('Excluir',self.h19_delete)]):self.h20_button(actions,lab,cmd,primary=(i==0)).pack(side='left',padx=2)
        self.h20_button(editor,'11 pistas históricas',self.h19_historical).pack(fill='x',pady=(1,0))
        ttk.Label(right,text='COMPARAÇÃO DE FORMAS E VIZINHANÇA',style='WHead.TLabel').pack(anchor='w',pady=(7,1));ttk.Label(right,text='Máscaras verificadas • IoU de forma e vizinhos • sem tradução.',style='WMuted.TLabel',wraplength=400).pack(fill='x');self.h20_button(right,'Comparar símbolo selecionado no acervo',self.h19_compare,primary=True).pack(fill='x',pady=3);self.h19_result_canvas,self.h19_result_cards=self.h20_scroll_cards(right,height=100,expand=True);self.h20_result_empty('Selecione um símbolo confirmado para comparar.')
        self.h20_sync_buttons()
        self.h19_load(row)
    def h20_button(self,parent,text,command,primary=False,width=None):
        kwargs={'width':width} if width else {};return tk.Button(parent,text=text,command=command,bg=BLUE if primary else '#eef2f7',fg='white' if primary else '#172238',activebackground='#dce8fc',activeforeground='#172238',relief='flat',bd=0,padx=6,pady=2,font=('Segoe UI',9),cursor='hand2',**kwargs)
    def h20_sync_buttons(self):
        for value,b in self.h20_tool_buttons.items():b.configure(bg=BLUE if value==self.h19_tool.get() else '#eef2f7',fg='white' if value==self.h19_tool.get() else '#172238')
        for value,b in self.h20_direction_buttons.items():b.configure(bg=BLUE if value==self.h19_dir.get() else '#eef2f7',fg='white' if value==self.h19_dir.get() else '#172238')
        for value,b in self.h20_mode_buttons.items():b.configure(bg=BLUE if value==self.h19_mode.get() else '#eef2f7',fg='white' if value==self.h19_mode.get() else '#172238')
        for value,b in self.h20_color_buttons.items():b.configure(relief='solid' if value==self.h19_color.get() else 'flat',bg='#e8effb' if value==self.h19_color.get() else CARD,bd=2 if value==self.h19_color.get() else 1)
    def h20_set_tool(self,value):
        if getattr(self,'h19_points',[]):self.h19_status.set('Conclua ou desfaça os pontos pendentes.');return
        self.h19_tool.set(value);self.h20_sync_buttons();self.h19_help.set({'Círculo':'Clique nos cantos do círculo.','Seta':'Clique na origem e destino.','Conexão':'Clique em A, B, C… e Concluir cadeia.','Pino':'Clique sobre a página para fixar o rótulo da dica.','Região':'Clique nos cantos da região.','Vincular':'Clique sobre um símbolo confirmado para vincular/desvincular da dica.','Selecionar':'Clique numa marca existente para abrir a dica.'}[value])
    def h20_set_color(self,value):self.h19_color.set(value);self.h20_sync_buttons()
    def h20_set_direction(self,value):self.h19_dir.set(value);self.h20_sync_buttons()
    def h20_set_mode(self,value):self.h19_mode.set(value);self.h20_sync_buttons();self.h19_mode_switch()
    def h20_pan(self,axis,v):getattr(self.h19_canvas,axis+'view_scroll')(v,'units')
    def h20_scroll_cards(self,parent,height=100,expand=False):
        f=ttk.Frame(parent,style='WInner.TFrame');f.pack(fill='both' if expand else 'x',expand=expand);cv=tk.Canvas(f,height=height,bg='#f2f5f9',highlightthickness=0);cv.pack(side='left',fill='both',expand=True);sc=ttk.Scrollbar(f,orient='vertical',command=cv.yview);sc.pack(side='right',fill='y');cv.configure(yscrollcommand=sc.set);inside=ttk.Frame(cv,style='WInner.TFrame');wid=cv.create_window(0,0,window=inside,anchor='nw');inside.bind('<Configure>',lambda e:cv.configure(scrollregion=cv.bbox('all')));cv.bind('<Configure>',lambda e:cv.itemconfigure(wid,width=e.width));cv.bind('<MouseWheel>',lambda e:cv.yview_scroll(int(-e.delta/120),'units'));return cv,inside
    def h20_result_empty(self,text):
        for child in self.h19_result_cards.winfo_children():child.destroy()
        ttk.Label(self.h19_result_cards,text=text,style='WMuted.TLabel',wraplength=350).pack(fill='x',padx=8,pady=8)
    def h19_reset_zoom(self):
        self.h19_zoom.set(1);self.h19_draw();self.h19_canvas.xview_moveto(0);self.h19_canvas.yview_moveto(0)
    def h19_load(self,row):
        self.h19_row=row;self.h19_source,self.h19_raw=self.r9_open_image(row);self.h19_base=self.app.lab.base.parent/'DIGITALIZACAO_GRUPOS';self.h19_store=HintStore(self.app.lab.base.parent/'DICAS_AUTORAIS_R19',self.proj.namespace,row['id'],self.h19_source);self.h19_state=self.h19_store.load();self.h19_items=confirmed_items(self.h19_base,self.proj.namespace,row['id'],self.h19_source['sha']);self.h19_pick=None;self.h19_refresh_notes();self.h19_new(force=True);self.h19_refresh_seq();self.h19_status.set('Origem verificada | revis\u00e3o '+str(self.h19_state['revision']));self.h19_draw()
    def h19_change(self):
        if self.h19_dirty():
            self.h19_status.set('Salve ou limpe a dica antes de trocar a p\u00e1gina.');self.h19_page.current(self.rows.index(self.h19_row));return
        try:self.h19_load(self.r9_pick_row(self.h19_page))
        except (ValueError,OSError) as e:self.h19_status.set(str(e))
    def h19_draft(self):
        return dict(id=self.h19_pick or '',kind=self.h19_kind.get(),text=self.h19_text.get('1.0','end-1c'),marks=self.h19_marks,refs=sorted(self.h19_refs),**({'number':self.h19_number} if getattr(self,'h19_number',None) else {}))
    def h19_dirty(self):
        return bool(getattr(self,'h19_text',None) and self.h19_text.winfo_exists() and (self.h19_draft()!=self.h19_initial or self.h19_points))
    def h19_refresh_notes(self):
        if not hasattr(self,'h19_note_cards'):return
        for child in self.h19_note_cards.winfo_children():child.destroy()
        if not self.h19_state['notes']:
            ttk.Label(self.h19_note_cards,text='Sem dicas salvas. Crie uma anotação ou marque a página.',style='WMuted.TLabel',wraplength=350).pack(fill='x',padx=8,pady=10)
        for idx,n in enumerate(self.h19_state['notes'],1):
            selected=n['id']==getattr(self,'h19_pick',None);card=tk.Frame(self.h19_note_cards,bg='#e7efff' if selected else 'white',highlightbackground=BLUE if selected else '#ccd5e1',highlightthickness=1,padx=7,pady=5);card.pack(fill='x',padx=3,pady=3);title=tk.Frame(card,bg=card['bg']);title.pack(fill='x');tk.Label(title,text=f"D{n.get('number',idx):02d}  ·  {n['kind']}",bg=card['bg'],fg=BLUE,font=('Segoe UI',10,'bold')).pack(side='left');self.h20_button(title,'Editar',lambda n=n:self.h20_choose_note(n)).pack(side='right');label=tk.Label(card,text=(n['text'].strip() or 'Anotação gráfica')[:180],fg='#172238',bg=card['bg'],anchor='w',justify='left',wraplength=340,font=('Segoe UI',9));label.pack(fill='x');card.bind('<Configure>',lambda e,l=label:l.configure(wraplength=max(130,e.width-18)),add='+');refs=[r for r in self.h19_items if r['id'] in n['refs']];links=' · '.join(f"G{r['order']}/L{r['line']}/S{r['ordinal']}" for r in refs[:4]);tk.Label(card,text=f"{len(n['marks'])} marca(s) • {len(n['refs'])} vínculo(s)"+('  |  '+links if links else ''),anchor='w',bg=card['bg'],fg=MUTED,font=('Segoe UI',8)).pack(fill='x');label.bind('<Button-1>',lambda e,n=n:self.h20_choose_note(n))
    def h20_choose_note(self,n):
        if n['id']==self.h19_pick:return
        if self.h19_dirty():self.h19_status.set('Salve ou descarte a dica em edição.');return
        self.h19_edit(n)
    def h19_new(self,force=False):
        if not force and self.h19_dirty() and not messagebox.askyesno('Dica n\u00e3o salva','Descartar altera\u00e7\u00f5es desta dica?',parent=self.app):return
        self.h19_edit(dict(id='',kind='Dica autoral',text='',marks=[],refs=[]))
    def h19_edit(self,n):
        import copy
        self.h19_pick=n['id'] or None;self.h19_number=n.get('number');self.h19_kind.set(n['kind']);self.h19_text.delete('1.0','end');self.h19_text.insert('1.0',n['text']);self.h19_marks=copy.deepcopy(n['marks']);self.h19_refs=set(n['refs']);self.h19_points=[];self.h19_initial=copy.deepcopy(self.h19_draft());self.h20_edit_title.set(f'D{self.h19_number:02d} • EDITAR DICA' if self.h19_number else 'NOVA DICA');self.h19_refresh_notes();self.h19_refresh_seq();self.h19_draw()
    def h19_save(self):
        if self.h19_points:self.h19_status.set('Conclua a marca pendente antes de salvar.');return
        n=self.h19_draft();n['id']=self.h19_pick or uuid.uuid4().hex
        if not n.get('number'):
            history=self.h19_store.history();n['number']=1+max((z.get('number',i+1) for _,st in history for i,z in enumerate(st['notes'])),default=0)
        notes=[n if x['id']==n['id'] else x for x in self.h19_state['notes']]
        if not any(x['id']==n['id'] for x in self.h19_state['notes']):notes.append(n)
        try:self.h19_state=self.h19_store.commit(notes,self.h19_state['revision'],'save');self.h19_refresh_notes();self.h19_edit(n);self.h19_status.set('Salvo | revis\u00e3o '+str(self.h19_state['revision']))
        except (ValueError,OSError) as e:self.h19_status.set(str(e))
    def h19_delete(self):
        if not self.h19_pick:return
        if not messagebox.askyesno('Excluir dica','Excluir da revis\u00e3o atual? O hist\u00f3rico ser\u00e1 preservado.',parent=self.app):return
        try:self.h19_state=self.h19_store.commit([x for x in self.h19_state['notes'] if x['id']!=self.h19_pick],self.h19_state['revision'],'delete');self.h19_refresh_notes();self.h19_new(force=True);self.h19_status.set('Exclus\u00e3o registrada em nova revis\u00e3o.')
        except (ValueError,OSError) as e:self.h19_status.set(str(e))
    def h19_undo(self):
        if self.h19_dirty():self.h19_status.set('Salve ou descarte o rascunho antes de desfazer revis\u00e3o.');return
        try:self.h19_state=self.h19_store.undo(self.h19_state['revision']);self.h19_refresh_notes();self.h19_new(force=True);self.h19_status.set('Estado anterior salvo em nova revis\u00e3o.')
        except (ValueError,OSError) as e:self.h19_status.set(str(e))
    def h19_toggle_symbol(self,ident):
        self.h19_primary=ident
        if ident in self.h19_refs:self.h19_refs.remove(ident)
        else:self.h19_refs.add(ident)
        self.h19_refresh_seq();self.h19_draw()
    def h19_refresh_seq(self):
        if not hasattr(self,'h19_items'):return
        for w in self.h19_seq_inner.winfo_children():w.destroy()
        self.h19_photos=[];self.h19_count.set(f'{len(self.h19_items)} símbolo(s) confirmado(s) • {len(self.h19_refs)} vinculado(s) à dica | Abra Símbolos isolados')
        if not self.h19_items:ttk.Label(self.h19_seq_inner,text='Sem s\u00edmbolos confirmados — anote diretamente na p\u00e1gina.',style='WMuted.TLabel').pack(padx=10,pady=15)
        for i in self.h19_items:
            frame=ttk.Frame(self.h19_seq_inner,style='WCard.TFrame',padding=3);frame.pack(side='left',padx=3)
            im=Image.new('RGBA',i['mask'].size,'white');im.alpha_composite(trace_rgba(i['mask']));im=im.convert('RGB');im.thumbnail((82,57));ph=ImageTk.PhotoImage(im);self.h19_photos.append(ph)
            var=tk.BooleanVar(value=i['id'] in self.h19_refs);cb=ttk.Checkbutton(frame,text=f"G{i['order']} L{i['line']} S{i['ordinal']}",variable=var,command=lambda id=i['id']:self.h19_toggle_symbol(id));cb.pack();lab=ttk.Label(frame,image=ph,style='WMuted.TLabel');lab.pack();lab.bind('<Button-1>',lambda e,id=i['id']:self.h19_toggle_symbol(id))
            if i['order_ambiguous']:ttk.Label(frame,text='Ordem em conflito',style='WMuted.TLabel').pack()
        self.h19_links.set(f'{len(self.h19_marks)} marca(s) / {len(self.h19_refs)} s\u00edmbolo(s) associados / {len(self.h19_points)} ponto(s) pendente(s)')
    def h19_click(self,e):
        c=self.h19_canvas
        if self.h19_mode.get()=='Sequência':
            for tag in reversed(c.find_overlapping(c.canvasx(e.x),c.canvasy(e.y),c.canvasx(e.x),c.canvasy(e.y))):
                ident=next((v[4:] for v in c.gettags(tag) if v.startswith('sym:')),None)
                if ident:self.h19_toggle_symbol(ident);return
            return
        if self.h19_tool.get()=='Selecionar':
            for item in reversed(c.find_overlapping(c.canvasx(e.x)-5,c.canvasy(e.y)-5,c.canvasx(e.x)+5,c.canvasy(e.y)+5)):
                ident=next((v[5:] for v in c.gettags(item) if v.startswith('note:')),None)
                if ident:
                    n=next((n for n in self.h19_state['notes'] if n['id']==ident),None)
                    if n and not self.h19_dirty():self.h19_edit(n)
                    elif self.h19_dirty():self.h19_status.set('Salve ou descarte a dica em edição.')
                    return
            return
        if not getattr(self,'h19_transform',None):return
        x,y,w,h=self.h19_transform;p=[(c.canvasx(e.x)-x)/w,(c.canvasy(e.y)-y)/h]
        if not point_ok(p):return
        if self.h19_tool.get()=='Vincular':
            rec=next((r for r in self.h19_items if r['box'][0]<=p[0]<=r['box'][2] and r['box'][1]<=p[1]<=r['box'][3]),None)
            if rec:self.h19_toggle_symbol(rec['id']);self.h19_status.set('Vínculo atualizado no rascunho da dica.')
            else:self.h19_status.set('Não existe símbolo confirmado nesse ponto. Use um pino de página.')
            return
        if self.h19_tool.get() in ('Seta','Conex\u00e3o','Pino'):
            for rec in self.h19_items:
                b=rec['box']
                if b[0]<=p[0]<=b[2] and b[1]<=p[1]<=b[3]:self.h19_refs.add(rec['id']);p=[(b[0]+b[2])/2,(b[1]+b[3])/2];break
        if len(self.h19_points)<40:self.h19_points.append(p)
        if (self.h19_tool.get() in ('C\u00edrculo','Regi\u00e3o','Seta') and len(self.h19_points)==2) or (self.h19_tool.get()=='Pino' and len(self.h19_points)==1):self.h19_finish()
        self.h19_refresh_seq();self.h19_draw()
    def h19_finish(self):
        kind=self.h19_tool.get();pts=self.h19_points[:]
        if kind in ('Selecionar','Vincular') or len(pts)<(1 if kind=='Pino' else 2):self.h19_status.set('Marque os pontos necessários.');return
        if kind in ('C\u00edrculo','Regi\u00e3o') and (pts[0][0]==pts[1][0] or pts[0][1]==pts[1][1]):self.h19_status.set('Marque um contorno com \u00e1rea.');return
        refs_by_point=[]
        for a,b in pts:
            refs_by_point.append(next((rec['id'] for rec in self.h19_items if rec['box'][0]<=a<=rec['box'][2] and rec['box'][1]<=b<=rec['box'][3]),None))
        self.h19_marks.append(dict(kind=kind,direction=self.h19_dir.get(),points=pts,refs_by_point=refs_by_point,color=self.h19_color.get(),label=self.h19_pin_label.get()[:45] if kind=='Pino' else '')); self.h19_points=[];self.h19_refresh_seq();self.h19_draw()
    def h19_undo_mark(self):
        if self.h19_points:self.h19_points.pop()
        elif self.h19_marks:self.h19_marks.pop()
        self.h19_refresh_seq();self.h19_draw()
    def h19_mode_switch(self):
        self.h19_draw();self.h19_canvas.xview_moveto(0);self.h19_canvas.yview_moveto(0)
    def h19_draw(self):
        if not getattr(self,'h19_raw',None) or not self.h19_canvas.winfo_exists():return
        c=self.h19_canvas;cw=max(40,c.winfo_width());ch=max(40,c.winfo_height());c.delete('all')
        if self.h19_mode.get()=='Sequência':
            self.h19_transform=None;self.h19_grid_photos=[]
            if not self.h19_items:c.create_text(cw/2,ch/2,text='Sem símbolos confirmados nesta página.',fill=MUTED);c.configure(scrollregion=(0,0,cw,ch));return
            width=138;height=116;cols=max(1,(cw-12)//width)
            for k,rec in enumerate(self.h19_items):
                x=6+(k%cols)*width;y=6+(k//cols)*height;tag='sym:'+rec['id'];selected=rec['id'] in self.h19_refs
                c.create_rectangle(x,y,x+width-6,y+height-6,fill='#e5eeff' if selected else CARD,outline=BLUE if selected else '#c9d1dd',width=2 if selected else 1,tags=(tag,))
                im=Image.new('RGBA',rec['mask'].size,'white');im.alpha_composite(trace_rgba(rec['mask']));im.thumbnail((width-22,height-42));ph=ImageTk.PhotoImage(im.convert('RGB'));self.h19_grid_photos.append(ph);c.create_image(x+(width-6)/2,y+42,image=ph,tags=(tag,));c.create_text(x+(width-6)/2,y+height-24,text=f"G{rec['order']} L{rec['line']} S{rec['ordinal']}",fill=BLUE if selected else MUTED,tags=(tag,))
                associated=[m.get('number',i+1) for i,m in enumerate(self.h19_state['notes']) if rec['id'] in m['refs']]
                if associated:c.create_text(x+(width-6)/2,y+height-10,text=' '.join('D%02d'%n for n in associated[:4]),fill=ORANGE,tags=(tag,))
            c.configure(scrollregion=(0,0,cw,max(ch,6+((len(self.h19_items)+cols-1)//cols)*height)));return
        im=self.h19_raw;scale=min((cw-12)/im.width,(ch-12)/im.height)*self.h19_zoom.get();w=max(1,int(im.width*scale));h=max(1,int(im.height*scale));x=max(6,(cw-w)//2);y=max(6,(ch-h)//2);self.h19_transform=(x,y,w,h);self.h19_bg=ImageTk.PhotoImage(im.resize((w,h),Image.Resampling.BILINEAR));c.create_image(x,y,image=self.h19_bg,anchor='nw');c.configure(scrollregion=(0,0,max(cw,w+12),max(ch,h+12)))
        if self.h19_symbols_layer.get():
            for rec in self.h19_items:
                b=rec['box'];selected=rec['id'] in self.h19_refs;c.create_rectangle(x+w*b[0],y+h*b[1],x+w*b[2],y+h*b[3],outline=BLUE if selected else '#8298b6',width=3 if selected else 1,dash=() if selected else (2,3),tags=('layer:symbols',))
        if self.h19_marks_layer.get():
            entries=[]
            if self.h19_all_layer.get():entries.extend((n['id'],n.get('number',i+1),n['marks']) for i,n in enumerate(self.h19_state['notes']) if n['id']!=self.h19_pick)
            entries.append((self.h19_pick,self.h19_number,getattr(self,'h19_marks',[])))
            for note_id,number,marks in entries:
                for mark in marks:
                    pts=[(x+w*a,y+h*b) for a,b in mark['points']];flat=[v for point in pts for v in point];kind=mark['kind'];direction={'Fim':'last','Início':'first','Ambos':'both','Sem seta':'none'}[mark['direction']];color=MARK_COLORS.get(mark.get('color','Laranja'),ORANGE);tags=('layer:marks',)+(('note:'+note_id,) if note_id else ())
                    if kind=='Pino':
                        a,b=pts[0];lab=('D%02d'%number if number else 'D — rascunho')+(' · '+mark['label'] if mark.get('label') else '');c.create_oval(a-6,b-6,a+6,b+6,fill=color,outline='white',width=1,tags=tags);tx=min(a+10,max(x+2,x+w-180));ty=max(y+6,b-10);text=c.create_text(tx,ty,text=lab,anchor='w',fill='white',font=('Segoe UI',9,'bold'),tags=tags);bb=c.bbox(text);rect=c.create_rectangle(bb[0]-4,bb[1]-2,bb[2]+4,bb[3]+2,fill=color,outline=color,tags=tags);c.tag_lower(rect,text)
                    elif kind in ('Círculo','Região'):
                        (a,b),(d,e)=pts[:2];box=(min(a,d),min(b,e),max(a,d),max(b,e));(c.create_oval if kind=='Círculo' else c.create_rectangle)(*box,outline=color,width=3,tags=tags)
                    else:c.create_line(*flat,fill=color,width=3,arrow=direction,arrowshape=(11,13,5),tags=tags)
            p=[(x+w*a,y+h*b) for a,b in getattr(self,'h19_points',[])]
            for a,b in p:c.create_oval(a-4,b-4,a+4,b+4,fill=BLUE,outline='white',tags=('layer:marks',))
            if len(p)>1:c.create_line(*[v for q in p for v in q],fill=BLUE,dash=(4,2),width=2,tags=('layer:marks',))
    def h19_historical(self):
        w=tk.Toplevel(self.app);w.title('Pistas hist\u00f3ricas — relatos, n\u00e3o tradu\u00e7\u00f5es');w.geometry('630x480');w.transient(self.app);t=tk.Text(w,wrap='word',font=('Segoe UI',11),padx=12,pady=12);t.pack(fill='both',expand=True)
        for i,row in enumerate(TEMAS,1):t.insert('end',f"{i:02d}. R\u00f3tulo candidato {row['rotulo'] or 'n\u00e3o localizado'}: {row['tema']}\n\n")
        t.configure(state='disabled')
    def h19_compare(self):
        self.h19_matches=[];self.h20_result_empty('Verificando máscaras confirmadas...');target=next((r for r in self.h19_items if r['id']==getattr(self,'h19_primary',None) and r['id'] in self.h19_refs),None)
        if target is None:self.h20_result_empty('Selecione um símbolo confirmado na sequência.');return
        all_items=confirmed_items(self.h19_base,self.proj.namespace);rowmap={r['id']:r for r in self.rows};verified={};out=[]
        for i in all_items:
            if i['id']==target['id']:continue
            key=(i['page'],i['source_sha'])
            if key not in verified:
                try:src=self.proj.page(rowmap[i['page']]);verified[key]=src['sha']==i['source_sha'] and digest(src['path'])==src['sha']
                except (OSError,KeyError,ValueError,TypeError):verified[key]=False
            if not verified[key]:continue
            score=similarity(target['mask'],i['mask'])
            if score is not None:out.append((score,i))
        out.sort(key=lambda q:(-q[0],q[1]['page'],q[1]['order'],q[1]['line'],q[1]['ordinal']));self.h19_matches=out[:12]
        for child in self.h19_result_cards.winfo_children():child.destroy()
        self.h20_comparison_photos=[]
        for score,i in self.h19_matches:
            neighbors=[n for n in all_items if n['page']==i['page'] and n['source_sha']==i['source_sha'] and n['group']==i['group'] and n['line']==i['line'] and abs(n['ordinal']-i['ordinal'])==1];vicinity=' / '.join('S'+str(n['ordinal']) for n in neighbors) or 'sem vizinho confirmado'
            card=tk.Frame(self.h19_result_cards,bg='white',highlightbackground='#ccd5e1',highlightthickness=1,padx=6,pady=4);card.pack(fill='x',padx=3,pady=3);im=Image.new('RGBA',i['mask'].size,'white');im.alpha_composite(trace_rgba(i['mask']));im.thumbnail((52,42));ph=ImageTk.PhotoImage(im.convert('RGB'));self.h20_comparison_photos.append(ph);tk.Label(card,image=ph,bg='white').pack(side='left',padx=(0,7));block=tk.Frame(card,bg='white');block.pack(side='left',fill='x',expand=True);tk.Label(block,text=f"P {i['page_label']} G{i['order']} L{i['line']} S{i['ordinal']}",anchor='w',bg='white',fg=BLUE,font=('Segoe UI',9,'bold'),wraplength=270,justify='left').pack(fill='x');tk.Label(block,text=f"IoU {score:.3f} • vizinhança: {vicinity}",anchor='w',bg='white',fg=MUTED,font=('Segoe UI',8),wraplength=270,justify='left').pack(fill='x')
        if not out:self.h20_result_empty('Nenhuma outra ocorrência confirmada e verificada.')
        self.h19_status.set(f'{len(out)} ocorrência(s) verificadas | IoU de forma, não probabilidade ou tradução.')
