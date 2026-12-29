import time,json, tkinter as tk
from pathlib import Path
from tkinter import ttk
from threading import Thread,Event
from queue import Queue,Empty
from .ciclo_investigativo import Ciclo

def abrir(parent,pasta,construir):
    """Opt-in: only while this window and the app are open. No network or system service."""
    w=tk.Toplevel(parent);w.title('Ciclo investigativo incremental');w.geometry('900x680')
    root=parent._root()
    if not hasattr(root,'_ultima_atividade_escriba'):
        root._ultima_atividade_escriba=time.monotonic()
        def atividade(_):root._ultima_atividade_escriba=time.monotonic()
        for ev in ('<Motion>','<KeyPress>','<ButtonPress>','<MouseWheel>','<Button-4>','<Button-5>'):
            root.bind_all(ev,atividade,add='+')
    auto=tk.BooleanVar(master=w,value=False);stop=Event();q=Queue();st={'rodando':False,'fechando':False,'ultima':0,'assinatura':None,'pendentes':True}
    head=ttk.Frame(w,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    status=ttk.Label(head,text='Modo automático desativado. Nenhuma tradução é confirmada pelo ciclo.',style='MastSub.TLabel',wraplength=600);status.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:status.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(w,head,(status,),compact=True)
    bar=ttk.Frame(w);bar.pack(fill='x');txt=tk.Text(w,wrap='word');txt.pack(fill='both',expand=True)
    def assinatura():
        # Metadados apenas: não reler todas as fotografias quando a fila está esgotada.
        p=Path(pasta);out=[]
        for f in [*p.glob('*.json'),*p.glob('*.sqlite3'),*p.glob('*.sqlite3-wal'),*p.glob('p_*/original.bin'),*p.glob('p_*/fotografias/*.bin')]:
            if f.name.startswith(('ciclo_investigativo.sqlite3','executor_investigativo.sqlite3')):continue
            try:
                info=f.stat();out.append((str(f),info.st_size,info.st_mtime_ns))
            except OSError:continue
        return tuple(sorted(out))
    def iniciar(manual=False,repetir=False):
        if st['rodando'] or st['fechando']:return
        stop.clear();st['rodando']=True;st['ultima']=time.monotonic();status.configure(text='Reavaliando dependências locais…')
        def trabalho():
            try:
                c=Ciclo(pasta);c.atualizar(construir())
                if repetir:c.repetir_erros()
                n=c.rodar(limite=20 if manual else 1,segundos=10,cancelar=stop.is_set)
                q.put(('resultado',(n,c.relatorio(),assinatura())))
            except Exception as e:q.put(('erro',str(e)))
            finally:q.put(('fim',None))
        Thread(target=trabalho,daemon=True).start()
    def pausa():auto.set(False);stop.set();status.configure(text='Pausando após a tarefa atual…' if st['rodando'] else 'Pausado.')
    def fechar():
        pausa();st['fechando']=True
        if not st['rodando']:w.destroy()
    def poll():
        try:
            while True:
                t,v=q.get_nowait()
                if t=='resultado':
                    n,r,sig=v;st['assinatura']=sig;st['pendentes']=bool(r['estados'].get('pendente'));txt.delete('1.0','end');txt.insert('end',json.dumps(r,ensure_ascii=False,indent=2));status.configure(text=f'{n} tarefas novas nesta rodada; {r["estados"]}; {len(r["novas_tarefas"])} solicitações de revisão.')
                elif t=='erro':status.configure(text='Erro: '+v);auto.set(False)
                elif t=='fim':
                    st['rodando']=False
                    if st['fechando']:w.destroy();return
        except Empty:pass
        now=time.monotonic()
        if auto.get() and not st['rodando'] and now-root._ultima_atividade_escriba>=30 and now-st['ultima']>=15:
            st['ultima']=now
            if st['pendentes'] or assinatura()!=st['assinatura']:iniciar()
        w.after(250,poll)
    ttk.Checkbutton(bar,text='Investigar após 30 s de ociosidade',variable=auto,command=lambda:stop.set() if not auto.get() else None).pack(side='left')
    ttk.Button(bar,text='Executar agora',command=lambda:iniciar(True)).pack(side='left')
    ttk.Button(bar,text='Repetir erros',command=lambda:iniciar(True,True)).pack(side='left')
    ttk.Button(bar,text='Pausar',command=pausa).pack(side='left')
    ttk.Button(bar,text='Fechar',command=fechar).pack(side='right')
    w.protocol('WM_DELETE_WINDOW',fechar);w.after(250,poll);return w
