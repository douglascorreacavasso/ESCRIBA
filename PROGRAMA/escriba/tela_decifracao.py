import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from pathlib import Path
import json
from .lingua import linhas_pagina
from .decifracao import decifrar,registrar
def abrir(app):
    if not app.p:return messagebox.showinfo("Escriba","Selecione uma página agrupada.")
    b,p=app.b,app.p
    w=tk.Toplevel(app);w.title("Decifração experimental — substituição");w.geometry("850x600")
    head=ttk.Frame(w,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    heading=ttk.Label(head,text="Hipótese monoalfabética • não é tradução confirmada",style='MastSub.TLabel',wraplength=600);heading.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:heading.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(w,head,(heading,),compact=True)
    out=tk.Text(w,wrap="word");out.pack(fill="both",expand=True)
    def executar():
        f=filedialog.askopenfilename(parent=w,filetypes=[("Corpus UTF-8","*.txt")])
        if not f:return
        pistas=simpledialog.askstring("Pistas","Mapa JSON opcional: identificador do grupo → caractere. Use {} se desconhecido.",initialvalue="{}",parent=w)
        if pistas is None:return
        def run():
            if Path(f).stat().st_size>2000000:raise ValueError("Corpus acima de 2 MB")
            r=decifrar(linhas_pagina(app.lab,b,p),Path(f).read_text(encoding="utf-8-sig"),json.loads(pistas))
            path=registrar(app.lab,b,p,r)
            out.delete("1.0","end");out.insert("end",json.dumps(r,ensure_ascii=False,indent=2)+"\\nSalvo: "+str(path))
        app.safe(run)
    ttk.Button(w,text="Selecionar corpus local e testar",command=executar).pack(pady=6)
