import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
from .memoria import Memoria
import json

def abrir(app):
    if not app.b:return messagebox.showinfo("Escriba","Selecione um livro.")
    m=Memoria(app.lab,app.b)
    win=tk.Toplevel(app);win.title("Memória e grafo local");win.geometry("850x600")
    bar=ttk.Frame(win);bar.pack(fill="x")
    from .frameless import install
    install(win,bar,compact=True)
    out=tk.Text(win,wrap="word");out.pack(fill="both",expand=True)
    def atualizar():
        r=m.sincronizar()
        out.delete("1.0","end")
        out.insert("end",json.dumps({"grafo":r,"hipoteses":m.hipoteses(),"historico_da_pagina":m.historico(app.p) if app.p and app.b==m.livro else []},ensure_ascii=False,indent=2))
    def pista():
        g=simpledialog.askstring("Pista","ID do grupo:",parent=win)
        if not g:return
        p=simpledialog.askstring("Pista","Leitura ou significado candidato:",parent=win)
        if not p:return
        peso=simpledialog.askfloat("Peso","Peso experimental 0 a 1:",minvalue=0,maxvalue=1,parent=win)
        if peso is None:return
        pos=messagebox.askyesnocancel("Evidência","Favorável? Não = contrária",parent=win)
        if pos is None:return
        fonte=simpledialog.askstring("Fonte","Origem da evidência:",parent=win)
        if not fonte:return
        i=m.pista(g,p,peso,1 if pos else -1,fonte);atualizar()
        messagebox.showinfo("Evidência",f"Registro {i}",parent=win)
    def revogar():
        i=simpledialog.askinteger("Revogar","ID da evidência:",parent=win)
        if i is not None:m.revogar(i);atualizar()
    for t,f in [("Revisar livro",atualizar),("Nova evidência",pista),("Revogar evidência",revogar)]:
        ttk.Button(bar,text=t,command=lambda f=f:app.safe(f)).pack(side="left")
    atualizar()
