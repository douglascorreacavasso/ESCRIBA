import tkinter as tk
from tkinter import ttk,messagebox
from PIL import Image,ImageTk
import cv2,json,hashlib
from .narrativas import investigar,guardar

def abrir(app):
    if not app.b or not app.p:raise ValueError('Selecione uma página importada.')
    pasta=app.lab.base/app.b; pagina=app.p
    raw=(pasta/pagina/'original.bin').read_bytes()
    import numpy as np
    im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
    if im is None:raise ValueError('Imagem inválida.')
    win=tk.Toplevel(app);win.title('Séries e narrativas — investigação local');win.geometry('1100x740')
    left=ttk.Frame(win);left.pack(side='left',fill='both',expand=True)
    right=ttk.Frame(win,padding=8);right.pack(side='right',fill='both',expand=True)
    head=ttk.Frame(right);head.pack(fill='x')
    caption=ttk.Label(head,text='Narrativas',style='Section.TLabel');caption.pack(side='left',padx=4)
    from .frameless import install
    install(win,head,(caption,),compact=True)
    pil=Image.fromarray(im[:,:,::-1]);pil.thumbnail((470,650)); photo=ImageTk.PhotoImage(pil)
    cv=tk.Canvas(left,width=pil.width,height=pil.height);cv.pack();cv.image=photo;cv.create_image(0,0,anchor='nw',image=photo)
    ttk.Label(left,text='Arraste sobre a fileira de figuras E legendas.').pack()
    state={'start':None,'box':None,'result':None,'rastreio':None}
    def begin(e):state['start']=(max(0,min(e.x,pil.width)),max(0,min(e.y,pil.height)));state['box']=None;cv.delete('sel')
    def end(e):
        if state['start'] is None:return
        x,y=state['start'];X=max(0,min(e.x,pil.width));Y=max(0,min(e.y,pil.height));a,b=sorted((x,X));c,d=sorted((y,Y))
        if b-a<4 or d-c<4:return
        state['box']=[a/pil.width,c/pil.height,b/pil.width,d/pil.height];cv.delete('sel');cv.create_rectangle(a,c,b,d,outline='orange',width=2,tags='sel')
    cv.bind('<Button-1>',begin);cv.bind('<B1-Motion>',end);cv.bind('<ButtonRelease-1>',end)
    ttk.Label(right,text='Quantidade de figuras esperada (informada)').pack(anchor='w');n=tk.StringVar(value='7');ttk.Entry(right,textvariable=n).pack(fill='x')
    ttk.Label(right,text='Divisão figura/legenda (% da altura da região)').pack(anchor='w');f=tk.StringVar(value='52');ttk.Entry(right,textvariable=f).pack(fill='x')
    ttk.Label(right,text='Ordem informada pelo usuário').pack(anchor='w');ordem=tk.StringVar(value='desconhecida');ttk.Combobox(right,textvariable=ordem,state='readonly',values=['desconhecida','esquerda_direita','direita_esquerda']).pack(fill='x')
    ttk.Label(right,text='Narrativa ou anotações (português)').pack(anchor='w');txt=tk.Text(right,height=8,wrap='word');txt.pack(fill='x')
    ttk.Label(right,text='Trecho literal que encerra o antecedente (marco)').pack(anchor='w');marco=ttk.Entry(right);marco.pack(fill='x')
    males=tk.BooleanVar(value=False);ttk.Checkbutton(right,text='Priorizar acontecimentos adversos (heurística)',variable=males).pack(anchor='w')
    ttk.Label(right,text='Pistas adicionais (ex.: último nome pode ser traição)').pack(anchor='w');pistas=ttk.Entry(right);pistas.pack(fill='x')
    resultado=tk.Text(right,height=9,wrap='word');resultado.pack(fill='both',expand=True)
    def run():
        try:
            if state['box'] is None:raise ValueError('Selecione a fileira.')
            r=investigar(im,state['box'],int(n.get()),txt.get('1.0','end-1c'),marco.get(),float(f.get())/100,ordem.get(),males.get(),pistas.get());state['result']=r;state['rastreio']=None
            cv.delete('detect')
            for it in r['serie']['itens']:
                for key,color in [('figura','green'),('legenda','purple')]:
                    a,b,c,d=it[key];cv.create_rectangle(a*pil.width,b*pil.height,c*pil.width,d*pil.height,outline=color,width=2,tags='detect')
            resultado.delete('1.0','end');resultado.insert('end',json.dumps(r,ensure_ascii=False,indent=2))
            arq=guardar(pasta,r,{'pagina':pagina,'sha256':hashlib.sha256(raw).hexdigest()});messagebox.showinfo('Escriba','Hipótese salva localmente em '+arq.name,parent=win)
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=win)
    ttk.Button(right,text='Analisar e salvar hipótese',command=run).pack(fill='x')
    def historico():
        resultado.delete('1.0','end')
        for p in sorted(pasta.glob('narrativa_*.json'),key=lambda p:p.stat().st_mtime,reverse=True):
            try:
                r=json.loads(p.read_text(encoding='utf8'))
                if r.get('origem',{}).get('pagina')==pagina:resultado.insert('end',p.name+'\n'+json.dumps(r,ensure_ascii=False,indent=2)+'\n\n')
            except (OSError,ValueError):continue
    ttk.Button(right,text='Histórico desta página',command=historico).pack(fill='x')

    # Trabalho pesado fora da thread Tk. O relatório é gravado apenas no livro local.
    import threading,queue
    fila=queue.Queue(); stop=threading.Event(); ativo={'sim':False}
    def rastrear():
        if ativo['sim']:return
        r=state['result']
        if r is None:
            messagebox.showinfo('Escriba','Analise primeiro a série para obter as inscrições.',parent=win);return
        itens=r['serie']['itens']
        if not itens:messagebox.showinfo('Escriba','Revise a segmentação antes de buscar.',parent=win);return
        from .rastreio_narrativo import rastrear as motor,guardar_rastreio
        destinos=[(p,pasta/p/'original.bin') for p in app.lab.paginas(pasta.name) if p!=pagina]
        if not destinos:messagebox.showinfo('Escriba','Importe outras páginas no livro.',parent=win);return
        ativo['sim']=True;stop.clear();btn.configure(state='disabled');cancel.configure(state='normal')
        def work():
            try:
                out=motor(pasta/pagina/'original.bin',itens,destinos,lambda i,n:fila.put(('progresso',i,n)),stop.is_set,pasta_revisoes=pasta)
                arq=guardar_rastreio(pasta,dict(out,pagina_origem=pagina));fila.put(('fim',out,arq.name))
            except Exception as e:fila.put(('erro',str(e)))
        threading.Thread(target=work,daemon=True).start()
        win.after(100,poll)
    def poll():
        try:
            while True:
                msg=fila.get_nowait()
                if msg[0]=='progresso':status.configure(text=f'Fotos: {msg[1]}/{msg[2]}')
                else:
                    ativo['sim']=False;btn.configure(state='normal');cancel.configure(state='disabled')
                    if msg[0]=='erro':status.configure(text=msg[1]);return
                    r=msg[1];state['rastreio']=r;status.configure(text=f"{r['estado']}: {msg[2]}")
                    resultado.delete('1.0','end')
                    resultado.insert('end',r['aviso']+'\n')
                    for item in r['inscricoes']:
                        resultado.insert('end','\n'+item['id']+' — melhores janelas:\n')
                        for x in item['ocorrencias'][:5]:resultado.insert('end',f"{x['pagina']} | correlação {x['correlacao']:.3f} | caixa {x['caixa']} | revisão {x.get('revisao_usuario','pendente')} | custo estrutural {x.get('revisao_estrutural',{}).get('custo')} | alertas {', '.join(x.get('alertas',[])) or 'nenhum'}\n")
                    return
        except queue.Empty:pass
        if ativo['sim']:win.after(100,poll)
    btn=ttk.Button(right,text='Rastrear inscrições no livro',command=rastrear);btn.pack(fill='x')
    cancel=ttk.Button(right,text='Cancelar busca',command=stop.set,state='disabled');cancel.pack(fill='x')
    status=ttk.Label(right,text='Busca exploratória; não traduz.');status.pack(anchor='w')
    def zoom():
        from .tela_zoom import abrir as visual
        try:
            r=state['result']; rr=state['rastreio']
            if not r:raise ValueError('Analise a série antes de ampliar.')
            w=tk.Toplevel(win);w.title('Escolher inscrição ou ocorrência');w.geometry('750x420')
            from .frameless import report_header
            report_header(w,'Escolher inscrição ou ocorrência')
            lb=tk.Listbox(w);lb.pack(fill='both',expand=True);refs=[];revisaveis={}
            for it in r['serie']['itens']:
                refs.append((pasta/pagina/'original.bin',it['legenda'],it['id']+' — origem'));lb.insert('end',refs[-1][2])
            if rr:
                for it in rr['inscricoes']:
                    for hit in it['ocorrencias'][:12]:
                        refs.append((pasta/hit['pagina']/'original.bin',hit['caixa'],it['id']+' | '+hit['pagina']+' | '+str(hit['correlacao'])))
                        lb.insert('end',refs[-1][2]);revisaveis[len(refs)-1]=(it['id'],hit)
            def show(*_):
                if not lb.curselection():return
                try:visual(w,*refs[lb.curselection()[0]])
                except Exception as e:messagebox.showerror('Escriba',str(e),parent=w)
            lb.bind('<Double-Button-1>',show);ttk.Button(w,text='Abrir zoom isolado',command=show).pack(fill='x')
            nota=ttk.Entry(w);nota.pack(fill='x')
            def revisar(decisao):
                from .revisao_estrutural import registrar_revisao
                if not lb.curselection() or lb.curselection()[0] not in revisaveis:return
                id_,hit=revisaveis[lb.curselection()[0]]
                arq=registrar_revisao(pasta,rr['origem_sha256'],id_,hit,decisao,nota.get())
                messagebox.showinfo('Escriba','Revisão gráfica registrada: '+arq.name,parent=w)
            for titulo,d in [('Semelhante visualmente','semelhante'),('Diferente','diferente'),('Incerto','incerto')]:ttk.Button(w,text=titulo,command=lambda d=d:revisar(d)).pack(fill='x')
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=win)
    ttk.Button(right,text='Zoom isolado / revisar ocorrências',command=zoom).pack(fill='x')
    def raizes():
        from .raizes import investigar as motor_raizes, guardar as salvar_raizes, cruzar_ocorrencias
        try:
            r=state['result']
            if not r or not r['serie']['itens']:raise ValueError('Analise uma série antes de investigar partes.')
            rr=motor_raizes(im,r['serie']['itens'],r['narrativa'])
            if state['rastreio']:
                rr['cruzamento']=cruzar_ocorrencias(im,state['rastreio'],{p:pasta/p/'original.bin' for p in app.lab.paginas(pasta.name)})
            rr['origem_sha256']=hashlib.sha256(raw).hexdigest()
            rr['pistas_usuario']=r.get('pistas_usuario','')
            arq=salvar_raizes(pasta,rr,rr['origem_sha256'])
            from .lexico_evidencial import construir,salvar
            salvar(pasta,construir(rr,dict(r,origem={'sha256':rr['origem_sha256']})))
            resultado.delete('1.0','end');resultado.insert('end',json.dumps(rr,ensure_ascii=False,indent=2))
            status.configure(text='Partes gráficas: '+arq.name)
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=win)
    ttk.Button(right,text='Investigar partes e raízes gráficas',command=raizes).pack(fill='x')
    def perfis_foneticos():
        from .perfil_fonetico import investigar as motor,guardar,cruzar_rastreio
        try:
            r=state['result']
            if not r or not r['serie']['itens']:raise ValueError('Analise uma série primeiro.')
            out=motor(pasta/pagina/'original.bin',r['serie']['itens'],pasta/'referencias_foneticas')
            if state['rastreio']:out.update(cruzar_rastreio(out,state['rastreio'],{p:pasta/p/'original.bin' for p in app.lab.paginas(pasta.name)}))
            arq=guardar(pasta,out)
            resultado.delete('1.0','end');resultado.insert('end',json.dumps(out,ensure_ascii=False,indent=2));status.configure(text='Perfis gráficos: '+arq.name)
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=win)
    ttk.Button(right,text='Perfis gráficos e fonética da série',command=perfis_foneticos).pack(fill='x')
    def lexico():
        from .tela_lexico_evidencial import abrir as abrir_lexico
        abrir_lexico(win,pasta)
    ttk.Button(right,text='Léxico de evidências e correções',command=lexico).pack(fill='x')
    def alinhamento():
        from .alinhamento_narrativo import investigar,guardar
        try:
            if not state['result']:raise ValueError('Analise uma série primeiro.')
            from tkinter import simpledialog
            pista=simpledialog.askstring('Pista opcional','Conceito candidato do último acontecimento (deixe vazio se desconhecido):',parent=win)
            if pista is None:return
            r=investigar(dict(state['result'],origem={'sha256':hashlib.sha256(raw).hexdigest()}),pista_final=pista or None,pasta=pasta)
            arq=guardar(pasta,r)
            resultado.delete('1.0','end');resultado.insert('end',json.dumps(r,ensure_ascii=False,indent=2))
            status.configure(text='Alinhamento narrativo: '+arq.name)
        except Exception as e:messagebox.showerror('Escriba',str(e),parent=win)
    ttk.Button(right,text='Investigar ordem, intenções e funções',command=alinhamento).pack(fill='x')
    def fechar():stop.set();win.destroy()
    win.protocol('WM_DELETE_WINDOW',fechar)
