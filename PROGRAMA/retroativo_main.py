"""Entrada desktop e CLI para a investigação automática."""
import argparse, json, sys, threading, sqlite3
from contextlib import closing
from pathlib import Path
from queue import Queue, Empty
from escriba.retroativo import executar as executar_motor, SAIDA, inventario
from escriba.reconciliacao_automatica import reconciliar, fontes, atomic
from escriba.runtime_paths import acervos, raiz_usuario, icone, logs

def base_padrao():
    for base in acervos():
        if (base/'PROCESSAR').is_dir() and next(fontes(base),None) is not None:return base
    return None

def executar(pasta, intervalo=2., cancelar=lambda:False, progresso=print, repetir=False):
    pasta=Path(pasta).resolve()
    if not pasta.is_dir():raise ValueError('Pasta inexistente')
    if not any(t in ('imagem','video') for t,_ in inventario(pasta)):raise ValueError('Não foram encontradas imagens ou vídeos. Prepare ou selecione o acervo primeiro.')
    out=pasta/SAIDA;out.mkdir(exist_ok=True)
    with closing(sqlite3.connect(out/'pipeline.lock.sqlite3',timeout=0)) as lock:
        try:lock.execute('BEGIN IMMEDIATE')
        except sqlite3.OperationalError as e:raise RuntimeError('A análise já está em execução nesta pasta.') from e
        progresso('Etapa 1/2 — reconciliando capturas e faces candidatas')
        r=reconciliar(pasta,cancelar,progresso)
        if cancelar():return dict(estado='pausado',capturas=0,retomadas=0,pares_candidatos=0,erros=[],estados_capturas={},estados_grafos={})
        progresso('Etapa 2/2 — investigando as imagens e filas existentes')
        z=executar_motor(pasta,intervalo,cancelar,progresso,repetir)
        z['reconciliacao']={k:r[k] for k in ('estado','faces_fisicas_esperadas','faces_confirmadas','grupos_candidatos','capturas','pares_planejados','pares_medidos','pares_retomados') if k in r}
        if r.get('erros') or any(x.get('estado')=='erro' for x in r.get('links',[])):
            z['erros'].append({'fase':'reconciliacao','motivo':'Consultar RECONCILIACAO_FACES.json'})
            if z['estado']!='pausado':z['estado']='fila_esgotada_com_pendencias'
        atomic(out/'RELATORIO.json',z)
        return z


def abrir(parent=None, pasta=None):
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox
    w=tk.Toplevel(parent) if parent is not None else tk.Tk()
    w.withdraw()
    w.title('ESCRIBA | Investigação automática');w.geometry('880x540');w.minsize(720,480)
    if icone():
        try:w.iconbitmap(default=str(icone()))
        except tk.TclError:pass
    q=Queue();stop=threading.Event();st={'rodando':False,'fechando':False}
    origem=tk.StringVar(master=w,value=str(base_padrao() or pasta or ''));intervalo=tk.StringVar(master=w,value='2');retry=tk.BooleanVar(master=w,value=False)
    box=ttk.Frame(w,padding=18);box.pack(fill='both',expand=True)
    ttk.Label(box,text='Investigação retroativa e contínua',font=('TkDefaultFont',16,'bold')).pack(anchor='w')
    ttk.Label(box,text='O acervo existente é localizado automaticamente. Se estiver ausente, use Preparar acervo.\nAs fontes são preservadas. Cada captura tem checkpoint local.').pack(anchor='w',pady=10)
    row=ttk.Frame(box);row.pack(fill='x');ent=ttk.Entry(row,textvariable=origem);ent.pack(side='left',fill='x',expand=True)
    def escolher():
        p=filedialog.askdirectory(parent=w,initialdir=origem.get() or str(Path.home()))
        if p:origem.set(p)
    pick=ttk.Button(row,text='Selecionar pasta',command=escolher);pick.pack(side='left',padx=6)
    row2=ttk.Frame(box);row2.pack(fill='x',pady=8);ttk.Label(row2,text='Amostragem de vídeo (segundos):').pack(side='left');spin=ttk.Spinbox(row2,from_=.25,to=60,increment=.25,textvariable=intervalo,width=7);spin.pack(side='left',padx=8)
    chk=ttk.Checkbutton(row2,text='Repetir tarefas com erro',variable=retry);chk.pack(side='left')
    status=ttk.Label(box,text='Acervo pronto para iniciar.' if base_padrao() else 'Se a base ainda não contém fotos, prepare o acervo de vídeos ou selecione a pasta original.',wraplength=790);status.pack(anchor='w',pady=8)
    bar=ttk.Progressbar(box,mode='indeterminate');bar.pack(fill='x')
    ttk.Label(box,text='Etapas: reconciliar faces, investigar imagens e executar filas existentes.\nA investigação termina ao esgotar a fila automática.\nTraduções e fonemas sem evidência ficam pendentes, não são inventados.').pack(anchor='w',pady=12)
    def iniciar():
        if st['rodando']:return
        try:
            p=Path(origem.get().strip()).expanduser();i=float(intervalo.get().replace(',','.'));r=retry.get()
            if not origem.get().strip() or not p.is_dir() or not .25<=i<=60:raise ValueError('Escolha uma pasta e um intervalo de 0,25 a 60 segundos.')
        except (ValueError,OSError) as e:messagebox.showerror('ESCRIBA',str(e),parent=w);return
        stop.clear();st['rodando']=True;bar.start(15)
        for b in (start,prep,ent,pick,spin,chk):b.configure(state='disabled')
        pause.configure(state='normal');status.configure(text='Inventariando fontes…')
        def run():
            try:q.put(('fim',executar(p,i,stop.is_set,lambda s:q.put(('status',s)),r)))
            except Exception as e:
                import traceback
                with (logs()/'investigacao.log').open('a',encoding='utf8') as f:f.write(traceback.format_exc()+'\n')
                q.put(('erro',str(e)))
        threading.Thread(target=run,daemon=True).start()
    def preparar():
        if st['rodando']:return
        src=filedialog.askdirectory(parent=w,title='Selecione a pasta com as fotos e vídeos do manuscrito')
        if not src:return
        dst=raiz_usuario()/'ACERVO'
        if (dst/'PROCESSAR').exists():
            messagebox.showinfo('ESCRIBA','Já existe um acervo local preparado. Ele será reutilizado.',parent=w)
            origem.set(str(dst));return
        stop.clear();st['rodando']=True;bar.start(15)
        for b in (start,prep,ent,pick,spin,chk):b.configure(state='disabled')
        pause.configure(state='normal')
        def run():
            try:
                from popular_acervo import preparar as montar
                p=montar(src,dst,lambda s:q.put(('status',s)),stop.is_set)
                q.put(('preparado',str(p)))
            except Exception as e:
                import traceback
                with (logs()/'investigacao.log').open('a',encoding='utf8') as f:f.write(traceback.format_exc()+'\n')
                q.put(('erro',str(e)))
        threading.Thread(target=run,daemon=True).start()
    def pausar():stop.set();status.configure(text='Pausando após a tarefa atual…')
    def fechar():
        if st['fechando']:return
        if st['rodando']:
            if not messagebox.askyesno('Voltar ao laboratório','Pausar a análise após a tarefa atual e voltar à tela principal? Os checkpoints serão preservados.',parent=w):return
            st['fechando']=True;pausar();voltar.configure(state='disabled')
        else:w.destroy()
    def poll():
        try:
            while True:
                t,v=q.get_nowait()
                if t=='status':status.configure(text=v);continue
                st['rodando']=False;bar.stop();pause.configure(state='disabled')
                for b in (start,prep,ent,pick,spin,chk):b.configure(state='normal')
                if st['fechando']:w.destroy();return
                if t=='preparado':
                    origem.set(v);status.configure(text='Acervo preparado. Iniciando análise…');iniciar();continue
                if t=='erro':status.configure(text='Erro: '+v);messagebox.showerror('ESCRIBA',v+'\n\nLog: '+str(logs()/'investigacao.log'),parent=w)
                else:status.configure(text=f"{v['estado']} | {v['capturas']} capturas | {v['retomadas']} retomadas | {v['pares_candidatos']} pares candidatos.\nFaces candidatas: {v.get('reconciliacao',{}).get('grupos_candidatos','—')} (não confirmadas).\nRelatório: {Path(origem.get())/SAIDA/'RELATORIO.json'}")
        except Empty:pass
        w.after(150,poll)
    actions=ttk.Frame(box);actions.pack(fill='x',pady=10)
    start=ttk.Button(actions,text='Iniciar / continuar análise',command=iniciar);start.pack(side='left')
    prep=ttk.Button(actions,text='Preparar acervo de fotos/vídeos',command=preparar);prep.pack(side='left',padx=8)
    w.btn_iniciar=start;w.btn_preparar=prep
    pause=ttk.Button(actions,text='Pausar',command=pausar,state='disabled');pause.pack(side='left',padx=8)
    voltar=ttk.Button(actions,text='Voltar ao laboratório' if parent is not None else 'Fechar',command=fechar);voltar.pack(side='right')
    w.btn_voltar=voltar
    w.protocol('WM_DELETE_WINDOW',fechar)
    if parent is not None:
        anterior=parent.state()
        def restaurar(event):
            if event.widget is not w:return
            try:
                if parent.winfo_exists():
                    parent.deiconify()
                    if anterior=='zoomed':parent.state('zoomed')
                    parent.lift()
                    parent.after_idle(parent.focus_set)
            except tk.TclError:pass
        w.bind('<Destroy>',restaurar,add='+')
        parent.withdraw()
    w.deiconify();w.lift();w.after_idle(w.focus_set)
    w.after(150,poll);return w

def main():
    parser=argparse.ArgumentParser(description='ESCRIBA — investigação local automática')
    parser.add_argument('--pasta');parser.add_argument('--intervalo',type=float,default=2.);parser.add_argument('--repetir-erros',action='store_true');args=parser.parse_args()
    if args.pasta:
        try:r=executar(args.pasta,args.intervalo,progresso=print,repetir=args.repetir_erros);print(json.dumps(r,ensure_ascii=False,indent=2));return 1 if r['erros'] or r['estados_capturas'].get('erro') or r['estados_grafos'].get('erro') else 0
        except KeyboardInterrupt:print('Interrompido. Retome com o mesmo comando.');return 130
    abrir().mainloop();return 0

if __name__=='__main__':sys.exit(main())
