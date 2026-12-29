"""Revisão manual de desenhos, separada dos resultados automáticos."""
import base64,hashlib,json,time
from pathlib import Path
import cv2,numpy as np
from .livro_digital import fonte,rastrear,digest
from .correlacao_textual import caixa
from .retroativo import gravar

NOME='REVISOES_DESENHO.json'

def recorte(base,ref,row):
    data=fonte(Path(base).resolve(),ref)
    b=caixa(row['caixa'])
    if b is None or row['id']!=digest([ref['sha256'],b])[:24]:raise ValueError('Identidade do símbolo inválida')
    im=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR)
    if im is None or im.shape[0]*im.shape[1]>25_000_000:raise ValueError('Imagem inválida')
    h,w=im.shape[:2];x,y,X,Y=b
    p=[int(x*w),int(y*h),min(w,int(np.ceil(X*w))),min(h,int(np.ceil(Y*h)))]
    if p!=row['pixels']:raise ValueError('Coordenadas diferentes do desenho original')
    x,y,X,Y=p
    g=cv2.cvtColor(im[y:Y,x:X],cv2.COLOR_BGR2GRAY)
    if not g.size:raise ValueError('Recorte vazio')
    info,m=rastrear(g)
    # A revisão usa grade própria limitada; nenhum pixel ampliado constitui evidência nova.
    s=min(1,384/max(g.shape));w,h=max(1,round(g.shape[1]*s)),max(1,round(g.shape[0]*s))
    original=cv2.resize(g,(w,h),interpolation=cv2.INTER_AREA)
    if m is None:m=np.zeros((h,w),np.uint8)
    return original,m,info

def historico(base):
    p=Path(base)/NOME
    if not p.is_file():return []
    if p.stat().st_size>32_000_000:raise ValueError('Histórico excede 32 MB')
    rows=json.loads(p.read_text(encoding='utf8'))
    if not isinstance(rows,list):raise ValueError('Histórico inválido')
    return rows

def mascara(row):
    raw=base64.b64decode(row['mascara_png'],validate=True)
    if len(raw)>400000:raise ValueError('Máscara excede limite')
    im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_GRAYSCALE)
    if im is None or im.shape!=tuple(row['dimensoes'][::-1]) or max(im.shape)>384 or not np.isin(im,[0,255]).all():raise ValueError('Máscara de revisão inválida')
    m=(im>0).astype(np.uint8)
    if hashlib.sha256(m.tobytes()).hexdigest()!=row['sha256_mascara']:raise ValueError('Hash da máscara divergente')
    return m

def salvar(base,ref,row,m,nota):
    original,auto,info=recorte(base,ref,row)
    a=np.asarray(m)
    if a.shape!=auto.shape or not np.isin(a,[0,1]).all():raise ValueError('Grade de desenho incompatível')
    nota=nota.strip()
    if not nota or len(nota)>1000:raise ValueError('Informe uma justificativa da revisão')
    a=a.astype(np.uint8)
    rows=historico(base)
    anterior=next((r for r in reversed(rows) if r['ocorrencia']==row['id']),None)
    if anterior and anterior['sha256_fonte']!=ref['sha256']:raise ValueError('Fonte de revisão incompatível')
    h=hashlib.sha256(a.tobytes()).hexdigest()
    if anterior and anterior['sha256_mascara']==h:return anterior
    ok,png=cv2.imencode('.png',a*255)
    if not ok:raise ValueError('Falha ao codificar desenho')
    x=dict(ocorrencia=row['id'],sha256_fonte=ref['sha256'],caixa=row['caixa'],grupo_candidato=row['grupo'],
        dimensoes=[a.shape[1],a.shape[0]],sha256_mascara=h,mascara_png=base64.b64encode(png.tobytes()).decode('ascii'),
        base_automatica=info.get('sha256_mascara'),pixels_adicionados=int(((a>0)&(auto==0)).sum()),
        pixels_removidos=int(((a==0)&(auto>0)).sum()),anterior=anterior['id'] if anterior else None,
        nota=nota,tempo_ns=time.time_ns(),estado='desenho_manual_candidato',confirmado=False,significado=None)
    x['id']=digest(x)
    if len(json.dumps(rows+[x],ensure_ascii=False).encode('utf8'))>25_000_000:raise ValueError('Histórico excede orçamento; preserve e exporte antes de novas revisões')
    gravar(Path(base)/NOME,rows+[x]);return x

def abrir(parent,livro,i):
    import tkinter as tk
    from tkinter import ttk,messagebox,simpledialog
    from PIL import Image,ImageTk
    meta=livro.dados_digitais(i);ref=livro.faces[i]['referencia']
    rows=meta['simbolos']
    if not rows:return messagebox.showinfo('Desenho','Nenhuma região rastreada nesta face.',parent=parent)
    win=tk.Toplevel(parent);win.title('Laboratório de desenho — revisão não confirmada');win.geometry('920x650');win.transient(parent)
    head=ttk.Frame(win);head.pack(fill='x')
    heading=ttk.Label(head,text='Original à esquerda • máscara editável à direita • revisão separada do livro automático');heading.pack(side='left',fill='x',expand=True)
    from escriba.frameless import install
    install(win,head,(heading,),compact=True)
    top=ttk.Frame(win);top.pack(fill='both',expand=True)
    lista=tk.Listbox(top,width=30,exportselection=False);lista.pack(side='left',fill='y')
    for x in rows:lista.insert('end',x['id'][:8]+' | '+str(x['grupo'] or 'sem grupo')+' | '+x['estado'])
    area=ttk.Frame(top);area.pack(side='left',fill='both',expand=True)
    original=ttk.Label(area);original.pack(side='left',padx=6)
    canvas=tk.Canvas(area,width=300,height=300,bg='#ffffff');canvas.pack(side='left',padx=6)
    msg=ttk.Label(win,text='',wraplength=880);msg.pack(fill='x',padx=8)
    mode=tk.IntVar(value=1);brush=tk.IntVar(value=2)
    controls=ttk.Frame(win);controls.pack(fill='x',pady=8)
    st={'m':None,'row':None,'undo':[],'last':None,'dirty':False}
    def mostrar():
        m=st['m'];W,H=st['display']
        im=Image.fromarray(255-m*255).resize((W,H),Image.Resampling.NEAREST)
        st['photo']=ImageTk.PhotoImage(im);canvas.delete('all');canvas.create_image(0,0,anchor='nw',image=st['photo'])
        canvas.configure(width=W,height=H)
    def abrir_row(e=None):
        if not lista.curselection():return
        if st['dirty'] and not messagebox.askyesno('Desenho','Descartar edição não salva?',parent=win):return
        row=rows[lista.curselection()[0]]
        try:
            g,m,info=recorte(livro.base,ref,row)
            st.update(row=row,m=m.copy(),auto=m.copy(),undo=[],last=None,dirty=False)
            rev=next((x for x in reversed(historico(livro.base)) if x['ocorrencia']==row['id']),None)
            if rev:
                if rev['sha256_fonte']!=ref['sha256']:raise ValueError('Revisão de outra fonte')
                a=mascara(rev)
                if a.shape!=m.shape:raise ValueError('Revisão usa outra grade')
                st['m']=a
            h,w=m.shape;s=min(285/w,380/h);W,H=max(1,round(w*s)),max(1,round(h*s))
            st['display']=(W,H)
            st['original']=ImageTk.PhotoImage(Image.fromarray(g).resize((W,H),Image.Resampling.NEAREST))
            original.configure(image=st['original'])
            mostrar();msg.configure(text=row['estado']+' | '+str(info.get('iou_metodos','—'))+' de concordância; nenhuma leitura confirmada.')
        except (OSError,ValueError,KeyError,cv2.error) as e:
            st.update(m=None,row=None,dirty=False);messagebox.showerror('Desenho',str(e),parent=win)
    def desenhar(e,inicio=False):
        m=st['m']
        if m is None:return
        W,H=st['display'];h,w=m.shape
        pt=(min(w-1,max(0,int(e.x*w/W))),min(h-1,max(0,int(e.y*h/H))))
        if inicio:
            st['undo']=(st['undo']+[m.copy()])[-30:];st['last']=pt
        cv2.line(m,st['last'] or pt,pt,int(mode.get()),max(1,int(brush.get())))
        st['last']=pt;st['dirty']=True;mostrar()
    def undo():
        if st['undo']:st['m']=st['undo'].pop();st['dirty']=True;mostrar()
    def reset():
        if st['m'] is not None:st['undo']=(st['undo']+[st['m'].copy()])[-30:];st['m']=st['auto'].copy();st['dirty']=True;mostrar()
    def save():
        if st['row'] is None:return
        nota=simpledialog.askstring('Desenho','Justificativa da revisão:',parent=win)
        if not nota:return
        try:
            x=salvar(livro.base,ref,st['row'],st['m'],nota)
            st['dirty']=False;msg.configure(text='Revisão salva: '+x['id'][:12]+' • original e desenho automático preservados.')
        except (OSError,ValueError,KeyError,cv2.error) as e:messagebox.showerror('Desenho',str(e),parent=win)
    def fechar():
        if not st['dirty'] or messagebox.askyesno('Desenho','Descartar edição não salva?',parent=win):win.destroy()
    ttk.Radiobutton(controls,text='Lápis',variable=mode,value=1).pack(side='left')
    ttk.Radiobutton(controls,text='Borracha',variable=mode,value=0).pack(side='left')
    ttk.Spinbox(controls,from_=1,to=12,textvariable=brush,width=4,state='readonly').pack(side='left',padx=4)
    ttk.Button(controls,text='Desfazer',command=undo).pack(side='left')
    ttk.Button(controls,text='Restaurar automático',command=reset).pack(side='left')
    ttk.Button(controls,text='Salvar revisão',command=save).pack(side='right',padx=6)
    canvas.bind('<Button-1>',lambda e:desenhar(e,True));canvas.bind('<B1-Motion>',desenhar)
    lista.bind('<<ListboxSelect>>',abrir_row);win.protocol('WM_DELETE_WINDOW',fechar)
    lista.selection_set(0);abrir_row()
