"""Six clear candidate workspaces backed by actual indexed evidence/native engines."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from PIL import Image,ImageTk
from collections import Counter
from pathlib import Path
import json,math
from .r11_linguistics import runs,sequence_summary,native_composition,native_graphic_profile,native_decipher
from .r10_docs import read_text,atomic
from .projeto_revisao import validbox,digest
TEXT='#182336';BLUE='#2960db';MUTED='#68758b';AMBER='#b58131';CARD='#ffffff'
class R11Views:
    def r11_split(self,c,width=290):
        body=ttk.Frame(c,style='W.TFrame');body.pack(fill='both',expand=True)
        main=ttk.Frame(body,style='W.TFrame');main.pack(side='left',fill='both',expand=True)
        side=self.inspector(body,width,12)
        return main,side
    def r11_table(self,parent,columns,labels,widths=None,height=10):
        frame=ttk.Frame(parent,style='W.TFrame');frame.pack(fill='both',expand=True)
        table=ttk.Treeview(frame,columns=columns,show='headings',height=height,style='W.Treeview')
        for i,(k,t) in enumerate(zip(columns,labels)):table.heading(k,text=t);table.column(k,width=(widths[i] if widths else 120),anchor='w')
        table.pack(side='left',fill='both',expand=True);v=ttk.Scrollbar(frame,orient='vertical',command=table.yview);v.pack(side='right',fill='y');table.configure(yscrollcommand=v.set)
        h=ttk.Scrollbar(parent,orient='horizontal',command=table.xview);h.pack(fill='x');table.configure(xscrollcommand=h.set);return table
    def r11_occ_picker(self,parent):
        occ=self.r9_occurrences();combo=ttk.Combobox(parent,state='readonly',values=[f'{g} • {r["name"]} • {s["id"]}' for g,r,s in occ]);combo.pack(fill='x',pady=6)
        if occ:combo.current(0)
        return occ,combo
    def composition(self):
        if not self.safe_leave():return
        c=self.shell('COMPOSIÇÕES & RAÍZES — COMPONENTES CANDIDATOS','08');self.current_view='composition';main,side=self.r11_split(c)
        self.comp_occ,self.comp_combo=self.r11_occ_picker(main)
        ttk.Button(main,text='Analisar componentes do recorte',style='WPrimary.TButton',command=self.comp_run).pack(anchor='w')
        self.comp_cards=ttk.Frame(main,style='W.TFrame');self.comp_cards.pack(fill='x',pady=8)
        ttk.Label(main,text='COMBINAÇÕES ADJACENTES NO ÍNDICE — não raízes linguísticas',style='WTitle.TLabel').pack(anchor='w',pady=5)
        self.comp_table=self.r11_table(main,('a','b','n','pages'),('Unidade A','Unidade B','Ocorrências','Páginas candidatas'),[150,150,95,150])
        ttk.Label(side,text='INSPEÇÃO DE COMPONENTES',style='WHead.TLabel').pack(anchor='w')
        self.comp_info=ttk.Label(side,text='Selecione a ocorrência e analise os tratamentos.',style='WMuted.TLabel',wraplength=260);self.comp_info.pack(anchor='w',pady=8)
        self.comp_json=tk.Text(side,height=14,width=30,wrap='word',bg='#f5f7fb');self.comp_json.pack(fill='both',expand=True,pady=6)
        ttk.Label(side,text='Partes conectadas e posição relativa são candidatas. Não equivalem a raiz, fonema ou tradução confirmada.',style='WMuted.TLabel',wraplength=260).pack(anchor='w')
        self.comp_summary=sequence_summary(runs(self.proj,page_ids=self.r21_scope_pages() if hasattr(self,'r21_scope_pages') else None),n=None)
        for r in self.comp_summary['transitions']:self.comp_table.insert('','end',values=(r['from'],r['to'],r['count'],len(r['pages'])))
    def comp_run(self):
        if not self.comp_occ:return
        try:
            occ=self.comp_occ[self.comp_combo.current()];src,crop=self.r9_occ_crop(occ);ms,d=native_composition(crop);self.comp_result=d
            for w in self.comp_cards.winfo_children():w.destroy()
            self.comp_photos=[]
            import numpy as np
            from PIL import ImageDraw
            variants=[('Recorte original',crop)]
            for name in ('contraste_relativo','iluminacao','adaptativo'):variants.append((name,Image.fromarray((255-ms[name]*255).astype('uint8'))))
            # Overlay only measured stable component boxes.
            annotated=crop.copy();draw=ImageDraw.Draw(annotated)
            for x in d['componentes_estaveis']:draw.rectangle(x['caixa'],outline=BLUE,width=2)
            variants.append(('Componentes estáveis',annotated))
            for i,(name,im) in enumerate(variants):
                im=im.copy();im.thumbnail((150,130));ph=ImageTk.PhotoImage(im);self.comp_photos.append(ph)
                card=ttk.Frame(self.comp_cards,padding=8,style='WCard.TFrame');card.pack(side='left',fill='x',expand=True,padx=3);ttk.Label(card,text=name,image=ph,compound='top',style='WCard.TLabel',wraplength=150).pack()
            self.comp_info.configure(text=f'{len(d["componentes_estaveis"])} componentes estáveis • {len(d["relacoes"])} relações posicionais candidatas. Origem {src["sha"][:12]}…')
            self.comp_json.delete('1.0','end');self.comp_json.insert('end',json.dumps({'componentes':d['componentes_estaveis'],'relações':d['relacoes'],'pronúncia':None,'significado':None},ensure_ascii=False,indent=2))
        except (OSError,ValueError,KeyError,TypeError) as e:self.r9_error(e)
    def repetitions(self):
        if not self.safe_leave():return
        c=self.shell('REPETIÇÕES ESPAÇADAS & PROBABILIDADE — ORDEM CANDIDATA','09');self.current_view='repetitions';main,side=self.r11_split(c)
        items=runs(self.proj,page_ids=self.r21_scope_pages() if hasattr(self,'r21_scope_pages') else None);self.rep_items=items;self.rep_result=sequence_summary(items,99);d=self.rep_result
        top=ttk.Frame(main,style='WCard.TFrame',padding=8);top.pack(fill='x')
        ttk.Label(top,text='Grupo na linha temporal',style='WCard.TLabel').pack(side='left')
        groups=sorted(d['gaps']);self.rep_group=ttk.Combobox(top,state='readonly',values=groups,width=18);self.rep_group.pack(side='left',padx=8)
        if groups:self.rep_group.current(0)
        self.rep_group.bind('<<ComboboxSelected>>',lambda e:self.rep_draw())
        self.rep_canvas=tk.Canvas(main,height=185,bg=CARD,highlightthickness=1,highlightbackground='#d8dde6');self.rep_canvas.pack(fill='x',pady=6);self.rep_canvas.bind('<Configure>',lambda e:self.rep_draw())
        ttk.Label(main,text='TRANSIÇÕES MARKOV — frequências condicionais observadas',style='WTitle.TLabel').pack(anchor='w',pady=6)
        self.rep_table=self.r11_table(main,('a','b','n','f','p'),('Origem','Destino','Contagem','Frequência cond.','Páginas'),[120,120,90,120,100])
        for x in d['transitions']:self.rep_table.insert('','end',values=(x['from'],x['to'],x['count'],f'{x["conditional_frequency"]:.3f}',len(x['pages'])))
        self.zipf=tk.Canvas(main,height=116,bg=CARD,highlightthickness=1,highlightbackground='#d8dde6');self.zipf.pack(fill='x',pady=5);self.zipf.bind('<Configure>',lambda e:self.rep_zipf())
        ttk.Label(side,text='MÉTRICAS OBSERVADAS',style='WHead.TLabel').pack(anchor='w')
        ttk.Label(side,text=f'{d["units"]} unidades • {d["groups"]} grupos\n{d["pairs"]} pares contíguos\nEntropia: {d["entropy_bits"]:.3f} bits',style='WCard.TLabel',wraplength=260).pack(anchor='w',pady=8)
        self.rep_status=ttk.Label(side,text=json.dumps(d['permutation'],ensure_ascii=False,indent=2),style='WMuted.TLabel',wraplength=260);self.rep_status.pack(anchor='w',pady=4)
        ttk.Label(side,text='Distâncias em ordem de faces candidatas. Controle permutado não demonstra língua, significado ou leitura. Lacunas interrompem sequências.',style='WMuted.TLabel',wraplength=260).pack(anchor='w',pady=8)
        self.rep_draw();self.rep_zipf()
    def rep_draw(self):
        if not getattr(self,'rep_result',None):return
        c=self.rep_canvas;c.delete('all');w=max(200,c.winfo_width());n=max(1,len(self.rows)-1)
        g=self.rep_group.get();d=self.rep_result['gaps'].get(g,{'pages':[],'intervals':[]});pos=d['pages']
        def x(i):return 25+i*(w-50)/n
        c.create_text(12,14,anchor='w',text=f'Intervalos entre faces candidatas • {g}',fill=TEXT)
        c.create_line(25,133,w-25,133,fill='#8fa2bf')
        for p in pos:c.create_oval(x(p)-3,130,x(p)+3,136,fill=BLUE,outline='');c.create_text(x(p),146,text=str(p+1),fill=MUTED,font=('Segoe UI',8))
        for a,b in zip(pos,pos[1:]):
            left,right=x(a),x(b);height=min(92,max(20,(right-left)*.55));c.create_arc(left,133-height,right,133+height,start=0,extent=180,style='arc',outline=BLUE,width=2)
            c.create_text((left+right)/2,128-height,text=str(b-a),fill=AMBER,font=('Segoe UI',8))
    def rep_zipf(self):
        if not getattr(self,'rep_result',None):return
        c=self.zipf;c.delete('all');w=max(120,c.winfo_width());rows=self.rep_result['zipf'];top=max([v for t,v in rows],default=1)
        c.create_text(10,12,anchor='w',text='Frequência por ordem (Zipf descritivo)',fill=TEXT)
        if rows:
            step=(w-30)/len(rows)
            for i,(t,v) in enumerate(rows):
                x=15+i*step;c.create_rectangle(x,98-68*v/top,x+max(1,step-2),98,fill=BLUE,outline='')
    def library_languages(self):
        if not self.safe_leave():return
        from .lingua import Biblioteca
        c=self.shell('BASE LÍNGUAS & CRUZAMENTO — CORPORA LOCAIS','10');self.current_view='library_languages';main,side=self.r11_split(c)
        self.lang_lib=Biblioteca(self.app.lab.base.parent/'CORPORA_R11');legacy=self.app.lab.base.parent/'linguas';self.lang_legacy=Biblioteca(legacy) if legacy.is_dir() else None;self.lang_runs=[r['tokens'] for r in runs(self.proj,page_ids=self.r21_scope_pages() if hasattr(self,'r21_scope_pages') else None)]
        ttk.Label(main,text='PERFIS DE FREQUÊNCIA — distâncias, não identificação',style='WTitle.TLabel').pack(anchor='w')
        self.lang_table=self.r11_table(main,('idioma','escrita','unidades','entropia','dist'),('Rótulo do corpus','Escrita','Unidades','Entropia (bits)','Distância'),[170,120,90,115,110])
        self.lang_chart=tk.Canvas(main,height=150,bg=CARD,highlightthickness=1,highlightbackground='#d8dde6');self.lang_chart.pack(fill='x',pady=6)
        ttk.Label(side,text='IMPORTAR CORPUS TEXTUAL',style='WHead.TLabel',wraplength=250).pack(anchor='w')
        self.lang_fields={}
        for k in ('idioma','escrita','fonte','licença'):
            ttk.Label(side,text=k,style='WCard.TLabel').pack(anchor='w',pady=(6,2));entry=ttk.Entry(side);entry.pack(fill='x');self.lang_fields[k]=entry
        ttk.Button(side,text='Selecionar texto UTF-8',style='WButton.TButton',command=self.lang_import).pack(fill='x',pady=8)
        ttk.Button(side,text='Comparar frequências',style='WPrimary.TButton',command=self.lang_compare).pack(fill='x',pady=3)
        self.lang_status=ttk.Label(side,text='Metadados inseridos pelo usuário, perfis persistidos separadamente. Nenhuma classificação automática.',style='WMuted.TLabel',wraplength=260);self.lang_status.pack(anchor='w',pady=8)
        self.lang_refresh()
    def lang_import(self):
        f=filedialog.askopenfilename(parent=self.app,title='Selecionar corpus UTF-8 autorizado',filetypes=[('Texto','*.txt *.md')])
        if f:
            try:
                v={k:w.get() for k,w in self.lang_fields.items()};self.lang_last=self.lang_lib.importar(f,v['idioma'],v['escrita'],v['fonte'],v['licença']);self.lang_status.configure(text='Perfil local salvo • SHA '+self.lang_last['sha256'][:12]+'…');self.lang_refresh()
            except (ValueError,OSError,KeyError) as e:self.r9_error(e)
    def lang_refresh(self,result=None):
        for i in self.lang_table.get_children():self.lang_table.delete(i)
        rows=self.lang_lib.listar()+(self.lang_legacy.listar() if self.lang_legacy else [])
        unique={}
        for x in rows:unique[(x['sha256'],x['idioma'],x['escrita'],x['fonte'])]=x
        rows=list(unique.values());self.lang_rows=rows
        for i,r in enumerate(rows):
            # Match by explicit corpus metadata, not a claimed language classification.
            ds=[x['distancia'] for x in (result or []) if x['idioma']==r['idioma'] and x['escrita']==r['escrita'] and x['fonte']==r['fonte'] and x.get('sha256')==r['sha256']]
            self.lang_table.insert('','end',values=(r['idioma'],r['escrita'],r['perfil']['unidades'],f'{r["perfil"]["entropia"]:.3f}',f'{ds[0]:.4f}' if len(ds)==1 else '—'))
        if result is not None:
            c=self.lang_chart;c.delete('all');w=max(300,c.winfo_width());c.create_text(12,12,anchor='w',text='Distância de frequências: cinco primeiros (tabela: todos)',fill=TEXT)
            for i,r in enumerate(result[:5]):
                y=32+i*24;c.create_text(10,y+8,anchor='w',text=r['idioma'][:20],fill=TEXT);c.create_rectangle(135,y,135+(w-160)*r['distancia'],y+16,fill=BLUE,outline='')
    def lang_compare(self):
        try:
            from .lingua import perfil
            q=perfil(self.lang_runs)
            # identical native metric; include existing profiles without importing or recalculating their corpus.
            self.lang_result=[{'idioma':r['idioma'],'escrita':r['escrita'],'fonte':r['fonte'],'distancia':sum(abs(a-b) for a,b in zip(q['faixas'],r['perfil']['faixas']))/2,'sha256':r['sha256']} for r in self.lang_rows]
            self.lang_result.sort(key=lambda r:r['distancia']);self.lang_refresh(self.lang_result)
            self.lang_status.configure(text=f'{len(self.lang_result)} perfis comparados. Mede distribuição de unidades, não fonética, idioma ou significado.')
        except (ValueError,OSError) as e:self.lang_status.configure(text=str(e))

    def sung_language(self):
        if not self.safe_leave():return
        c=self.shell('LÍNGUA CANTADA — PERFIL GRÁFICO E HIPÓTESE FONÉTICA','11');self.current_view='sung_language';main,side=self.r11_split(c)
        self.phone_occ,self.phone_combo=self.r11_occ_picker(main)
        ttk.Button(main,text='Analisar perfil gráfico',style='WPrimary.TButton',command=self.phone_run).pack(anchor='w')
        upper=ttk.Frame(main,style='WCard.TFrame',padding=12);upper.pack(fill='both',expand=True,pady=7)
        ttk.Label(upper,text='RECORTE & ORIENTAÇÕES DO ESQUELETO',style='WHead.TLabel').pack(anchor='w')
        self.phone_crop=ttk.Label(upper,text='Selecione um recorte',style='WCard.TLabel');self.phone_crop.pack(pady=12)
        self.phone_chart=tk.Canvas(upper,height=230,bg=CARD,highlightthickness=0);self.phone_chart.pack(fill='both',expand=True);self.phone_chart.bind('<Configure>',lambda e:self.phone_draw())
        ttk.Label(main,text='Sem curva sonora ou duração medida: a imagem não contém áudio.',style='WMuted.TLabel').pack(anchor='w')
        ttk.Label(side,text='PERFIL GRÁFICO EXPERIMENTAL',style='WHead.TLabel',wraplength=260).pack(anchor='w')
        self.phone_info=ttk.Label(side,text='Aguardando análise',style='WMuted.TLabel',wraplength=255);self.phone_info.pack(anchor='w',pady=8)
        ttk.Label(side,text='Hipótese fonética informada pelo usuário (não inferida)',style='WCard.TLabel',wraplength=250).pack(anchor='w')
        self.phone_hyp=tk.Entry(side);self.phone_hyp.pack(fill='x',pady=6)
        ttk.Button(side,text='Registrar hipótese',style='WPrimary.TButton',command=self.phone_save).pack(fill='x')
        self.phone_status=ttk.Label(side,text='Síntese IPA/eSpeak e cadência cantada não disponíveis neste runtime. Nenhum som foi reconstruído.',style='WMuted.TLabel',wraplength=260);self.phone_status.pack(anchor='w',pady=12)
        self.phone_history=ttk.Label(side,text='',style='WMuted.TLabel',wraplength=260);self.phone_history.pack(anchor='w',pady=4)
        self.phone_result=None
    def r11_history_text(self,page,source,symbol,decision):
        events=[x for x in self.ledger.list(self.proj.namespace,page,source['sha']) if x['decision']==decision and (x.get('symbol') or {}).get('id')==symbol]
        return f'{len(events)} hipótese(s) preservada(s). Última: '+events[-1]['note'] if events else 'Nenhuma hipótese registrada neste recorte.'
    def phone_run(self):
        if not self.phone_occ:return
        if self.phone_hyp.get().strip():self.phone_status.configure(text='Registre ou limpe a hipótese antes de trocar o recorte.');return
        try:
            self.phone_selected=self.phone_occ[self.phone_combo.current()];self.phone_source,crop=self.r9_occ_crop(self.phone_selected);d=native_graphic_profile(crop);self.phone_result=d
            c=crop.copy();scale=min(225/max(c.width,1),160/max(c.height,1));c=c.resize((max(1,round(c.width*scale)),max(1,round(c.height*scale))),Image.Resampling.NEAREST);self.phone_photo=ImageTk.PhotoImage(c);self.phone_crop.configure(image=self.phone_photo,text='')
            info=d['consenso'];self.phone_info.configure(text=f'Pixels do esqueleto: {info["pixels_esqueleto"]}\nComponentes: {info["componentes"]}\nLacunas: {info["lacunas"]}\nExtremidades: {info["extremidades"]}\nJunções: {info["juncoes"]}\nAlertas: '+(', '.join(d['alertas']) or 'nenhum no perfil'))
            self.phone_draw()
            _,row,s=self.phone_selected
            self.phone_history.configure(text=self.r11_history_text(row['id'],self.phone_source,s['id'],'Hipótese fonética'))
        except (OSError,ValueError,TypeError,KeyError) as e:self.r9_error(e)
    def phone_draw(self):
        if not getattr(self,'phone_result',None):return
        c=self.phone_chart;c.delete('all');w=max(320,c.winfo_width());hh=max(150,c.winfo_height())
        vals=self.phone_result['consenso']['orientacao_axial'];c.create_text(15,15,anchor='w',text='Orientação axial da geometria (não tempo ou frequência acústica)',fill=TEXT)
        for i,(label,v) in enumerate(zip(('0°','45°','90°','135°'),vals)):
            x=70+i*(w-120)/4;top=hh-55-(hh-95)*v;c.create_rectangle(x,top,x+45,hh-55,fill=BLUE,outline='');c.create_text(x+22,top-10,text=f'{v:.3f}',fill=TEXT);c.create_text(x+22,hh-38,text=label,fill=MUTED)
    def phone_save(self):
        if not self.phone_result or not self.phone_hyp.get().strip():return
        try:
            _,row,s=self.phone_selected
            self.phone_last=self.ledger.save(self.proj.namespace,row['id'],self.phone_source,s,'Hipótese fonética',self.phone_hyp.get().strip());self.phone_hyp.delete(0,'end')
            self.phone_status.configure(text='Hipótese separada, sem pronúncia confirmada nem síntese de áudio.');self.phone_history.configure(text=self.r11_history_text(row['id'],self.phone_source,s['id'],'Hipótese fonética'))
        except (ValueError,OSError) as e:self.r9_error(e)
    def decipher(self):
        if not self.safe_leave():return
        c=self.shell('DECIFRAÇÃO EXPERIMENTAL — SUBSTITUIÇÃO MONOALFABÉTICA','12');self.current_view='decipher';main,side=self.r11_split(c)
        ttk.Label(main,text='MAPEAMENTO PROPOSTO — SEM CONFIRMAÇÃO LINGUÍSTICA',style='WTitle.TLabel').pack(anchor='w')
        self.dec_table=self.r11_table(main,('glyph','letter'),('Grupo candidato','Unidade de referência experimental'),[180,260],height=8)
        ttk.Label(main,text='TRANSCRIÇÃO EXPERIMENTAL • saída do modelo, não tradução',style='WTitle.TLabel').pack(anchor='w',pady=5)
        self.dec_text=tk.Text(main,height=9,wrap='word',bg='#f5f7fb');self.dec_text.pack(fill='both',expand=True)
        ttk.Label(side,text='CORPUS DE REFERÊNCIA',style='WHead.TLabel').pack(anchor='w')
        self.dec_corpus=None;self.dec_corpus_label=ttk.Label(side,text='Nenhuma referência selecionada',style='WMuted.TLabel',wraplength=260);self.dec_corpus_label.pack(anchor='w',pady=8)
        ttk.Button(side,text='Selecionar texto',style='WButton.TButton',command=self.dec_import).pack(fill='x')
        self.dec_steps=ttk.Combobox(side,state='readonly',values=('100','300','1000','3000','10000','20000'));self.dec_steps.current(1)
        ttk.Label(side,text='Passos reais do annealing',style='WCard.TLabel').pack(anchor='w',pady=(8,1));self.dec_steps.pack(fill='x')
        ttk.Label(side,text='Faixa de faces candidatas (1…N)',style='WCard.TLabel').pack(anchor='w',pady=(8,2))
        fr=ttk.Frame(side,style='WInner.TFrame');fr.pack(fill='x')
        self.dec_first=ttk.Entry(fr,width=7);self.dec_first.insert(0,'1');self.dec_first.pack(side='left');self.dec_last=ttk.Entry(fr,width=7);self.dec_last.insert(0,str(len(self.rows)));self.dec_last.pack(side='left',padx=8)
        ttk.Label(side,text='Pistas opcionais grupo=caractere (uma por linha)',style='WCard.TLabel',wraplength=255).pack(anchor='w',pady=5)
        self.dec_hints=tk.Text(side,height=3,width=25,bg='#f5f7fb');self.dec_hints.pack(fill='x')
        ttk.Button(side,text='Executar teste experimental',style='WPrimary.TButton',command=self.dec_run).pack(fill='x',pady=8)
        self.dec_status=ttk.Label(side,text='O motor existente usa validação separada e 199 permutações. Não é tradutor; tamanho de amostra e inventário são requisitos científicos.',style='WMuted.TLabel',wraplength=260);self.dec_status.pack(anchor='w')
        self.dec_result=None
    def dec_reset(self):
        self.dec_result=None;self.last_decipher=None
        for i in self.dec_table.get_children():self.dec_table.delete(i)
        self.dec_text.delete('1.0','end')
    def dec_import(self):
        f=filedialog.askopenfilename(parent=self.app,title='Selecionar corpus de referência autorizado',filetypes=[('Texto UTF-8','*.txt *.md')])
        if f:
            self.dec_corpus=None;self.dec_reset();self.dec_corpus_label.configure(text='Nenhuma referência válida')
            try:self.dec_corpus=read_text(f);self.dec_corpus_label.configure(text=self.dec_corpus['source_name']+' • '+str(len(self.dec_corpus['text']))+' caracteres')
            except (ValueError,OSError) as e:self.dec_status.configure(text=str(e))
    def dec_run(self):
        self.dec_reset()
        if not self.dec_corpus:self.dec_status.configure(text='Selecione uma referência textual.');return
        try:
            first=int(self.dec_first.get());last=int(self.dec_last.get())
            if not 1<=first<=last<=len(self.rows):raise ValueError('Faixa de faces inválida')
            hints={}
            for l in self.dec_hints.get('1.0','end').splitlines():
                if not l.strip():continue
                g,v=l.split('=',1);g=g.strip();v=v.strip()
                if not g or len(v)!=1:raise ValueError('Pista deve ser grupo=um caractere')
                hints[g]=v
            items=runs(self.proj,first-1,last,page_ids=self.r21_scope_pages() if hasattr(self,'r21_scope_pages') else None);self.last_decipher=None;self.dec_result=None
            self.dec_status.configure(text='Executando o modelo experimental…');self.app.update_idletasks()
            d=native_decipher(items,self.dec_corpus['text'],int(self.dec_steps.get()),hints);self.dec_result=d
            self.last_decipher={'project':self.proj.namespace,'result':d,'run_ids':d['source_runs'],'input_sha':self.dec_corpus['source_sha256'],'run_sources':{r['id']:r['source_sha256'] for r in items}}
            for i in self.dec_table.get_children():self.dec_table.delete(i)
            for k,v in d['mapa'].items():self.dec_table.insert('','end',values=(k,v))
            self.dec_text.delete('1.0','end');self.dec_text.insert('end','\n'.join(d['transcricao_experimental']))
            self.dec_status.configure(text=f'{d["estado"]}\nTreino {d["treino"]:.4f} | validação {d["validacao"]:.4f}\np experimental {d["p"]:.4f}, {d["permutacoes"]} permutações\nConfirmado: não.')
        except (ValueError,OSError,KeyError,TypeError) as e:self.dec_status.configure(text=str(e))
    def translation(self):
        if not self.safe_leave():return
        c=self.shell('TRADUÇÃO PROBABILÍSTICA & TRANSCRIÇÃO — EVIDÊNCIAS','13');self.current_view='translation';main,side=self.r11_split(c)
        self.trans_items=runs(self.proj,page_ids=self.r21_scope_pages() if hasattr(self,'r21_scope_pages') else None)
        pair=ttk.Panedwindow(main,orient='horizontal');pair.pack(fill='both',expand=True)
        a=ttk.Frame(pair,style='WCard.TFrame',padding=8);b=ttk.Frame(pair,style='WCard.TFrame',padding=8);pair.add(a,weight=4);pair.add(b,weight=6)
        ttk.Label(a,text='ORIGEM E REGIÃO',style='WHead.TLabel').pack(anchor='w')
        self.trans_canvas=tk.Canvas(a,bg='#e8edf4',highlightthickness=0);self.trans_canvas.pack(fill='both',expand=True)
        ttk.Label(b,text='ALINHAMENTO DE SEQUÊNCIAS',style='WHead.TLabel').pack(anchor='w')
        self.trans_table=self.r11_table(b,('line','tokens','sub'),('Região','Grupos candidatos','Substituição experimental'),[100,180,170],height=10)
        d=getattr(self,'last_decipher',None);self.trans_map={}
        if d and d['project']==self.proj.namespace:
            self.trans_map=dict(zip(d['run_ids'],d['result']['transcricao_experimental']))
        for i,item in enumerate(self.trans_items):
            sub=self.trans_map.get(item['id'],'—')
            if d and d['run_sources'].get(item['id'])!=item['source_sha256']:sub='—'
            self.trans_table.insert('', 'end',iid=str(i),values=(item['id'],' '.join(item['tokens']),sub))
        self.trans_table.bind('<<TreeviewSelect>>',lambda e:self.trans_select())
        ttk.Label(side,text='JUSTIFICATIVA & HIPÓTESE',style='WHead.TLabel',wraplength=260).pack(anchor='w')
        self.trans_info=ttk.Label(side,text='Nenhuma tradução automática comprovada. Selecione a linha.',style='WMuted.TLabel',wraplength=260);self.trans_info.pack(anchor='w',pady=8)
        ttk.Label(side,text='Hipótese de leitura/tradução do usuário',style='WCard.TLabel',wraplength=255).pack(anchor='w')
        self.trans_hyp=tk.Text(side,height=6,width=26,wrap='word',bg='#f5f7fb');self.trans_hyp.pack(fill='x',pady=5)
        ttk.Button(side,text='Registrar hipótese separada',style='WPrimary.TButton',command=self.trans_save).pack(fill='x',pady=5)
        ttk.Button(side,text='Limpar rascunho',style='WButton.TButton',command=lambda:self.trans_hyp.delete('1.0','end')).pack(fill='x')
        ttk.Button(side,text='Mesa técnica original',style='WButton.TButton',command=lambda:self.native('mesa_traducao',True)).pack(fill='x',pady=4)
        self.trans_status=ttk.Label(side,text='Sem probabilidades ou alternativas inventadas. Substituição experimental só aparece se calculada para a mesma região e SHA.',style='WMuted.TLabel',wraplength=260);self.trans_status.pack(anchor='w',pady=8)
        self.trans_history=ttk.Label(side,text='',style='WMuted.TLabel',wraplength=260);self.trans_history.pack(anchor='w',pady=4)
        self.trans_selected=None;self.trans_raw=None
        self.trans_canvas.bind('<Configure>',lambda e:self.trans_draw())
        if self.trans_items:self.trans_table.selection_set('0');self.trans_select()
    def trans_select(self):
        ids=self.trans_table.selection()
        if not ids:return
        if self.trans_hyp.get('1.0','end').strip():
            if self.trans_selected in self.trans_items:self.trans_table.selection_set(str(self.trans_items.index(self.trans_selected)))
            self.trans_status.configure(text='Registre ou limpe o rascunho antes de trocar de região.');return
        try:
            item=self.trans_items[int(ids[0])];row=self.rows[item['page_index']];self.trans_source,self.trans_raw=self.r9_open_image(row);self.trans_selected=item
            self.trans_info.configure(text=row['name']+'\nSHA '+item['source_sha256'][:12]+'…\nGrupos: '+' '.join(item['tokens']))
            self.trans_draw()
            self.trans_history.configure(text=self.r11_history_text(item['page_id'],self.trans_source,item['id'],'Hipótese textual'))
        except (OSError,ValueError,KeyError) as e:self.trans_status.configure(text=str(e))
    def trans_draw(self):
        if self.trans_raw is None or not self.trans_selected:return
        ox,oy,w,h=self.r9_canvas_image(self.trans_canvas,self.trans_raw);b=self.trans_selected['box'];self.trans_canvas.create_rectangle(ox+b[0]*w,oy+b[1]*h,ox+b[2]*w,oy+b[3]*h,outline=BLUE,width=3)
    def trans_save(self):
        if not self.trans_selected or not self.trans_hyp.get('1.0','end').strip():return
        item=self.trans_selected;s={'id':item['id'],'box':item['box'],'label':'Sequência candidata','tokens':item['tokens']}
        try:
            self.trans_last=self.ledger.save(self.proj.namespace,item['page_id'],self.trans_source,s,'Hipótese textual',self.trans_hyp.get('1.0','end').strip());self.trans_hyp.delete('1.0','end');self.trans_status.configure(text='Hipótese registrada • não confirmada nem promovida a tradução.');self.trans_history.configure(text=self.r11_history_text(item['page_id'],self.trans_source,item['id'],'Hipótese textual'))
        except (ValueError,OSError) as e:self.r9_error(e)
