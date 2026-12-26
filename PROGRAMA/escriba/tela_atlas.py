import tkinter as tk
from tkinter import ttk
import cv2
from PIL import Image,ImageTk
from .atlas import pagina_atlas, miniatura, REFERENCIAS
from .comparacao_atlas import buscar

def abrir(app):
    if not app.b: raise ValueError("Selecione um livro")
    base=app.lab.base/app.b
    paginas=app.lab.paginas(app.b)
    if not paginas: raise ValueError("Importe páginas")
    win=tk.Toplevel(app);win.title("Atlas visual — candidatos, não traduções")
    page=tk.StringVar(value=app.p if app.p in paginas else paginas[0])
    tipo=tk.StringVar(value="texto_candidato")
    head=ttk.Frame(win);head.pack(fill="x")
    ttk.Combobox(head,textvariable=page,values=paginas,state="readonly",width=45).pack(side="left")
    from .frameless import install
    install(win,head,compact=True)
    ttk.Combobox(win,textvariable=tipo,values=["texto_candidato","micro","estrutura","todos"],state="readonly").pack()
    status=ttk.Label(win);status.pack()
    grid=ttk.Frame(win);grid.pack()
    state={"offset":0}
    def comparar(c):
        pares=buscar(state["mask"],state["d"]["componentes"],state["labels"],c)
        w=tk.Toplevel(win);w.title("Variantes candidatas — mesma página")
        head=ttk.Frame(w);head.pack(fill='x')
        label=ttk.Label(head,text=f"Alvo {c['id']} — distância gráfica, não leitura");label.pack(side='left',padx=5)
        from .frameless import install
        install(w,head,(label,),compact=True)
        origem=(state["d"],state["labels"])
        ttk.Button(w,text="Buscar em outras paginas",command=lambda:app.safe(lambda:cruzar(c,origem))).pack()
        def ref_fonetica(adicionar=False):
            from .referencia_fonetica import cadastrar,buscar_referencias,NOMES,MODOS
            from tkinter import filedialog,simpledialog
            pasta=base/"referencias_foneticas"
            if adicionar or not list(pasta.glob("*.json")):
                arquivo=filedialog.askopenfilename(parent=w,title="Imagem de referência: glifo escuro isolado")
                if not arquivo:return
                nome=simpledialog.askstring("Glifo",", ".join(NOMES),parent=w)
                if not nome:return
                modo=simpledialog.askstring("Modo",", ".join(MODOS),parent=w)
                if not modo:return
                fonte=simpledialog.askstring("Origem","Fonte da imagem de referência",parent=w)
                if not fonte:return
                cadastrar(pasta,arquivo,nome,modo,fonte)
            x,y,l,h=c["bbox"]
            res=buscar_referencias(pasta,origem[1][y:y+h,x:x+l]==c["id"])
            t=tk.Toplevel(w);t.title("Referências fonéticas candidatas")
            from .frameless import report_header
            report_header(t,'Referências fonéticas candidatas')
            txt=tk.Text(t,width=85,height=15);txt.pack()
            txt.insert("end","Nenhuma leitura confirmada.\\n")
            for r in res:txt.insert("end",f"{r['nome']} | {r['modo']} | {r['valor']} | distância {r['distancia']:.3f}\\n")
            if not res:txt.insert("end","Sem correspondência no limiar.")
            txt.config(state="disabled")
        ttk.Button(w,text="Comparar referência fonética",command=lambda:app.safe(ref_fonetica)).pack()
        ttk.Button(w,text="Adicionar referência",command=lambda:app.safe(lambda:ref_fonetica(True))).pack()
        g=ttk.Frame(w);g.pack()
        for j,(d,item) in enumerate([(0,c)]+pares):
            im=ImageTk.PhotoImage(Image.fromarray(miniatura(state["mask"],state["labels"],item)))
            b=ttk.Label(g,image=im,text=f"{item['id']} | {d:.2f}",compound="top")
            b.photo=im;b.grid(row=j//5,column=j%5)
    def cruzar(c,origem):
        from .cruzamento_atlas import busca, preparar
        from tkinter import simpledialog
        limite=simpledialog.askfloat("Distancia grafica","Limiar (0 a 2,5; menor = mais estrito)",initialvalue=1.25,minvalue=0,maxvalue=2.5,parent=win)
        if limite is None:return
        ausentes=[]
        def outras():
            for pid in paginas:
                if pid==origem[0]["pagina"]:continue
                m=cv2.imread(str(base/pid/"tinta.png"),0)
                if m is None:
                    ausentes.append(pid);continue
                yield preparar(255-m,pid)
        resultado=busca(c,origem,outras(),limiar=limite)
        from .laboratorio import save
        save(base/origem[0]["pagina"]/"cruzamento_atlas.json",{"alvo":c["id_atlas"],"limiar":limite,"paginas":resultado,"indisponiveis":ausentes})
        w=tk.Toplevel(win);w.title("Candidatos interpaginas")
        from .frameless import report_header
        report_header(w,'Candidatos interpaginas')
        txt=tk.Text(w,width=90,height=22);txt.pack()
        txt.insert("end","Paginas ausentes: "+", ".join(ausentes)+"\n")
        for r in resultado:
            txt.insert("end",f"{r['pagina']}: {r['quantidade']} candidatos\n")
            for v in r["candidatos"]:txt.insert("end",f"  {v['id_atlas'].split(':')[-1]} | {v['distancia']:.3f} | {v['bbox']}\n")
        txt.config(state="disabled")
    def render():
        for w in grid.winfo_children():w.destroy()
        items=[c for c in state["d"]["componentes"] if tipo.get()=="todos" or c["tipo"]==tipo.get()]
        start=min(state["offset"],max(0,((len(items)-1)//48)*48));state["offset"]=start
        status.config(text=f"{start+1 if items else 0}–{min(start+48,len(items))} de {len(items)}; clique para comparar variantes")
        for i,c in enumerate(items[start:start+48]):
            im=ImageTk.PhotoImage(Image.fromarray(miniatura(state["mask"],state["labels"],c)))
            b=ttk.Button(grid,image=im,text=str(c["id"]),compound="top",command=lambda c=c:app.safe(lambda:comparar(c)))
            b.photo=im;b.grid(row=i//8,column=i%8)
    def carregar(*args):
        pasta=base/page.get();state["d"]=pagina_atlas(pasta)
        state["mask"]=255-cv2.imread(str(pasta/"tinta.png"),0)
        _,state["labels"]=cv2.connectedComponents((state["mask"]>0).astype("uint8"),connectivity=8)
        state["offset"]=0;render()
    def mover(n):
        state["offset"]=max(0,state["offset"]+n);render()
    bar=ttk.Frame(win);bar.pack()
    ttk.Button(bar,text="Carregar página",command=lambda:app.safe(carregar)).pack(side="left")
    ttk.Button(bar,text="Anterior",command=lambda:mover(-48)).pack(side="left")
    ttk.Button(bar,text="Próxima",command=lambda:mover(48)).pack(side="left")
    def refs():
        w=tk.Toplevel(win);w.title("Referências externas — sem correspondências confirmadas")
        from .frameless import report_header
        report_header(w,'Referências externas — sem correspondências confirmadas')
        t=tk.Text(w,width=95,height=16);t.pack()
        for r in REFERENCIAS:t.insert("end",f"{r['sistema']} | {r['modo']}\n{r['fonte']}\n")
        t.config(state="disabled")
    ttk.Button(bar,text="Referências",command=refs).pack(side="left")
    def importar_fonte():
        from tkinter import filedialog,messagebox
        from .importacao_glifos import importar,ler_mapa
        fonte=filedialog.askopenfilename(parent=win,title="Fonte Tengwar local (TTF/OTF)",filetypes=[("Fontes","*.ttf *.otf")])
        if not fonte:return
        mapa=filedialog.askopenfilename(parent=win,title="Mapa JSON de códigos e modos",filetypes=[("JSON","*.json")])
        if not mapa:return
        r=importar(base/"referencias_foneticas",fonte,ler_mapa(mapa))
        messagebox.showinfo("Importação local",f"Importados: {len(r['importados'])}; recusados: {len(r['recusados'])}. Nenhuma leitura confirmada.",parent=win)
    ttk.Button(bar,text="Importar fonte + mapa",command=lambda:app.safe(importar_fonte)).pack(side="left")
    def carregar_alcarin():
        from tkinter import filedialog,messagebox
        from .alcarin import importar_alcarin
        fonte=filedialog.askopenfilename(parent=win,title="Alcarin Tengwar local",filetypes=[("Fontes","*.ttf *.otf")])
        if not fonte:return
        r=importar_alcarin(base/"referencias_foneticas",fonte)
        messagebox.showinfo("Alcarin",f"Referências: {len(r['importados'])}; recusadas: {len(r['recusados'])}. Marcas presentes na fonte: {r['perfil']['marcas_presentes']} (ainda não importadas). Nenhuma leitura do livro confirmada.",parent=win)
    ttk.Button(bar,text="Importar Alcarin",command=lambda:app.safe(carregar_alcarin)).pack(side="left")


    def marcas():
        from .modificadores import associar
        from .laboratorio import save
        res=associar(state["d"]["componentes"])
        save(base/state["d"]["pagina"]/"modificadores_candidatos.json",res)
        w=tk.Toplevel(win);w.title("Modificadores candidatos — sem leitura confirmada")
        from .frameless import report_header
        report_header(w,'Modificadores candidatos — sem leitura confirmada')
        txt=tk.Text(w,width=85,height=20);txt.pack()
        for r in res:
            txt.insert("end",f"{r['marca']} -> {r['base']} | {r['lado']} | ambiguo={r['ambiguo']}\\n")
        txt.config(state="disabled")
    ttk.Button(bar,text="Modificadores",command=lambda:app.safe(marcas)).pack(side="left")
    def catalogo_publico():
        from tkinter import filedialog, messagebox
        from .catalogo_referencias import buscar, exportar_sqlite
        w=tk.Toplevel(win);w.title("Catálogo público — referências, não traduções")
        w.geometry("850x520")
        filtro=tk.StringVar()
        head=ttk.Frame(w);head.pack(fill="x")
        entrada=ttk.Entry(head,textvariable=filtro);entrada.pack(side="left",fill="x",expand=True,padx=8,pady=6)
        from .frameless import install
        install(w,head,compact=True)
        ttk.Label(w,text="Pesquise por sistema, traço, elemento ou conceito.").pack()
        area=ttk.Frame(w);area.pack(fill="both",expand=True,padx=8,pady=6)
        texto=tk.Text(area,wrap="word",height=18)
        rolar=ttk.Scrollbar(area,command=texto.yview)
        texto.configure(yscrollcommand=rolar.set)
        rolar.pack(side="right",fill="y");texto.pack(side="left",fill="both",expand=True)
        def atualizar(*args):
            import json
            dados=buscar(filtro.get())
            texto.config(state="normal");texto.delete("1.0","end")
            texto.insert("end",f"{len(dados)} registros encontrados. Nenhuma tradução confirmada.\n\n")
            for v in dados:
                texto.insert("end",json.dumps(v,ensure_ascii=False,indent=2)+"\n\n")
            texto.config(state="disabled")
        def exportar():
            arquivo=filedialog.asksaveasfilename(parent=w,defaultextension=".sqlite",filetypes=[("SQLite","*.sqlite")],title="Criar banco novo de referências")
            if not arquivo:return
            try:
                totais=exportar_sqlite(arquivo)
            except Exception as e:
                messagebox.showerror("Exportação",str(e),parent=w);return
            messagebox.showinfo("Banco de referências",str(totais),parent=w)
        filtro.trace_add("write",atualizar)
        ttk.Button(w,text="Exportar banco SQLite",command=exportar).pack(pady=6)
        atualizar()
    ttk.Button(bar,text="Catálogo público",command=lambda:app.safe(catalogo_publico)).pack(side="left")
    tipo.trace_add("write",lambda *a:render() if "d" in state else None)
    carregar()
