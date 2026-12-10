"""Teste de operação Tk; execute em ambiente com display (ex.: xvfb-run)."""
import tkinter as tk
from tkinter import ttk,messagebox
from tempfile import TemporaryDirectory
from pathlib import Path
import json
from escriba.lexico_evidencial import chave,salvar
from escriba.tela_grafo_investigativo import abrir
from escriba.alinhamento_narrativo import guardar
from escriba.grafo_investigativo import compativel
sha='1'*64;box=[.1,.2,.3,.4];e=dict(id='E1',texto='roubo',intervalo=[0,5]);l=dict(origem_sha256=sha,fonte_narrativa='2'*64,eventos_elegiveis=[e],inscricoes=[dict(id='S01',chave=chave(sha,box),caixa=box,conceitos=[dict(conceito='roubo')])]);a=dict(origem={'sha256':sha},eventos=[e],inscricoes=[dict(id='S01',legenda=box,eventos=['E1'],conceitos=['roubo'],lacuna_possivel=True)],cenarios=[dict(direcao='direta',arranjos=1)])
assert compativel(l,a)
with TemporaryDirectory() as p:
    salvar(p,l);guardar(p,a);root=tk.Tk();root.withdraw();erros=[];messagebox.showerror=lambda *args,**kw:erros.append(args)
    w=abrir(root,p);root.update()
    def walk(w):
        for c in w.winfo_children():yield c;yield from walk(c)
    botoes={c.cget('text'):c for c in walk(w) if isinstance(c,ttk.Button)}
    botoes['Recalcular fila'].invoke();root.update();botoes['Salvar grafo JSON'].invoke();root.update()
    files=list(Path(p).glob('grafo_investigativo_*.json'));assert len(files)==1 and not erros,erros
    r=json.loads(files[0].read_text(encoding='utf8'));assert r['resumo']['hipoteses']==1 and r['resumo']['significados_confirmados']==0 and r['fila'][0]['tipo']=='completar_relato'
    root.destroy()
print('Tk: seleção de fontes, cálculo da fila e salvamento aprovados')
