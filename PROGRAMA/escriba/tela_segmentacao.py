"""Revisão manual não destrutiva da máscara de tinta."""
import hashlib
import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
import cv2
import numpy as np
from .segmentacao import analisar, visualizar
from .laboratorio import save
from . import aprendizado_mascara as aprendizado
from . import particao_glifos
import json


from .integridade_revisao import EditorMascara


def abrir(app):
    if not app.b or not app.p:
        raise ValueError("Selecione uma página.")
    pasta = app.lab.base/app.b/app.p
    mask = cv2.imread(str(pasta/"tinta.png"), 0)
    if mask is None:
        raise ValueError("Imagem de tinta indisponível.")
    editor = EditorMascara(255-mask)
    # Mantém as saídas da segmentação automática anteriores.
    d = analisar(255-mask)
    save(pasta/"segmentacao_alternativa.json", d)
    cv2.imwrite(str(pasta/"segmentacao_alternativa.png"), visualizar(255-mask,d))
    caminho = pasta/"revisao_mascara.json"
    if caminho.exists():
        editor.carregar(json.loads(caminho.read_text(encoding="utf8")))
    folha = cv2.imread(str(pasta/"folha.png"))
    alinhada = folha is not None and folha.shape[:2] == editor.base.shape
    if alinhada:
        folha = cv2.cvtColor(folha, cv2.COLOR_BGR2RGB)
    win = tk.Toplevel(app)
    win.title("Segmentação alternativa — lápis e borracha")
    win.geometry("1080x760")
    ferramentas = ttk.Frame(win)
    ferramentas.pack(fill="x")
    from .frameless import install
    install(win,ferramentas,compact=True)
    ferramenta = tk.StringVar(value="lapis")
    modo = tk.StringVar(value="Sobreposição" if alinhada else "Máscara corrigida")
    raio = tk.IntVar(value=3)
    zoom = tk.DoubleVar(value=1.0)
    estado = tk.StringVar()
    sujo = False
    sugestoes = None
    trilha = []
    traco = None
    escala = min(1., 900/editor.base.shape[1], 570/editor.base.shape[0])
    sx = sy = escala
    for nome, valor in (("Lápis","lapis"),("Borracha","borracha")):
        ttk.Radiobutton(ferramentas,text=nome,value=valor,variable=ferramenta).pack(side="left",padx=4)
    ttk.Label(ferramentas,text="Raio (px)").pack(side="left")
    ttk.Spinbox(ferramentas,from_=1,to=100,width=4,textvariable=raio).pack(side="left")
    barra = ttk.Frame(win)
    barra.pack(fill="x")
    painel = ttk.Frame(win)
    painel.pack(fill="both",expand=True)
    painel.rowconfigure(0,weight=1)
    painel.columnconfigure(0,weight=1)
    canvas = tk.Canvas(painel,background="#dddddd")
    canvas.grid(row=0,column=0,sticky="nsew")
    for ori,cmd,key,loc in (("horizontal",canvas.xview,"xscrollcommand",(1,0)),("vertical",canvas.yview,"yscrollcommand",(0,1))):
        sb=ttk.Scrollbar(painel,orient=ori,command=cmd)
        sb.grid(row=loc[0],column=loc[1],sticky="ew" if ori=="horizontal" else "ns")
        canvas.configure(**{key:sb.set})
    ttk.Label(win,textvariable=estado).pack(fill="x")
    ttk.Label(win,text="Edite a máscara, não a fotografia. Adições em verde, remoções em vermelho; traços não são traduções.").pack(fill="x")

    def render(*_):
        nonlocal sx,sy
        b=editor.base
        a=editor.atual
        v=modo.get()
        if v=="Folha" and alinhada:
            im=folha
        elif v=="Sobreposição" and alinhada:
            im=folha.copy()
            im[a.astype(bool)]=(im[a.astype(bool)]*.45+np.array([30,170,230])*.55).astype(np.uint8)
            im[(a>0)&(b==0)]=[0,190,70]
            im[(a==0)&(b>0)]=[225,60,60]
        elif v=="Sugestões de aprendizado" and sugestoes is not None:
            im=folha.copy() if alinhada else cv2.cvtColor(255-a*255,cv2.COLOR_GRAY2RGB)
            im[sugestoes["adicionar"] & (a==0)]=[0,190,70]
            im[sugestoes["remover"] & (a>0)]=[225,60,60]
        elif v=="Máscara original":
            im=255-b*255
        elif v=="Componentes automáticos":
            im=cv2.cvtColor(visualizar(b,d),cv2.COLOR_BGR2RGB)
        elif v=="Componentes revisados":
            im=cv2.cvtColor(visualizar(a,analisar(a)),cv2.COLOR_BGR2RGB)
        else:
            im=255-a*255
        h,w=b.shape
        f=min(escala*zoom.get(),(12_000_000/(h*w))**.5)
        W,H=max(1,round(w*f)),max(1,round(h*f))
        sx,sy=W/w,H/h
        pil=Image.fromarray(im).resize((W,H),Image.Resampling.NEAREST)
        canvas.photo=ImageTk.PhotoImage(pil)
        canvas.delete("all")
        canvas.create_image(0,0,anchor="nw",image=canvas.photo)
        canvas.configure(scrollregion=(0,0,W,H))
        estado.set(f"Operações: {editor.pos} | +{np.count_nonzero((a>0)&(b==0))} px / -{np.count_nonzero((a==0)&(b>0))} px | "+("Não salvo" if sujo else "Sem alterações pendentes"))

    def ponto(e):
        h,w=editor.base.shape
        x,y=canvas.canvasx(e.x),canvas.canvasy(e.y)
        if not (0<=x<w*sx and 0<=y<h*sy):
            return None
        return min(w-1,int(x/sx)),min(h-1,int(y/sy))

    def inicio(e):
        nonlocal traco
        trilha.clear()
        if modo.get() not in ("Sobreposição","Máscara corrigida"):
            estado.set("Selecione Sobreposição ou Máscara corrigida para editar.")
            return
        p=ponto(e)
        try:
            r=raio.get()
            if not 1<=r<=100:
                raise ValueError()
        except (tk.TclError,ValueError):
            estado.set("Raio inválido: use 1 a 100.")
            return
        if p is not None:
            trilha.append(p)
            traco=(ferramenta.get(),r)

    def mover(e):
        if not trilha:
            return
        p=ponto(e)
        if p is None:
            fim(e)
            return
        a=trilha[-1]
        trilha.append(p)
        canvas.create_line(a[0]*sx,a[1]*sy,p[0]*sx,p[1]*sy,
                           fill="#00aa44" if traco[0]=="lapis" else "#ef4444",
                           width=max(1,(2*traco[1]+1)*sx),capstyle="round")

    def fim(e):
        nonlocal sujo
        if not trilha:
            return
        p=ponto(e)
        if p is not None:
            trilha.append(p)
        editor.traco(traco[0],trilha,traco[1])
        trilha.clear()
        sujo=True
        render()

    def historico(refazer=False):
        nonlocal sujo
        antes=editor.pos
        (editor.refazer if refazer else editor.desfazer)()
        if editor.pos!=antes:
            sujo=True
        render()

    def gravar():
        nonlocal sujo
        try:
            save(caminho,editor.dados())
            # O JSON é a fonte de verdade; PNG e catálogo são derivados.
            if not cv2.imwrite(str(pasta/"mascara_revisada.png"),255-editor.atual*255):
                raise OSError("Não foi possível gravar a máscara revisada.")
            save(pasta/"segmentacao_revisada.json",analisar(editor.atual))
        except Exception as ex:
            messagebox.showerror("ESCRIBA",str(ex),parent=win)
            return False
        sujo=False
        render()
        return True

    def aprovar_aprendizado():
        nonlocal sugestoes
        if not messagebox.askyesno("Aprendizado local",
            "Confirma que revisou TODA a máscara desta página, inclusive áreas sem correções? "
            "Somente confirme se a página inteira estiver correta. "
            "Isso não confirma a tradução.",parent=win):
            return
        if not gravar():
            return
        try:
            aprendizado.aprovar(pasta)
            sugestoes=None
            render()
            messagebox.showinfo("ESCRIBA","Página aprovada como exemplo local.",parent=win)
        except Exception as ex:
            messagebox.showerror("ESCRIBA",str(ex),parent=win)

    def revogar_aprendizado():
        nonlocal sugestoes
        try:
            (pasta/"aprendizado_aprovacao.json").unlink(missing_ok=True)
            sugestoes=None
            render()
            messagebox.showinfo("ESCRIBA","Aprovação removida. A revisão foi preservada.",parent=win)
        except OSError as ex:
            messagebox.showerror("ESCRIBA",str(ex),parent=win)

    def mostrar_sugestoes():
        nonlocal sugestoes
        sugestoes=None
        try:
            sugestoes=aprendizado.sugerir(pasta.parent,pasta)
            modo.set("Sugestões de aprendizado")
            render()
            messagebox.showinfo("Sugestões experimentais",
                f"Base: {sugestoes['paginas']} outras imagens aprovadas. "
                "Verde: possível adição; vermelho: possível remoção. "
                "Nenhuma alteração aplicada. Confira na fotografia e use lápis ou borracha.",parent=win)
        except Exception as ex:
            render()
            messagebox.showwarning("ESCRIBA",str(ex),parent=win)

    def abrir_particao():
        if not gravar():
            return
        try:
            particao_glifos.abrir(win,pasta,editor.atual.copy())
        except Exception as ex:
            messagebox.showerror("ESCRIBA",str(ex),parent=win)

    def fechar():
        if sujo:
            resposta=messagebox.askyesnocancel("ESCRIBA","Salvar correções locais?",parent=win)
            if resposta is None or (resposta and not gravar()):
                return
        win.destroy()

    ttk.Button(ferramentas,text="Desfazer",command=historico).pack(side="left")
    ttk.Button(ferramentas,text="Refazer",command=lambda:historico(True)).pack(side="left")
    ttk.Button(ferramentas,text="Salvar revisão",command=gravar).pack(side="right")
    ttk.Button(barra,text="Aprovar página para aprender",command=aprovar_aprendizado).pack(side="left")
    ttk.Button(barra,text="Revogar aprovação",command=revogar_aprendizado).pack(side="left")
    ttk.Button(barra,text="Sugerir correções",command=mostrar_sugestoes).pack(side="left")
    ttk.Button(ferramentas,text="Unir / separar glifos",command=abrir_particao).pack(side="left")
    opcoes=["Máscara corrigida","Máscara original","Componentes automáticos","Componentes revisados","Sugestões de aprendizado"]
    if alinhada:
        opcoes += ["Folha","Sobreposição"]
    combo=ttk.Combobox(barra,state="readonly",textvariable=modo,values=opcoes,width=25)
    combo.pack(side="left")
    combo.bind("<<ComboboxSelected>>",render)
    ttk.Label(barra,text="Zoom").pack(side="left")
    ttk.Scale(barra,from_=0.5,to=8,variable=zoom,command=render).pack(side="left",fill="x",expand=True)
    canvas.bind("<ButtonPress-1>",inicio)
    canvas.bind("<B1-Motion>",mover)
    canvas.bind("<ButtonRelease-1>",fim)
    win.bind("<Control-z>",lambda e:historico())
    win.bind("<Control-y>",lambda e:historico(True))
    win.bind("<Control-s>",lambda e:gravar())
    win.protocol("WM_DELETE_WINDOW",fechar)
    render()
    return win
