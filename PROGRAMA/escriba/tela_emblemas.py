"""Seleção manual de duas regiões em fotografias originais, local."""
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from PIL import Image,ImageTk
import json
from .fotografias import ler
from .emblemas_cruzados import comparar_arquivos
from .laboratorio import save

def abrir(app):
    win=tk.Toplevel(app);win.title("Comparar emblemas em duas fotografias");win.geometry("1000x670")
    head=ttk.Frame(win,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    heading=ttk.Label(head,text="Abra duas fotos e arraste um retângulo sobre cada inscrição. Exclua a moldura quando possível.",style='MastSub.TLabel',wraplength=600);heading.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:heading.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(win,head,(heading,),compact=True)
    area=ttk.Frame(win);area.pack(fill="both",expand=True)
    estados=[]
    for i in range(2):
        frame=ttk.Frame(area);frame.pack(side="left",fill="both",expand=True)
        cv=tk.Canvas(frame,width=450,height=490,background="#e6eaf0");cv.pack()
        st={"cv":cv,"path":None,"box":None,"start":None};estados.append(st)
        def carregar(st=st):
            p=filedialog.askopenfilename(parent=win,filetypes=[("Imagens","*.jpg *.jpeg *.png *.webp *.bmp"),("Todos","*.*")])
            if not p:return
            try:
                im=ler(p); pil=Image.fromarray(im[:,:,::-1]);pil.thumbnail((450,490))
                st.update(path=p,box=None,start=None,w=pil.width,h=pil.height,photo=ImageTk.PhotoImage(pil))
                st["cv"].delete("all");st["cv"].create_image(0,0,anchor="nw",image=st["photo"])
            except Exception as e:messagebox.showerror("Escriba",str(e),parent=win)
        def inicio(e,st=st):
            if not st["path"]:return
            st["start"]=(max(0,min(e.x,st["w"])),max(0,min(e.y,st["h"])))
            st["box"]=None;st["cv"].delete("selecao")
        def fim(e,st=st):
            if not st["start"]:return
            x,y=st["start"];X=max(0,min(e.x,st["w"]));Y=max(0,min(e.y,st["h"]))
            a,b=sorted((x,X));c,d=sorted((y,Y))
            if b-a<3 or d-c<3:return
            st["box"]=[a/st["w"],c/st["h"],b/st["w"],d/st["h"]]
            st["cv"].delete("selecao");st["cv"].create_rectangle(a,c,b,d,outline="#ef6b35",width=2,tags="selecao")
        def soltar(e,st=st,fim=fim):
            fim(e);st["start"]=None
        cv.bind("<Button-1>",inicio);cv.bind("<B1-Motion>",fim);cv.bind("<ButtonRelease-1>",soltar)
        ttk.Button(frame,text=f"Abrir fotografia {i+1}",command=carregar).pack()
    def executar():
        try:
            a,b=estados
            if not all(s["box"] for s in estados):raise ValueError("Selecione as duas regiões.")
            res=comparar_arquivos(a["path"],a["box"],b["path"],b["box"])
            pasta=app.lab.base/app.b
            import uuid
            destino=pasta/("emblemas_"+uuid.uuid4().hex+".json")
            save(destino,res)
            m=res["mediana"]
            messagebox.showinfo("Escriba",f"Distância mediana: {m}. Menor é mais semelhante. Sem limiar validado ou leitura confirmada.\nSalvo em {destino.name}",parent=win)
        except Exception as e:messagebox.showerror("Escriba",str(e),parent=win)
    ttk.Button(win,text="Comparar e salvar hipótese",command=executar).pack()
