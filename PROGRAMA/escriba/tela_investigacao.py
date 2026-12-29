import tkinter as tk
from tkinter import ttk,simpledialog,messagebox
from PIL import Image,ImageTk
from .investigacao import Investigacao

def abrir(app):
    if not app.p:return messagebox.showinfo('Escriba','Selecione uma página.')
    inv=Investigacao(app.lab,app.b,app.p)
    win=tk.Toplevel(app);win.title('Escriba — Estrutura e evidências');win.geometry('1100x760')
    left=ttk.Frame(win);left.pack(side='left',fill='both',expand=True)
    right=ttk.Frame(win,padding=8);right.pack(side='right',fill='both',expand=True)
    head=ttk.Frame(right);head.pack(fill='x')
    caption=ttk.Label(head,text='Estrutura',style='Section.TLabel');caption.pack(side='left',padx=4)
    from .frameless import install
    install(win,head,(caption,),compact=True)
    im=Image.open(inv.lab.base/inv.livro/inv.pagina/'caixas.png'); W,H=im.size;im.thumbnail((590,680));sx=im.width/W;sy=im.height/H
    photo=ImageTk.PhotoImage(im); canvas=tk.Canvas(left,width=im.width,height=im.height);canvas.pack();canvas.photo=photo
    lst=tk.Listbox(right,height=12,exportselection=False);lst.pack(fill='x')
    out=tk.Text(right,wrap='word',width=50);out.pack(fill='both',expand=True)
    tipo=ttk.Combobox(left,state='readonly',values=['elemento','receita','titulo','formula','texto','diagrama','anotacao']);tipo.set('elemento');tipo.pack()
    ttk.Label(left,text='Arraste uma caixa para adicionar uma região.').pack()
    def refresh():
        canvas.delete('all');canvas.create_image(0,0,anchor='nw',image=photo);lst.delete(0,'end')
        for r in inv.estado()['regioes']:
            x,y,w,h=r['bbox'];canvas.create_rectangle(x*sx,y*sy,(x+w)*sx,(y+h)*sy,outline='#b51d72',width=2);canvas.create_text(x*sx,y*sy,anchor='sw',text=r['id'],fill='#7a164f')
            lst.insert('end',r['id']+' / '+r['tipo'])
        out.delete('1.0','end');out.insert('end','PISTAS (não confirmadas)\n')
        for p in inv.estado()['pistas']:out.insert('end',f"{p['peso']}: {p['texto']}\n")
        out.insert('end','\nDISTÂNCIA VISUAL (menor = mais semelhante; não é tradução)\n')
        for r in inv.candidatos():out.insert('end',f"{r['elemento']} → {r['receita']}: {r['distancia']} / posição {r['posicao_relativa']} de {r['comparacoes']} / {r['estado']}\n")
    start=[]
    def press(e):start[:]=[e.x,e.y]
    def release(e):
        if not start:return
        x,y=start;x0,x1=sorted([x,e.x]);y0,y1=sorted([y,e.y]);start.clear()
        try:inv.regiao(tipo.get(),[x0/sx,y0/sy,(x1-x0)/sx,(y1-y0)/sy]);refresh()
        except ValueError as err:messagebox.showerror('Região',str(err),parent=win)
    canvas.bind('<ButtonPress-1>',press);canvas.bind('<ButtonRelease-1>',release)
    def pista():
        t=simpledialog.askstring('Pista','Informação incerta:',parent=win)
        if not t:return
        p=simpledialog.askfloat('Peso','Peso de 0 a 1:',minvalue=0,maxvalue=1,parent=win)
        if p is not None:inv.pista(t,p);refresh()
    def excluir():
        if lst.curselection() and messagebox.askyesno('Excluir','Remover região e relações associadas?',parent=win):
            inv.excluir(inv.estado()['regioes'][lst.curselection()[0]]['id']);refresh()
    def relacao():
        a=simpledialog.askstring('Relação','ID do elemento:',parent=win)
        b=simpledialog.askstring('Relação','ID da receita:',parent=win)
        s=simpledialog.askstring('Relação','desconhecido, possível, confirmado ou refutado:',parent=win)
        try:inv.relacionar(a,b,s);refresh()
        except ValueError as err:messagebox.showerror('Relação',str(err),parent=win)
    def stats():
        out.insert('end','\nCONTROLE ESTATÍSTICO\n'+str(inv.estatistica())+'\n')
    for t,c in [('Adicionar pista',pista),('Excluir região',excluir),('Registrar relação',relacao),('Teste de sequência',stats)]:ttk.Button(right,text=t,command=c).pack(fill='x')
    refresh()
