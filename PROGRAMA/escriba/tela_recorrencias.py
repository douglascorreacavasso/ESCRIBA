import json,threading,queue,tkinter as tk
from pathlib import Path
from tkinter import ttk,messagebox
from .recorrencias import listar,investigar,guardar
from . import isolamento_central as central
from . import tracos_locais as tracos
from . import gramatica_grafica as grafica
from . import reconhecimento_adaptativo as adaptativo
from . import assinaturas_distintivas as distintivas
from . import composicao_fonetica as composicao

def abrir(parent,pasta):
    w=tk.Toplevel(parent);w.title('Recorrências entre páginas');w.geometry('900x680')
    head=ttk.Frame(w,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    heading=ttk.Label(head,text='Cadastre regiões no Zoom isolado. Selecione 2 a 64 regiões; raízes e modificadores aceita uma.',style='MastSub.TLabel',wraplength=600);heading.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:heading.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(w,head,(heading,),compact=True)
    lb=tk.Listbox(w,selectmode='extended',exportselection=False,height=9);lb.pack(fill='x')
    txt=tk.Text(w,wrap='word');txt.pack(fill='both',expand=True)
    status=ttk.Label(w,text='Pronto');status.pack(fill='x');bar=ttk.Frame(w);bar.pack(fill='x');state={'itens':[],'r':None};q=queue.Queue()
    def refresh():
        state['itens']=listar(pasta);state['r']=None;lb.delete(0,'end')
        for r,p in state['itens']:lb.insert('end',f"{r['pagina']} | {r['tipo']} | {r['sha256'][:8]} | {r['caixa']}")
    def poll():
        try:ok,r=q.get_nowait()
        except queue.Empty:w.after(100,poll);return
        run.configure(state='normal');at.configure(state='normal');iso.configure(state='normal');part.configure(state='normal');gram.configure(state='normal');ada.configure(state='normal');dist.configure(state='normal');fon.configure(state='normal')
        if not ok:status.configure(text=str(r));return
        state['r']=r;txt.delete('1.0','end');txt.insert('end',json.dumps(r,ensure_ascii=False,indent=2));status.configure(text='Análise concluída. Nenhuma leitura atribuída.')
    def rodar(modo=False):
        itens=[state['itens'][i] for i in lb.curselection()];state['r']=None;state['central']=modo
        if len(itens)<(1 if modo=='fonetica' else 2):raise ValueError('Selecione pelo menos duas regiões.')
        run.configure(state='disabled');at.configure(state='disabled');iso.configure(state='disabled');part.configure(state='disabled');gram.configure(state='disabled');ada.configure(state='disabled');dist.configure(state='disabled');fon.configure(state='disabled');status.configure(text='Investigando…')
        def work():
            try:q.put((True,composicao.investigar(itens,Path(pasta)/'referencias_foneticas') if modo=='fonetica' else (distintivas.investigar if modo=='distintivas' else adaptativo.investigar if modo=='adaptativo' else grafica.investigar if modo=='gramatica' else tracos.investigar if modo=='partes' else central.investigar if modo else investigar)(itens)))
            except Exception as e:q.put((False,str(e)))
        threading.Thread(target=work,daemon=True).start();w.after(100,poll)
    def salvar():
        if state['r'] is None:raise ValueError('Execute a análise primeiro.')
        status.configure(text='Salvo: '+(composicao.guardar if state.get('central')=='fonetica' else distintivas.guardar if state.get('central')=='distintivas' else adaptativo.guardar if state.get('central')=='adaptativo' else grafica.guardar if state.get('central')=='gramatica' else tracos.guardar if state.get('central')=='partes' else central.guardar if state.get('central') else guardar)(pasta,state['r']).name)
    def safe(f):
        try:f()
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=w)
    at=ttk.Button(bar,text='Atualizar',command=lambda:safe(refresh));at.pack(side='left')
    run=ttk.Button(bar,text='Investigar selecionadas',command=lambda:safe(rodar));run.pack(side='left')
    iso=ttk.Button(bar,text='Comparar traços centrais',command=lambda:safe(lambda:rodar(True)));iso.pack(side='left')
    part=ttk.Button(bar,text='Comparar partes',command=lambda:safe(lambda:rodar('partes')));part.pack(side='left')
    bar2=ttk.Frame(w);bar2.pack(fill='x')
    gram=ttk.Button(bar2,text='Gramática gráfica',command=lambda:safe(lambda:rodar('gramatica')));gram.pack(side='left')
    ada=ttk.Button(bar2,text='Reconhecimento adaptativo',command=lambda:safe(lambda:rodar('adaptativo')));ada.pack(side='left')
    dist=ttk.Button(bar2,text='Assinaturas distintivas',command=lambda:safe(lambda:rodar('distintivas')));dist.pack(side='left')
    bar3=ttk.Frame(w);bar3.pack(fill='x')
    fon=ttk.Button(bar3,text='Raízes e modificadores',command=lambda:safe(lambda:rodar('fonetica')));fon.pack(side='left')
    ttk.Button(bar3,text='Salvar relatório',command=lambda:safe(salvar)).pack(side='left');refresh();return w
