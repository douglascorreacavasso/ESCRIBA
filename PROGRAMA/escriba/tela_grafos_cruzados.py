import json, tkinter as tk
from tkinter import ttk,messagebox
from .grafos_cruzados import listar_grafos,ler_grafos,cruzar,guardar

def abrir(parent,pasta):
    w=tk.Toplevel(parent);w.title('Cruzamento de grafos do livro');w.geometry('920x680')
    head=ttk.Frame(w,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    heading=ttk.Label(head,text='Selecione os grafos salvos deste livro (Ctrl/Shift). Revisões antigas não contam como novas provas.',style='MastSub.TLabel',wraplength=600);heading.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:heading.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(w,head,(heading,),compact=True)
    lb=tk.Listbox(w,selectmode='extended',height=7,exportselection=False);lb.pack(fill='x')
    txt=tk.Text(w,wrap='word');txt.pack(fill='both',expand=True)
    bar=ttk.Frame(w);bar.pack(fill='x');status=ttk.Label(w,text='Salve grafos na ferramenta Grafo e fila antes de cruzar.');status.pack(fill='x')
    dados={'arquivos':[],'r':None}
    def atualizar():
        dados['arquivos']=listar_grafos(pasta);dados['r']=None;lb.delete(0,'end');txt.delete('1.0','end')
        for p in dados['arquivos']:lb.insert('end',p.name)
    def rodar():
        dados['r']=None;r=cruzar(ler_grafos([dados['arquivos'][i] for i in lb.curselection()]));dados['r']=r
        txt.delete('1.0','end');txt.insert('end',json.dumps({k:r[k] for k in ('resumo','conflitos','pontes','fila','aviso')},ensure_ascii=False,indent=2));status.configure(text='Auditoria concluída; as tarefas exigem revisão.')
    def salvar():
        if dados['r'] is None:raise ValueError('Execute o cruzamento primeiro.')
        status.configure(text='Salvo: '+guardar(pasta,dados['r']).name)
    def safe(f):
        try:f()
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=w)
    for t,f in [('Atualizar grafos',atualizar),('Cruzar selecionados',rodar),('Salvar relatório',salvar)]:ttk.Button(bar,text=t,command=lambda f=f:safe(f)).pack(side='left',expand=True,fill='x')
    atualizar();return w
