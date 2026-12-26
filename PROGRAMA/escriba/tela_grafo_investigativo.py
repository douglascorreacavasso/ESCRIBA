import json, tkinter as tk
from tkinter import ttk,messagebox
from pathlib import Path
from .grafo_investigativo import reconstruir,guardar,compativel
from .lexico_evidencial import listar
from .navegacao import navegar


def abrir(parent,pasta):
    w=tk.Toplevel(parent);w.title('Grafo e fila de investigação');w.geometry('960x720')
    head=ttk.Frame(w,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    heading=ttk.Label(head,text='Escolha uma investigação léxica. Recalcular relê as revisões locais.',style='MastSub.TLabel',wraplength=600);heading.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:heading.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(w,head,(heading,),compact=True)
    cb=ttk.Combobox(w,state='readonly');cb.pack(fill='x')
    ac=ttk.Combobox(w,state='readonly');ac.pack(fill='x')
    dados={'lexicos':[],'alinhamentos':[],'resultado':None}
    txt=tk.Text(w,wrap='word');txt.pack(fill='both',expand=True)
    status=ttk.Label(w,text='Prioridade de investigação não é confiança de tradução.');status.pack(fill='x')
    def safe(f):
        try:f()
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=w)
    def escolher(*_):
        dados['resultado']=None;dados['alinhamentos']=[None]
        if cb.current()>=0:
            l=dados['lexicos'][cb.current()][1]
            for p in sorted(Path(pasta).glob('alinhamento_narrativo_*.json'),key=lambda x:x.stat().st_mtime,reverse=True):
                if p.stat().st_size>8_000_000:continue
                try:r=json.loads(p.read_text(encoding='utf8'))
                except (OSError,ValueError):continue
                if compativel(l,r):dados['alinhamentos'].append((p,r))
        ac['values']=['Sem alinhamento']+[x[0].name for x in dados['alinhamentos'][1:]];ac.current(0)
        if len(dados['alinhamentos'])>1:ac.current(1)
        txt.delete('1.0','end');txt.insert('end','Selecione o alinhamento e clique Recalcular.')
    def atualizar():
        dados['lexicos']=listar(pasta);cb['values']=[i[:16]+' — '+str(len(r['inscricoes']))+' inscrições' for i,r in dados['lexicos']]
        if dados['lexicos']:cb.current(0)
        escolher()
    def run():
        dados['resultado']=None
        if cb.current()<0:raise ValueError('Execute primeiro a investigação de partes e raízes.')
        a=dados['alinhamentos'][ac.current()];r=reconstruir(pasta,dados['lexicos'][cb.current()][0],a[1] if a else None);dados['resultado']=r
        txt.delete('1.0','end');txt.insert('end',json.dumps({'resumo':r['resumo'],'fila':r['fila'],'aviso':r['aviso']},ensure_ascii=False,indent=2));status.configure(text='Investigação reconstruída; revise as tarefas sugeridas.')
    def gravar():
        if dados['resultado'] is None:raise ValueError('Recalcule antes de salvar.')
        status.configure(text='Salvo: '+guardar(pasta,dados['resultado']).name)
    def executar():
        if dados['resultado'] is None:raise ValueError('Recalcule antes de executar.')
        from .tela_executor_investigativo import abrir as abrir_executor
        navegar(w,lambda:abrir_executor(w,pasta,dados['resultado']))
    def ciclo():
        if cb.current()<0:raise ValueError('Selecione uma investigação léxica.')
        ident=dados['lexicos'][cb.current()][0]
        a=dados['alinhamentos'][ac.current()]
        # A investigação mantém a fonte selecionada; revisões locais são relidas a cada rodada.
        def fonte():
            from .lexico_evidencial import listar
            l=dict(listar(pasta))[ident]
            r=json.loads(a[0].read_text(encoding='utf8')) if a and a[0].exists() else None
            return reconstruir(pasta,ident,r if compativel(l,r) else None)
        from .tela_ciclo_investigativo import abrir as abrir_ciclo
        navegar(w,lambda:abrir_ciclo(w,pasta,fonte))
    cb.bind('<<ComboboxSelected>>',lambda e:safe(escolher));ac.bind('<<ComboboxSelected>>',lambda e:dados.update(resultado=None))
    bar=ttk.Frame(w);bar.pack(fill='x',before=txt)
    for t,f in [('Atualizar fontes',atualizar),('Recalcular fila',run),('Salvar grafo JSON',gravar),('Executar fila',executar),('Ciclo automático',ciclo)]:ttk.Button(bar,text=t,command=lambda f=f:safe(f)).pack(side='left',expand=True,fill='x')
    atualizar();return w
