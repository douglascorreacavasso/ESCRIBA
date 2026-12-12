"""Segunda passagem: prioriza componentes dentro de faixas textuais, preservando a fase original."""
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib,json,os,sqlite3
import cv2,numpy as np
from .mesa_traducao import assinatura
from .retroativo import gravar
from .correlacao_textual import caixa,correlacionar,VERSAO as V_CORRELACAO

VERSAO=1
def ler_json(p):
    return json.loads(p.read_text(encoding='utf8'))

def selecionar(r):
    linhas=[caixa(x['caixa']) for x in r.get('candidatos',[]) if x['tipo']=='texto']
    linhas=[l for l in linhas if l];out=[]
    for x in r.get('candidatos',[]):
        if x['tipo']!='indefinido':continue
        b=caixa(x['caixa'])
        if not b:continue
        cx=(b[0]+b[2])/2;cy=(b[1]+b[3])/2
        if any(l[0]<=cx<=l[2] and l[1]<=cy<=l[3] and .12*(l[3]-l[1])<=b[3]-b[1]<=1.25*(l[3]-l[1]) and b[2]-b[0]<=.65*(l[2]-l[0]) for l in linhas):
            out.append(b)
    return sorted(set(out))

def extrair(job):
    meta,r,p=job
    try:
        data=p.read_bytes()
        if hashlib.sha256(data).hexdigest()!=meta['sha256']:raise ValueError('Fonte mudou')
        im=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR)
        if im is None or im.shape[0]*im.shape[1]>25_000_000:raise ValueError('Imagem invalida')
        prev={caixa(d['caixa']):d['descritor'] for d in r.get('descritores',[])}
        desc=[];reuso=0
        for b in selecionar(r):
            if b in prev:a=prev[b];reuso+=1
            else:a=assinatura(im,b)
            if a is not None:desc.append(dict(caixa=list(b),descritor=a))
        return dict(estado='preanalise_concluida',descritores=desc,candidatos=r['candidatos'],reuso=reuso)
    except Exception as e:return dict(estado='erro',motivo=str(e))

def buscar(caps,faces,cancelar,progresso,db):
    refs=[(c['id'],faces[c['id']],d['caixa'],d['descritor']) for c in caps for d in c['resultado'].get('descritores',[])]
    if len(refs)<2:return [],0
    mat=np.ascontiguousarray([x[3] for x in refs],np.float32)
    face=np.asarray([x[1] for x in refs])
    # Cache por conteúdo do índice, não só pela quantidade de descritores.
    h=hashlib.sha256(mat.tobytes())
    h.update(json.dumps([(x[0],x[1],x[2]) for x in refs],separators=(',',':')).encode())
    key=f'{VERSAO}:{h.hexdigest()}'
    db.execute('CREATE TABLE IF NOT EXISTS buscas(chave TEXT,lote INTEGER,resultado TEXT,PRIMARY KEY(chave,lote))')
    cv2.setRNGSeed(42);idx=None;pares=[];n=0
    for i in range(0,len(refs),128):
        if cancelar():break
        row=db.execute('SELECT resultado FROM buscas WHERE chave=? AND lote=?',(key,i)).fetchone()
        if row:batch=json.loads(row[0])
        else:
            if idx is None:idx=cv2.flann_Index(mat,dict(algorithm=1,trees=4))
            ids,_=idx.knnSearch(mat[i:i+128],min(96,len(refs)),params={'checks':96})
            batch=[]
            for j,vs in enumerate(ids):
                a=i+j;vs=np.unique(vs);vs=vs[(vs>=0)&(vs<len(refs))]
                vs=vs[face[vs]!=face[a]]
                if not len(vs):continue
                bmat=mat[vs];cost=np.abs(bmat-mat[a]).sum(axis=1)/np.maximum(1e-6,np.maximum(bmat,mat[a]).sum(axis=1))
                # Reranking vetorizado e até um vizinho por grupo candidato.
                seen=set()
                for k in np.argsort(cost,kind='stable'):
                    b=int(vs[k]);d=float(cost[k])
                    if d>.28:break
                    if refs[b][1] in seen:continue
                    seen.add(refs[b][1])
                    batch.append(dict(origem=refs[a][0],caixa_origem=refs[a][2],destino=refs[b][0],caixa_destino=refs[b][2],custo=round(d,6)))
                    if len(seen)>=8:break
            with db:db.execute('INSERT OR REPLACE INTO buscas VALUES(?,?,?)',(key,i,json.dumps(batch,separators=(',',':'))))
        pares.extend(batch);n+=min(128,len(refs)-i)
        progresso(f'Textos: {n}/{len(refs)} consultas de vizinhanca')
    return pares,n

def executar(base,out,cancelar=lambda:False,progresso=lambda s:None):
    base=Path(base).resolve();out=Path(out)
    if not (out/'RECONCILIACAO_FACES.json').is_file() or not (out/'checkpoint.sqlite3').is_file():
        return dict(estado='aguarda_evidencia',motivo='Reconciliacao ou checkpoint original ausente')
    rr=ler_json(out/'RECONCILIACAO_FACES.json')
    if rr.get('estado')!='concluido_com_revisao':return dict(estado='aguarda_evidencia',motivo='Reconciliacao incompleta')
    grupos=sorted(rr['grupos'],key=lambda g:(not bool(g.get('rotulos_candidatos')),-g['referencia']['pixels'],-g['referencia']['qualidade'],g['id']))
    conflitos={h for c in rr.get('conflitos',[]) for h in (c['a'],c['b'])}
    caps=[];faces={};erros=[];cache=0;rotulos={};workers=min(4,max(1,(os.cpu_count() or 2)//2))
    cv2.setNumThreads(1)
    with closing(sqlite3.connect(out/'checkpoint.sqlite3',timeout=30)) as antigo, closing(sqlite3.connect(out/'texto_prioritario.sqlite3',timeout=30)) as db, ThreadPoolExecutor(max_workers=workers) as pool:
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE IF NOT EXISTS extracao(chave TEXT PRIMARY KEY,resultado TEXT)')
        tarefas=[]
        def registrar(g,ident,r):
            if r.get('estado')!='preanalise_concluida':
                erros.append(dict(captura=ident,motivo=r.get('motivo','Falha')));return
            caps.append(dict(id=ident,sha256_fonte=g['referencia']['sha256'],frame=None,resultado=r));faces[ident]=g['id'];rotulos[g['id']]=g.get('rotulos_candidatos',[])
        def flush():
            for g,ident,key,f in tarefas:
                r=f.result()
                if r['estado']=='preanalise_concluida':
                    with db:db.execute('INSERT OR REPLACE INTO extracao VALUES(?,?)',(key,json.dumps(r,separators=(',',':'))))
                registrar(g,ident,r)
            tarefas.clear()
        for i,g in enumerate(grupos):
            if cancelar():break
            m=g['referencia'];h=m['sha256']
            if h in conflitos:continue
            ident='1:'+h+':imagem'
            row=antigo.execute('SELECT resultado FROM tarefas WHERE id=?',(ident,)).fetchone()
            if not row:erros.append(dict(captura=ident,motivo='Checkpoint ausente'));continue
            r=json.loads(row[0])
            if r.get('estado')!='preanalise_concluida':continue
            key=f'{VERSAO}:{ident}:'+hashlib.sha256(row[0].encode()).hexdigest()
            v=db.execute('SELECT resultado FROM extracao WHERE chave=?',(key,)).fetchone()
            if v:registrar(g,ident,json.loads(v[0]));cache+=1
            else:
                p=(base/m['arquivo']).resolve()
                if not p.is_relative_to(base):erros.append(dict(captura=ident,motivo='Caminho fora do acervo'));continue
                tarefas.append((g,ident,key,pool.submit(extrair,(m,r,p))))
            if len(tarefas)>=workers*2:flush()
            if i%20==0:progresso(f'Textos: {i+1}/{len(grupos)} referencias | {cache} retomadas')
        flush()
        if cancelar():return dict(estado='pausado',referencias=len(caps))
        caps.sort(key=lambda c:c['id'])
        pares,n=buscar(caps,faces,cancelar,progresso,db)
    if cancelar():return dict(estado='pausado',referencias=len(caps),consultas=n)
    # A extração e a busca já possuem cache; a correlação final também deve ser retomável.
    h=hashlib.sha256()
    for obj in (caps,pares,rr):
        for chunk in json.JSONEncoder(sort_keys=True,separators=(',',':'),ensure_ascii=False).iterencode(obj):
            if cancelar():return dict(estado='pausado')
            h.update(chunk.encode('utf8'))
        h.update(b'\0')
    chave_correlacao=f'{VERSAO}:{V_CORRELACAO}:'+h.hexdigest()
    dest=out/'TEXTOS_PRIORITARIOS.json';r=None;correlacao_retomada=False
    if dest.is_file():
        try:
            anterior=ler_json(dest)
            if anterior.get('chave_correlacao')==chave_correlacao and anterior.get('estado')=='concluido_com_revisao':
                r=anterior;correlacao_retomada=True;progresso('Correlação textual prioritária recuperada do checkpoint')
        except (OSError,ValueError,TypeError):pass
    if r is None:r=correlacionar(caps,pares,rr,cancelar,progresso)
    if cancelar() or r.get('estado')=='pausado':return dict(estado='pausado')
    r['chave_correlacao']=chave_correlacao;r['correlacao_retomada']=correlacao_retomada
    for seq in r['sequencias']:
        labels={l for e in seq['evidencias'] for l in rotulos.get(e['face_candidata'],[])}
        seq['rotulos_observados']=sorted(labels)
        seq['prioridade']='contraste_rotulos_distintos' if len(labels)>=2 else 'revisao_de_faces'
    r['sequencias'].sort(key=lambda x:(x['prioridade']!='contraste_rotulos_distintos',-x['faces_candidatas'],-x['ocorrencias']))
    r.update(versao_prioritaria=VERSAO,referencias=len(caps),retomadas=cache,descritores_textuais=sum(len(c['resultado']['descritores']) for c in caps),descritores_reaproveitados=sum(c['resultado']['reuso'] for c in caps),consultas=n,pares_candidatos=len(pares),workers_cpu=workers,erros=erros,nota='Faixas automaticas e componentes graficos, nao palavras ou traducoes. Nenhuma GPU usada; busca aproximada e limiar exploratorio.')
    gravar(out/'TEXTOS_PRIORITARIOS.json',r)
    return r
