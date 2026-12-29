import tkinter as tk
from tkinter import ttk,messagebox,filedialog
from pathlib import Path
import json
from .conceitos_contextuais import analisar_texto, revisar, guardar

def abrir(parent,pasta,texto=''):
    w=tk.Toplevel(parent);w.title('Conceitos e relações — léxico contextual');w.geometry('900x720')
    head=ttk.Frame(w,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    heading=ttk.Label(head,text='Relato em português (não é transcrição do caderno)',style='MastSub.TLabel',wraplength=600);heading.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:heading.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(w,head,(heading,),compact=True)
    src=tk.Text(w,height=8,wrap='word');src.pack(fill='x');src.insert('1.0',texto)
    bar=ttk.Frame(w);bar.pack(fill='x')
    campos=[]
    for label in ('Termo ou expressão','Conceito candidato','Justificativa'):
        col=ttk.Frame(bar);col.pack(side='left',fill='x',expand=True);ttk.Label(col,text=label).pack(anchor='w');e=ttk.Entry(col);e.pack(fill='x');campos.append(e)
    out=tk.Text(w,wrap='word');out.pack(fill='both',expand=True)
    status=ttk.Label(w,text='As associações são hipóteses sobre o relato, não leituras de símbolos.');status.pack(fill='x')
    def run():
        fonte=src.get('1.0','end-1c');r=analisar_texto(fonte,pasta);r['texto_fonte']=fonte;f=guardar(pasta,r);out.delete('1.0','end');out.insert('end',json.dumps(r,ensure_ascii=False,indent=2));status.configure(text='Salvo: '+f.name)
    def safe(fn):
        try:fn()
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=w)
    def rev(d):
        revisar(pasta,campos[0].get(),campos[1].get(),d,campos[2].get());status.configure(text='Revisão salva.');
        if src.get('1.0','end-1c').strip():run()
    def recuperar():
        f=filedialog.askopenfilename(parent=w,initialdir=pasta,filetypes=[('Narrativas JSON','narrativa_*.json'),('Análises JSON','conceitos_contextuais_*.json')])
        if not f:return
        p=Path(f)
        if p.resolve().parent!=Path(pasta).resolve() or p.stat().st_size>8_000_000:raise ValueError('Selecione um relato salvo neste livro (até 8 MB).')
        dado=json.loads(p.read_text(encoding='utf8'));fonte=dado.get('texto_fonte')
        if not isinstance(fonte,str) or not fonte.strip() or len(fonte)>100000:raise ValueError('Arquivo sem relato válido.')
        src.delete('1.0','end');src.insert('1.0',fonte);run()
    buttons=ttk.Frame(w);buttons.pack(fill='x',before=out)
    for t,f in [('Reabrir relato',recuperar),('Analisar e salvar',run),('Propor associação',lambda:rev('propor')),('Rejeitar associação',lambda:rev('rejeitar'))]:ttk.Button(buttons,text=t,command=lambda f=f:safe(f)).pack(side='left',expand=True,fill='x')
    return w
