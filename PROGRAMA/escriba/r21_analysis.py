"""R21 evidence-first analysis workbenches. No inferred translation or synthetic results."""
import tkinter as tk
from tkinter import ttk
from collections import Counter
from PIL import ImageTk
from .r9_engines import crossing,crop_at
from .r11_linguistics import runs,sequence_summary,native_graphic_profile,native_composition
from .r9_views import R9Views
from .r11_views import R11Views

BLUE='#1659df'; INK='#10243c'; PAPER='#eef3f9'; WHITE='#ffffff'
class R21Analysis:
    def _a_panels(self,c,weights=(30,43,27),compact_scroll=()):
        body=ttk.Frame(c,style='W.TFrame');body.pack(fill='both',expand=True,pady=5)
        out=[]
        for i,w in enumerate(weights):
            body.columnconfigure(i,weight=w,uniform='r21analysis')
            f=ttk.Frame(body,style='WCard.TFrame',padding=9);f.grid(row=0,column=i,sticky='nsew',padx=(0 if i==0 else 4,0))
            if i in compact_scroll and self.app.winfo_height()<820:
                cv=tk.Canvas(f,bg=WHITE,highlightthickness=0,width=1,height=1);cv.pack(side='left',fill='both',expand=True)
                sb=ttk.Scrollbar(f,orient='vertical',command=cv.yview);sb.pack(side='right',fill='y');cv.configure(yscrollcommand=sb.set)
                inner=ttk.Frame(cv,style='WInner.TFrame');wid=cv.create_window(0,0,window=inner,anchor='nw')
                inner.bind('<Configure>',lambda e,cv=cv:cv.configure(scrollregion=cv.bbox('all')))
                cv.bind('<Configure>',lambda e,cv=cv,wid=wid:cv.itemconfigure(wid,width=max(1,e.width)))
                cv.bind('<MouseWheel>',lambda e,cv=cv:cv.yview_scroll(-int(e.delta/120),'units'))
                out.append(inner)
            else:out.append(f)
        body.rowconfigure(0,weight=1);return out
    def _a_label(self,p,s,head=False,wrap=250):
        v=ttk.Label(p,text=s,style='WHead.TLabel' if head else 'WMuted.TLabel',wraplength=wrap);v.pack(fill='x',anchor='w',pady=3);return v
    def _a_btn(self,p,s,cmd,primary=False):
        b=ttk.Button(p,text=s,command=cmd,style='WPrimary.TButton' if primary else 'WButton.TButton');b.pack(fill='x',pady=3);return b
    def _a_img(self,p,im,size=(100,80)):
        image=im.copy();image.thumbnail(size);ph=ImageTk.PhotoImage(image,master=p)
        l=ttk.Label(p,image=ph,style='WCard.TLabel');l.image=ph;l.pack(pady=3);return l
    def _a_canvas(self,p):
        cv=tk.Canvas(p,bg=PAPER,highlightthickness=0);cv.pack(fill='both',expand=True,pady=3);return cv
    def _a_page(self,cv,occ):
        try:
            group,row,symbol=occ;src,im=self.r9_open_image(row)
            x,y,w,h=self.r9_canvas_image(cv,im);b=symbol['box']
            cv.create_rectangle(x+w*b[0],y+h*b[1],x+w*b[2],y+h*b[3],outline=BLUE,width=3)
        except (OSError,ValueError,KeyError) as e:cv.delete('all');cv.create_text(10,10,text=str(e),anchor='nw')
    def _a_crop(self,occ):
        return self.r9_occ_crop(occ)[1]
    def _a_occ(self):
        return self.r9_occurrences()
    def _a_feedback(self,a,b,decision,note=''):
        _,ar,aa=a;_,br,bb=b;src,_=self.r9_open_image(br);asrc,_=self.r9_open_image(ar)
        symbol={**bb,'exemplo':{'page':ar['id'],'source_sha256':asrc['sha'],'symbol_id':aa['id'],'box':aa['box']},'relacao':'correspondencia_candidata','perfil_escopo':getattr(self,'r21_scope_id',None)}
        return self.ledger.save(self.proj.namespace,br['id'],src,symbol,decision,note or 'Feedback explícito do usuário.')
    def atlas(self,n='05'):
        if not self.safe_leave():return
        c=self.shell('Análise e tradução — Léxico e atlas',n);self.current_view='atlas'
        left,mid,right=self._a_panels(c);self._a_label(left,'Página de origem',True);cv=self._a_canvas(left)
        self._a_label(mid,'Biblioteca de símbolos extraídos',True)
        query=tk.StringVar();ttk.Entry(mid,textvariable=query).pack(fill='x',pady=4)
        grid=ttk.Frame(mid,style='WInner.TFrame');grid.pack(fill='both',expand=True)
        nav=ttk.Frame(mid,style='WInner.TFrame');nav.pack(fill='x',side='bottom',before=grid)
        status=ttk.Label(nav,style='WCard.TLabel');status.pack(side='left',expand=True)
        found=self._a_occ();state={'page':0,'selected':None}
        self._a_label(right,'Detalhe do símbolo',True);detail=ttk.Frame(right,style='WInner.TFrame');detail.pack(fill='both',expand=True)
        def select(o):
            state['selected']=o;self._a_page(cv,o)
            for w in detail.winfo_children():w.destroy()
            g,r,s=o
            try:self._a_img(detail,self._a_crop(o),(155,100))
            except (ValueError,OSError,KeyError) as e:self._a_label(detail,str(e))
            self._a_label(detail,g+' • '+s['id'],True);self._a_label(detail,'Origem: '+r['name']+'\nEstado: candidato — não confirmado')
            rivals=[v for v in found if v[0]==g and v!=o]
            self._a_label(detail,'Ocorrências indexadas: '+str(len(rivals)+1),True)
            for v in rivals[:3]:
                box=ttk.Frame(detail,style='WInner.TFrame');box.pack(fill='x')
                try:self._a_img(box,self._a_crop(v),(92,46))
                except (ValueError,OSError,KeyError):pass
                self._a_label(box,v[1]['name'])
            self._a_btn(detail,'Revisar origem',lambda:self.atlas_review(r,s))
            self._a_btn(detail,'Comparar no acervo',lambda:self.cross(),True)
        def draw(*_):
            items=[o for o in found if query.get().casefold() in (o[0]+' '+o[1]['name']+' '+o[2]['id']).casefold()]
            state['page']=min(state['page'],max(0,(len(items)-1)//12))
            for w in grid.winfo_children():w.destroy()
            for i in range(4):grid.columnconfigure(i,weight=1,uniform='glyph')
            for i,o in enumerate(items[state['page']*12:state['page']*12+12]):
                card=ttk.Frame(grid,style='WCard.TFrame',padding=4);card.grid(row=i//4,column=i%4,sticky='nsew',padx=3,pady=3)
                try:l=self._a_img(card,self._a_crop(o),(90,48));l.bind('<Button-1>',lambda e,o=o:select(o))
                except (ValueError,OSError,KeyError):pass
                self._a_btn(card,o[0][:19],lambda o=o:select(o))
                self._a_label(card,o[1]['name'][:22],wrap=140)
            status.configure(text=f"{len(items)} ocorrências • pág. {state['page']+1}")
            if items:select(items[state['page']*12])
            else:self._a_label(grid,'Nenhuma ocorrência neste perfil.')
        def turn(d):state['page']=max(0,state['page']+d);draw()
        ttk.Button(nav,text='‹',command=lambda:turn(-1)).pack(side='left');ttk.Button(nav,text='›',command=lambda:turn(1)).pack(side='right')
        self._a_btn(right,'Atlas técnico',lambda:self.native('atlas_visual'))
        cv.bind('<Configure>',lambda e:self._a_page(cv,state['selected']) if state['selected'] else None)
        query.trace_add('write',lambda *_:(state.update(page=0),draw()));draw()
    def cross(self):
        if not self.safe_leave():return
        c=self.shell('Cruzamento de símbolos e sequências','06');self.current_view='cross';left,mid,right=self._a_panels(c,(25,50,25),(0,))
        occ=self._a_occ();self._a_label(left,'Configurar comparação',True)
        values=[f'{g} | {r["name"]} | {s["id"]}' for g,r,s in occ]
        a=ttk.Combobox(left,state='readonly',values=values,width=22);b=ttk.Combobox(left,state='readonly',values=values,width=22)
        for lab,cb,i in [('Origem A',a,0),('Variante B',b,1)]:
            self._a_label(left,lab);cb.pack(fill='x'); 
            if occ:cb.current(min(i,len(occ)-1))
        inv=tk.BooleanVar();ttk.Checkbutton(left,text='Inverter cor da origem',variable=inv).pack(anchor='w',pady=4)
        self._a_label(left,'Intervalo de páginas (índice)')
        rangebox=ttk.Frame(left,style='WInner.TFrame');rangebox.pack(fill='x')
        first=tk.IntVar(value=1);last=tk.IntVar(value=max(1,len(self.rows)))
        for var in (first,last):ttk.Spinbox(rangebox,from_=1,to=max(1,len(self.rows)),textvariable=var,width=6).pack(side='left',padx=3)
        self._a_label(left,'Vizinhança na sequência')
        neighbors=tk.StringVar(value='2');ttk.Combobox(left,state='readonly',textvariable=neighbors,values=('1','2','3','4','Todos'),width=10).pack(fill='x')
        self._a_label(left,'Frequência mínima no intervalo')
        minfreq=tk.StringVar(value='1');ttk.Combobox(left,state='readonly',textvariable=minfreq,values=('1','2','3','5','10'),width=10).pack(fill='x')
        self._a_label(left,'Distância geométrica máxima (opcional)')
        distance=tk.StringVar(value='Todas');ttk.Combobox(left,state='readonly',textvariable=distance,values=('Todas','0.1','0.5','1.0','2.0','5.0'),width=10).pack(fill='x')
        self._a_label(left,'Escopo: perfil selecionado. Distâncias não são probabilidades.')
        self._a_label(mid,'Matriz e relações entre ocorrências',True)
        toolbar=ttk.Frame(mid,style='WInner.TFrame');toolbar.pack(fill='x')
        mode=tk.StringVar(value='Sequências');cv=self._a_canvas(mid);self._a_label(right,'Comparação de ocorrência',True);detail=ttk.Frame(right,style='WInner.TFrame');detail.pack(fill='both',expand=True)
        state={'data':None}
        def render(*_):
            cv.delete('all');d=state['data']
            if not d:return
            ta,tb,cells=d;w=max(350,cv.winfo_width());h=max(250,cv.winfo_height());valid=sorted((v,x,y) for (x,y),v in cells.items() if v is not None and (distance.get()=='Todas' or v<=float(distance.get())))
            if mode.get()=='Sequências':
                target=occ[a.current()][0]
                try:lo=max(0,first.get()-1);hi=min(len(self.rows),last.get())
                except tk.TclError:return
                items=runs(self.proj,lo,hi,page_ids=self.r21_scope_pages()) if hi>lo else []
                items=[r for r in items if target in r['tokens']]
                total=sum(r['tokens'].count(target) for r in items)
                if total<int(minfreq.get()):items=[]
                cv.create_text(14,12,text=f'{len(items)} sequências | {total} ocorrências de {target}',anchor='nw',fill=INK,font=('Segoe UI Semibold',11))
                state['photos']=[];offset=state.get('offset',0);limit=max(1,(h-50)//57)
                offset=min(offset,max(0,len(items)-limit));state['offset']=offset
                for i,r in enumerate(items[offset:offset+limit]):
                    yy=60+i*57;cv.create_rectangle(3,yy-23,w-5,yy+26,fill=WHITE,outline='#cbd5e2')
                    cv.create_text(9,yy,text=self.rows[r['page_index']]['name'][:17],anchor='w',fill=INK,font=('Segoe UI',9))
                    try:_,raw=self.r9_open_image(self.rows[r['page_index']])
                    except (OSError,ValueError,KeyError):raw=None
                    center=r['tokens'].index(target);n=neighbors.get()
                    start=0 if n=='Todos' else max(0,center-int(n))
                    end=len(r['tokens']) if n=='Todos' else min(len(r['tokens']),center+int(n)+1)
                    slots=max(1,min(9,end-start));cell=min(100,max(30,(w-150)/slots))
                    for j,k in enumerate(range(start,min(end,start+slots))):
                        t=r['tokens'][k];xx=140+j*cell;tag=f'run{i}_{k}'
                        cv.create_rectangle(xx,yy-22,xx+cell-4,yy+22,outline=BLUE if t==target else '#cbd5e2',fill='#e1edff' if t==target else PAPER,tags=tag)
                        if raw is not None:
                            im=crop_at(raw,r['boxes'][k]);im.thumbnail((max(12,int(cell-8)),31));ph=ImageTk.PhotoImage(im,master=cv);state['photos'].append(ph);cv.create_image(xx+cell/2-2,yy-4,image=ph,tags=tag)
                        cv.create_text(xx+cell/2-2,yy+15,text=t[-9:],fill=INK,font=('Segoe UI',7),tags=tag)
                        def pick(e,r=r,k=k):
                            match=next((i for i,o in enumerate(occ) if o[1]['id']==r['page_id'] and o[2]['box']==r['boxes'][k]),None)
                            if match is not None:b.current(match);compute()
                        cv.tag_bind(tag,'<Button-1>',pick)
                if not items:cv.create_text(w/2,h/2,text='Nenhuma sequência corresponde aos filtros.',fill=INK)
                cv.create_text(9,h-6,text=f'Exibindo {offset+1 if items else 0}–{min(offset+limit,len(items))} de {len(items)} | use a roda para navegar',anchor='sw',fill=INK,font=('Segoe UI',8))
            elif mode.get()=='Matriz':
                names=list(ta);cols=list(tb);sx=(w-105)/len(cols);sy=(h-42)/len(names);hi=max([v for v,_,_ in valid],default=1) or 1
                for j,n in enumerate(cols):cv.create_text(105+(j+.5)*sx,16,text=n[:10],font=('Segoe UI',8),fill=INK)
                for i,n in enumerate(names):
                    cv.create_text(4,32+(i+.5)*sy,text=n,anchor='w',font=('Segoe UI',8),fill=INK)
                    for j,m in enumerate(cols):
                        v=cells[n,m];v=None if v is not None and distance.get()!='Todas' and v>float(distance.get()) else v;k=0 if v is None else min(1,v/hi);col='#e1e5eb' if v is None else f'#{int(185+60*k):02x}{int(235-85*k):02x}{int(218-80*k):02x}'
                        x=105+j*sx;y=32+i*sy;cv.create_rectangle(x,y,x+sx-2,y+sy-2,fill=col,outline='');cv.create_text(x+sx/2,y+sy/2,text='—' if v is None else f'{v:.2f}',font=('Segoe UI',8))
            elif mode.get()=='Lista':
                for i,(v,x,y) in enumerate(valid[:max(1,(h-24)//22)]):cv.create_text(12,14+i*22,text=f'{x} ↔ {y}    distância {v:.4f}',anchor='w',fill=INK)
            else:
                cv.create_text(w/2,23,text='Transformações com menor distância (até 8)',fill=INK)
                for i,(v,x,y) in enumerate(valid[:8]):
                    yy=55+i*(h-70)/8;cv.create_line(w*.25,yy,w*.75,yy,fill=BLUE,width=2);cv.create_text(w*.15,yy,text=x,fill=INK);cv.create_text(w*.85,yy,text=y,fill=INK);cv.create_text(w*.5,yy-10,text=f'{v:.3f}',fill=INK)
        for m in ('Sequências','Matriz','Rede','Lista'):ttk.Radiobutton(toolbar,text=m,value=m,variable=mode,command=render).pack(side='left',padx=6)
        def compute():
            if a.current()<0 or b.current()<0:return
            for child in detail.winfo_children():child.destroy()
            try:
                aa,bb=occ[a.current()],occ[b.current()];ia,ib=self._a_crop(aa),self._a_crop(bb);state['data']=crossing(ia,ib,inv.get());render()
                pair=ttk.Frame(detail,style='WInner.TFrame');pair.pack(fill='x',pady=4)
                for j,(img,o,cap) in enumerate(((ia,aa,'Origem A'),(ib,bb,'Variante B'))):
                    tile=ttk.Frame(pair,style='WCard.TFrame',padding=3);tile.grid(row=0,column=j,sticky='nsew',padx=2);pair.columnconfigure(j,weight=1)
                    self._a_label(tile,cap,True,wrap=110);self._a_img(tile,img,(110,86));self._a_label(tile,o[1]['name'],wrap=110)
                self._a_label(detail,'Evidências geométricas',True)
                values=[v for v in state['data'][2].values() if v is not None]
                self._a_label(detail,f'{len(values)}/64 compatíveis. Menor distância: '+(f'{min(values):.4f}' if values else 'indisponível'))
                msg=self._a_label(detail,'Registro humano separado.')
                def feedback(dec):
                    try:self._a_feedback(aa,bb,dec);msg.configure(text='Feedback salvo; índice preservado.')
                    except (ValueError,OSError,KeyError) as e:msg.configure(text=str(e))
                self._a_btn(detail,'Confirmar equivalência',lambda:feedback('Confirmar correspondência'),True)
                self._a_btn(detail,'Marcar diferente',lambda:feedback('Rejeitar correspondência'))
                self._a_btn(detail,'Manter em dúvida',lambda:feedback('Indeterminado'))
            except (ValueError,OSError,KeyError) as e:self._a_label(detail,str(e))
        self._a_btn(left,'Iniciar análise',compute,True);self._a_btn(left,'Composições',self.composition);self._a_btn(left,'Repetições',self.repetitions)
        self._a_btn(left,'Comparação técnica',lambda:R9Views.cross(self));cv.bind('<Configure>',render)
        cv.bind('<MouseWheel>',lambda e:(state.update(offset=max(0,state.get('offset',0)+(-1 if e.delta>0 else 1))),render()))
        for var in (first,last,neighbors,minfreq,distance):var.trace_add('write',lambda *_:(state.update(offset=0),render()))
        if occ:compute()
    def decipher(self):
        if not self.safe_leave():return
        c=self.shell('Línguas e decifração — investigação','12');self.current_view='decipher';left,mid,right=self._a_panels(c,(27,45,28),(0,1,2))
        self._a_label(left,'Investigar hipóteses',True);self._a_label(left,'Métodos disponíveis')
        self._a_btn(left,'Sistemas de escrita / referências',self.library_languages);self._a_btn(left,'Fonética e língua cantada',self.sung_language);self._a_btn(left,'Composição gráfica',self.composition)
        self._a_label(left,'Corpus de referência',True);self.dec_corpus=None;self.dec_corpus_label=self._a_label(left,'Nenhuma referência selecionada');self._a_btn(left,'Importar corpus textual',self.dec_import)
        self.dec_steps=ttk.Combobox(left,state='readonly',values=('100','300','1000','3000','10000','20000'));self.dec_steps.current(1);self.dec_steps.pack(fill='x')
        self._a_label(left,'Faixa de faces candidatas')
        fr=ttk.Frame(left,style='WInner.TFrame');fr.pack(fill='x')
        self.dec_first=ttk.Entry(fr,width=6);self.dec_first.insert(0,'1');self.dec_first.pack(side='left')
        self.dec_last=ttk.Entry(fr,width=6);self.dec_last.insert(0,str(len(self.rows)));self.dec_last.pack(side='left',padx=6)
        self._a_label(left,'Pistas opcionais: grupo=caractere');self.dec_hints=tk.Text(left,height=3,width=20);self.dec_hints.pack(fill='x')
        self._a_btn(left,'Executar teste experimental',self.dec_run,True)
        self._a_label(mid,'Tabela comparativa de hipóteses',True)
        evidence_frame=ttk.Frame(mid,style='WCard.TFrame',padding=4);evidence_frame.pack(fill='x',pady=3)
        method_table=ttk.Treeview(evidence_frame,columns=('method','evidence','limit'),show='headings',height=3)
        for key,title,width in [('method','Método',115),('evidence','Evidência calculada',170),('limit','Limite / estado',160)]:
            method_table.heading(key,text=title);method_table.column(key,width=width,stretch=True)
        method_table.pack(fill='x')
        chain=ttk.Frame(mid,style='WCard.TFrame',padding=4);chain.pack(fill='x',pady=3)
        self._a_label(chain,'Sequência real — ordem candidata',True)
        chain_body=ttk.Frame(chain,style='WInner.TFrame');chain_body.pack(fill='x')
        def draw_chain(item):
            for widget in chain_body.winfo_children():widget.destroy()
            if not item:self._a_label(chain_body,'Não há sequência indexada para o recorte.');return
            try:
                _,raw=self.r9_open_image(self.rows[item['page_index']])
                for k,(token,box) in enumerate(zip(item['tokens'],item['boxes'])):
                    if k>=7:break
                    tile=ttk.Frame(chain_body,style='WCard.TFrame',padding=2);tile.pack(side='left',padx=2)
                    self._a_img(tile,crop_at(raw,box),(56,45));self._a_label(tile,f'{k+1}: {token[-9:]}',wrap=80)
            except (ValueError,OSError,KeyError) as e:self._a_label(chain_body,str(e))
        self._a_label(mid,'Mapeamento experimental',True);self.dec_table=self.r11_table(mid,('glyph','letter'),('Grupo candidato','Unidade experimental'),[140,145],height=6)
        self._a_label(mid,'Transcrição experimental — não tradução',True);self.dec_text=tk.Text(mid,height=5,wrap='word');self.dec_text.pack(fill='both',expand=True)
        self._a_label(right,'Detalhe da hipótese',True);self.dec_status=self._a_label(right,'Método: substituição monoalfabética. Aguardando corpus. Sem confirmação linguística.')
        items=runs(self.proj,page_ids=self.r21_scope_pages());stats=sequence_summary(items,n=None);draw_chain(items[0] if items else None)
        self._a_label(right,f"Escopo indexado: {len(items)} sequências / {stats['units']} unidades / {stats['groups']} grupos.")
        occ=self._a_occ()
        cards=ttk.Frame(right,style='WInner.TFrame');cards.pack(fill='x',pady=3)
        self._a_label(cards,'Evidência e restrições',True)
        evi=self._a_label(cards,f"{stats['pairs']} pares indexados; entropia {stats['entropy_bits']:.3f} bits." if stats['units'] else 'Nenhuma unidade indexada.')
        self._a_label(cards,'Não há significado ou pronúncia confirmados.')
        method_table.insert('','end',iid='mono',values=('Substituição','Aguardando corpus','Não testada'))
        method_table.insert('','end',iid='phone',values=('Perfil gráfico','Aguardando recorte','Não equivale a fonética'))
        method_table.insert('','end',iid='comp',values=('Composição',f"{stats['pairs']} pares candidatos",'Relação não semântica'))
        if occ:
            picker=ttk.Combobox(right,state='readonly',values=[f'{g} | {r["name"]}' for g,r,_ in occ]);picker.current(0);picker.pack(fill='x')
            preview=ttk.Frame(right,style='WInner.TFrame');preview.pack(fill='x')
            def inspect():
                for child in preview.winfo_children():child.destroy()
                o=occ[picker.current()];draw_chain(next((r for r in items if r['page_id']==o[1]['id'] and o[2]['box'] in r['boxes']),None))
                try:
                    im=self._a_crop(o);self._a_img(preview,im,(105,55));prof=native_graphic_profile(im);_,comp=native_composition(im)
                    method_table.item('phone',values=('Perfil gráfico',f"{prof['consenso']['componentes']} componentes",'Sem pronúncia'))
                    method_table.item('comp',values=('Composição',f"{len(comp['componentes_estaveis'])} componentes estáveis",'Sem significado'))
                    evi.configure(text=f"{len(comp['relacoes'])} relações posicionais; {prof['consenso']['extremidades']} extremidades. Origem indexada.")
                except (ValueError,OSError,KeyError,TypeError) as e:evi.configure(text=str(e))
            self._a_btn(right,'Calcular evidência do recorte',inspect)
            picker.bind('<<ComboboxSelected>>',lambda e:inspect());inspect()
            self._a_label(right,'Nota / hipótese humana')
            note=tk.Text(right,height=2,width=20,wrap='word');note.pack(fill='x')
            history=self._a_label(right,'Selecione método e recorte para registrar decisão.')
            def decision(dec):
                o=occ[picker.current()];g,row,symbol=o
                text=note.get('1.0','end').strip()
                if not text:history.configure(text='Informe uma nota ou hipótese antes de registrar.');return
                try:
                    src,_=self.r9_open_image(row);m=method_table.selection();kind=m[0] if m else 'a investigar'
                    self.ledger.save(self.proj.namespace,row['id'],src,{**symbol,'metodo':kind,'estado_revisao':dec,'perfil_escopo':getattr(self,'r21_scope_id',None)},('Hipótese fonética' if kind=='phone' else 'Hipótese textual') if dec=='Aceitar para revisão' else 'Indeterminado',text)
                    note.delete('1.0','end');history.configure(text='Decisão registrada para revisão, não tradução confirmada.')
                except (ValueError,OSError,KeyError) as e:history.configure(text=str(e))
            decisions=ttk.Frame(right,style='WInner.TFrame');decisions.pack(fill='x')
            for title in ('Aceitar para revisão','Rejeitar','Manter aberto'):
                ttk.Button(decisions,text=title,command=lambda title=title:decision(title),style='WButton.TButton').pack(fill='x',pady=1)
        def run_and_update():
            self.dec_run()
            if self.dec_result:method_table.item('mono',values=('Substituição',f"p={self.dec_result['p']:.4f}",self.dec_result['estado']))
            else:method_table.item('mono',values=('Substituição','Sem resultado válido','Não confirmada'))
        for child in left.winfo_children():
            if isinstance(child,ttk.Button) and child.cget('text')=='Executar teste experimental':child.configure(command=run_and_update)
        self._a_btn(right,'Mesa experimental técnica',lambda:R11Views.decipher(self));self._a_btn(right,'Revisar transcrição e hipóteses',self.translation,True);self.dec_result=None
    def translation(self):
        if not self.safe_leave():return
        c=self.shell('Tradução e revisão — evidências','13');self.current_view='translation';left,mid,right=self._a_panels(c,(31,42,27),(2,))
        self.trans_items=runs(self.proj,page_ids=self.r21_scope_pages());self._a_label(left,'Página original e região',True);self.trans_canvas=self._a_canvas(left)
        self._a_label(mid,'Sequência original indexada — ordem do índice',True);strip=ttk.Frame(mid,style='WInner.TFrame');strip.pack(fill='x',pady=5)
        d=getattr(self,'last_decipher',None);self.trans_map={}
        if d and d['project']==self.proj.namespace:self.trans_map=dict(zip(d['run_ids'],d['result']['transcricao_experimental']))
        self.trans_table=self.r11_table(mid,('line','tokens','sub'),('Região','Grupos candidatos','Substituição experimental'),[100,130,140],height=8)
        def region_events(item):
            return [e for e in self.ledger.list(self.proj.namespace,item['page_id'],item['source_sha256']) if (e.get('symbol') or {}).get('id')==item['id']]
        filters=ttk.Frame(mid,style='WInner.TFrame');filters.pack(fill='x')
        filter_var=tk.StringVar(value='Todas')
        def reload_filter(*_):
            if getattr(self,'trans_hyp',None) is not None and self.trans_hyp.winfo_exists() and self.trans_hyp.get('1.0','end').strip():return
            for k in self.trans_table.get_children():self.trans_table.delete(k)
            for i,item in enumerate(self.trans_items):
                ev=region_events(item);status=(ev[-1].get('symbol') or {}).get('estado_revisao','Hipótese registrada') if ev else 'Em análise'
                mode=filter_var.get()
                if mode=='Em análise' and ev:continue
                if mode=='Com hipóteses' and not any(e['decision']=='Hipótese textual' for e in ev):continue
                if mode=='Desconhecido' and status!='Desconhecido':continue
                sub=self.trans_map.get(item['id'],'—')
                if d and d['run_sources'].get(item['id'])!=item['source_sha256']:sub='—'
                self.trans_table.insert('','end',iid=str(i),values=(item['id'],' '.join(item['tokens']),sub+' | '+status))
        for opt in ('Todas','Em análise','Com hipóteses','Desconhecido'):
            ttk.Radiobutton(filters,text=opt,value=opt,variable=filter_var,command=reload_filter).pack(side='left',padx=3)
        reload_filter()
        self._a_label(right,'Evidências da hipótese',True);self.trans_info=self._a_label(right,'Selecione uma região.')
        self._a_label(right,'Hipótese de leitura do usuário');self.trans_hyp=tk.Text(right,height=3,width=22,wrap='word');self.trans_hyp.pack(fill='x')
        self._a_btn(right,'Registrar hipótese separada',self.trans_save,True);self._a_btn(right,'Limpar rascunho',lambda:self.trans_hyp.delete('1.0','end'))
        self.trans_status=self._a_label(right,'Sem tradução confirmada automaticamente.');self.trans_history=self._a_label(right,'')
        alternatives=ttk.Frame(right,style='WCard.TFrame',padding=4);alternatives.pack(fill='x',pady=4)
        self._a_label(alternatives,'Alternativas e revisão',True);alt_list=tk.Listbox(alternatives,height=3,exportselection=False);alt_list.pack(fill='x')
        alt_status=self._a_label(alternatives,'Aguardando seleção.')
        def alt_refresh():
            alt_list.delete(0,'end');item=self.trans_selected
            if not item:return
            ev=region_events(item)
            alternatives._events=ev
            for e in ev:alt_list.insert('end',(e.get('symbol') or {}).get('estado_revisao',e['decision'])+' — '+e.get('note','')[:48])
            alt_status.configure(text=f'{len(ev)} registros; nenhuma hipótese promovida automaticamente.')
            iid=str(self.trans_items.index(item))
            if self.trans_table.exists(iid):
                values=list(self.trans_table.item(iid,'values'))
                sub=self.trans_map.get(item['id'],'—')
                if d and d['run_sources'].get(item['id'])!=item['source_sha256']:sub='—'
                label=(ev[-1].get('symbol') or {}).get('estado_revisao','Hipótese registrada') if ev else 'Em análise'
                values[2]=sub+' | '+label;self.trans_table.item(iid,values=values)
        def review_status(decision):
            item=self.trans_selected
            if not item:return
            chosen=alt_list.curselection();events=getattr(alternatives,'_events',[])
            base=events[chosen[0]] if chosen else None
            note=self.trans_hyp.get('1.0','end').strip()
            if not base and not note and decision!='Desconhecido':alt_status.configure(text='Escolha alternativa ou escreva nota.');return
            try:
                symbol={'id':item['id'],'box':item['box'],'label':'Sequência candidata','tokens':item['tokens'],'estado_revisao':decision,'hipotese_ref':base['id'] if base else None,'perfil_escopo':getattr(self,'r21_scope_id',None)}
                self.ledger.save(self.proj.namespace,item['page_id'],self.trans_source,symbol,'Indeterminado',note or (base.get('note','') if base else 'Marcado desconhecido pelo usuário.'))
                self.trans_hyp.delete('1.0','end');alt_refresh();alt_status.configure(text=f'{decision}: revisão registrada; tradução não confirmada.')
            except (ValueError,OSError,KeyError) as e:alt_status.configure(text=str(e))
        self._a_btn(alternatives,'Aceitar para revisão',lambda:review_status('Aceitar para revisão'))
        self._a_btn(alternatives,'Rejeitar hipótese',lambda:review_status('Rejeitada'))
        self._a_btn(alternatives,'Marcar desconhecido',lambda:review_status('Desconhecido'))
        for child in right.winfo_children():
            if isinstance(child,ttk.Button) and child.cget('text')=='Registrar hipótese separada':child.configure(command=lambda:(self.trans_save(),alt_refresh()))
        self._a_btn(right,'Mesa técnica original',lambda:self.native('mesa_traducao',True))
        self.trans_selected=None;self.trans_raw=None
        def selected(*_):
            self.trans_select();alt_refresh()
            for child in strip.winfo_children():child.destroy()
            if not self.trans_selected or self.trans_raw is None:return
            for token,box in list(zip(self.trans_selected['tokens'],self.trans_selected['boxes']))[:6]:
                f=ttk.Frame(strip,style='WCard.TFrame',padding=3);f.pack(side='left',padx=2)
                self._a_img(f,crop_at(self.trans_raw,box),(53,55));self._a_label(f,token[:12],wrap=60)
        self.trans_table.bind('<<TreeviewSelect>>',selected);self.trans_canvas.bind('<Configure>',lambda e:self.trans_draw())
        if self.trans_items:self.trans_table.selection_set('0');selected()
    def graph(self):
        if not self.safe_leave():return
        c=self.shell('Aprendizado e memória — grafo de ocorrências','14');self.current_view='graph';left,mid,right=self._a_panels(c,(22,51,27))
        occ=self._a_occ();self._a_label(left,'Filtros e navegação',True);self._a_label(left,'Fonte: '+str(getattr(self,'r21_title','Acervo')));groups=sorted(set(o[0] for o in occ))
        cb=ttk.Combobox(left,state='readonly',values=groups);cb.pack(fill='x')
        self._a_label(left,'Perfil ativo: escopo selecionado no cabeçalho.');self._a_label(left,'Legenda: tracejado = candidato. O histórico humano fica no inspector.')
        self._a_btn(left,'Mesa de ensino',self.teaching);self._a_btn(left,'Grafo técnico',lambda:R9Views.graph(self));self._a_btn(left,'Memória técnica',lambda:self.native('memoria'))
        self._a_label(mid,'Grafo de ocorrências candidatas',True);cv=self._a_canvas(mid)
        self._a_label(right,'Detalhe da associação',True);detail=ttk.Frame(right,style='WInner.TFrame');detail.pack(fill='both',expand=True)
        state={'items':[],'photos':[]}
        def select(o):
            for child in detail.winfo_children():child.destroy()
            self._a_label(detail,o[0]+' • '+o[1]['name'],True)
            try:self._a_img(detail,self._a_crop(o),(175,110))
            except (ValueError,OSError,KeyError) as e:self._a_label(detail,str(e))
            self._a_label(detail,'Ocorrência candidata. Vínculo de índice não é equivalência confirmada.');self._a_label(detail,self.r11_history_text(o[1]['id'],self.r9_open_image(o[1])[0],o[2]['id'],'Confirmar correspondência'))
            a=state['items'][0] if state['items'] else o
            if a==o:return
            note=tk.Text(detail,height=3,width=20);note.pack(fill='x')
            msg=self._a_label(detail,'Feedback humano separado.')
            def feedback(dec):
                try:self._a_feedback(a,o,dec,note.get('1.0','end').strip());msg.configure(text='Registro salvo. Nenhum peso alterado automaticamente.')
                except (ValueError,OSError,KeyError) as e:msg.configure(text=str(e))
            self._a_btn(detail,'Confirmar associação',lambda:feedback('Confirmar correspondência'),True)
            self._a_btn(detail,'Rejeitar associação',lambda:feedback('Rejeitar correspondência'))
            self._a_btn(detail,'Manter em dúvida',lambda:feedback('Indeterminado'))
        def draw(*_):
            cv.delete('all');state['photos']=[];items=[o for o in occ if o[0]==cb.get()];state['items']=items
            if not items:return
            import math
            w=max(360,cv.winfo_width());h=max(320,cv.winfo_height());center=(w/2,h/2);radius=min(w,h)*.34
            for i,o in enumerate(items[:9]):
                angle=2*math.pi*i/max(1,min(8,len(items)-1));x,y=center if i==0 else (center[0]+radius*math.cos(angle),center[1]+radius*math.sin(angle))
                if i:cv.create_line(*center,x,y,fill='#8ca6ce',dash=(4,4),width=2,tags='relation')
                tag='glyph'+str(i);cv.create_rectangle(x-49,y-44,x+49,y+44,fill=WHITE,outline=BLUE,tags=tag)
                try:
                    im=self._a_crop(o);im.thumbnail((75,56));ph=ImageTk.PhotoImage(im,master=cv);state['photos'].append(ph);cv.create_image(x,y-9,image=ph,tags=tag)
                except (ValueError,OSError,KeyError):pass
                cv.create_text(x,y+29,text=o[1]['name'][:17],font=('Segoe UI',8),fill=INK,tags=tag);cv.tag_bind(tag,'<Button-1>',lambda e,o=o:select(o))
            cv.tag_lower('relation');cv.create_text(w/2,h-10,text=f'{len(items)} ocorrências • até 9 exibidas • tracejado=candidata',fill=INK)
        cb.bind('<<ComboboxSelected>>',draw);cv.bind('<Configure>',draw)
        if groups:cb.current(0);draw();select(state['items'][min(1,len(state['items'])-1)])
