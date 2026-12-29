import tkinter as tk
from tkinter import ttk, messagebox
from .ocr_local import idiomas, reconhecer, traduzir, registrar

def abrir(app):
    if not app.p: return messagebox.showinfo("Escriba","Selecione uma página.")
    pasta=app.lab.base/app.b/app.p
    win=tk.Toplevel(app); win.title("OCR e tradução local"); win.geometry("900x600")
    bar=ttk.Frame(win);bar.pack(fill="x")
    from .frameless import install
    install(win,bar,compact=True)
    try: disponiveis=idiomas()
    except (RuntimeError,OSError): disponiveis=[]
    lang=ttk.Combobox(bar,values=disponiveis,width=15);lang.set("por");lang.pack(side="left")
    origem=ttk.Entry(bar,width=8);origem.insert(0,"pt");origem.pack(side="left")
    ttk.Label(bar,text="Código de origem Argos (ex.: en, es, pt)").pack(side="left")
    pane=ttk.Panedwindow(win,orient="horizontal");pane.pack(fill="both",expand=True)
    a=tk.Text(pane,wrap="word");b=tk.Text(pane,wrap="word");pane.add(a,weight=1);pane.add(b,weight=1)
    def ocr():
        r=reconhecer(pasta/"original.png",lang.get());registrar(pasta,r)
        a.delete("1.0","end");a.insert("end",r["texto"])
    def trad():
        text=a.get("1.0","end-1c");out=traduzir(text,origem.get())
        registrar(pasta,dict(texto=text,traducao=out,origem=origem.get(),estado="traducao_nao_revisada"))
        b.delete("1.0","end");b.insert("end",out)
    ttk.Button(bar,text="Reconhecer",command=lambda:app.safe(ocr)).pack(side="left")
    ttk.Button(bar,text="Traduzir",command=lambda:app.safe(trad)).pack(side="left")
    ttk.Label(win,text="Somente idiomas conhecidos. Resultados não revisados; registros locais versionados.").pack()
