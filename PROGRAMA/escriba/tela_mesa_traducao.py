"""Interface de investigação colaborativa em uma única imagem."""
import tkinter as tk
from tkinter import ttk, filedialog, simpledialog, messagebox
from pathlib import Path
import shutil, hashlib
from PIL import Image, ImageTk
import cv2
from .mesa_traducao import Mesa, TIPOS, comparar
from . import mesa_investigacao as inv

class Janela(tk.Toplevel):
    def __init__(self,parent,pasta,fonte):
        super().__init__(parent);self.title('Escriba • Mesa de tradução colaborativa');self.geometry('1200x800');self.minsize(850,560)
        self.m=Mesa(pasta,fonte);self.z=1.;self.sel=None;self.start=None;self.points=[];self.photo=None
        self.ancora=None;self.tipo=tk.StringVar(value='indefinido');self.forma=tk.StringVar(value='oval');self.modo=tk.StringVar(value='Marcar');self.human=tk.BooleanVar(value=True);self.auto=tk.BooleanVar(value=True)
        header=ttk.Frame(self,padding=8);header.pack(fill='x')
        ttk.Label(header,text='MESA DE TRADUÇÃO',font=('Arial',16,'bold')).pack(side='left')
        self.label=ttk.Label(header,text=self.m.dados['rotulo']);self.label.pack(side='left',padx=12)
        ttk.Button(header,text='Identificar face',command=self.rotulo).pack(side='right')
        ttk.Button(header,text='Língua / OCR',command=self.lingua).pack(side='right',padx=4)
        from .frameless import install
        install(self,header,tuple(x for x in header.winfo_children() if isinstance(x,ttk.Label)),compact=True)
        tools=ttk.Frame(self,padding=(8,3));tools.pack(fill='x')
        for v,vals,w in [(self.modo,['Marcar','Selecionar','Corrigir traço','Ajustar contorno'],16),(self.tipo,TIPOS,12),(self.forma,['oval','retângulo'],10)]:ttk.Combobox(tools,textvariable=v,values=vals,state='readonly',width=w).pack(side='left',padx=2)
        for text,fn in [('−',lambda:self.zoom(.8)),('+',lambda:self.zoom(1.25)),('Escanear página',lambda:self.scan(False)),('Escanear seleção',lambda:self.scan(True))]:ttk.Button(tools,text=text,command=fn).pack(side='left',padx=2)
        ttk.Checkbutton(tools,text='Humano',variable=self.human,command=self.render).pack(side='left');ttk.Checkbutton(tools,text='Programa',variable=self.auto,command=self.render).pack(side='left')
        workbar=ttk.Frame(self,padding=(8,3));workbar.pack(fill='x')
        for t,f in [('Analisar página',lambda:self.analisar(False)),('Analisar seleção',lambda:self.analisar(True)),('Contexto da página',self.contextos),('Qualificar marca',self.qualificar),('Fixar comparação A',self.fixar),('Relacionar A ↔ B',self.relacionar),('Notação gráfica',self.notacao)]:ttk.Button(workbar,text=t,command=f).pack(side='left',padx=2)
        pane=ttk.Panedwindow(self,orient='horizontal');pane.pack(fill='both',expand=True,padx=8,pady=5)
        area=ttk.Frame(pane);pane.add(area,weight=3);area.rowconfigure(0,weight=1);area.columnconfigure(0,weight=1)
        self.canvas=tk.Canvas(area,bg='#cbd2dc',highlightthickness=0);self.canvas.grid(row=0,column=0,sticky='nsew')
        sy=ttk.Scrollbar(area,orient='vertical',command=self.canvas.yview);sy.grid(row=0,column=1,sticky='ns');sx=ttk.Scrollbar(area,orient='horizontal',command=self.canvas.xview);sx.grid(row=1,column=0,sticky='ew');self.canvas.configure(yscrollcommand=sy.set,xscrollcommand=sx.set)
        self.canvas.bind('<ButtonPress-1>',self.down);self.canvas.bind('<B1-Motion>',self.move);self.canvas.bind('<ButtonRelease-1>',self.up)
        side=ttk.Frame(pane,padding=6);pane.add(side,weight=2)
        ttk.Label(side,text='Comparação humano × programa',font=('Arial',12,'bold')).pack(anchor='w')
        self.summary=ttk.Label(side,wraplength=350);self.summary.pack(fill='x')
        self.lst=tk.Listbox(side,height=12,exportselection=False);self.lst.pack(fill='both',expand=True);self.lst.bind('<<ListboxSelect>>',self.pick)
        r=ttk.Frame(side);r.pack(fill='x')
        for i,(t,f) in enumerate([('Aceitar',lambda:self.revisar(True)),('Rejeitar',lambda:self.revisar(False)),('Reclassificar',self.reclassificar),('Excluir marca',self.excluir),('Guardar exemplo (opcional)',lambda:self.ensinar(False)),('Guardar traço (opcional)',lambda:self.ensinar(True)),('Limpar traços',self.limpar),('Zoom na marca',self.foco)]):ttk.Button(r,text=t,command=f).grid(row=i//2,column=i%2,sticky='ew',padx=1,pady=1)
        r.columnconfigure(0,weight=1);r.columnconfigure(1,weight=1)
        ttk.Label(side,text='Hipóteses e evidências',font=('Arial',12,'bold')).pack(anchor='w',pady=(8,2))
        self.hlist=tk.Listbox(side,height=5,exportselection=False);self.hlist.pack(fill='both',expand=True)
        hbar=ttk.Frame(side);hbar.pack(fill='x');ttk.Button(hbar,text='Nova hipótese',command=self.hipotese).pack(side='left');ttk.Button(hbar,text='Revisar hipótese',command=self.revhip).pack(side='left');ttk.Button(hbar,text='Detalhes',command=self.detalhe).pack(side='left')
        ttk.Button(side,text='Investigar hipóteses semelhantes',command=self.investigar_hipoteses).pack(fill='x')
        self.status=ttk.Label(self,padding=6,text='Rosa: humano • Azul: programa • Dourado: traço corrigido. Marque ou escaneie a imagem.');self.status.pack(fill='x')
        self.refresh()
    def safe(self,fn):
        try:return fn()
        except Exception as e:messagebox.showerror('Mesa de tradução',str(e),parent=self)
    def refresh(self):
        d=self.m.dados;c=comparar(d['humanas'],d['auto']);self.summary.configure(text=f"Coincidências de região: {len(c['pares'])} (categorias iguais: {sum(p['tipo_igual'] for p in c['pares'])})\nSó humano: {len(c['so_humano'])} • Só programa: {len(c['so_programa'])} • Exemplos: {len(self.m.exemplos())}")
        self.lst.delete(0,'end');self.ids=[]
        for r in d['humanas']+d['auto']:
            if r['estado']=='excluída':continue
            h=r['id'].startswith('h_');s=r.get('sugestao');nota=(' → '+str(s['tipo'] or 'ambíguo')) if s else ''
            if r.get('metodo'):nota+=' | '+r['metodo']
            if r.get('funcao_candidata'):nota+=' | '+r['funcao_candidata']
            prefix='Só humano' if r['id'] in c['so_humano'] else 'Só programa' if r['id'] in c['so_programa'] else 'Revisão/pareado'
            self.ids.append(r['id']);self.lst.insert('end',f"{'H' if h else 'A'} | {r['tipo']}{nota} | {r.get('certeza','não sei')} | {r['estado']} | {prefix}")
            self.lst.itemconfig('end',fg='#9c3c68' if h else '#245f97')
        if self.sel in self.ids:self.lst.selection_set(self.ids.index(self.sel));self.lst.see(self.ids.index(self.sel))
        self.hlist.delete(0,'end');self.hids=[]
        for i,h in enumerate(d['hipoteses']):
            if self.sel and h['regiao']!=self.sel:continue
            self.hids.append(i);self.hlist.insert('end',f"{h['tipo']} | {h['estado']} | {h['texto']}")
        self.render()
    def render(self):
        im=self.m.im;h,w=im.shape[:2];s=min(1,850/w,1050/h)*self.z;self.W=max(1,round(w*s));self.H=max(1,round(h*s));self.canvas.delete('all')
        if self.W*self.H>12_000_000:self.z/=1.25;return self.render()
        arr=cv2.resize(im,(self.W,self.H),interpolation=cv2.INTER_AREA if s<1 else cv2.INTER_LINEAR);self.photo=ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(arr,cv2.COLOR_BGR2RGB)));self.canvas.create_image(0,0,anchor='nw',image=self.photo);self.canvas.configure(scrollregion=(0,0,self.W,self.H))
        for r in self.m.dados['auto']+self.m.dados['humanas']:
            h=r['id'].startswith('h_')
            if r['estado'] in ('excluída','rejeitada') or (h and not self.human.get()) or (not h and not self.auto.get()):continue
            x,y,X,Y=r['caixa'];coords=(x*self.W,y*self.H,X*self.W,Y*self.H);color='#b23a75' if h else '#2574bb';width=3 if self.sel==r['id'] else 1
            fn=self.canvas.create_oval if r.get('forma')=='oval' else self.canvas.create_rectangle;fn(*coords,outline=color,width=width,dash=() if h else (4,3))
            for t in r.get('tracos',[]):self.canvas.create_line(*[v for p in t for v in (p[0]*self.W,p[1]*self.H)],fill='#d5a329',width=2)
    def xy(self,e):return (min(1,max(0,self.canvas.canvasx(e.x)/self.W)),min(1,max(0,self.canvas.canvasy(e.y)/self.H)))
    def down(self,e):
        self.start=self.xy(e);self.points=[self.start]
        if self.modo.get()=='Selecionar':
            x,y=self.start;rs=[r for r in self.m.dados['humanas']+self.m.dados['auto'] if r['estado'] not in ('excluída','rejeitada') and (self.human.get() if r['id'].startswith('h_') else self.auto.get()) and r['caixa'][0]<=x<=r['caixa'][2] and r['caixa'][1]<=y<=r['caixa'][3]]
            if rs:self.sel=min(rs,key=lambda r:(r['caixa'][2]-r['caixa'][0])*(r['caixa'][3]-r['caixa'][1]))['id'];self.refresh()
    def move(self,e):
        if self.start is None:return
        p=self.xy(e);self.canvas.delete('temp');x,y=self.start
        if self.modo.get() in ('Marcar','Ajustar contorno'):
            fn=self.canvas.create_oval if self.forma.get()=='oval' else self.canvas.create_rectangle;fn(x*self.W,y*self.H,p[0]*self.W,p[1]*self.H,outline='#b23a75',width=2,tags='temp')
        elif self.modo.get()=='Corrigir traço':
            self.points.append(p);self.canvas.create_line(*[v for q in self.points for v in (q[0]*self.W,q[1]*self.H)],fill='#d5a329',width=2,tags='temp')
    def up(self,e):
        if self.start is None:return
        p=self.xy(e);x,y=self.start;self.canvas.delete('temp');self.start=None
        def work():
            if self.modo.get()=='Marcar' and abs(x-p[0])*self.W>5 and abs(y-p[1])*self.H>5:self.sel=self.m.marcar([min(x,p[0]),min(y,p[1]),max(x,p[0]),max(y,p[1])],self.tipo.get(),self.forma.get())['id']
            elif self.modo.get()=='Ajustar contorno' and abs(x-p[0])*self.W>5 and abs(y-p[1])*self.H>5:
                r=self.m.get(self.need());inv.qualificar(self.m,r['id'],r.get('certeza','não sei'),'contorno ajustado', [min(x,p[0]),min(y,p[1]),max(x,p[0]),max(y,p[1])])
            elif self.modo.get()=='Corrigir traço':self.m.traco(self.need(),self.points+[p])
            self.refresh()
        self.safe(work)
    def need(self):
        if not self.sel:raise ValueError('Selecione uma região')
        return self.sel
    def pick(self,e=None):
        if self.lst.curselection():self.sel=self.ids[self.lst.curselection()[0]];self.refresh()
    def zoom(self,f):self.z=max(.3,min(5,self.z*f));self.render()
    def foco(self):
        def work():
            x,y,X,Y=self.m.get(self.need())['caixa'];self.z=min(5,max(1,.75/max(X-x,Y-y)));self.render();self.update_idletasks();self.canvas.xview_moveto(max(0,(x+X)/2-self.canvas.winfo_width()/2/self.W));self.canvas.yview_moveto(max(0,(y+Y)/2-self.canvas.winfo_height()/2/self.H))
        self.safe(work)
    def scan(self,local):
        def work():
            self.status.configure(text='Escaneando candidatos gráficos...');self.update_idletasks();b=self.m.get(self.need())['caixa'] if local else (0,0,1,1);self.m.scan(b);self.refresh();self.status.configure(text='Varredura concluída. Em faixas largas, agrupamentos alternativos aparecem como faixa:tratamento. Revise antes de aceitar.')
        self.safe(work)
    def revisar(self,yes):
        def work():
            r=self.m.revisar(self.need(),yes,self.tipo.get());self.sel=r['id'] if r else None;self.refresh()
        self.safe(work)
    def reclassificar(self):
        def work():
            r=self.m.get(self.need())
            if not r['id'].startswith('h_'):raise ValueError('Aceite o candidato antes de reclassificar')
            self.m.reclassificar(r['id'],self.tipo.get());self.refresh()
        self.safe(work)
    def excluir(self):
        def work():
            r=self.m.get(self.need())
            if not r['id'].startswith('h_'):raise ValueError('Use Rejeitar para candidatos automáticos')
            self.m.excluir(r['id']);self.sel=None;self.refresh()
        self.safe(work)
    def limpar(self):
        def work():
            r=self.m.get(self.need());self.m.invalidar_exemplo(r['id']);r['tracos']=[];self.m.gravar('limpeza de traços '+r['id']);self.refresh()
        self.safe(work)
    def ensinar(self,traco):self.safe(lambda:(self.m.ensinar(self.need(),traco),self.refresh(),self.status.configure(text='Exemplo aprendido. Escaneie novamente para obter sugestões.')))
    def escolher(self,titulo,opcoes,atual=None):
        w=tk.Toplevel(self);w.title(titulo);w.transient(self);v=tk.StringVar(value=atual if atual in opcoes else opcoes[0]);result=[]
        for o in opcoes:ttk.Radiobutton(w,text=o,value=o,variable=v).pack(anchor='w',padx=12,pady=3)
        def ok():result.append(v.get());w.destroy()
        ttk.Button(w,text='Continuar',command=ok).pack(pady=6);w.grab_set();self.wait_window(w);return result[0] if result else None
    def qualificar(self):
        def work():
            r=self.m.get(self.need());c=self.escolher('Qualidade da identificação visual (não da tradução)',inv.CERTEZAS,r.get('certeza'))
            if c is None:return
            n=simpledialog.askstring('Observação opcional','Ex.: curva mais acentuada, provável mistura de texto e símbolo',parent=self)
            if n is not None:inv.qualificar(self.m,r['id'],c,n);self.refresh()
        self.safe(work)
    def fixar(self):
        def work():
            self.ancora=self.need();self.status.configure(text='Região A fixada. Selecione outra região e clique Relacionar A ↔ B.')
        self.safe(work)
    def relacionar(self):
        def work():
            if not self.ancora:raise ValueError('Fixe primeiro a região A')
            t=self.escolher('Relação visual, não linguística',inv.RELACOES)
            if t is None:return
            n=simpledialog.askstring('Observação opcional','Por que parecem iguais ou diferentes?',parent=self)
            if n is not None:inv.relacionar(self.m,self.ancora,self.need(),t,n);self.refresh();self.status.configure(text='Relação visual registrada. Reanalise para utilizar a revisão.')
        self.safe(work)
    def contextos(self):
        w=tk.Toplevel(self);w.title('Contexto independente da leitura');w.geometry('720x560');w.transient(self)
        from .frameless import report_header
        report_header(w,'Contexto independente')
        ttk.Label(w,text='Conte o que sabe aproximadamente. Não é necessário identificar a palavra nem a localização.',wraplength=680).pack(padx=8,pady=5)
        l=tk.Listbox(w,height=6,exportselection=False);l.pack(fill='x',padx=8);ids=[]
        def refresh():
            l.delete(0,'end');ids.clear()
            for c in self.m.dados.get('contextos',[]):
                if c['estado']=='ativo':ids.append(c['id']);l.insert('end',c['escopo']+' | '+c['natureza']+' | '+c['texto'][:100])
        f=ttk.Frame(w);f.pack(fill='x',padx=8);e=ttk.Combobox(f,values=inv.ESCOPOS,state='readonly');e.set('algum trecho da página');e.pack(side='left',fill='x',expand=True);n=ttk.Combobox(f,values=inv.NATUREZAS,state='readonly');n.set('resumo aproximado');n.pack(side='left',fill='x',expand=True)
        t=tk.Text(w,wrap='word',height=10);t.pack(fill='both',expand=True,padx=8,pady=6)
        def add():
            inv.contexto(self.m,t.get('1.0','end-1c'),e.get(),n.get(),self.need() if e.get()=='região selecionada' else None);t.delete('1.0','end');refresh()
        def retirar():
            if l.curselection():inv.retirar_contexto(self.m,ids[l.curselection()[0]]);refresh()
        ttk.Button(w,text='Registrar contexto (sem traduzir)',command=lambda:self.safe(add)).pack(fill='x',padx=8)
        ttk.Button(w,text='Retirar contexto selecionado',command=lambda:self.safe(retirar)).pack(fill='x',padx=8,pady=4);refresh()
    def analisar(self,local):
        def work():
            id=self.need() if local else None
            self.status.configure(text='Analisando marcas, comparando com base visual e contexto...');self.update_idletasks()
            if id is None and not self.m.dados['auto']:self.m.scan()
            r,p=inv.investigar(self.m,id,referencias=self.m.pasta.parent/'referencias_foneticas');self.refresh()
            w=tk.Toplevel(self);w.title('Análise: evidências visuais e contexto separado');w.geometry('900x650')
            from .frameless import report_header
            report_header(w,'Análise visual e contexto')
            t=tk.Text(w,wrap='word');t.pack(fill='both',expand=True)
            t.insert('end',f"Base visual: {r['base_visual']} • Regiões analisadas: {len(r['alvos'])}\n{r['aviso']}\n\n")
            cmp=r['comparacao_varredura'];t.insert('end',f"Varredura: {len(cmp['pares'])} regiões coincidentes, {len(cmp['so_humano'])} só humano, {len(cmp['so_programa'])} só programa.\n\n")
            for a in r['alvos']:
                t.insert('end',f"REGIÃO {a['regiao']} | {a['tipo_visual']} | {a['certeza']}\n")
                if not a['comparacoes'] and not a['referencias_foneticas']:t.insert('end','Sem correspondência candidata nos limiares atuais.\n')
                for c in a['comparacoes']:t.insert('end',f"  {c['regiao']} / face {c['sha256'][:10]} — distância {c['distancia']} — {c['revisao_visual'] or c['estado']}\n")
                for c in a['referencias_foneticas']:t.insert('end',f"  Referência {c['nome']} ({c['modo']}): {c['valor']} — hipótese visual, não leitura.\n")
                t.insert('end','\n')
            t.insert('end','CONTEXTO — SEM ATRIBUIÇÃO A SÍMBOLOS\n')
            for c in r['contextos_separados']:
                t.insert('end',f"{c['escopo']} | {c['natureza']}\n{c['texto']}\nConceitos possíveis: {', '.join(c['conceitos_candidatos']) or 'não reconhecidos pelo catálogo'}\n\n")
                for x in c['inferencias_indiretas']:t.insert('end',f"  Inferência contextual: {x['conceito']} (não traduzida)\n")
                for x in c['hipoteses_para_confrontar']:t.insert('end',f"  Hipótese anterior a confrontar: {x['texto']} / {x['regiao']}\n")
            if r['limite_atingido']:t.insert('end','Limite de regiões atingido; analise outras por seleção.\n')
            t.insert('end',f'Relatório local: {p.name}');t.configure(state='disabled');self.status.configure(text='Análise concluída. Compare candidatos, corrija as formas e reanalise.')
        self.safe(work)
    def notacao(self):
        def work():
            from .notacao_visual import detectar
            from tkinter import messagebox
            regiao=self.m.get(self.sel)['caixa'] if self.sel else (0,0,1,1)
            novos=detectar(self.m.im,regiao)
            antigas={r['id']:r for r in self.m.dados['auto']}
            for r in novos:
                if r['id'] in antigas:r['estado']=antigas[r['id']]['estado']
                antigas[r['id']]=r
            self.m.dados['auto']=list(antigas.values());self.m.gravar('notação gráfica candidata');self.refresh()
            messagebox.showinfo('Notação gráfica',f'{len(novos)} candidatos de moldura ou barras paralelas. Revise as marcações; nenhuma operação ou tradução está confirmada.',parent=self)
        self.safe(work)
    def rotulo(self):
        s=simpledialog.askstring('Identificar face','Rótulo livre (ex.: folha 1 — frente, folha 1 — verso, foto avulsa)',initialvalue=self.m.dados['rotulo'],parent=self)
        if s:self.m.dados['rotulo']=s;self.m.gravar('rótulo');self.label.configure(text=s)
    def lingua(self):
        s=simpledialog.askstring('Língua candidata','Língua provável (ou desconhecida). Isto é uma hipótese, não detecção automática.',initialvalue=self.m.dados['lingua'],parent=self)
        if s:self.m.dados['lingua']=s;self.m.gravar('língua candidata')
        if messagebox.askyesno('OCR local','Abrir ferramenta de OCR e tradução para línguas conhecidas?',parent=self):
            self.safe(self.ocr)
    def ocr(self):
        from .ocr_local import idiomas,reconhecer,traduzir,registrar
        import tempfile
        win=tk.Toplevel(self);win.title('OCR e tradução local • idiomas conhecidos');win.geometry('850x520')
        bar=ttk.Frame(win);bar.pack(fill='x')
        from .frameless import install
        install(win,bar,compact=True)
        try:langs=idiomas()
        except (RuntimeError,OSError):langs=[]
        lang=ttk.Combobox(bar,values=langs,width=12);lang.set('por' if 'por' in langs else (langs[0] if langs else 'por'));lang.pack(side='left')
        src=ttk.Entry(bar,width=7);src.insert(0,'pt');src.pack(side='left');ttk.Label(bar,text='Origem Argos').pack(side='left')
        pane=ttk.Panedwindow(win,orient='horizontal');pane.pack(fill='both',expand=True);a=tk.Text(pane,wrap='word');b=tk.Text(pane,wrap='word');pane.add(a,weight=1);pane.add(b,weight=1)
        def ler():
            im=self.m.im
            if self.sel:
                x,y,X,Y=self.m.get(self.sel)['caixa'];h,w=im.shape[:2];im=im[int(y*h):max(int(y*h)+1,int(Y*h)),int(x*w):max(int(x*w)+1,int(X*w))]
            with tempfile.TemporaryDirectory() as d:
                p=Path(d)/'recorte.png';cv2.imwrite(str(p),im);r=reconhecer(p,lang.get());r['regiao']=self.sel;r['sha256']=self.m.sha;registrar(self.m.pasta,r)
            a.delete('1.0','end');a.insert('end',r['texto'])
        def traduz():
            text=a.get('1.0','end-1c');out=traduzir(text,src.get());registrar(self.m.pasta,{'texto':text,'traducao':out,'origem':src.get(),'sha256':self.m.sha,'regiao':self.sel,'estado':'traducao_nao_revisada'});b.delete('1.0','end');b.insert('end',out)
        ttk.Button(bar,text='Reconhecer imagem/seleção',command=lambda:self.safe(ler)).pack(side='left');ttk.Button(bar,text='Traduzir para português',command=lambda:self.safe(traduz)).pack(side='left');ttk.Label(win,text='OCR/Argos dependem de pacotes locais. Resultados não revisados; texto editável.').pack()
    def investigar_hipoteses(self):
        def work():
            vals=self.m.investigar_hipoteses(self.need())
            if not vals:return messagebox.showinfo('Investigação','Nenhuma hipótese visualmente próxima nesta imagem. Não significa ausência de relação.',parent=self)
            mensagem='\n'.join(f"{i+1}. {r['tipo']}: {r['texto']} | distância {r['distancia']}" for i,r in enumerate(vals))
            n=simpledialog.askinteger('Hipóteses por semelhança',mensagem+'\nEscolha uma para registrar como candidata. Cancelar mantém apenas a consulta.',minvalue=1,maxvalue=len(vals),parent=self)
            if n:
                r=vals[n-1];self.m.hipotese(self.need(),r['texto'],f"Hipótese {r['hipotese_origem']}; distância {r['distancia']}. Semelhança visual, não confirmação.",r['tipo']);self.m.dados['hipoteses'][-1]['origem']='comparação automática';self.m.gravar('proposta por comparação');self.refresh()
        self.safe(work)
    def hipotese(self):
        def work():
            id=self.need();t=simpledialog.askstring('Tipo','significado, leitura, língua ou função',initialvalue='significado',parent=self)
            if not t:return
            txt=simpledialog.askstring('Hipótese','Proposta de leitura, significado ou função',parent=self)
            if not txt:return
            ev=simpledialog.askstring('Evidência','Por que? Informe contexto, fonte ou comparação',parent=self)
            if ev:self.m.hipotese(id,txt,ev,t);self.refresh()
        self.safe(work)
    def revhip(self):
        def work():
            if not self.hlist.curselection():raise ValueError('Selecione uma hipótese')
            h=self.m.dados['hipoteses'][self.hids[self.hlist.curselection()[0]]];s=simpledialog.askstring('Revisão','candidata, rejeitada ou validada pelo usuário',initialvalue=h['estado'],parent=self)
            if not s:return
            if s not in ('candidata','rejeitada','validada pelo usuário'):raise ValueError('Estado inválido')
            ev=simpledialog.askstring('Justificativa da revisão','Informe a nova evidência',parent=self)
            if ev:h.setdefault('revisoes',[]).append({'anterior':h['estado'],'novo':s,'evidencia':ev});h['estado']=s;self.m.gravar('revisão de hipótese');self.refresh()
        self.safe(work)
    def detalhe(self):
        if self.hlist.curselection():
            h=self.m.dados['hipoteses'][self.hids[self.hlist.curselection()[0]]];messagebox.showinfo('Hipótese',h['texto']+'\n\nEvidência: '+h['evidencia']+'\nEstado: '+h['estado'],parent=self)

def abrir(parent,base,fonte=None):
    if getattr(parent,'mesa_aberta',None) and parent.mesa_aberta.winfo_exists():parent.mesa_aberta.lift();return parent.mesa_aberta
    if fonte is None:
        p=filedialog.askopenfilename(parent=parent,title='Abrir imagem avulsa',filetypes=[('Imagens','*.jpg *.jpeg *.png *.webp *.bmp *.tif')]);
        if not p:return
        p=Path(p)
        if p.stat().st_size>40_000_000:raise ValueError('Arquivo acima de 40 MB')
        sha=hashlib.sha256(p.read_bytes()).hexdigest();base=Path(base)/sha;base.mkdir(parents=True,exist_ok=True);fonte=base/('original'+p.suffix.lower())
        if not fonte.exists():shutil.copy2(p,fonte)
    win=Janela(parent,base,fonte);parent.mesa_aberta=win;return win
