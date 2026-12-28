import tkinter as tk
from tkinter import ttk, filedialog, simpledialog, messagebox
from pathlib import Path
import sys, os, json, traceback, logging
from escriba.runtime_paths import dados, icone, logs
from escriba.navegacao import navegar
from escriba.tema import aplicar,INK,PAPER,PANEL,GOLD,TEAL
from PIL import Image, ImageTk
from escriba.laboratorio import Laboratorio
from escriba.livro_pesquisado import LivroPesquisado
from escriba.runtime_paths import raiz_usuario

class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('ESCRIBA 2.5.3 • Laboratório de símbolos'); self.geometry('1250x800'); self.minsize(min(1200,max(1000,self.winfo_screenwidth()-32)),min(700,max(600,self.winfo_screenheight()-56)))
        self.configure(bg=PAPER); self.lab=Laboratorio(dados()/'livros'); self.b=None;self.p=None;self.g=None;self.zoom=1;self.pesquisado=None;self.face_auto=None;self.modo_auto=False;self.vista_auto=0;self.inscricao=None
        style=aplicar(self)
        bar=ttk.Frame(self,padding=(18,12),style='Mast.TFrame');bar.pack(fill='x')
        marca=ttk.Frame(bar,style='Mast.TFrame');marca.pack(side='left')
        ttk.Label(marca,text='ESCRIBA',style='Mast.TLabel').pack(anchor='w')
        ttk.Label(marca,text='LABORATÓRIO DE LÍNGUAS, MANUSCRITOS E SÍMBOLOS',style='MastSub.TLabel').pack(anchor='w')
        from escriba.frameless import install
        install(self,bar,(marca,*marca.winfo_children()))
        tk.Frame(self,bg="#d5dee9",height=1).pack(fill='x')
        ttk.Button(bar,text='Mesa de tradução',command=self.mesa_traducao).pack(side='right',padx=4)
        ttk.Button(bar,text='Imagem avulsa',command=self.mesa_avulsa).pack(side='right',padx=4)
        ttk.Button(bar,text='Retomar mesa',command=self.retomar_mesa).pack(side='right',padx=4)
        ttk.Button(bar,text='Dados locais',command=self.abrir_dados_locais).pack(side='right',padx=4)
        tools=ttk.Frame(self,padding=(8,0));tools.pack(fill='x')
        for text,cmd in [('Novo livro',self.novo),('Importar fotos',self.importar),('Agrupar',self.agrupar),('Desfazer',self.undo),('Tutorial',self.ajuda),('Estrutura',self.estrutura),('Fotos da página',self.fotos),('Quadros',self.quadros)]:
            ttk.Button(tools,text=text,command=cmd).pack(side='left',padx=2)
        if icone():
            try:self.iconbitmap(default=str(icone()))
            except tk.TclError:pass
        faixa=ttk.Frame(self,padding=(8,8));faixa.pack(fill='x')
        self.btn_continuar=ttk.Button(faixa,text='CONTINUAR ANÁLISE',style='Continuar.TButton',command=self.retroativo)
        self.btn_continuar.pack(side='left',padx=(0,12))
        ttk.Label(faixa,text='Reconciliação de faces  /  Correlação textual  /  Evidências',style='Section.TLabel',wraplength=610).pack(side='left',fill='x',expand=True)
        body=ttk.Panedwindow(self,orient='horizontal');body.pack(fill='both',expand=True,padx=8,pady=8)
        left=ttk.Frame(body,padding=8);body.add(left,weight=1)
        ttk.Label(left,text='01  Biblioteca',style='Section.TLabel').pack(anchor='w');self.books=tk.Listbox(left,exportselection=False,height=8);self.books.pack(fill='x');self.books.bind('<<ListboxSelect>>',self.selbook)
        ttk.Label(left,text='02  Faces e páginas',style='Section.TLabel').pack(anchor='w');self.pages=tk.Listbox(left,exportselection=False,height=12);self.pages.pack(fill='both',expand=True);self.pages.bind('<<ListboxSelect>>',self.selpage)
        mid=ttk.Frame(body);body.add(mid,weight=4);self.tabs=ttk.Notebook(mid);self.tabs.pack(fill='both',expand=True)
        page=ttk.Frame(self.tabs);self.tabs.add(page,text='Documento original')
        controls=ttk.Frame(page);controls.pack(fill='x');self.stage=ttk.Combobox(controls,state='readonly',values=['original','folha','sem_fundo','tinta','sem_linhas','reflexos_candidatos','caixas']);self.stage.set('caixas');self.stage.pack(side='left');self.stage.bind('<<ComboboxSelected>>',lambda e:self.preview())
        for name,delta in [('−',-0.2),('+',0.2)]:ttk.Button(controls,text=name,command=lambda d=delta:self.changezoom(d)).pack(side='left')
        ttk.Button(controls,text='Identificar folha / lado',command=self.identificar_pagina).pack(side='left',padx=3)
        ttk.Button(controls,text='Plano de novas fotos',command=self.plano_fotos).pack(side='left',padx=3)
        ttk.Button(controls,text='◀',command=lambda:self.folhear(-1)).pack(side='left',padx=2)
        ttk.Button(controls,text='▶',command=lambda:self.folhear(1)).pack(side='left',padx=2)
        self.vistas_auto=ttk.Combobox(controls,state='readonly',width=16)
        self.vistas_auto.bind('<<ComboboxSelected>>',lambda e:self.preview())
        self.revisao_auto=ttk.Frame(page,padding=(4,4))
        self.info_inscricao=ttk.Label(self.revisao_auto,text='Clique numa caixa verde da referência.',wraplength=440)
        self.info_inscricao.pack(side='left',fill='x',expand=True)
        ttk.Button(self.revisao_auto,text='Ocorrências',command=self.ocorrencias_auto).pack(side='left',padx=3)
        ttk.Button(self.revisao_auto,text='Registrar pista',command=self.pista_auto).pack(side='left',padx=3)
        ttk.Button(self.revisao_auto,text='Desenhar',command=self.desenho_auto).pack(side='left',padx=3)
        self.canvas=tk.Canvas(page,bg='#d9cbb1');self.canvas.pack(side='left',fill='both',expand=True);sy=ttk.Scrollbar(page,orient='vertical',command=self.canvas.yview);sy.pack(side='right',fill='y');self.canvas.configure(yscrollcommand=sy.set)
        self.canvas.bind('<Button-1>',self.clicar_inscricao,add='+')
        sx=ttk.Scrollbar(mid,orient='horizontal',command=self.canvas.xview);sx.pack(fill='x');self.canvas.configure(xscrollcommand=sx.set)
        alpha=ttk.Frame(self.tabs);self.tabs.add(alpha,text='Léxico e símbolos')
        self.groups=tk.Listbox(alpha,exportselection=False,width=32);self.groups.pack(side='left',fill='y');self.groups.bind('<<ListboxSelect>>',self.selgroup)
        right=ttk.Frame(alpha,padding=8);right.pack(fill='both',expand=True)
        self.glabel=ttk.Label(right,text='Selecione um grupo');self.glabel.pack(anchor='w');self.members=tk.Listbox(right,exportselection=False,height=10);self.members.pack(fill='x');self.members.bind('<<ListboxSelect>>',self.selmember)
        self.crop=ttk.Label(right);self.crop.pack(pady=8)
        ttk.Button(right,text='Definir leitura / pista',command=self.corrigir).pack(fill='x');ttk.Button(right,text='Mover símbolo para grupo',command=self.mover).pack(fill='x')
        ana=ttk.Frame(self.tabs);self.tabs.add(ana,text='Análise e tradução');self.result=tk.Text(ana,wrap='word',height=9,padx=12,pady=12,font=('Georgia',11));self.result.pack(fill='both',expand=True)
        actions=ttk.Frame(ana);actions.pack(fill='x')
        ttk.Button(actions,text='Atualizar análise',command=self.analise).grid(row=0,column=0,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Biblioteca linguística',command=self.linguas).grid(row=0,column=1,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Morfologia e fonética',command=self.morfologia).grid(row=0,column=2,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Decifração experimental',command=self.decifracao).grid(row=1,column=0,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Composições experimentais',command=self.semantica).grid(row=1,column=1,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='OCR e tradução local',command=self.ocr_local).grid(row=1,column=2,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Memória e grafo',command=self.memoria).grid(row=2,column=0,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Corpus e duplicatas',command=self.corpus).grid(row=2,column=1,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Auditar alfabeto global',command=self.auditar_alfabeto).grid(row=2,column=2,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Variantes e temas',command=self.variantes).grid(row=3,column=0,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Gramática experimental',command=self.gramatica).grid(row=3,column=1,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Partituras e notações',command=self.notacao).grid(row=3,column=2,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Dicionário e tradução parcial',command=self.dicionario).grid(row=4,column=0,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Segmentação alternativa',command=self.segmentacao).grid(row=4,column=1,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Atlas visual e referências',command=self.atlas_visual).grid(row=4,column=2,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Nomes, emblemas e legendas',command=self.nomes).grid(row=5,column=0,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text='Comparar emblemas em fotos',command=self.emblemas_cruzados).grid(row=5,column=1,sticky='ew',padx=2,pady=2)
        ttk.Button(actions,text="Séries e narrativas",command=self.narrativas).grid(row=6,column=0,sticky="ew",padx=2,pady=2)
        ttk.Button(actions,text="Zoom isolado",command=self.zoom_isolado).grid(row=6,column=1,sticky="ew",padx=2,pady=2)
        ttk.Button(actions,text='Contraste semântico entre páginas',command=self.contextos_cruzados).grid(row=5,column=2,sticky='ew',padx=2,pady=2)
        for col in range(3):actions.columnconfigure(col,weight=1)
        menu=tk.Menu(self); investigacao=tk.Menu(menu,tearoff=False)
        investigacao.add_command(label='Conceitos e relações',command=self.conceitos_contextuais)
        investigacao.add_command(label='Grafo e fila de investigação',command=self.grafo_investigativo)
        investigacao.add_command(label='Executar investigação automática completa',command=self.retroativo)
        investigacao.add_command(label='Cruzamento de grafos',command=self.grafos_cruzados)
        investigacao.add_command(label='Recorrências entre páginas',command=self.recorrencias)
        ttk.Menubutton(tools,text='Investigação',menu=investigacao).pack(side='left',padx=2)
        self.status=ttk.Label(self,text='ESCRIBA 2.5.3  •  Acervo local  |  Traduções verificadas e hipóteses separadas',padding=6);self.status.pack(fill='x')
        self._project_technical=False
        self.bind('<FocusIn>',self.atualizar_biblioteca_ao_voltar,add='+')
        self.ids=self.lab.livros()
        for b in self.ids:self.books.insert('end',self.lab.livro(b)['nome'])
        from escriba.workspace_r8 import Workspace
        self.project_panel=Workspace(self,{tools:dict(fill='x'),faixa:dict(fill='x'),body:dict(fill='both',expand=True,padx=8,pady=8)})
        self._project_legacy_header=[w for w in bar.winfo_children() if isinstance(w,ttk.Button)]
        self._project_legacy_header_pack={w:w.pack_info() for w in self._project_legacy_header}
        ttk.Button(tools,text='← Menu principal',command=self.project_panel.home).pack(side='left',padx=2,before=tools.winfo_children()[0])
        self.project_panel.home()
        def close_project_window():
            if not messagebox.askyesno('Sair do ESCRIBA','Você está encerrando o programa inteiro.\n\nPara fechar apenas a bancada, escolha Não e use Menu principal.',parent=self):return
            if not self.project_panel.safe_leave():return
            self.destroy()
        self.protocol('WM_DELETE_WINDOW',close_project_window)
    def atualizar_biblioteca_ao_voltar(self,e):
        if e.widget is self and not self.modo_auto and self._project_technical:
            try:
                if self.pesquisado is None:self.carregar_acervo_pesquisado()
            except (OSError,ValueError,KeyError,TypeError):pass
    def carregar_acervo_pesquisado(self):
        try:self.pesquisado=LivroPesquisado()
        except (OSError,ValueError,KeyError,TypeError):
            logging.exception('Não foi possível carregar a biblioteca automática')
            return
        if '@acervo' not in self.ids:
            self.ids.insert(0,'@acervo');self.books.insert(0,'Manuscrito investigado • acervo automático')
        if not self.b:
            self.books.selection_clear(0,'end');self.books.selection_set(0);self.selbook()
    def folhear(self,d):
        if self.modo_auto and self.pesquisado:
            i=max(0,min(len(self.pesquisado.faces)-1,(self.face_auto or 0)+d))
            if not self.pesquisado.faces:return
            self.pages.selection_clear(0,'end');self.pages.selection_set(i);self.pages.see(i);self.selpage()
        elif self.b and self.pids:
            i=max(0,min(len(self.pids)-1,(self.pids.index(self.p) if self.p in self.pids else 0)+d))
            self.pages.selection_clear(0,'end');self.pages.selection_set(i);self.pages.see(i);self.selpage()
    def abrir_dados_locais(self):
        from escriba.runtime_paths import acervo_pesquisado
        from tkinter import messagebox
        p=acervo_pesquisado()
        if p and (p/'_ESCRIBA_RETROATIVO').is_dir():p=p/'_ESCRIBA_RETROATIVO'
        else:p=raiz_usuario();p.mkdir(parents=True,exist_ok=True)
        if sys.platform=='win32':os.startfile(str(p))
        else:
            import subprocess
            subprocess.Popen(['open' if sys.platform=='darwin' else 'xdg-open',str(p)])
    def retomar_mesa(self):
        from escriba.tela_mesa_traducao import abrir
        base=self.lab.base.parent/'mesas'/'avulsas';base.mkdir(parents=True,exist_ok=True)
        f=filedialog.askopenfilename(parent=self,title='Selecione a fotografia preservada na pasta de uma mesa',initialdir=base,filetypes=[('Imagens','*.jpg *.jpeg *.png *.webp *.bmp *.tif')])
        if f:
            p=Path(f)
            if p.parent.parent!=base or not p.name.startswith('original.'):return messagebox.showinfo('Mesa','Escolha uma imagem preservada dentro da pasta de uma mesa. Para novas fotos, use Imagem avulsa.')
            self.navegar(lambda:abrir(self,p.parent,p))
    def mesa_avulsa(self):
        from escriba.tela_mesa_traducao import abrir
        self.navegar(lambda:abrir(self,self.lab.base.parent/"mesas"/"avulsas"))
    def mesa_traducao(self):
        from escriba.tela_mesa_traducao import abrir
        if not self.b or not self.p:return self.mesa_avulsa()
        base=self.lab.base/self.b
        self.navegar(lambda:abrir(self,base/"mesa_traducao",base/self.p/"original.bin"))
    def recorrencias(self):
        from escriba.tela_recorrencias import abrir
        if not self.b:return messagebox.showinfo('Escriba','Selecione um livro.')
        self.navegar(lambda:abrir(self,self.lab.base/self.b))
    def grafos_cruzados(self):
        from escriba.tela_grafos_cruzados import abrir
        if not self.b:return messagebox.showinfo('Escriba','Selecione um livro.')
        self.navegar(lambda:abrir(self,self.lab.base/self.b))
    def retroativo(self):
        from retroativo_main import abrir
        if getattr(self,'_investigador',None) is not None and self._investigador.winfo_exists():
            self._investigador.lift();self._investigador.focus_force();return
        self._investigador=self.navegar(lambda:abrir(self,self.lab.base/self.b if self.b else self.lab.base))
        if self._investigador:
            self._investigador.bind('<Destroy>',lambda e:self.after_idle(self.refresh) if e.widget is self._investigador else None,add='+')
    def grafo_investigativo(self):
        from escriba.tela_grafo_investigativo import abrir
        if not self.b:return messagebox.showinfo('Escriba','Selecione um livro.')
        self.navegar(lambda:abrir(self,self.lab.base/self.b))
    def conceitos_contextuais(self):
        from escriba.tela_conceitos_contextuais import abrir
        if not self.b:return messagebox.showinfo('Escriba','Selecione um livro.')
        self.navegar(lambda:abrir(self,self.lab.base/self.b))
    def navegar(self,fn):
        try:return navegar(self,fn)
        except Exception as e:
            logging.exception('Falha na navegação')
            messagebox.showerror('ESCRIBA',str(e),parent=self)
    def safe(self,fn):
        try:fn()
        except Exception as e:messagebox.showerror('Escriba',str(e))
    def refresh(self):
        self.ids=self.lab.livros();self.books.delete(0,'end')
        for b in self.ids:self.books.insert('end',self.lab.livro(b)['nome'])
        self.carregar_acervo_pesquisado()
        if self.b in self.ids:self.books.selection_set(self.ids.index(self.b));self.loadpages()
    def novo(self):
        n=simpledialog.askstring('Novo livro','Nome do livro')
        if n:self.safe(lambda:self.create(n))
    def create(self,n):self.modo_auto=False;self.vistas_auto.pack_forget();self.revisao_auto.pack_forget();self.inscricao=None;self.stage.configure(values=['original','folha','sem_fundo','tinta','sem_linhas','reflexos_candidatos','caixas']);self.b=self.lab.novo(n);self.p=None;self.refresh()
    def selbook(self,e=None):
        if not self.books.curselection():return
        b=self.ids[self.books.curselection()[0]]
        if b=='@acervo':
            self.modo_auto=True;self.b=None;self.p=None;self.g=None;self.face_auto=None
            self.stage.configure(values=['original','caixas','livro digital']);self.stage.set('caixas');self.vistas_auto.pack(side='left',padx=2);self.revisao_auto.pack(fill='x',before=self.canvas)
            self.pages.delete(0,'end');self.groups.delete(0,'end');self.members.delete(0,'end');self.canvas.delete('all')
            for i in range(len(self.pesquisado.faces)):self.pages.insert('end',self.pesquisado.nome(i))
            self.status.configure(text=f'Acervo automático • {self.pesquisado.total_grupos} grupos candidatos + {len(self.pesquisado.pendentes)} detalhes sem referência / {self.pesquisado.esperadas} faces esperadas • {self.pesquisado.confirmadas} confirmadas')
            if self.pesquisado.faces:self.pages.selection_set(0);self.selpage()
            return
        self.modo_auto=False;self.vistas_auto.pack_forget();self.revisao_auto.pack_forget();self.inscricao=None;self.stage.configure(values=['original','folha','sem_fundo','tinta','sem_linhas','reflexos_candidatos','caixas']);self.b=b;self.p=None;self.loadpages();self.canvas.delete('all')
    def loadpages(self):
        self.pids=self.lab.paginas(self.b);self.pages.delete(0,'end')
        for p in self.pids:
            import json
            pasta=self.lab.base/self.b/p
            rotulo=pasta/'identificacao_pagina.json'
            nome=json.loads((pasta/'meta.json').read_text(encoding='utf8'))['nome']
            if rotulo.exists():nome='['+json.loads(rotulo.read_text(encoding='utf8'))['rotulo']+'] '+nome
            self.pages.insert('end',nome)
        if self.p in self.pids:self.pages.selection_set(self.pids.index(self.p))
        self.loadgroups()
    def importar(self):
        if not self.b:return messagebox.showinfo('Escriba','Crie ou selecione um livro.')
        files=filedialog.askopenfilenames(filetypes=[('Imagens','*.png *.jpg *.jpeg *.bmp *.tif *.webp')])
        def work():
            for f in files:
                ang=simpledialog.askinteger('Orientação da foto','Rotação anti-horária: 0, 90, 180 ou 270. Cancelar = sugestão automática (180° ambíguo).',minvalue=0,maxvalue=270)
                if ang is not None and ang not in (0,90,180,270): raise ValueError('Use 0, 90, 180 ou 270.')
                self.status.configure(text='Processando '+Path(f).name);self.update_idletasks();self.p=self.importar_com_revisao(f,ang)
            self.loadpages();self.preview();self.status.configure(text='Importação concluída')
        self.safe(work)
    def importar_com_revisao(self,f,ang):
        from escriba.corpus import candidatos, importar_verificado
        matches=candidatos(self.lab,self.b,f)
        for m in matches:
            p=m["pagina"]
            if m["exato"]:return p
            import json
            nome=json.loads((self.lab.base/self.b/p/"meta.json").read_text(encoding="utf8"))["nome"]
            resposta=messagebox.askyesnocancel("Possível mesma página",f"Comparação geométrica com {nome}: {m['inliers']} pontos.\\nSim: anexar à página existente. Não: testar outra sugestão. Cancelar: interromper importação.")
            if resposta is None:raise ValueError("Importação interrompida pelo usuário")
            if resposta:return importar_verificado(self.lab,self.b,f,pagina=p)
        return importar_verificado(self.lab,self.b,f,rotacao=ang)
    def corpus(self):
        if not self.b:return messagebox.showinfo('Contexto necessário','Esta função exige livro local com páginas processadas. O acervo pesquisado não será alterado automaticamente.',parent=self)
        from escriba.corpus import resumo,sugestoes_antigas
        import json
        def work():
            a=resumo(self.lab,self.b)
            if messagebox.askyesno("Corpus","Investigar duplicatas antigas? Pode demorar em livros grandes. Nenhuma página será excluída."):
                a["duplicatas_candidatas"]=sugestoes_antigas(self.lab,self.b)
            from escriba.cruzamento import investigar
            a['sequencias_entre_paginas']=investigar(self.lab,self.b)
            self.result.delete("1.0","end")
            self.result.insert("end",json.dumps(a,ensure_ascii=False,indent=2))
        self.safe(work)
    def auditar_alfabeto(self):
        if not self.b:return messagebox.showinfo('Contexto necessário','Esta função exige livro local com páginas processadas. O acervo pesquisado não será alterado automaticamente.',parent=self)
        from escriba.alfabeto_global import auditar
        import json
        def work():
            self.result.delete('1.0','end')
            self.result.insert('end',json.dumps(auditar(self.lab,self.b),ensure_ascii=False,indent=2))
        self.safe(work)
    def variantes(self):
        if not self.b:return messagebox.showinfo('Contexto necessário','Esta função exige livro local com páginas processadas. O acervo pesquisado não será alterado automaticamente.',parent=self)
        from escriba.variantes import variantes,tema
        import json
        def work():
            if messagebox.askyesno("Investigação","Investigar variantes visuais? Não altera os grupos."):
                a=variantes(self.lab,self.b)
            else:
                ids=self.lab.paginas(self.b)
                legenda="\\n".join(f"{i+1}: {p[:18]}" for i,p in enumerate(ids))
                nome=simpledialog.askstring("Tema","Conceito candidato")
                if not nome:return
                def escolher(t):
                    v=simpledialog.askstring(t,legenda+"\\nNúmeros separados por vírgula")
                    if not v:raise ValueError("Seleção cancelada")
                    nums=[int(x.strip()) for x in v.split(",")]
                    if any(not 1<=x<=len(ids) for x in nums):raise ValueError("Página inválida")
                    return [ids[x-1] for x in nums]
                a=tema(self.lab,self.b,nome,escolher("Páginas positivas"),escolher("Controles"))
            self.result.delete("1.0","end")
            self.result.insert("end",json.dumps(a,ensure_ascii=False,indent=2))
        self.safe(work)
    def identificar_pagina(self):
        if self.modo_auto or (not self.b and self.project_panel.proj):
            self.project_panel.r21_action('miningvideo');return
        if not self.b or not self.p:return messagebox.showinfo('Escriba','Selecione uma página.')
        from escriba.laboratorio import save
        def work():
            rotulo=simpledialog.askstring('Identificar página','Número impresso ou rótulo (ex.: 21, SN-A, 25?). Não mescla páginas.',parent=self)
            if rotulo and rotulo.strip():
                save(self.lab.base/self.b/self.p/'identificacao_pagina.json',{'rotulo':rotulo.strip()[:100],'origem':'informado_pelo_usuario'})
                self.loadpages()
        self.safe(work)
    def plano_fotos(self):
        import json,hashlib
        from escriba.recaptura import planejar
        if not self.b:return messagebox.showinfo('Escriba','Selecione um livro.')
        def work():
            f=filedialog.askopenfilename(parent=self,title='Relatório de perfis com contraste_janelas',filetypes=[('JSON','*.json')])
            if not f:return
            rel=json.loads(Path(f).read_text(encoding='utf8'))
            if 'contraste_janelas' not in rel:raise ValueError('Escolha um relatório de perfis com janelas externas.')
            nomes={}
            for p in self.lab.paginas(self.b):
                folder=self.lab.base/self.b/p;label=folder/'identificacao_pagina.json'
                if label.exists():
                    r=json.loads(label.read_text(encoding='utf8'))['rotulo'];nomes[hashlib.sha256((folder/'original.bin').read_bytes()).hexdigest()]=r
                    for a in (folder/'fotografias').glob('*.bin'):nomes[a.stem]=r
            plano=planejar(rel,nomes)
            self.tabs.select(2);self.result.delete('1.0','end');self.result.insert('end',json.dumps(plano,ensure_ascii=False,indent=2))
            from escriba.laboratorio import save
            save(self.lab.base/self.b/'plano_recaptura.json',plano)
        self.safe(work)
    def zoom_isolado(self):
        from escriba.tela_zoom import selecionar
        if not self.b or not self.p:return messagebox.showinfo("Escriba","Selecione uma página.")
        self.navegar(lambda:selecionar(self,self.lab.base/self.b/self.p/"original.bin"))
    def contextos_cruzados(self):
        from escriba.tela_contextos_cruzados import abrir
        self.navegar(lambda:abrir(self))
    def narrativas(self):
        from escriba.tela_narrativas import abrir
        self.navegar(lambda:abrir(self))
    def emblemas_cruzados(self):
        if not self.b:return messagebox.showinfo('Escriba','Selecione um livro.')
        from escriba.tela_emblemas import abrir
        self.navegar(lambda:abrir(self))
    def nomes(self):
        if not self.p:return messagebox.showinfo("Escriba","Selecione uma página.")
        from escriba.atlas import pagina_atlas
        from escriba.nomes import investigar
        from escriba.laboratorio import save
        import json
        def work():
            pasta=self.lab.base/self.b/self.p
            a=investigar(pagina_atlas(pasta))
            save(pasta/"nomes_candidatos.json",a)
            self.result.delete("1.0","end")
            self.result.insert("end",json.dumps(a,ensure_ascii=False,indent=2))
        self.safe(work)
    def atlas_visual(self):
        from escriba.tela_atlas import abrir
        self.navegar(lambda:abrir(self))
    def segmentacao(self):
        from escriba.tela_segmentacao import abrir
        self.navegar(lambda:abrir(self))
    def notacao(self):
        from escriba.tela_notacao import abrir
        self.navegar(lambda:abrir(self))
    def dicionario(self):
        from escriba.tela_dicionario import abrir
        self.navegar(lambda:abrir(self))
    def gramatica(self):
        if not self.b:return messagebox.showinfo('Contexto necessário','Esta função exige livro local com páginas processadas. O acervo pesquisado não será alterado automaticamente.',parent=self)
        from escriba.gramatica import analisar,fonetica
        import json
        def work():
            a={'ordem_registrada':analisar(self.lab,self.b),'ordem_inversa':analisar(self.lab,self.b,'inversa'),'pistas_foneticas':fonetica(self.lab,self.b)}
            self.result.delete('1.0','end')
            self.result.insert('end',json.dumps(a,ensure_ascii=False,indent=2))
        self.safe(work)
    def selpage(self,e=None):
        if not self.pages.curselection():return
        if self.modo_auto:
            self.face_auto=self.pages.curselection()[0];self.inscricao=None
            self.info_inscricao.configure(text='Clique numa caixa verde da referência.')
            vs=self.pesquisado.vistas(self.face_auto)
            self.vistas_auto.configure(values=['Referência']+[f'Vista {i+1}' for i in range(1,len(vs))]);self.vistas_auto.current(0)
            self.preview();self.analise();return
        self.p=self.pids[self.pages.curselection()[0]];self.preview();self.analise()
    def changezoom(self,d):self.zoom=max(.2,min(4,self.zoom+d));self.preview()
    def preview(self):
        if self.modo_auto and self.face_auto is not None:
            try:
                tamanho=(int(850*self.zoom),int(1400*self.zoom))
                if self.stage.get()=='livro digital':im=self.pesquisado.imagem_digital(self.face_auto,tamanho)
                else:im=self.pesquisado.imagem(self.face_auto,self.stage.get()!='original',tamanho,vista=max(0,self.vistas_auto.current()))
                self.photo=ImageTk.PhotoImage(im);self.canvas.delete('all');self.canvas.create_image(0,0,anchor='nw',image=self.photo);self.canvas.configure(scrollregion=(0,0,im.width,im.height));self.destacar_inscricao()
            except (OSError,ValueError,KeyError) as e:
                logging.exception('Falha na prévia do acervo automático')
                self.status.configure(text=str(e));self.canvas.delete('all');self.photo=None
            return
        if not self.p:return
        path=self.lab.base/self.b/self.p/(self.stage.get()+'.png')
        if not path.exists():return self.status.configure(text='Etapa não disponível nesta versão da página.')
        im=Image.open(path);im.thumbnail((int(850*self.zoom),int(1400*self.zoom)))
        self.photo=ImageTk.PhotoImage(im);self.canvas.delete('all');self.canvas.create_image(0,0,anchor='nw',image=self.photo);self.canvas.configure(scrollregion=(0,0,im.width,im.height))

    def clicar_inscricao(self,e):
        if not self.modo_auto or self.face_auto is None or self.vistas_auto.current()!=0 or self.stage.get()!='caixas' or not getattr(self,'photo',None):return
        x=self.canvas.canvasx(e.x)/self.photo.width();y=self.canvas.canvasy(e.y)/self.photo.height()
        self.inscricao=self.pesquisado.localizar(self.face_auto,x,y)
        if self.inscricao:
            l,j=self.inscricao;g=l['tokens'][j];n=len(self.pesquisado.ocorrencias[g])
            self.info_inscricao.configure(text=f'{g} • {n} ocorrências gráficas candidatas')
        else:self.info_inscricao.configure(text='Nenhuma unidade agrupada nesse ponto.')
        self.destacar_inscricao()

    def destacar_inscricao(self):
        self.canvas.delete('selecao_auto')
        if not self.inscricao or self.vistas_auto.current()!=0 or self.stage.get()!='caixas':return
        l,j=self.inscricao;g=l['tokens'][j];w,h=self.photo.width(),self.photo.height()
        def rect(b):return [b[0]*w,b[1]*h,b[2]*w,b[3]*h]
        a=rect(l['caixas'][j]);cx=(a[0]+a[2])/2;cy=(a[1]+a[3])/2
        for i,ln,k in self.pesquisado.ocorrencias[g]:
            if i!=self.face_auto or (ln is l and k==j):continue
            b=rect(ln['caixas'][k])
            self.canvas.create_line(cx,cy,(b[0]+b[2])/2,(b[1]+b[3])/2,fill='#b68a32',dash=(5,3),width=2,tags='selecao_auto')
            self.canvas.create_rectangle(*b,outline='#eab65a',width=2,tags='selecao_auto')
        self.canvas.create_rectangle(*a,outline='#ffffff',width=4,tags='selecao_auto')

    def ocorrencias_auto(self):
        if not self.inscricao:return messagebox.showinfo('Ocorrências','Selecione uma unidade agrupada na fotografia de referência.',parent=self)
        l,j=self.inscricao;g=l['tokens'][j];rows=self.pesquisado.ocorrencias[g]
        win=tk.Toplevel(self);win.title('Ocorrências gráficas • '+g);win.geometry('680x480');win.transient(self)
        head=ttk.Frame(win);head.pack(fill='x')
        heading=ttk.Label(head,text=f'{len(rows)} ocorrências em {len({i for i,_,_ in rows})} grupos candidatos. Não são significados confirmados.',wraplength=640);heading.pack(side='left',fill='x',expand=True)
        from escriba.frameless import install
        install(win,head,(heading,),compact=True)
        box=tk.Listbox(win,exportselection=False);box.pack(fill='both',expand=True,padx=12)
        for i,ln,k in rows:box.insert('end',self.pesquisado.nome(i)+' • faixa '+ln['id'][:8]+' • unidade '+str(k+1))
        def ir():
            if not box.curselection():return
            i,ln,k=rows[box.curselection()[0]]
            self.pages.selection_clear(0,'end');self.pages.selection_set(i);self.pages.see(i);self.selpage()
            self.inscricao=(ln,k);self.stage.set('caixas');self.preview()
            self.info_inscricao.configure(text=f'{g} • {len(rows)} ocorrências gráficas candidatas')
            b=ln['caixas'][k];self.canvas.yview_moveto(max(0,b[1]-.1));self.canvas.xview_moveto(max(0,b[0]-.1));win.destroy()
        ttk.Button(win,text='Abrir ocorrência selecionada',command=ir).pack(pady=8)
        box.bind('<Double-1>',lambda e:ir())

    def desenho_auto(self):
        if self.face_auto is None:
            from escriba.desenho_avulso import escolher
            return self.safe(lambda:escolher(self,self.lab.base.parent/'mesas'/'desenho_manual'))
        try:
            from escriba.desenho_simbolos import abrir
            abrir(self,self.pesquisado,self.face_auto)
        except (OSError,ValueError,KeyError) as e:messagebox.showerror('Desenho',str(e),parent=self)

    def pista_auto(self):
        if not self.inscricao or self.vistas_auto.current()!=0:return messagebox.showinfo('Pista semântica','Selecione uma inscrição na referência.',parent=self)
        l,j=self.inscricao
        n=simpledialog.askinteger('Inscrição','Quantidade de unidades consecutivas a partir da seleção (1–8):',initialvalue=1,minvalue=1,maxvalue=8,parent=self)
        if n is None:return
        try:sha,ts,bs=self.pesquisado.selecao(self.face_auto,l,j,n)
        except ValueError as e:return messagebox.showwarning('Seleção inválida',str(e),parent=self)
        v=simpledialog.askstring('Pista semântica','Conceito associado a esta inscrição (não tradução confirmada):',parent=self)
        if not v:return
        fonte=simpledialog.askstring('Origem da pista','Qual é a evidência de que este conceito está nesta região específica?',parent=self)
        if not fonte:return
        if not messagebox.askyesno('Registrar pista localizada','Você revisou a associação desta inscrição com o conceito informado? A associação será tratada como hipótese, não tradução.',parent=self):return
        try:
            ok=self.pesquisado.registrar_pista(self.face_auto,l,j,n,v,fonte)
            messagebox.showinfo('Pista registrada','Pista salva. A próxima pesquisa linguística investigará as ocorrências.' if ok else 'Esta pista já está registrada.',parent=self)
        except (OSError,ValueError,KeyError,TypeError) as e:messagebox.showerror('Não foi possível registrar',str(e),parent=self)

    def agrupar(self):
        if self.b:self.safe(lambda:(self.lab.agrupar(self.b),self.loadgroups(),self.analise()))
    def loadgroups(self):
        self.gs=self.lab.livro(self.b)['grupos'];self.keys=list(self.gs);self.groups.delete(0,'end');self.members.delete(0,'end');self.g=None
        for k,g in self.gs.items():self.groups.insert('end',f"{k} • {len(g['membros'])} • {g['leitura'] or '?'}")
    def selgroup(self,e=None):
        if not self.groups.curselection():return
        self.g=self.keys[self.groups.curselection()[0]];self.ms=self.gs[self.g]['membros'];self.members.delete(0,'end');self.glabel.configure(text=self.g+' • leitura: '+(self.gs[self.g]['leitura'] or 'desconhecida'))
        for m in self.ms:self.members.insert('end',m[-22:])
        if self.ms:self.members.selection_set(0);self.selmember()
    def selmember(self,e=None):
        if not self.members.curselection():return
        p,s=self.ms[self.members.curselection()[0]].split('/');im=Image.open(self.lab.base/self.b/p/'recortes'/(s+'.png'));im=im.resize((max(1,im.width*3),max(1,im.height*3)));im.thumbnail((300,300));self.cphoto=ImageTk.PhotoImage(im);self.crop.configure(image=self.cphoto)
    def corrigir(self):
        if not self.g:return
        v=simpledialog.askstring('Pista manual','Leitura proposta (não é tradução confirmada):',initialvalue=self.gs[self.g]['leitura'])
        if v is not None:self.safe(lambda:(self.lab.corrigir(self.b,self.g,v),self.loadgroups(),self.analise()))
    def mover(self):
        if not self.g or not self.members.curselection():return
        m=self.ms[self.members.curselection()[0]];d=simpledialog.askstring('Corrigir grupo','Identificador do grupo de destino')
        if d:self.safe(lambda:(self.lab.mover(self.b,m,d),self.loadgroups()))
    def undo(self):
        if self.b:self.safe(lambda:(self.lab.desfazer(self.b),self.loadgroups(),self.analise()))
    def analise(self):
        self.result.delete('1.0','end')
        if self.modo_auto and self.face_auto is not None:
            self.result.insert('end',self.pesquisado.texto(self.face_auto));return
        if not self.p:return
        a=self.lab.analise(self.b,self.p);self.result.insert('end','TRANSCRIÇÃO POR PISTAS (□ = desconhecido)\n'+a['transcricao']+'\n\nFREQUÊNCIAS\n'+str(a['frequencias'])+'\n\nRELAÇÕES DE VIZINHANÇA\n')
        for e in a['arestas']:self.result.insert('end',f"{e['origem']} → {e['destino']}: {e['contagem']}\n")
    def memoria(self):
        from escriba.tela_memoria import abrir
        self.navegar(lambda:abrir(self))
    def fotos(self):
        if not self.p:return messagebox.showinfo('Escriba','Selecione a página de referência.')
        files=filedialog.askopenfilenames(title='Outras fotografias DA MESMA página',filetypes=[('Imagens','*.png *.jpg *.jpeg *.bmp *.tif *.webp')])
        if not files:return
        def work():
            from escriba.fotografias import registrar
            path,reports=registrar(self.lab,self.b,self.p,files)
            win=tk.Toplevel(self);win.title('Fusão experimental • revise o alinhamento')
            from escriba.frameless import report_header
            report_header(win,'Fusão experimental')
            im=Image.open(path);im.thumbnail((850,650));photo=ImageTk.PhotoImage(im)
            label=ttk.Label(win,image=photo);label.image=photo;label.pack()
            ttk.Label(win,text=f"{sum(r['aceito'] for r in reports)}/{len(reports)} fotografias alinhadas. Original preservado.").pack()
        self.safe(work)
    def ocr_local(self):
        from escriba.tela_ocr import abrir
        self.navegar(lambda:abrir(self))
    def semantica(self):
        from escriba.tela_semantica import abrir
        self.navegar(lambda:abrir(self))
    def decifracao(self):
        from escriba.tela_decifracao import abrir
        self.navegar(lambda:abrir(self))
    def morfologia(self):
        from escriba.tela_morfologia import abrir
        self.navegar(lambda:abrir(self))
    def linguas(self):
        from escriba.tela_lingua import abrir
        self.navegar(lambda:abrir(self))
    def quadros(self):
        from escriba.tela_quadros import abrir
        self.navegar(lambda:abrir(self))
    def estrutura(self):
        from escriba.tela_investigacao import abrir
        self.navegar(lambda:abrir(self))
    def ajuda(self):messagebox.showinfo('Tutorial','1. Crie um livro.\n2. Importe fotografias.\n3. Compare as etapas de preparação.\n4. Agrupe símbolos.\n5. Revise os recortes e ensine leituras.\n6. Analise frequências e vizinhanças.\nOs dados ficam neste computador.')
def principal():
    logging.basicConfig(filename=str(logs()/'escriba.log'),level=logging.INFO,format='%(asctime)s %(levelname)s %(message)s',encoding='utf-8')
    mutex=None
    try:
        if sys.platform=='win32':
            import ctypes
            kernel=ctypes.WinDLL('kernel32',use_last_error=True)
            kernel.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p]
            kernel.CreateMutexW.restype=ctypes.c_void_p
            mutex=kernel.CreateMutexW(None,False,'ESCRIBA.Desktop.Main')
            if not mutex:raise OSError(ctypes.get_last_error(),'Falha ao criar mutex do aplicativo')
            if ctypes.get_last_error()==183:
                # A instância existente permanece aberta, inclusive se estiver investigando.
                user=ctypes.WinDLL('user32',use_last_error=True)
                user.FindWindowW.argtypes=[ctypes.c_wchar_p,ctypes.c_wchar_p]
                user.FindWindowW.restype=ctypes.c_void_p
                user.IsWindowVisible.argtypes=[ctypes.c_void_p]
                user.ShowWindow.argtypes=[ctypes.c_void_p,ctypes.c_int]
                user.SetForegroundWindow.argtypes=[ctypes.c_void_p]
                for title in ('ESCRIBA | Investigação automática','ESCRIBA 2.5.3 • Laboratório de símbolos'):
                    h=user.FindWindowW(None,title)
                    if h and user.IsWindowVisible(h):
                        user.ShowWindow(h,9);user.SetForegroundWindow(h);break
                return 0
        if len(sys.argv)>2 and sys.argv[1]=='--self-test-ia':
            from escriba.ia_planejador import autoteste
            autoteste(sys.argv[2]);return 0
        if len(sys.argv)>2 and sys.argv[1]=='--analisar':
            from retroativo_main import executar
            r=executar(sys.argv[2],progresso=logging.info)
            return 1 if r['erros'] or r['estados_capturas'].get('erro') or r['estados_grafos'].get('erro') else 0
        app=App()
        def erro_tk(tipo,valor,tb):
            logging.error('Erro na interface',exc_info=(tipo,valor,tb))
            messagebox.showerror('ESCRIBA',f'{valor}\n\nDetalhes em {logs() / "escriba.log"}',parent=app)
        app.report_callback_exception=erro_tk
        if len(sys.argv)>2 and sys.argv[1]=='--self-test-cain':
            from escriba.cain24_selftest import run
            run(app,sys.argv[2]);return 0
        if len(sys.argv)>2 and sys.argv[1]=='--self-test-ui':
            app.project_panel.pack_forget();app._project_technical=True
            for w,opts in app.project_panel.legacy.items():w.pack(**opts,before=app.status)
            for w,opts in app._project_legacy_header_pack.items():w.pack(**opts)
            app.refresh()
            app.update()
            assert app.btn_continuar.winfo_ismapped()
            if os.environ.get('ESCRIBA_TEST_LIVRO'):
                assert '@acervo' in app.ids and app.modo_auto and app.pages.size()>0, 'Acervo automático ausente ou vazio'
                assert getattr(app,'photo',None) is not None and app.photo.width()>0 and app.face_auto is not None, 'Prévia da referência ausente: '+str(app.status.cget('text'))
                assert app.revisao_auto.winfo_ismapped() and app.vistas_auto.winfo_ismapped(), 'Controles da biblioteca não visíveis'
                assert app.pesquisado.confirmadas==0, 'Faces sintéticas promovidas indevidamente'
                app.folhear(1);app.update();assert app.face_auto is not None
            app.btn_continuar.invoke();app.update()
            w=app._investigador
            assert w.winfo_exists() and 'Investigação automática' in w.title()
            assert w.btn_iniciar.winfo_exists() and w.btn_preparar.winfo_exists()
            assert w.btn_aprofundar.winfo_ismapped() and w.btn_exportar.winfo_ismapped(), 'Rodapé de ações oculto após abrir investigação'
            assert app.state()=='withdrawn' and w.winfo_viewable()
            w2=app.retroativo();app.update()
            assert app._investigador is w
            w.btn_voltar.invoke();app.update()
            assert app.winfo_viewable() and not w.winfo_exists()
            app.btn_continuar.invoke();app.update()
            w=app._investigador
            assert app.state()=='withdrawn'
            app.tk.call(w.protocol('WM_DELETE_WINDOW'));app.update()
            assert app.winfo_viewable() and not w.winfo_exists()
            # Exercita também uma tela comum e o retorno pelo fechamento do Windows.
            app.linguas();app.update()
            tela=app._tela_ativa
            assert tela is not None and tela.winfo_viewable() and app.state()=='withdrawn'
            tela.destroy();app.update()
            assert app.winfo_viewable()
            Path(sys.argv[2]).write_text(json.dumps({'janela_principal':True,'botao_visivel':True,'investigador_aberto':True,'iniciar':True,'preparar':True,'principal_oculta':True,'retorno_botao':True,'retorno_x':True,'sem_duplicacao':True,'navegacao_biblioteca':True,'exportar_visivel':True,'aprofundar_visivel':True,'versao':'2.5.3'}),encoding='utf8')
            app.destroy();return 0
        app.mainloop();return 0
    except Exception as e:
        logging.exception('Falha ao abrir o ESCRIBA')
        if '--self-test-cain' not in sys.argv and '--self-test-ui' not in sys.argv and '--self-test-ia' not in sys.argv and '--analisar' not in sys.argv:
            try:
                root=tk.Tk();root.withdraw();messagebox.showerror('ESCRIBA — falha na abertura',f'{e}\n\nConsulte {logs() / "escriba.log"}',parent=root);root.destroy()
            except Exception:pass
        return 1
    finally:
        if mutex:
            kernel.CloseHandle.argtypes=[ctypes.c_void_p]
            kernel.CloseHandle(mutex)

if __name__=='__main__':sys.exit(principal())


