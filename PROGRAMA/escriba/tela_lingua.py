import tkinter as tk
from tkinter import ttk,filedialog,simpledialog,messagebox
import json
from .lingua import Biblioteca,linhas_pagina,perfil
from .investigacao import teste_sequencias

def abrir(app):
    bib=Biblioteca(app.lab.base.parent/'linguas')
    w=tk.Toplevel(app);w.title('Biblioteca linguística local');w.geometry('850x580')
    head=ttk.Frame(w,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    ttk.Label(head,text='Comparação exploratória • não identifica idiomas nem traduz').pack(side='left',pady=8)
    from .frameless import install
    install(w,head,tuple(head.winfo_children()))
    out=tk.Text(w,wrap='word');out.pack(fill='both',expand=True)
    def mostrar(d):
        out.delete('1.0','end');out.insert('end',json.dumps(d,ensure_ascii=False,indent=2))
    def importar():
        f=filedialog.askopenfilename(parent=w,filetypes=[('Texto UTF-8','*.txt')])
        if not f:return
        vals=[]
        for label in ('Idioma','Sistema de escrita','Fonte','Licença / permissão'):
            v=simpledialog.askstring('Metadados',label,parent=w)
            if not v:return
            vals.append(v)
        app.safe(lambda:mostrar(bib.importar(f,*vals)))
    def comparar():
        if not app.p:return messagebox.showinfo('Escriba','Selecione uma página e agrupe os símbolos.',parent=w)
        def run():
            ls=linhas_pagina(app.lab,app.b,app.p)
            mostrar(dict(perfil=perfil(ls),controle=teste_sequencias(ls),referencias=bib.comparar(ls),
               aviso='Distância de distribuição de frequências, não probabilidade de idioma.'))
        app.safe(run)
    bar=ttk.Frame(w);bar.pack(fill='x')
    for t,c in [('Importar corpus TXT',importar),('Listar perfis',lambda:app.safe(lambda:mostrar(bib.listar()))),('Comparar página',comparar)]:
        ttk.Button(bar,text=t,command=c).pack(side='left',padx=4,pady=5)
    mostrar(bib.listar())
