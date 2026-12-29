import tkinter as tk
from tkinter import ttk,messagebox
import json
from .lexico_evidencial import listar,avaliar,revisar

def abrir(parent,pasta):
    w=tk.Toplevel(parent);w.title('Léxico de evidências — hipóteses');w.geometry('900x650')
    analyses=listar(pasta); nomes=[i[:12] for i,_ in analyses]
    head=ttk.Frame(w,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    heading=ttk.Label(head,text='Investigações salvas em Séries e narrativas → Investigar partes e raízes gráficas',style='MastSub.TLabel',wraplength=600);heading.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:heading.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(w,head,(heading,),compact=True)
    combo=ttk.Combobox(w,state='readonly',values=nomes);combo.pack(fill='x')
    items=ttk.Combobox(w,state='readonly');items.pack(fill='x')
    txt=tk.Text(w,wrap='word');txt.pack(fill='both',expand=True)
    conceito=ttk.Entry(w);ttk.Label(w,text='Conceito candidato').pack(anchor='w');conceito.pack(fill='x')
    nota=ttk.Entry(w);ttk.Label(w,text='Justificativa / evidência / correção').pack(anchor='w');nota.pack(fill='x')
    def atual(*_):
        if combo.current()<0:return
        r=avaliar(pasta,analyses[combo.current()][1]); idx=items.current(); txt.delete('1.0','end')
        if idx>=0:txt.insert('end',json.dumps(r['inscricoes'][idx],ensure_ascii=False,indent=2))
    def selecionar(*_):
        if combo.current()<0:return
        r=analyses[combo.current()][1];items.configure(values=[a['id'] for a in r['inscricoes']]);items.current(0);atual()
    def registrar(d):
        try:
            if combo.current()<0 or items.current()<0:raise ValueError('Selecione investigação e inscrição')
            a=analyses[combo.current()][1]['inscricoes'][items.current()];revisar(pasta,a['chave'],conceito.get(),d,nota.get());atual()
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=w)
    combo.bind('<<ComboboxSelected>>',selecionar);items.bind('<<ComboboxSelected>>',atual)
    bar=ttk.Frame(w);bar.pack(fill='x')
    for d,t in [('pista','Registrar pista'),('rejeitado','Rejeitar conceito'),('incerto','Marcar incerto')]:ttk.Button(bar,text=t,command=lambda d=d:registrar(d)).pack(side='left',expand=True,fill='x')
    if analyses:combo.current(0);selecionar()
    else:txt.insert('end','Nenhuma investigação léxica salva neste livro. Execute a análise de raízes primeiro.')
    return w
