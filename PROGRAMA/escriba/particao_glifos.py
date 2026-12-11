"""Agrupamento lógico de tinta: não apaga, inventa ou desloca pixels."""
import hashlib
import copy
from .integridade_revisao import mascara as validar_mascara, ids_validos, pontos_validos, operacoes_validas
import json
import uuid
import tkinter as tk
from tkinter import ttk, messagebox
import cv2
import numpy as np
from PIL import Image, ImageTk
from .laboratorio import save


class Particao:
    def __init__(self, mascara):
        self.base = validar_mascara(mascara)
        if self.base.ndim!=2 or not self.base.size:
            raise ValueError("Máscara inválida")
        _,self.original=cv2.connectedComponents(self.base.astype(np.uint8),connectivity=8)
        self.rotulos=self.original.copy()
        self.ops=[]
        self.pos=0
        self.sha=hashlib.sha256(str(self.base.shape).encode()+self.base.tobytes()).hexdigest()

    def _aplicar(self, op):
        r=self.rotulos
        ids=sorted(set(map(int,op["ids"])))
        if not ids or ids[0]<=0 or any(not (r==i).any() for i in ids):
            raise ValueError("Seleção inválida")
        if op["tipo"]=="unir":
            if len(ids)<2:
                raise ValueError("Selecione pelo menos dois componentes")
            r[np.isin(r,ids)]=ids[0]
        elif op["tipo"]=="separar":
            if len(ids)!=1:
                raise ValueError("Selecione exatamente um grupo")
            (x,y),(X,Y)=op["linha"]
            h,w=r.shape
            if not all(0<=a<w and 0<=b<h for a,b in ((x,y),(X,Y))) or (x,y)==(X,Y):
                raise ValueError("Linha inválida")
            yy,xx=np.where(r==ids[0])
            lado=(X-x)*(yy.astype(np.int64)-y)-(Y-y)*(xx.astype(np.int64)-x)>0
            if not lado.any() or lado.all():
                raise ValueError("A linha deve dividir a tinta em dois grupos")
            r[yy[lado],xx[lado]]=int(r.max())+1
        else:
            raise ValueError("Operação desconhecida")

    def editar(self, tipo, ids, linha=None):
        op=dict(tipo=tipo,ids=ids_validos(ids))
        if tipo=="separar" and linha is None:
            raise ValueError("Linha obrigatória")
        if linha is not None:
            op["linha"]=pontos_validos(linha,self.base.shape,quantidade=2)
        self._aplicar(op)
        self.ops=self.ops[:self.pos]+[op]
        self.pos+=1

    def reconstruir(self):
        self.rotulos=self.original.copy()
        for op in self.ops[:self.pos]:
            self._aplicar(op)

    def desfazer(self):
        if self.pos:
            self.pos-=1
            self.reconstruir()

    def refazer(self):
        if self.pos<len(self.ops):
            self.pos+=1
            self.reconstruir()

    def dados(self):
        r=self.rotulos
        # Catálogo compacto; a máscara e as operações são a fonte de verdade.
        ys,xs=np.nonzero(r)
        ids=r[ys,xs]
        n=int(r.max())+1
        cont=np.bincount(ids,minlength=n)
        xmin=np.full(n,r.shape[1],dtype=np.int32)
        ymin=np.full(n,r.shape[0],dtype=np.int32)
        xmax=np.zeros(n,dtype=np.int32)
        ymax=np.zeros(n,dtype=np.int32)
        np.minimum.at(xmin,ids,xs)
        np.minimum.at(ymin,ids,ys)
        np.maximum.at(xmax,ids,xs)
        np.maximum.at(ymax,ids,ys)
        grupos=[dict(id=int(i),caixa=[int(xmin[i]),int(ymin[i]),int(xmax[i])+1,int(ymax[i])+1],
                     pixels=int(cont[i]),estado="candidato") for i in np.flatnonzero(cont)]
        return dict(versao=1,sha256=self.sha,shape=list(r.shape),operacoes=copy.deepcopy(self.ops[:self.pos]),
                    grupos=grupos,traducao_confirmada=False)

    def carregar(self,d):
        ops=operacoes_validas(d,self.base.shape,self.sha)
        novo=Particao(self.base)
        for op in ops:
            if not {"tipo","ids"}<=op.keys():
                raise ValueError("Operação incompleta")
            novo.editar(op["tipo"],op["ids"],op.get("linha"))
        self.rotulos,self.ops,self.pos=novo.rotulos,novo.ops,novo.pos


def abrir(parent,pasta,mascara):
    ed=Particao(mascara)
    caminho=pasta/"particao_manual.json"
    if caminho.exists():
        try:
            ed.carregar(json.loads(caminho.read_text(encoding="utf8")))
        except (ValueError,KeyError,TypeError,OSError) as exc:
            if not messagebox.askyesno("Partição",str(exc)+" Arquivar a revisão anterior e iniciar uma nova partição?",parent=parent):
                return
            try:
                arquivo=pasta/("particao_arquivada_"+uuid.uuid4().hex+".json")
                caminho.rename(arquivo)
            except OSError as erro:
                messagebox.showerror("Partição",str(erro),parent=parent)
                return
            ed=Particao(mascara)
    w=tk.Toplevel(parent)
    w.title("ESCRIBA — Unir e separar glifos")
    w.geometry("1080x760")
    w.transient(parent)
    selecionados=set()
    inicio=None
    salvo=ed.dados()["operacoes"]
    estado=tk.StringVar()
    modo=tk.StringVar(value="selecionar")
    zoom=tk.DoubleVar(value=1.)
    barra=ttk.Frame(w);barra.pack(fill="x")
    painel=ttk.Frame(w);painel.pack(fill="both",expand=True)
    painel.rowconfigure(0,weight=1);painel.columnconfigure(0,weight=1)
    canvas=tk.Canvas(painel,background="#ddd")
    canvas.grid(row=0,column=0,sticky="nsew")
    for ori,cmd,key,loc in (("horizontal",canvas.xview,"xscrollcommand",(1,0)),("vertical",canvas.yview,"yscrollcommand",(0,1))):
        sb=ttk.Scrollbar(painel,orient=ori,command=cmd)
        sb.grid(row=loc[0],column=loc[1],sticky="ew" if ori=="horizontal" else "ns")
        canvas.configure(**{key:sb.set})
    ttk.Label(w,textvariable=estado).pack(fill="x")
    ttk.Label(w,text="Clique na tinta para selecionar/desselecionar. Para separar: selecione um grupo e arraste a linha de divisão.").pack(fill="x")
    h,larg=ed.base.shape
    escala=min(1.,900/larg,570/h)
    sx=sy=escala

    def render(*_):
        nonlocal sx,sy
        r=ed.rotulos
        ids=np.arange(int(r.max())+1,dtype=np.int64)
        cores=np.stack((70+ids*53%130,70+ids*97%130,70+ids*151%130),axis=1).astype(np.uint8)
        cores[0]=255
        for i in selecionados:
            if i<len(cores):
                cores[i]=[240,40,70]
        f=min(escala*zoom.get(),(12_000_000/(h*larg))**.5)
        W,H=max(1,round(larg*f)),max(1,round(h*f))
        sx,sy=W/larg,H/h
        # Redimensiona rótulos antes de colorir para reduzir memória.
        pequenos=cv2.resize(r.astype(np.float32),(W,H),interpolation=cv2.INTER_NEAREST).astype(np.int32)
        canvas.photo=ImageTk.PhotoImage(Image.fromarray(cores[pequenos]))
        canvas.delete("all")
        canvas.create_image(0,0,anchor="nw",image=canvas.photo)
        canvas.configure(scrollregion=(0,0,W,H))
        estado.set(f"Selecionados: {len(selecionados)} | Operações: {ed.pos} | Tinta preservada")

    def ponto(e):
        x,y=canvas.canvasx(e.x),canvas.canvasy(e.y)
        if 0<=x<larg*sx and 0<=y<h*sy:
            return min(larg-1,int(x/sx)),min(h-1,int(y/sy))

    def operar(tipo,linha=None):
        try:
            ed.editar(tipo,selecionados,linha)
        except ValueError as exc:
            messagebox.showwarning("Partição",str(exc),parent=w)
            return
        selecionados.clear()
        modo.set("selecionar")
        render()

    def pressionar(e):
        nonlocal inicio
        inicio=ponto(e)
        if inicio is None:
            return
        if modo.get()=="selecionar":
            x,y=inicio
            i=int(ed.rotulos[y,x])
            if i:
                selecionados.symmetric_difference_update({i})
            render()

    def mover(e):
        if modo.get()=="separar" and inicio is not None:
            p=ponto(e)
            if p is not None:
                canvas.delete("divisao")
                canvas.create_line(inicio[0]*sx,inicio[1]*sy,p[0]*sx,p[1]*sy,fill="#d11234",width=2,tags="divisao")

    def soltar(e):
        nonlocal inicio
        p=ponto(e)
        canvas.delete("divisao")
        if modo.get()=="separar" and inicio is not None and p is not None:
            operar("separar",[inicio,p])
        inicio=None

    def historico(refazer=False):
        (ed.refazer if refazer else ed.desfazer)()
        selecionados.clear()
        render()

    def gravar():
        nonlocal salvo
        try:
            d=ed.dados()
            save(caminho,d)
            salvo=d["operacoes"]
            estado.set("Partição local salva. Grupos ainda são candidatos.")
            return True
        except OSError as exc:
            messagebox.showerror("ESCRIBA",str(exc),parent=w)
            return False

    def fechar():
        if ed.ops[:ed.pos]!=salvo:
            v=messagebox.askyesnocancel("Partição","Salvar alterações?",parent=w)
            if v is None or (v and not gravar()):
                return
        w.destroy()

    ttk.Radiobutton(barra,text="Selecionar",variable=modo,value="selecionar").pack(side="left")
    ttk.Button(barra,text="Unir selecionados",command=lambda:operar("unir")).pack(side="left")
    ttk.Radiobutton(barra,text="Separar por linha",variable=modo,value="separar").pack(side="left")
    ttk.Button(barra,text="Limpar seleção",command=lambda:(selecionados.clear(),render())).pack(side="left")
    ttk.Button(barra,text="Desfazer",command=historico).pack(side="left")
    ttk.Button(barra,text="Refazer",command=lambda:historico(True)).pack(side="left")
    ttk.Button(barra,text="Salvar",command=gravar).pack(side="right")
    ttk.Scale(barra,from_=.5,to=8,variable=zoom,command=render).pack(side="left",fill="x",expand=True)
    canvas.bind("<ButtonPress-1>",pressionar)
    canvas.bind("<B1-Motion>",mover)
    canvas.bind("<ButtonRelease-1>",soltar)
    w.protocol("WM_DELETE_WINDOW",fechar)
    render()
    w.grab_set()
    return w
