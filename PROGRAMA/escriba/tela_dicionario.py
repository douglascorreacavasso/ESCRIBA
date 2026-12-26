import tkinter as tk
from tkinter import ttk, simpledialog, messagebox
import json
from .dicionario import Dicionario

def abrir(app):
    if not app.b:return messagebox.showinfo('Escriba','Selecione um livro.')
    d=Dicionario(app.lab,app.b); pagina=app.p
    w=tk.Toplevel(app);w.title('Dicionário experimental e tradução parcial');w.geometry('950x650')
    head=ttk.Frame(w,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    heading=ttk.Label(head,text='Sequências de grupos • hipóteses não são traduções',padding=8,style='MastSub.TLabel',wraplength=600);heading.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:heading.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(w,head,(heading,),compact=True)
    out=tk.Text(w,wrap='word');out.pack(fill='both',expand=True)
    def mostrar(a):
        out.delete('1.0','end');out.insert('end',json.dumps(a,ensure_ascii=False,indent=2))
    def registrar():
        s=simpledialog.askstring('Sequência','IDs de grupos separados por espaço',parent=w)
        if not s:return
        m=simpledialog.askstring('Significado','Significado candidato em português',parent=w)
        if not m:return
        f=simpledialog.askstring('Fonte','Origem da evidência',parent=w)
        if not f:return
        peso=simpledialog.askfloat('Peso','Peso experimental (0 a 1)',minvalue=0,maxvalue=1,parent=w)
        if peso is None:return
        e=simpledialog.askstring('Estado','experimental / validado_usuario / refutado',initialvalue='experimental',parent=w)
        if e is None:return
        if e=='validado_usuario' and not messagebox.askyesno('Validação','Você confirma manualmente esta leitura? Isto não prova a tradução.',parent=w):return
        d.registrar(s.split(),m,f,peso,e);mostrar(d.historico())
    bar=ttk.Frame(w);bar.pack(fill='x')
    ttk.Button(bar,text='Registrar / revisar entrada',command=lambda:app.safe(registrar)).pack(side='left')
    ttk.Button(bar,text='Histórico',command=lambda:app.safe(lambda:mostrar(d.historico()))).pack(side='left')
    ttk.Button(bar,text='Traduzir página selecionada',command=lambda:app.safe(lambda:mostrar(d.traduzir(pagina)))).pack(side='left')
    mostrar(d.historico())
