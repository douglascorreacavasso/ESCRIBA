import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import json, hashlib
from .lexico_evidencial import listar, avaliar
from .contextos_cruzados import carregar, registrar, investigar, estado


def abrir(app):
    if not app.b:return messagebox.showinfo('Escriba','Selecione um livro.')
    pasta=app.lab.base/app.b
    win=tk.Toplevel(app);win.title('Contraste entre páginas — M8.7g');win.geometry('900x640')
    head=ttk.Frame(win,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    heading=ttk.Label(head,text='Cadastre páginas lógicas, temas e revisões gráficas. Hipóteses não são traduções.',style='MastSub.TLabel',wraplength=600);heading.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:heading.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(win,head,(heading,),compact=True)
    ids=app.lab.paginas(app.b); analises=listar(pasta)
    nomes=[json.loads((pasta/p/'meta.json').read_text(encoding='utf8'))['nome'] for p in ids]
    foto=ttk.Combobox(win,state='readonly',values=[f'{i+1}: {n}' for i,n in enumerate(nomes)]);foto.pack(fill='x')
    if app.p in ids:foto.current(ids.index(app.p))
    elif ids:foto.current(0)
    pagina=ttk.Entry(win);pagina.pack(fill='x');ttk.Label(win,text='ID da página lógica (ex.: 21; use o mesmo para fotos da mesma página)').pack(anchor='w')
    def guardar(t,d):
        try:
            d.update(pagina=pagina.get(),nota=simpledialog.askstring('Evidência','Justificativa da decisão (obrigatória)',parent=win) or '')
            registrar(pasta,t,d);relatorio()
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=win)
    def sha():
        if foto.current()<0:raise ValueError('Selecione a fotografia.')
        return hashlib.sha256((pasta/ids[foto.current()]/'original.bin').read_bytes()).hexdigest()
    def cadastrar():
        try:guardar('foto',{'sha256':sha()})
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=win)
    ttk.Button(win,text='Cadastrar foto na página lógica',command=cadastrar).pack(fill='x')
    conceito=ttk.Entry(win);conceito.pack(fill='x');ttk.Label(win,text='Conceito temático (ausente somente se conteúdo revisado)').pack(anchor='w')
    bar=ttk.Frame(win);bar.pack(fill='x')
    for v in ('presente','ausente','desconhecido'):ttk.Button(bar,text='Tema: '+v,command=lambda v=v:guardar('tema',{'conceito':conceito.get(),'estado':v})).pack(side='left',expand=True,fill='x')
    combo=ttk.Combobox(win,state='readonly',values=[k[:12] for k,_ in analises]);combo.pack(fill='x')
    itens=ttk.Combobox(win,state='readonly');itens.pack(fill='x')
    def selecionar(*_):
        if combo.current()<0:return
        a=analises[combo.current()][1]['inscricoes'];itens.configure(values=[x['id'] for x in a]);itens.set('');
        if a:itens.current(0)
        relatorio()
    combo.bind('<<ComboboxSelected>>',selecionar)
    def revisar(v):
        try:
            if combo.current()<0 or itens.current()<0:raise ValueError('Escolha análise e inscrição.')
            a=analises[combo.current()][1]['inscricoes'][itens.current()];d={'inscricao':a['chave'],'estado':v}
            if v=='presente_revisado':
                q=simpledialog.askstring('Localização revisada','Caixa normalizada x,y,X,Y (0 a 1), após revisar símbolo inteiro no zoom.',parent=win)
                if not q:return
                d.update(sha256=sha(),caixa=[float(x) for x in q.split(',')])
            guardar('ocorrencia',d)
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=win)
    bar2=ttk.Frame(win);bar2.pack(fill='x')
    for v,t in [('presente_revisado','Inscrição inteira presente'),('ausente_revisado','Ausência revisada'),('incerto','Incerto')]:ttk.Button(bar2,text=t,command=lambda v=v:revisar(v)).pack(side='left',expand=True,fill='x')
    txt=tk.Text(win,wrap='word');txt.pack(fill='both',expand=True)
    def relatorio():
        ev=carregar(pasta);txt.delete('1.0','end')
        if combo.current()<0:txt.insert('end','Registros locais: '+str(len(ev))+'\nExecute a investigação de raízes para obter um léxico.');return
        r=investigar(avaliar(pasta,analises[combo.current()][1]),ev)
        txt.insert('end',json.dumps(r,ensure_ascii=False,indent=2))
    ttk.Button(win,text='Recalcular contraste',command=relatorio).pack(fill='x')
    if analises:combo.current(0);selecionar()
    else:relatorio()
    return win
