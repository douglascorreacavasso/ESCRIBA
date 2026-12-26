import tkinter as tk
from tkinter import ttk,messagebox
from PIL import Image,ImageTk
import cv2
from .quadros import Quadros,detectar

def abrir(app):
    if not app.p:return messagebox.showinfo('Escriba','Selecione uma página.')
    q=Quadros(app.lab,app.b,app.p)
    win=tk.Toplevel(app);win.title('Quadros de referência — comparação experimental');win.geometry('1100x760')
    left=ttk.Frame(win);left.pack(side='left',fill='both',expand=True)
    right=ttk.Frame(win,padding=8);right.pack(side='right',fill='both',expand=True)
    head=ttk.Frame(right);head.pack(fill='x')
    caption=ttk.Label(head,text='Quadros',style='Section.TLabel');caption.pack(side='left',padx=4)
    from .frameless import install
    install(win,head,(caption,),compact=True)
    im=Image.fromarray(cv2.cvtColor(q.im,cv2.COLOR_BGR2RGB));im.thumbnail((600,620));sx=im.width/q.W;sy=im.height/q.H
    photo=ImageTk.PhotoImage(im);c=tk.Canvas(left,width=im.width,height=im.height);c.pack();c.photo=photo
    lst=tk.Listbox(right,height=12,exportselection=False);lst.pack(fill='x')
    out=tk.Text(right,width=45,wrap='word');out.pack(fill='both',expand=True)
    tipo=ttk.Combobox(left,values=['elemento','receita'],state='readonly');tipo.set('elemento');tipo.pack()
    ttk.Label(left,text='Arraste para marcar. Exclua regiões incorretas e redesenhe.').pack()
    def refresh():
        c.delete('all');c.create_image(0,0,anchor='nw',image=photo);lst.delete(0,'end')
        for r in q.estado():
            x,y,w,h=r['bbox'];c.create_rectangle(x*sx,y*sy,(x+w)*sx,(y+h)*sy,outline='#ce396c' if r['tipo']=='receita' else '#15965b',width=2);c.create_text(x*sx,y*sy,anchor='sw',text=r['id'],fill='#fff');lst.insert('end',r['id']+' / '+r['origem'])
    def safe(fn):
        try:fn()
        except Exception as e:messagebox.showerror('Quadros',str(e),parent=win)
    def perfil():
        if messagebox.askyesno('Perfil','Use apenas na primeira foto vertical de referência da página de alquimia. As caixas são anotações aproximadas, não detecções. Aplicar?',parent=win):safe(lambda:(q.perfil(),refresh()))
    def candidatos():
        refresh()
        for x,y,w,h in detectar(q.im):c.create_rectangle(x*sx,y*sy,(x+w)*sx,(y+h)*sy,outline='#ffb000',dash=(4,3))
    start=[]
    c.bind('<ButtonPress-1>',lambda e:start.__setitem__(slice(None),[e.x,e.y]))
    def soltar(e):
        if not start:return
        x,y=start;start.clear();safe(lambda:(q.adicionar(tipo.get(),[min(x,e.x)/sx,min(y,e.y)/sy,abs(x-e.x)/sx,abs(y-e.y)/sy]),refresh()))
    c.bind('<ButtonRelease-1>',soltar)
    def excluir():
        if lst.curselection():safe(lambda:(q.excluir(q.estado()[lst.curselection()[0]]['id']),refresh()))
    def matriz(f):
        out.delete('1.0','end');out.insert('end','Semelhança visual, não tradução.\\n')
        for r in sorted(q.matriz(f),key=lambda r:(r['receita'],-(r['resultado'] or {}).get('score',-2))):out.insert('end',str(r)+'\\n')
    for t,fn in [('Perfil da página de alquimia',perfil),('Mostrar candidatos automáticos',candidatos),('Excluir região',excluir),('Comparar original',lambda:safe(lambda:matriz(False))),('Comparar imagem fundida',lambda:safe(lambda:matriz(True)))]:ttk.Button(right,text=t,command=fn).pack(fill='x')
    refresh()
