"""Segunda passagem: prioriza componentes dentro de faixas textuais, preservando a fase original."""
from pathlib import Path
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import hashlib,json,os,sqlite3
import cv2,numpy as np
from .mesa_traducao import assinatura
from .segmentacao_grafica import investigar as investigar_segmentacao_grafica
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

def alvos_sem_descritor(r):
    """Mesmo critério geométrico amplo do corpus; não inclui quebras artificiais."""
    linhas=sorted(set(caixa(x['caixa']) for x in r.get('candidatos',[]) if x['tipo']=='texto')-{None})
    existentes={caixa(d['caixa']) for d in r.get('descritores',[]) if d.get('descritor') is not None}
    alvos=set()
    for x in r.get('candidatos',[]):
        if x['tipo']!='indefinido':continue
        b=caixa(x['caixa'])
        if not b or b in existentes:continue
        cx,cy=(b[0]+b[2])/2,(b[1]+b[3])/2
        if any(l[0]<=cx<=l[2] and l[1]<=cy<=l[3] and b[3]-b[1]<=1.25*(l[3]-l[1]) for l in linhas):alvos.add(b)
    return sorted(alvos)


def recuperar_descritor(im,b):
    """Duas binarizações independentes; consenso conservador, não reconhecimento."""
    h,w=im.shape[:2];x,y,X,Y=b
    crop=im[int(y*h):min(h,int(np.ceil(Y*h))),int(x*w):min(w,int(np.ceil(X*w)))]
    if min(crop.shape[:2])<9:return dict(estado='resolucao_insuficiente')
    g=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
    if max(g.shape)>256:
        s=256/max(g.shape)
        g=cv2.resize(g,(max(1,round(g.shape[1]*s)),max(1,round(g.shape[0]*s))),interpolation=cv2.INTER_AREA)
    if min(g.shape)<9:return dict(estado='resolucao_insuficiente')
    if np.percentile(g,99)-np.percentile(g,1)<15:return dict(estado='contraste_insuficiente')
    _,a=cv2.threshold(g,0,255,cv2.THRESH_BINARY_INV|cv2.THRESH_OTSU)
    k=min(31,(min(g.shape)//2)*2-1)
    z=cv2.adaptiveThreshold(g,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,k,7)
    a,z=a>0,z>0
    un=int(np.count_nonzero(a|z));inter=int(np.count_nonzero(a&z))
    iou=inter/max(1,un);ocup=inter/g.size
    m=dict(iou=round(iou,4),ocupacao=round(ocup,4))
    if not .025<=ocup<=.65:return dict(estado='ocupacao_inadequada',**m)
    if iou<.75:return dict(estado='binarizacoes_divergentes',**m)
    consenso=a&z
    borda=np.zeros_like(consenso);borda[0,:]=borda[-1,:]=True;borda[:,0]=borda[:,-1]=True
    if np.count_nonzero(consenso&borda)/max(1,np.count_nonzero(borda))>.4:return dict(estado='borda_suspeita',**m)
    mask=np.where(consenso,0,255).astype(np.uint8)
    d=assinatura(cv2.cvtColor(mask,cv2.COLOR_GRAY2BGR),(0,0,1,1))
    if d is None:return dict(estado='assinatura_inviavel',**m)
    return dict(estado='descritor_candidato',descritor=d,confirmado=False,significado=None,**m)


def recuperar_ausentes(base,caps,grupos,out,cancelar,progresso):
    """Cache por captura e caixas; mantém descritores recuperados fora do corpus."""
    base=Path(base).resolve();out=Path(out)
    refs={g['referencia']['sha256']:g['referencia'] for g in grupos}
    itens=[];erros=[];total=0;retomadas=0
    with closing(sqlite3.connect(out/'texto_prioritario.sqlite3',timeout=30)) as db:
        db.execute('CREATE TABLE IF NOT EXISTS recuperacao_descritores(chave TEXT PRIMARY KEY,resultado TEXT)')
        for c in caps:
            if cancelar():return dict(estado='pausado')
            alvos=alvos_sem_descritor(c['resultado']);total+=len(alvos)
            if not alvos:continue
            meta=refs[c['sha256_fonte']]
            chave='1:'+hashlib.sha256(json.dumps([c['id'],meta['sha256'],alvos],separators=(',',':')).encode()).hexdigest()
            row=db.execute('SELECT resultado FROM recuperacao_descritores WHERE chave=?',(chave,)).fetchone()
            if row:
                batch=json.loads(row[0]);retomadas+=len(batch)
            else:
                try:
                    p=(base/meta['arquivo']).resolve()
                    if not p.is_relative_to(base):raise ValueError('Caminho fora do acervo')
                    data=p.read_bytes()
                    if hashlib.sha256(data).hexdigest()!=meta['sha256']:raise ValueError('Fonte mudou')
                    im=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR)
                    if im is None or im.shape[0]*im.shape[1]>25_000_000:raise ValueError('Imagem invalida')
                    batch=[]
                    for b in alvos:
                        if cancelar():return dict(estado='pausado')
                        batch.append(dict(captura=c['id'],sha256_fonte=meta['sha256'],caixa=list(b),**recuperar_descritor(im,b)))
                    with db:db.execute('INSERT OR REPLACE INTO recuperacao_descritores VALUES(?,?)',(chave,json.dumps(batch,separators=(',',':'))))
                except (OSError,ValueError,cv2.error) as e:
                    erros.append(dict(captura=c['id'],alvos=len(alvos),motivo=str(e)));continue
            itens.extend(batch)
            progresso(f'Recuperação de descritores: {len(itens)} regiões avaliadas')
    estados=defaultdict(int)
    for x in itens:estados[x['estado']]+=1
    return dict(estado='executado_com_pendencias' if erros else 'executado_exploratorio',alvos=total,avaliados=len(itens),retomadas=retomadas,
        recuperados=estados['descritor_candidato'],estados=dict(estados),erros=erros,itens=itens,
        nota='Descritores candidatos isolados; não alteram grupos, corpus ou traduções. Contagem inclui caixas textuais amplas, não apenas linhas com dois componentes.')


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


def investigar_variantes(caps, grupos, cancelar=lambda:False, progresso=lambda s:None, db=None, chave_cache=None):
    """Propostas de variantes, sem modificar grupos, tokens ou âncoras existentes.

    Usa descritores 12x12 já extraídos: pequenas deformações afins e
    variações de espessura. Exige suporte direto em duas faces candidatas
    distintas e margem sobre o segundo grupo. Não usa propostas como treino.
    """
    descr={};faces={}
    for c in caps:
        ident=c['id'];faces[ident]=c.get('face_candidata',ident)
        for d in c['resultado'].get('descritores',[]):
            b=caixa(d['caixa']);a=np.asarray(d['descritor'],dtype=np.float32)
            if b and a.shape==(144,) and np.isfinite(a).all() and (a>=0).all() and (a<=1).all() and a.sum()>0:
                descr[(ident,b)]=a
    donos={};refs=[]
    for g in grupos:
        for m in g['membros']:
            k=(m['captura'],caixa(m['caixa']))
            donos[k]=g['id']
            if k in descr:refs.append((k,g['id'],m['face_candidata']))
    alvos=sorted(set(descr)-set(donos))
    total=len(alvos)
    if not refs or not alvos:return dict(estado='executado_exploratorio',alvos=total,avaliados=0,propostas=[],ambiguos=0,sem_suporte=0,nota='Sem alvos ou referências elegíveis.')
    refs.sort()
    mat=np.ascontiguousarray([descr[k] for k,_,_ in refs]);somas=mat.sum(axis=1)
    # A mesma transformação vale para ambas as comparações de suporte.
    transforms=[('original',lambda z:z)]
    for ang in (-7,7):
        def rot(z,a=ang):
            return cv2.warpAffine(z,cv2.getRotationMatrix2D((5.5,5.5),a,1),(12,12),flags=cv2.INTER_LINEAR)
        transforms.append(('rotacao_'+str(ang),rot))
    for sh in (-.12,.12):
        def shear(z,s=sh):
            return cv2.warpAffine(z,np.float32([[1,s,-s*5.5],[0,1,0]]),(12,12),flags=cv2.INTER_LINEAR)
        transforms.append(('inclinacao_'+str(sh),shear))
    kernel=cv2.getStructuringElement(cv2.MORPH_CROSS,(3,3))
    transforms.extend([('traco_mais_grosso',lambda z:.8*z+.2*cv2.dilate(z,kernel)),('traco_mais_fino',lambda z:.8*z+.2*cv2.erode(z,kernel))])
    # Custos exploratórios fixados; não representam probabilidades.
    limiar=.24;margem=.05
    propostas=[];ambiguos=0;sem_suporte=0;avaliados=0;retomadas=0;pendentes=[];anteriores={}
    if db is not None and chave_cache:
        db.execute('CREATE TABLE IF NOT EXISTS variantes(chave TEXT, alvo INTEGER, resultado TEXT, PRIMARY KEY(chave,alvo))')
        anteriores=dict(db.execute('SELECT alvo,resultado FROM variantes WHERE chave=?',(chave_cache,)))
    def salvar():
        if db is not None and chave_cache and pendentes:
            with db:db.executemany('INSERT OR REPLACE INTO variantes VALUES(?,?,?)',pendentes)
        pendentes.clear()
    for pos,k in enumerate(alvos):
        if cancelar():
            salvar();return dict(estado='pausado',alvos=total,avaliados=avaliados,retomadas=retomadas)
        if pos in anteriores:
            v=json.loads(anteriores[pos]);avaliados+=1;retomadas+=1
            if v=='ambiguo':ambiguos+=1
            elif v=='sem_suporte':sem_suporte+=1
            else:propostas.append(v)
            continue
        z=descr[k].reshape(12,12);best={}
        for nome,fn in transforms:
            q=fn(z).ravel()
            l1=np.abs(mat-q).sum(axis=1)
            dist=2*l1/np.maximum(2e-6,somas+q.sum()+l1)
            # Retém dois suportes de faces diferentes para cada grupo, por transformação.
            by=defaultdict(dict)
            for idx in np.flatnonzero(dist<=limiar+margem):
                ref,g,f=refs[int(idx)]
                if f==faces[k[0]] or ref[0]==k[0]:continue
                d=float(dist[idx]);old=by[g].get(f)
                if old is None or d<old[0]:by[g][f]=(d,ref,f)
            for g,fs in by.items():
                if len(fs)<2:continue
                a,b=sorted(fs.values())[:2];cost=b[0]
                if g not in best or cost<best[g][0]:best[g]=(cost,nome,a,b)
        rank=sorted(best.items(),key=lambda p:(p[1][0],p[0]))
        avaliados+=1
        if not rank or rank[0][1][0]>limiar:sem_suporte+=1;v='sem_suporte'
        elif len(rank)>1 and rank[1][1][0]-rank[0][1][0]<margem:ambiguos+=1;v='ambiguo'
        else:
            g,(d,nome,a,b)=rank[0]
            v=dict(captura=k[0],caixa=list(k[1]),grupo_candidato=g,transformacao=nome,custo=round(d,6),
                margem=round(rank[1][1][0]-d,6) if len(rank)>1 else None,
                suportes=[dict(captura=v[1][0],caixa=list(v[1][1]),face_candidata=v[2],custo=round(v[0],6)) for v in (a,b)],confirmado=False,significado=None)
            propostas.append(v)
        if db is not None and chave_cache:
            pendentes.append((chave_cache,pos,json.dumps(v,separators=(',',':'))))
            if len(pendentes)>=64:salvar()
        if avaliados%64==0:progresso(f'Variantes caligráficas: {avaliados}/{total} componentes')
    salvar()
    return dict(estado='executado_exploratorio',alvos=total,avaliados=avaliados,retomadas=retomadas,propostas=propostas,ambiguos=ambiguos,sem_suporte=sem_suporte,
        limiar=limiar,margem_minima=margem,transformacoes=[n for n,_ in transforms],
        nota='Candidatos de semelhança gráfica em descritores de baixa resolução; não são novos tokens confirmados. Margem apenas entre grupos com dois suportes. Não inclui componentes sem descritor. Faces candidatas não garantem independência física.')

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
    # Contadores de retomada são telemetria, não evidência: mudam a cada execução.
    # Preserve todos os demais campos (inclusive rótulos, conflitos e revisões).
    evidencia_rr={k:v for k,v in rr.items() if k not in ('pares_retomados','perfis_retomados','pares_novos','segundos_comparacao','inventario_delta','alternativa_inversa','alternativa_orb')}
    for obj in (caps,pares,evidencia_rr):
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
    # Cache separado: o resultado exploratório não altera grupos nem corpus canônico.
    vkey='1:'+chave_correlacao
    vr=r.get('variantes_caligraficas',{})
    if vr.get('chave')!=vkey or vr.get('estado')!='executado_exploratorio':
        with closing(sqlite3.connect(out/'texto_prioritario.sqlite3',timeout=30)) as db:
            vr=investigar_variantes([dict(c,face_candidata=faces[c['id']]) for c in caps],r['grupos'],cancelar,progresso,db,vkey)
        if cancelar() or vr.get('estado')=='pausado':return dict(estado='pausado')
        vr['chave']=vkey
    r['variantes_caligraficas']=vr
    rec=recuperar_ausentes(base,caps,grupos,out,cancelar,progresso)
    if cancelar() or rec.get('estado')=='pausado':return dict(estado='pausado')
    r['recuperacao_descritores']=rec
    seg=investigar_segmentacao_grafica(base,caps,grupos,out,cancelar,progresso)
    if cancelar() or seg.get('estado')=='pausado':return dict(estado='pausado')
    r['segmentacao_grafica']=seg
    gravar(out/'TEXTOS_PRIORITARIOS.json',r)
    return r
