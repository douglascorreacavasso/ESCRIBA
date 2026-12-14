"""Varredura local retomável. Candidatos gráficos não são traduções."""
import hashlib, json, os, sqlite3
from pathlib import Path
from contextlib import closing
from collections import Counter
import cv2
import numpy as np
from .mesa_traducao import escanear, assinatura
from .zoom_simbolos import qualidade
from .notacao_visual import detectar as notacao
from .ciclo_investigativo import Ciclo
from .grafo_investigativo import reconstruir, compativel
from .lexico_evidencial import listar

VERSAO=1
SAIDA='_ESCRIBA_RETROATIVO'
IMAGENS={'.jpg','.jpeg','.png','.webp','.bmp','.tif','.tiff'}
VIDEOS={'.mp4','.avi','.mov','.mkv','.webm','.m4v'}

def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def gravar(p,d):
    tmp=p.with_suffix(p.suffix+'.tmp')
    tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8');os.replace(tmp,p)

def inventario(base):
    for raiz,dirs,files in os.walk(base,followlinks=False):
        p=Path(raiz)
        if p==base and (base/'PROCESSAR').is_dir():dirs[:]=[d for d in dirs if d in ('PROCESSAR','RESERVA')]
        dirs[:]=sorted(d for d in dirs if d not in (SAIDA,'REFERENCIAS_GRAFICAS') and not d.startswith('.') and not d.endswith('.tmp') and not (p/d).is_symlink())
        interna=any(x.startswith('p_') and len(x)==66 for x in (base.name,*p.relative_to(base).parts))
        for n in sorted(files):
            f=p/n
            if f.is_symlink():continue
            if n=='livro.json':yield 'livro',p
            elif interna:
                if n=='original.bin' or (p.name=='fotografias' and f.suffix=='.bin'):yield 'imagem',f
            elif f.suffix.lower() in IMAGENS or n=='original.bin':yield 'imagem',f
            elif f.suffix.lower() in VIDEOS:yield 'video',f

def abrir_db(out):
    db=sqlite3.connect(out/'checkpoint.sqlite3',timeout=20)
    db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA synchronous=FULL')
    db.execute('CREATE TABLE IF NOT EXISTS tarefas(id TEXT PRIMARY KEY, resultado TEXT NOT NULL)')
    return db

def tarefa(db,k,func,repetir):
    db.execute('BEGIN IMMEDIATE')
    try:
        row=db.execute('SELECT resultado FROM tarefas WHERE id=?',(k,)).fetchone()
        if row:
            r=json.loads(row[0])
            if not (repetir and r.get('estado')=='erro'):db.rollback();return r,True
        try:r=func()
        except Exception as e:r={'estado':'erro','motivo':str(e)}
        db.execute('INSERT OR REPLACE INTO tarefas VALUES(?,?)',(k,json.dumps(r,ensure_ascii=False,allow_nan=False)));db.commit();return r,False
    except BaseException:db.rollback();raise

def analisar(im):
    if im is None or im.shape[0]*im.shape[1]>25_000_000:raise ValueError('Imagem inválida ou acima de 25 MP')
    candidatos=escanear(im,limite=120);regioes=[]
    # Descritores limitados aos 24 componentes prioritários por captura.
    for c in [x for x in candidatos if x['tipo']=='indefinido'][:24]:
        a=assinatura(im,c['caixa'])
        if a is not None:regioes.append({'caixa':c['caixa'],'descritor':a})
    return {'estado':'preanalise_concluida','qualidade':qualidade(im),'candidatos':candidatos,'notacao_candidata':notacao(im),'descritores':regioes,'significado':None,'pronuncia':None}

def executar(base,intervalo=2.,cancelar=lambda:False,progresso=lambda s:None,repetir=False):
    base=Path(base).resolve()
    if not base.is_dir() or not .25<=intervalo<=60:raise ValueError('Pasta ou intervalo inválido')
    out=base/SAIDA;out.mkdir(exist_ok=True)
    with closing(sqlite3.connect(out/'execucao.lock.sqlite3',timeout=0)) as lock:
        try:lock.execute('BEGIN IMMEDIATE')
        except sqlite3.OperationalError as e:raise RuntimeError('Já existe uma investigação aberta nesta pasta.') from e
        return _executar(base,out,intervalo,cancelar,progresso,repetir)

def _executar(base,out,intervalo,cancelar,progresso,repetir):
    fontes=[];livros=set();erros=[];vistos=set();resultados=[];grafo=[];cont=Counter();n_cache=0
    def aviso(s):progresso(s)
    def registrar(k,f,ident,frame,r,cache):
        nonlocal n_cache
        cont[r['estado']]+=1;n_cache+=int(cache)
        resultados.append({'id':k,'fonte':str(f.relative_to(base)),'sha256_fonte':ident,'frame':frame,'resultado':r})
        aviso(f"Capturas: {len(resultados)} | retomadas: {n_cache} | {f.name}" )
    with closing(abrir_db(out)) as db:
        entradas=list(inventario(base))
        ordem={}
        arquivo=out/'RECONCILIACAO_FACES.json'
        if arquivo.is_file():
            try:
                rr=json.loads(arquivo.read_text(encoding='utf8'))
                for i,g in enumerate(rr.get('grupos',[])):ordem[g['referencia']['arquivo']]=(0,i)
                for i,g in enumerate(rr.get('grupos',[])):
                    for v in g['vistas']+g['detalhes']:ordem.setdefault(v['arquivo'],(1,i))
            except (OSError,ValueError,KeyError,TypeError):ordem={}
        entradas.sort(key=lambda x:(ordem.get(str(x[1].relative_to(base)),(2,0)),str(x[1])))
        for tipo,f in entradas:
            if cancelar():break
            if tipo=='livro':livros.add(f);continue
            try:
                st=f.stat();ident=sha(f)
                if ident in vistos:cont['duplicata_exata']+=1;continue
                vistos.add(ident);fontes.append({'arquivo':str(f.relative_to(base)),'sha256':ident,'tipo':tipo})
                def verificar():
                    s=f.stat()
                    if (s.st_size,s.st_mtime_ns)!=(st.st_size,st.st_mtime_ns):raise ValueError('Fonte mudou durante a execução')
                if tipo=='imagem':
                    def foto():
                        verificar()
                        if st.st_size>40_000_000:raise ValueError('Imagem acima de 40 MB')
                        return analisar(cv2.imdecode(np.frombuffer(f.read_bytes(),np.uint8),cv2.IMREAD_COLOR))
                    k=f'{VERSAO}:{ident}:imagem';r,c=tarefa(db,k,foto,repetir);registrar(k,f,ident,None,r,c)
                else:
                    cap=cv2.VideoCapture(str(f))
                    try:
                        fps=cap.get(cv2.CAP_PROP_FPS);n=int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                        if not cap.isOpened() or not np.isfinite(fps) or fps<=0 or n<=0:raise ValueError('Vídeo sem índice de quadros utilizável')
                        salto=max(1,round(fps*intervalo))
                        for i in range(0,n,salto):
                            if cancelar():break
                            def quadro():
                                verificar();cap.set(cv2.CAP_PROP_POS_FRAMES,i);ok,im=cap.read()
                                if not ok:raise ValueError('Quadro não decodificado')
                                return analisar(im)
                            k=f'{VERSAO}:{ident}:frame:{i}';r,c=tarefa(db,k,quadro,repetir);registrar(k,f,ident,i,r,c)
                    finally:cap.release()
            except Exception as e:erros.append({'fonte':str(f),'erro':str(e)})
        # Reconstroi as investigações antigas sem alterar revisões ou grafo original.
        for livro in sorted(livros):
            if cancelar():break
            try:
                if not (livro/'lexico_evidencial.sqlite3').is_file():continue
                alinhamentos=[]
                for f in livro.glob('alinhamento_narrativo_*.json'):
                    try:
                        if f.stat().st_size<=8_000_000:alinhamentos.append((f.stat().st_mtime_ns,json.loads(f.read_text(encoding='utf8'))))
                    except (OSError,ValueError) as e:erros.append({'fonte':str(f),'erro':str(e)})
                alinhamentos.sort(key=lambda x:x[0],reverse=True)
                for ident,l in listar(livro):
                    if cancelar():break
                    try:
                        a=next((r for _,r in alinhamentos if compativel(l,r)),None)
                        c=Ciclo(livro);c.atualizar(reconstruir(livro,ident,a),extras=[base/f['arquivo'] for f in fontes if f['tipo']=='imagem'])
                        if repetir:c.repetir_erros()
                        while not cancelar():
                            n=c.rodar(limite=100,segundos=300,cancelar=cancelar)
                            if not n:break
                            aviso(f'Grafo {ident[:12]}: mais {n} tarefas concluídas')
                        grafo.append({'livro':str(livro.relative_to(base)),'lexico':ident,'relatorio':c.relatorio()})
                    except Exception as e:erros.append({'livro':str(livro),'lexico':ident,'erro':str(e)})
            except Exception as e:erros.append({'livro':str(livro),'erro':str(e)})
    # Busca aproximada de recorrências entre fontes distintas; sem identidade linguística.
    refs=[(x['id'],x['sha256_fonte'],d['caixa'],d['descritor']) for x in resultados for d in x['resultado'].get('descritores',[])]
    pares=[]; consultas=0
    if len(refs)>1 and not cancelar():
        try:
            mat=np.ascontiguousarray([x[3] for x in refs],dtype=np.float32)
            cv2.setRNGSeed(42);idx=cv2.flann_Index(mat,dict(algorithm=1,trees=4))
            for ini in range(0,len(refs),256):
                if cancelar():break
                ids,_=idx.knnSearch(mat[ini:ini+256],min(48,len(refs)),params={'checks':64})
                for j,vs in enumerate(ids):
                    a=ini+j;consultas+=1;rank=[]
                    for b in set(map(int,vs)):
                        if b<0 or refs[a][1]==refs[b][1]:continue
                        custo=float(np.abs(mat[a]-mat[b]).sum()/max(1e-6,np.maximum(mat[a],mat[b]).sum()));rank.append((custo,b))
                    for custo,b in sorted(rank)[:3]:pares.append({'origem':refs[a][0],'caixa_origem':refs[a][2],'destino':refs[b][0],'caixa_destino':refs[b][2],'custo':round(custo,6),'estado':'revisar','significado':None})
                aviso(f'Recorrências: {consultas}/{len(refs)} consultas')
        except Exception as e:erros.append({'fase':'recorrencias','erro':str(e)})
    gravar(out/'capturas.json',resultados);gravar(out/'recorrencias.json',pares);gravar(out/'grafos.json',grafo)
    estados=Counter()
    for g in grafo:estados.update(g['relatorio']['estados'])
    r={'versao':VERSAO,'estado':'pausado' if cancelar() else 'sem_fontes' if not fontes and not grafo and not erros else 'fila_esgotada_com_pendencias' if erros or cont['erro'] or estados['erro'] or estados['aguarda_evidencia'] else 'fila_automatica_esgotada','fontes':fontes,'capturas':len(resultados),'estados_capturas':dict(cont),'retomadas':n_cache,'livros':len(livros),'grafos':len(grafo),'estados_grafos':dict(estados),'descritores':len(refs),'consultas_recorrencia':consultas,'pares_candidatos':len(pares),'erros':erros,'novas_traducoes_confirmadas':0,'revisao_necessaria':True,'aviso':'Fim das tarefas automáticas disponíveis, não tradução integral. Frames não equivalem a faces. Busca aproximada top-3 entre fontes distintas, limitada aos 24 componentes por captura; revisão humana necessária. Dados permanecem locais.'}
    gravar(out/'RELATORIO.json',r);aviso(r['estado']);return r
