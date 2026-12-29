import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
from .morfologia import analisar_pagina,pista_fonetica

def abrir(app):
    if not app.p: return messagebox.showinfo('Escriba','Selecione uma página.')
    b,p=app.b,app.p
    win=tk.Toplevel(app);win.title('Morfologia e fonética experimental');win.geometry('850x600')
    head=ttk.Frame(win,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    heading=ttk.Label(head,text='Componentes gráficos candidatos — não são fonemas confirmados',style='MastSub.TLabel',wraplength=600);heading.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:heading.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(win,head,(heading,),compact=True)
    text=tk.Text(win,wrap='word');text.pack(fill='both',expand=True)
    def run():
        d=analisar_pagina(app.lab,b,p)
        text.delete('1.0','end')
        text.insert('end',f"Glifos analisados: {len(d['glifos'])}\n"+d['observacao']+'\n\n')
        for g in sorted(d['familias'],key=lambda x:-x['ocorrencias']):
            text.insert('end',f"{g['id']} — {g['ocorrencias']} ocorrências\n")
    def hint():
        group=simpledialog.askstring('Grupo','ID do grupo de glifos',parent=win)
        if not group:return
        sound=simpledialog.askstring('Pista','Som candidato (não confirmado)',parent=win)
        if not sound:return
        weight=simpledialog.askfloat('Peso','0.2, 0.6 ou 0.9',parent=win)
        if weight is not None:
            pista_fonetica(app.lab,b,group,sound,weight);messagebox.showinfo('Escriba','Pista experimental salva.',parent=win)
    ttk.Button(win,text='Analisar componentes',command=lambda:app.safe(run)).pack(fill='x')
    ttk.Button(win,text='Registrar pista fonética',command=lambda:app.safe(hint)).pack(fill='x')
