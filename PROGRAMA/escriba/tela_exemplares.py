"""Revisão explícita de exemplares na biblioteca do livro."""
import tkinter as tk
from tkinter import ttk,messagebox
from pathlib import Path
import hashlib,json
from .exemplares import Biblioteca
from .consenso_fotos import tinta

def abrir(parent,path,caixa,crop,consenso=None):
    p=Path(path)
    if p.name!="original.bin":
        messagebox.showwarning("Exemplares","Importe a fotografia no livro antes de cadastrar exemplares.",parent=parent)
        return
    try:
        b=Biblioteca(p.parent.parent);sha=hashlib.sha256(p.read_bytes()).hexdigest()
        m=tinta(crop) if consenso is None else consenso[1]
    except Exception as e:
        messagebox.showerror("Exemplares",str(e),parent=parent);return
    w=tk.Toplevel(parent);w.title("Biblioteca gráfica — revisão de exemplares");w.geometry("800x570")
    head=ttk.Frame(w,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    heading=ttk.Label(head,text="Identifique a mesma página lógica com o mesmo rótulo em todas as fotografias.",style='MastSub.TLabel',wraplength=600);heading.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:heading.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(w,head,(heading,),compact=True)
    frame=ttk.Frame(w);frame.pack(fill="x",padx=8,pady=5)
    pag=tk.StringVar();fam=tk.StringVar();nota=tk.StringVar();dec=tk.StringVar(value="incerto")
    for i,(label,var) in enumerate((("Página lógica",pag),("Família gráfica",fam),("Nota",nota))):
        ttk.Label(frame,text=label).grid(row=i,column=0,sticky="w");ttk.Entry(frame,textvariable=var,width=48).grid(row=i,column=1,sticky="ew")
    ttk.Label(frame,text="Decisão").grid(row=3,column=0,sticky="w")
    ttk.Combobox(frame,textvariable=dec,values=("incerto","semelhante","diferente"),state="readonly").grid(row=3,column=1,sticky="w")
    frame.columnconfigure(1,weight=1)
    txt=tk.Text(w,wrap="word");txt.pack(fill="both",expand=True,padx=8)
    def mostrar(r):
        txt.delete("1.0","end");txt.insert("end",json.dumps(r,ensure_ascii=False,indent=2))
    def guardar():
        try:
            if not fam.get().strip():raise ValueError("Informe uma família gráfica; não use um significado como confirmação.")
            ident=b.cadastrar(m,sha,pag.get(),caixa,"foto" if consenso is None else "consenso",None if consenso is None else consenso[0])
            b.revisar(ident,fam.get(),dec.get(),nota.get())
            mostrar({"id":ident,"familia":fam.get(),"decisao":dec.get(),"significado":None,"pronuncia":None})
        except Exception as e:messagebox.showerror("Exemplares",str(e),parent=w)
    def buscar():
        try:
            if not pag.get().strip():raise ValueError("Informe a página lógica da consulta.")
            mostrar(b.buscar(m,pag.get().strip(),sha))
        except Exception as e:messagebox.showerror("Exemplares",str(e),parent=w)
    bar=ttk.Frame(w);bar.pack(fill="x",padx=8,pady=5)
    ttk.Button(bar,text="Registrar revisão",command=guardar).pack(side="left")
    ttk.Button(bar,text="Buscar famílias revisadas",command=buscar).pack(side="left",padx=6)
    ttk.Label(w,text="Apenas hipóteses gráficas. Nenhuma pronúncia ou tradução é herdada.").pack(anchor="w",padx=8)
    return w
