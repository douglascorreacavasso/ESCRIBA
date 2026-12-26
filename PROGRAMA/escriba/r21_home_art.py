"""Native ESCRIBA home with exact approved decorative artwork (not a screenshot UI)."""
import base64,io
import tkinter as tk
from tkinter import ttk
from PIL import Image,ImageTk
from .r21_home_art_assets import ART

class R21HomeArt:
    def _home_art(self,host,key,height=140):
        bg='#fffdf9';cv=tk.Canvas(host,bg=bg,highlightthickness=0,height=height,takefocus=False)
        im=Image.open(io.BytesIO(base64.b64decode(ART[key]))).convert('RGB')
        def draw(event):
            w,h=max(1,event.width),max(1,event.height)
            # Contain full exact illustration; no distortion or invented pixels.
            thumb=im.copy();thumb.thumbnail((w,h),Image.Resampling.LANCZOS)
            photo=ImageTk.PhotoImage(thumb,master=cv);cv._art_photo=photo
            cv.delete('all');cv.create_image(w/2,h/2,image=photo)
        cv.bind('<Configure>',draw);return cv
    def project_home(self):
        host=self._r21_hub('ESCRIBA — Menu principal','home')
        if host is None:return
        self.proj=None;self.cards={}
        # Only duplicate heading from common hub is hidden; global header and native logo remain.
        for child in host.winfo_children():
            if isinstance(child,ttk.Frame) and any(isinstance(x,ttk.Label) and x.cget('text')=='ESCRIBA — Menu principal' for x in child.winfo_children()):
                child.pack_forget();break
        style=ttk.Style(self.app)
        style.configure('R21Home.TFrame',background='#f8f4ee')
        style.configure('R21HomeCard.TFrame',background='#fffdf9',borderwidth=1,relief='solid',bordercolor='#85a6ce')
        style.configure('R21HomeTitle.TLabel',background='#f8f4ee',foreground='#102752',font=('Segoe UI Semibold',28))
        style.configure('R21HomeSub.TLabel',background='#f8f4ee',foreground='#354960',font=('Segoe UI',16))
        style.configure('R21HomeCardTitle.TLabel',background='#fffdf9',foreground='#102752',font=('Segoe UI Semibold',17))
        style.configure('R21HomeCardText.TLabel',background='#fffdf9',foreground='#354960',font=('Segoe UI',11))
        body=ttk.Frame(host,style='R21Home.TFrame',padding=(18,8));body.pack(fill='both',expand=True)
        heading=tk.Label(body,text='Seu espaço de criação e estudo',bg='#f8f4ee',fg='#102752',font=('Segoe UI Semibold',32));heading.pack(pady=(8,0))
        subheading=tk.Label(body,text='Escolha o que deseja fazer hoje.',bg='#f8f4ee',fg='#354960',font=('Segoe UI',17));subheading.pack(pady=(0,18))
        row=ttk.Frame(body,style='R21Home.TFrame');row.pack(fill='x',pady=(4,8))
        row.rowconfigure(0,weight=1)
        entries=[('biblioteca','Biblioteca','Consulte seus livros, projetos e documentos.','Abrir biblioteca',self.r21_library),
                 ('documentos','Criação e edição','Crie, edite e converta documentos.','Criar documento',self.r21_creation),
                 ('digitalizacao','Digitalização e tradução','Digitalize livros, analise símbolos e investigue traduções.','Iniciar digitalização',self.r21_digitize)]
        title_widgets=[];desc_widgets=[];arts=[]
        for i,(key,title,desc,cta,callback) in enumerate(entries):
            row.columnconfigure(i,weight=1,uniform='home')
            card=ttk.Frame(row,style='R21HomeCard.TFrame',padding=(10,8));card.grid(row=0,column=i,padx=7,sticky='nsew')
            pic=self._home_art(card,key,255);pic.pack(fill='x');arts.append(pic)
            l=tk.Label(card,text=title,bg='#fffdf9',fg='#102752',font=('Segoe UI Semibold',20),anchor='w',justify='left');l.pack(fill='x',padx=8,pady=(4,0));title_widgets.append(l)
            desc_label=tk.Label(card,text=desc,bg='#fffdf9',fg='#354960',font=('Segoe UI',12),wraplength=360,anchor='w',justify='left');desc_label.pack(fill='x',padx=8,pady=(2,8));desc_widgets.append(desc_label)
            button=tk.Button(card,text=cta,bg='#064584',activebackground='#0b589c',fg='white',activeforeground='white',font=('Segoe UI Semibold',14),relief='flat',bd=0,pady=7,command=callback,cursor='hand2',takefocus=True);button.pack(fill='x',side='bottom',padx=12,pady=(4,5));self.cards[key]=button
        def adjust(e):
            width=max(110,e.width//3-44)
            for lab in title_widgets+desc_widgets:lab.configure(wraplength=width)
            compact=e.width<1250
            heading.configure(font=('Segoe UI Semibold',25 if compact else 32));subheading.configure(font=('Segoe UI',14 if compact else 17))
            for art in arts:art.configure(height=max(90,min(270,int(width*255/481)-(25 if compact else 0))))
        row.bind('<Configure>',adjust)
        tk.Label(body,text='Continuar de onde parou',bg='#f8f4ee',fg='#102752',font=('Segoe UI Semibold',18)).pack(anchor='w',pady=(12,4))
        recent=ttk.Frame(body,style='R21HomeCard.TFrame',padding=6);recent.pack(fill='x')
        history=self.project_state.history();ident=None
        if history:
            rec=history[0];ident=next((k for k in self.catalog.list() if self.catalog.open(k).namespace==rec['namespace']),None)
        if ident:
            art=self._home_art(recent,'retomar',68);art.configure(width=215);art.pack(side='left')
            labels=ttk.Frame(recent,style='R21HomeCard.TFrame',padding=6);labels.pack(side='left',fill='both',expand=True,padx=8)
            ttk.Label(labels,text=rec.get('name','Projeto'),style='R21HomeCardTitle.TLabel').pack(anchor='w')
            ttk.Label(labels,text='Projeto de digitalização',style='R21HomeCardText.TLabel').pack(anchor='w')
            ttk.Button(recent,text='Continuar projeto',style='WPrimary.TButton',command=lambda:self.r21_open_context(ident,'01')).pack(side='right',padx=8)
        else:
            ttk.Label(recent,text='Nenhum projeto recente — escolha uma opção acima para começar.',style='R21HomeCardText.TLabel').pack(anchor='w',padx=8,pady=10)
        tk.Label(body,text='ESCRIBA • Espaço de trabalho local',bg='#f8f4ee',fg='#354960',font=('Segoe UI',11)).pack(side='bottom',pady=(8,0))
