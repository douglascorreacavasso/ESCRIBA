import tkinter as tk
from tkinter import ttk,messagebox
from threading import Thread,Event
from queue import Queue,Empty
import json
from .executor_investigativo import Executor

def abrir(parent,pasta,grafo):
    w=tk.Toplevel(parent);w.title('Executor investigativo local');w.geometry('900x700')
    ex=Executor(pasta,grafo);fila=Queue();stop=Event();estado={'rodando':False,'fechando':False}
    head=ttk.Frame(w,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    status=ttk.Label(head,text='Checkpoint por tarefa. Nenhuma tradução é confirmada automaticamente.',style='MastSub.TLabel',wraplength=600);status.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:status.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(w,head,(status,),compact=True)
    barra=ttk.Frame(w);barra.pack(fill='x');txt=tk.Text(w,wrap='word');txt.pack(fill='both',expand=True)
    def atualizar():
        r=ex.relatorio();txt.delete('1.0','end');txt.insert('end',json.dumps(r,ensure_ascii=False,indent=2));status.configure(text=str(r['estados']))
    def iniciar():
        if estado['rodando']:return
        stop.clear();estado['rodando']=True;btn.configure(state='disabled');retry.configure(state='disabled')
        def trabalho():
            try:ex.executar(100,stop.is_set,lambda r:fila.put(('passo',r['estado'])))
            except Exception as e:fila.put(('erro',str(e)))
            finally:fila.put(('fim',None))
        Thread(target=trabalho,daemon=True).start()
    def poll():
        try:
            while True:
                t,v=fila.get_nowait()
                if t=='passo':status.configure(text='Checkpoint salvo: '+v)
                elif t=='erro':messagebox.showerror('Escriba',v,parent=w)
                elif t=='fim':
                    estado['rodando']=False
                    if estado['fechando']:w.destroy();return
                    btn.configure(state='normal');retry.configure(state='normal');atualizar()
        except Empty:pass
        w.after(120,poll)
    def repetir():
        if not estado['rodando']:ex.repetir_erros();atualizar()
    def fechar():
        stop.set()
        if estado['rodando']:estado['fechando']=True;status.configure(text='Parando após a tarefa atual…')
        else:w.destroy()
    btn=ttk.Button(barra,text='Executar / retomar',command=iniciar);btn.pack(side='left')
    ttk.Button(barra,text='Pausar após tarefa',command=stop.set).pack(side='left')
    retry=ttk.Button(barra,text='Repetir erros',command=repetir);retry.pack(side='left')
    ttk.Button(barra,text='Fechar',command=fechar).pack(side='left')
    w.protocol('WM_DELETE_WINDOW',fechar);atualizar();w.after(120,poll);return w
