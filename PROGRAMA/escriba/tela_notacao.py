import tkinter as tk
from tkinter import ttk,messagebox
from PIL import Image,ImageTk
from .notacao import Notacao

def abrir(app):
    if not app.p:return messagebox.showinfo('Escriba','Selecione uma página.')
    m=Notacao(app.lab,app.b,app.p); win=tk.Toplevel(app);win.title('Partituras e notações experimentais');win.geometry('1100x750')
    left=ttk.Frame(win);left.pack(side='left',fill='both',expand=True);right=ttk.Frame(win);right.pack(side='right',fill='both',expand=True)
    head=ttk.Frame(right);head.pack(fill='x')
    caption=ttk.Label(head,text='Notação',style='Section.TLabel');caption.pack(side='left',padx=4)
    from .frameless import install
    install(win,head,(caption,),compact=True)
    im=Image.fromarray(m.im);im.thumbnail((580,650));sx=im.width/m.im.shape[1];sy=im.height/m.im.shape[0]
    photo=ImageTk.PhotoImage(im); c=tk.Canvas(left,width=im.width,height=im.height);c.pack();c.photo=photo
    ttk.Label(left,text='Arraste uma caixa por partitura. Linhas podem ser do caderno.').pack()
    lst=tk.Listbox(right,exportselection=False);lst.pack(fill='x');out=tk.Text(right,wrap='word',width=40);out.pack(fill='both',expand=True)
    def refresh():
        c.delete('all');c.create_image(0,0,anchor='nw',image=photo);lst.delete(0,'end')
        for i,r in enumerate(m.estado()):
            x,y,w,h=r['bbox'];c.create_rectangle(x*sx,y*sy,(x+w)*sx,(y+h)*sy,outline='#ce396c',width=2);lst.insert('end',f"Região {i+1}: {len(r['linhas_y'])} linhas candidatas")
            for yy in r['linhas_y']:c.create_line(x*sx,yy*sy,(x+w)*sx,yy*sy,fill='#15965b',dash=(3,3))
    start=[]
    c.bind('<ButtonPress-1>',lambda e:start.__setitem__(slice(None),[e.x,e.y]))
    def soltar(e):
        if not start:return
        x,y=start;start.clear()
        try:m.adicionar([min(x,e.x)/sx,min(y,e.y)/sy,abs(x-e.x)/sx,abs(y-e.y)/sy]);refresh()
        except Exception as ex:messagebox.showerror('Notação',str(ex),parent=win)
    c.bind('<ButtonRelease-1>',soltar)
    def detalhe(e=None):
        if not lst.curselection():return
        r=m.estado()[lst.curselection()[0]];out.delete('1.0','end');out.insert('end',f"Linhas candidatas: {r['linhas_y']}\nIntervalos em pixels: {r['intervalos_px']}\nFragmentos: {len(r['fragmentos'])}\nNão representa notas, altura sonora ou frequência.\n")
        for s in r['fragmentos'][:200]:out.insert('end',str(s)+'\n')
    lst.bind('<<ListboxSelect>>',detalhe)
    def excluir():
        if lst.curselection():m.excluir(lst.curselection()[0]);refresh();out.delete('1.0','end')
    ttk.Button(right,text='Excluir região',command=excluir).pack(fill='x');refresh()
