"""Visualizador local de variantes, com coordenadas e zoom explícito."""
import tkinter as tk
from tkinter import ttk,messagebox
from PIL import Image,ImageTk
import cv2
from .zoom_simbolos import ler_nativo,recorte,variantes,ampliar,qualidade,MODOS

def abrir(parent,path,caixa,titulo='Inscrição'):
    im=ler_nativo(path);crop,coords=recorte(im,caixa);del im
    vs=variantes(crop);q=qualidade(crop)
    from .recaptura import separar
    ms=separar(crop);vs["Tinta sem linhas (experimental)"]=(255*(1-ms["alternativa"])).astype("uint8")
    vs["Linhas candidatas"]=(255*(1-ms["linhas_candidatas"])).astype("uint8")
    win=tk.Toplevel(parent);win.title('Zoom isolado — '+titulo);win.geometry('1000x680')
    head=ttk.Frame(win,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    heading=ttk.Label(head,text=f"Pixels nativos: {q['largura_nativa']} × {q['altura_nativa']} | Caixa: {coords} | Contraste: {q['contraste_p05_p95']}",style='MastSub.TLabel',wraplength=600);heading.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:heading.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(win,head,(heading,),compact=True)
    bar=ttk.Frame(win);bar.pack(fill='x',padx=8)
    modo=tk.StringVar(value='Contraste local');fator=tk.StringVar(value='4');pixel=tk.BooleanVar(value=False)
    ttk.Label(bar,text='Variante:').pack(side='left');m=ttk.Combobox(bar,textvariable=modo,values=tuple(vs),state='readonly',width=24);m.pack(side='left')
    ttk.Label(bar,text='Zoom:').pack(side='left');z=ttk.Combobox(bar,textvariable=fator,values=('1','2','3','4','6','8'),state='readonly',width=4);z.pack(side='left')
    panel=ttk.Frame(win);panel.pack(fill='both',expand=True)
    for i in (0,1):panel.columnconfigure(i,weight=1)
    panel.rowconfigure(1,weight=1)
    canv=[]
    for i,t in enumerate(('Original (mesmo zoom)','Variante selecionada')):
        ttk.Label(panel,text=t).grid(row=0,column=i)
        frame=ttk.Frame(panel);frame.grid(row=1,column=i,sticky='nsew',padx=4);frame.rowconfigure(0,weight=1);frame.columnconfigure(0,weight=1)
        c=tk.Canvas(frame,background='#e3e6ed');c.grid(row=0,column=0,sticky='nsew');sx=ttk.Scrollbar(frame,orient='horizontal',command=c.xview);sy=ttk.Scrollbar(frame,orient='vertical',command=c.yview);sx.grid(row=1,column=0,sticky='ew');sy.grid(row=0,column=1,sticky='ns');c.configure(xscrollcommand=sx.set,yscrollcommand=sy.set);canv.append(c)
    def atualizar(*_):
        try:
            imgs=[ampliar(vs[k],int(fator.get()),pixel.get()) for k in ('Original',modo.get())]
            for c,a in zip(canv,imgs):
                if a.ndim==3:a=cv2.cvtColor(a,cv2.COLOR_BGR2RGB)
                p=ImageTk.PhotoImage(Image.fromarray(a));c.delete('all');c.create_image(0,0,anchor='nw',image=p);c.image=p;c.configure(scrollregion=(0,0,p.width(),p.height()))
        except ValueError as e:messagebox.showwarning('Zoom',str(e),parent=win)
    ttk.Checkbutton(bar,text='Pixels sem suavização',variable=pixel,command=atualizar).pack(side='left',padx=8)
    m.bind('<<ComboboxSelected>>',atualizar);z.bind('<<ComboboxSelected>>',atualizar)
    ttk.Label(win,text='Ampliação por interpolação; nenhum detalhe ausente é reconstruído. Compare sempre com o original.').pack(anchor='w',padx=8,pady=5)
    def investigar_forma():
        try:
            import json
            from pathlib import Path
            from .perfil_fonetico import investigar,guardar
            p=Path(path);livro=p.parent.parent if p.name=='original.bin' else None
            r=investigar(p,[{'id':titulo,'legenda':caixa}],livro/'referencias_foneticas' if livro else None)
            if livro:guardar(livro,r)
            t=tk.Toplevel(win);t.title('Perfil gráfico e hipóteses fonéticas');t.geometry('820x580')
            from .frameless import report_header
            report_header(t,'Perfil gráfico')
            txt=tk.Text(t,wrap='word');txt.pack(fill='both',expand=True);txt.insert('end',json.dumps(r,ensure_ascii=False,indent=2));txt.configure(state='disabled')
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=win)
    ttk.Button(bar,text='Investigar forma e fonética',command=investigar_forma).pack(side='left',padx=5)
    def nova_foto():
        from tkinter import filedialog
        from .recaptura import comparar_foto
        from .laboratorio import save
        from pathlib import Path
        import json,uuid
        f=filedialog.askopenfilename(parent=win,filetypes=[('Imagens','*.jpg *.jpeg *.png *.webp *.tif *.bmp')])
        if not f:return
        try:
            r=comparar_foto(path,f,caixa)
            p=Path(path)
            if p.name=='original.bin':save(p.parent/('recaptura_'+uuid.uuid4().hex+'.json'),r)
            t=tk.Toplevel(win);t.title('Comparação de nova fotografia');t.geometry('700x480')
            from .frameless import report_header
            report_header(t,'Comparação de nova fotografia')
            txt=tk.Text(t,wrap='word');txt.pack(fill='both',expand=True);txt.insert('end',json.dumps(r,ensure_ascii=False,indent=2));txt.configure(state='disabled')
            if r.get('estado')=='mesma_regiao_candidata':
                ttk.Button(t,text='Inspecionar região na nova foto',command=lambda:abrir(t,f,r['caixa_nova'],'Nova fotografia')).pack()
        except Exception as e:messagebox.showerror('Recaptura',str(e),parent=win)
    ttk.Button(win,text='Comparar foto melhor da mesma região',command=nova_foto).pack(anchor='w',padx=8)
    def exemplares():
        from .tela_exemplares import abrir as abrir_exemplares
        # Mesma caixa sem margem para que a procedência corresponda ao recorte.
        a,_=recorte(ler_nativo(path),caixa,0)
        abrir_exemplares(win,path,caixa,a)
    ttk.Button(win,text='Biblioteca de exemplares / revisar família',command=exemplares).pack(anchor='w',padx=8)
    def consenso_fotos():
        from tkinter import filedialog
        from .consenso_fotos import investigar,guardar
        from pathlib import Path
        import json
        fs=filedialog.askopenfilenames(parent=win,filetypes=[('Imagens','*.jpg *.jpeg *.png *.webp *.tif *.bmp')])
        if not fs:return
        try:
            info,ms,orig=investigar(path,fs,caixa)
            p=Path(path)
            if p.name=='original.bin':guardar(p.parent/'consensos',info,ms)
            t=tk.Toplevel(win);t.title('Consenso de fotografias — experimental');t.geometry('920x650')
            from .frameless import report_header
            report_header(t,'Consenso experimental de fotografias')
            painel=ttk.Frame(t);painel.pack(fill='x')
            imagens=[orig,255*(~ms['estavel']).astype('uint8'),255*(~ms['conflito']).astype('uint8')]
            for i,(nome,a) in enumerate(zip(('Original','Tinta estável candidata','Divergências'),imagens)):
                fr=ttk.Frame(painel);fr.pack(side='left',expand=True)
                ttk.Label(fr,text=nome).pack()
                if a.ndim==3:a=cv2.cvtColor(a,cv2.COLOR_BGR2RGB)
                img=Image.fromarray(a);img.thumbnail((280,280));ph=ImageTk.PhotoImage(img)
                lb=ttk.Label(fr,image=ph);lb.image=ph;lb.pack()
            if info['estado']=='consenso_candidato':
                from .tela_exemplares import abrir as abrir_exemplares
                ttk.Button(t,text='Revisar consenso como exemplar',command=lambda:abrir_exemplares(t,path,caixa,orig,(info,ms['estavel']))).pack()
            txt=tk.Text(t,wrap='word');txt.pack(fill='both',expand=True);txt.insert('end',json.dumps(info,ensure_ascii=False,indent=2));txt.configure(state='disabled')
        except Exception as e:messagebox.showerror('Consenso de fotografias',str(e),parent=win)
    ttk.Button(win,text='Comparar várias fotos / consenso de traços',command=consenso_fotos).pack(anchor='w',padx=8)
    def registrar_recorrencia():
        from pathlib import Path
        from tkinter import simpledialog
        from .recorrencias import registrar
        p=Path(path)
        if p.name!='original.bin':return messagebox.showinfo('Escriba','Importe a fotografia no livro primeiro.',parent=win)
        pg=simpledialog.askstring('Página lógica','Número ou identificador lógico (mesmo para fotos da mesma página):',parent=win)
        if not pg:return
        tipo=simpledialog.askstring('Tipo','incerto, emblema, inscricao ou controle_visual:',initialvalue='incerto',parent=win)
        if not tipo:return
        try:registrar(p.parent.parent,p,caixa,pg,tipo);messagebox.showinfo('Escriba','Região cadastrada para investigação entre páginas.',parent=win)
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=win)
    ttk.Button(win,text='Cadastrar região para recorrências',command=registrar_recorrencia).pack(anchor='w',padx=8)
    atualizar();return win

def selecionar(parent,path):
    im=ler_nativo(path);p=Image.fromarray(cv2.cvtColor(im,cv2.COLOR_BGR2RGB));del im;p.thumbnail((760,650))
    win=tk.Toplevel(parent);win.title('Selecione uma região para ampliar');w,h=p.size
    from .frameless import report_header
    report_header(win,'Selecionar região')
    c=tk.Canvas(win,width=w,height=h);c.pack();c.image=ImageTk.PhotoImage(p);c.create_image(0,0,anchor='nw',image=c.image)
    state={'inicio':None,'caixa':None}
    def inicio(e):state['inicio']=(max(0,min(w,e.x)),max(0,min(h,e.y)));state['caixa']=None;c.delete('selecionado')
    def fim(e):
        if state['inicio'] is None:return
        x,y=state['inicio'];a,b=sorted((x,max(0,min(w,e.x))));d,f=sorted((y,max(0,min(h,e.y))));c.delete('selecionado')
        if b-a<3 or f-d<3:state['caixa']=None;return
        state['caixa']=[a/w,d/h,b/w,f/h];c.create_rectangle(a,d,b,f,outline='orange',width=2,tags='selecionado')
    c.bind('<Button-1>',inicio);c.bind('<B1-Motion>',fim);c.bind('<ButtonRelease-1>',fim)
    def mostrar():
        try:
            if state['caixa'] is None:raise ValueError('Arraste para selecionar um símbolo.')
            abrir(win,path,state['caixa'],'Região manual')
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=win)
    ttk.Button(win,text='Ampliar região selecionada',command=mostrar).pack(fill='x');return win
