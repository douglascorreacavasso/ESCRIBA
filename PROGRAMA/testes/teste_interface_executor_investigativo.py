import tkinter as tk,time
from tkinter import ttk
from tempfile import TemporaryDirectory
from escriba.tela_executor_investigativo import abrir
from escriba.executor_investigativo import Executor
from escriba.grafo_investigativo import construir
from escriba.lexico_evidencial import chave
s='1'*64;b=[.1,.2,.3,.4];g=construir(dict(origem_sha256=s,fonte_narrativa='2'*64,eventos_elegiveis=[],inscricoes=[dict(id='S01',chave=chave(s,b),caixa=b,conceitos=[dict(conceito='roubo')])]))
with TemporaryDirectory() as p:
    root=tk.Tk();root.withdraw();w=abrir(root,p,g)
    def walk(w):
        for c in w.winfo_children():yield c;yield from walk(c)
    btn={c.cget('text'):c for c in walk(w) if isinstance(c,ttk.Button)};btn['Executar / retomar'].invoke()
    for _ in range(100):
        root.update();time.sleep(.025)
        if str(btn['Executar / retomar'].cget('state'))=='normal':break
    assert Executor(p,g).relatorio()['estados']=={'aguarda_evidencia':2}
    assert str(btn['Executar / retomar'].cget('state'))=='normal'
    btn['Fechar'].invoke();root.update();root.destroy()
print('Tk: execução em thread, atualização, checkpoint e fechamento aprovados')
