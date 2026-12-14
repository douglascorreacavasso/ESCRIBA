"""Reconciliacao automatica experimental de capturas, sem confirmar faces por semelhanca."""
import hashlib, json, sqlite3, re, time
from itertools import combinations, chain
from pathlib import Path
from collections import Counter, defaultdict
from contextlib import closing
import cv2
import numpy as np
from .fotografias import alinhar
from .identidade_faces import inventariar

VERSAO=2
EXT={'.jpg','.jpeg','.png','.webp','.bmp','.tif','.tiff'}

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def fontes(base):
    base=Path(base)
    if (base/'PROCESSAR').is_dir():
        roots=[base/'PROCESSAR',base/'RESERVA']
    else: roots=[base]
    for root in roots:
        if not root.is_dir():continue
        for p in sorted(root.rglob('*')):
            if not p.is_file() or p.is_symlink():continue
            if any(x.startswith('.') or x.startswith('_ESCRIBA') or x=='REFERENCIAS_GRAFICAS' for x in p.relative_to(base).parts):continue
            if p.suffix.lower() not in EXT and p.name!='original.bin' and not (p.parent.name=='fotografias' and p.suffix=='.bin'):continue
            if any(x.startswith('p_') and len(x)==66 for x in p.relative_to(base).parts) and p.name!='original.bin' and not (p.parent.name=='fotografias' and p.suffix=='.bin'):continue
            yield p

def perfil(p):
    if p.stat().st_size>40_000_000:raise ValueError('Imagem acima de 40 MB')
    im=cv2.imdecode(np.frombuffer(p.read_bytes(),np.uint8),cv2.IMREAD_GRAYSCALE)
    if im is None or im.size>25_000_000:raise ValueError('Imagem invalida ou grande')
    h,w=im.shape;s=min(1.,900/max(h,w));g=cv2.resize(im,(max(1,round(w*s)),max(1,round(h*s))),interpolation=cv2.INTER_AREA) if s<1 else im
    eq=cv2.createCLAHE(2.,(8,8)).apply(g)
    k,d=cv2.SIFT_create(nfeatures=650).detectAndCompute(eq,None)
    if d is None:d=np.empty((0,128),np.float32)
    thumb=cv2.resize(g,(32,32),interpolation=cv2.INTER_AREA).astype(np.float32);z=cv2.dct(thumb)[:8,:8].ravel()[1:]
    return dict(g=g,k=k,d=d,ph=z>np.median(z),qualidade=float(cv2.Laplacian(g,cv2.CV_32F).var()),pixels=int(h*w))

def perfil_cache(p,h,out):
    d=out/'perfis_faces';d.mkdir(exist_ok=True)
    f=d/(str(VERSAO)+'_'+h+'.npz')
    if f.is_file():
        try:
            with np.load(f,allow_pickle=False) as z:
                g=z['g'];pts=z['pts'];ds=z['d'];ph=z['ph']
                if g.ndim!=2 or max(g.shape)>900 or ds.ndim!=2 or ds.shape[1]!=128 or len(pts)!=len(ds) or ph.shape!=(63,):raise ValueError('Cache invalido')
                return dict(g=g,k=[cv2.KeyPoint(float(x),float(y),1.) for x,y in pts],d=ds,ph=ph,qualidade=float(z['qualidade']),pixels=int(z['pixels'])),True
        except (OSError,ValueError,KeyError):pass
    p0=perfil(p)
    tmp=f.with_suffix('.tmp.npz')
    np.savez_compressed(tmp,g=p0['g'],pts=np.asarray([k.pt for k in p0['k']],dtype=np.float32).reshape(-1,2),d=p0['d'],ph=p0['ph'],qualidade=p0['qualidade'],pixels=p0['pixels'])
    tmp.replace(f)
    return p0,False

def medir(a,b):
    # H mapeia B para A. Motor original recebe descritores previamente calculados.
    H,r=alinhar(cv2.cvtColor(a['g'],cv2.COLOR_GRAY2BGR),cv2.cvtColor(b['g'],cv2.COLOR_GRAY2BGR),(a['k'],a['d']),(b['k'],b['d']))
    if H is None or r.get('inliers',0)<30 or r.get('proporcao',0)<.55:return dict(estado='insuficiente',geometria=r)
    return validar_homografia(a,b,H,r)

def validar_homografia(a,b,H,r):
    ha,wa=a['g'].shape;hb,wb=b['g'].shape
    ra=np.float32([[0,0],[wa-1,0],[wa-1,ha-1],[0,ha-1]])
    rb=np.float32([[0,0],[wb-1,0],[wb-1,hb-1],[0,hb-1]])
    try:
        proj=cv2.perspectiveTransform(rb[None],H)[0];inv=cv2.perspectiveTransform(ra[None],np.linalg.inv(H))[0]
        if not np.isfinite(proj).all() or not np.isfinite(inv).all() or not cv2.isContourConvex(proj) or not cv2.isContourConvex(inv):return dict(estado='insuficiente',geometria=r)
        ca=float(cv2.intersectConvexConvex(proj,ra)[0])/max(1.,cv2.contourArea(ra))
        cb=float(cv2.intersectConvexConvex(inv,rb)[0])/max(1.,cv2.contourArea(rb))
        ca,cb=min(1.,max(0.,ca)),min(1.,max(0.,cb))
        if max(ca,cb)<.70 or min(ca,cb)<.08:return dict(estado='insuficiente',geometria=r)
        warp=cv2.warpPerspective(b['g'],H,(wa,ha))
        valid=cv2.warpPerspective(np.ones((hb,wb),np.uint8),H,(wa,ha),flags=cv2.INTER_NEAREST)
        valid=cv2.erode(valid,np.ones((9,9),np.uint8))>0
        if valid.sum()<500:return dict(estado='insuficiente',geometria=r)
        def corr(x,y):
            x=x[valid].astype(np.float32);y=y[valid].astype(np.float32)
            if min(x.std(),y.std())<1:return 0.
            return float(np.mean((x-x.mean())*(y-y.mean()))/(x.std()*y.std()))
        def tinta(g):
            return g.astype(np.float32)-cv2.GaussianBlur(g,(0,0),3).astype(np.float32)
        c=corr(a['g'],warp);t=corr(tinta(a['g']),tinta(warp))
        # A tinta e a cobertura devem concordar; linhas do papel isoladas nao bastam.
        if c<.65 or t<.35:tipo='insuficiente'
        elif min(ca,cb)>=.66 and r['cobertura_pontos']>=.10:tipo='vista_equivalente'
        elif max(ca,cb)>=.82 and r['proporcao']>=.60 and r['cobertura_pontos']>=.035:tipo='detalhe_candidato'
        else:tipo='insuficiente'
        return dict(estado=tipo,cobertura_a=round(ca,4),cobertura_b=round(cb,4),correlacao=round(c,4),tinta=round(t,4),geometria=r)
    except (cv2.error,ValueError,np.linalg.LinAlgError):return dict(estado='insuficiente',geometria=r)

def candidatos(perfis,nomes,cancelar=lambda:False):
    n=len(perfis);pares=set()
    if n<2:return []
    # Busca aproximada interimagem por voto de descritores e por miniatura.
    chunks=[p['d'][:180] for p in perfis];owner=np.repeat(np.arange(n),[len(x) for x in chunks])
    if len(owner)>=2:
        mat=np.ascontiguousarray(np.concatenate(chunks),dtype=np.float32)
        cv2.setRNGSeed(42);idx=cv2.flann_Index(mat,dict(algorithm=1,trees=3))
        for i,p in enumerate(perfis):
            if cancelar():return sorted(pares)
            if not len(p['d']):continue
            ids,dist=idx.knnSearch(np.ascontiguousarray(p['d'][:90]),min(12,len(mat)),params={'checks':48})
            votos=Counter()
            for row,ds in zip(ids,dist):
                for j in set(int(owner[x]) for x,d in zip(row,ds) if x>=0 and owner[x]!=i and d<180000):
                    votos[j]+=1
            for j,v in sorted(votos.items(),key=lambda q:(-q[1],q[0]))[:14]:
                if v>=3:pares.add(tuple(sorted((i,j))))
        del idx,mat
    ph=np.asarray([p['ph'] for p in perfis])
    for i in range(n):
        if cancelar():return sorted(pares)
        d=np.count_nonzero(ph!=ph[i],axis=1)
        for j in np.argsort(d,kind='stable')[:9]:
            if j!=i and d[j]<=20:pares.add(tuple(sorted((i,int(j)))))
    tempos=defaultdict(list)
    for i,s in enumerate(nomes):
        m=re.match(r'([0-9a-f]{11,12})_\d+_([\d.]+)s\.jpg$',Path(s).name)
        if m:tempos[m[1]].append((float(m[2]),i))
    for grupo in tempos.values():
        grupo.sort()
        for k,(t,i) in enumerate(grupo):
            for u,j in grupo[k+1:k+7]:
                if u-t<=30:pares.add(tuple(sorted((i,j))))
    return sorted(pares)

def atomic(p,x):
    tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8');tmp.replace(p)

def rotulos(base,reg):
    # Ancoras antigas e revisoes novas nao sao sobrescritas pela automacao.
    encontrados={x['sha256'] for x in reg};observados={};revisados={}
    for p in [*[(d/'TREINAMENTO'/'ancoras_faces.json') for d in Path(__file__).resolve().parents],base/'ancoras_faces.json']:
        if p.is_file():
            for a in json.loads(p.read_text(encoding='utf8')).get('ancoras',[]):
                if a['sha256'] in encontrados:observados[a['sha256']]=a['rotulo']
    for f in base.rglob('identificacao_pagina.json'):
        if any(x.startswith('_ESCRIBA') for x in f.relative_to(base).parts):continue
        raw=f.parent/'original.bin'
        if raw.is_file():
            h=digest(raw);a=json.loads(f.read_text(encoding='utf8'))
            if h in encontrados and a.get('origem')=='informado_pelo_usuario':observados[h]=a['rotulo']
    p=base/'REVISOES_FACES.json'
    if p.is_file():
        rows=json.loads(p.read_text(encoding='utf8'))
        if not isinstance(rows,list) or len(rows)>1000:raise ValueError('Revisoes invalidas ou acima de 1000 registros')
        valid=[]
        for i,a in enumerate(rows):
            if a['sha256'] in encontrados:
                valid.append(dict(id=str(i),sha256=a['sha256'],face=a['face'],ordem=a.get('ordem'),revisado=True))
        inv=inventariar(valid)
        revisados={g['sha256']:g['face_revisada'] for g in inv['grupos_exatos'] if g['face_revisada']}
    return observados,revisados

def medir_inverso(a,b):
    """Segunda estratégia: casamento SIFT B→A e A→B não é simétrico.
    Mantém os limiares originais, normaliza a orientação da cobertura.
    """
    r=medir(b,a)
    if 'cobertura_a' in r and 'cobertura_b' in r:
        r=dict(r,cobertura_a=r['cobertura_b'],cobertura_b=r['cobertura_a'])
    return dict(r,metodo='sift_direcao_inversa')

# Terceira passagem: descritores binários independentes do perfil SIFT.
V_ORB=1

def hashes_rotacao(g):
    thumb=cv2.resize(g,(32,32),interpolation=cv2.INTER_AREA).astype(np.float32)
    out=[]
    for k in range(4):
        z=cv2.dct(np.ascontiguousarray(np.rot90(thumb,k)))[:8,:8].ravel()[1:]
        out.append(z>np.median(z))
    return np.asarray(out)

def plano_orb(perfis,prioritarios,links,cancelar=lambda:False):
    positivos={tuple(sorted((r['a'],r['b']))) for r in links if r['estado'] in ('vista_equivalente','detalhe_candidato')}
    ligados={i for par in positivos for i in par}
    isolados=set(range(len(perfis)))-ligados
    pares={p for p in prioritarios if p not in positivos and (p[0] in isolados or p[1] in isolados)}
    if not isolados or len(perfis)<2:return sorted(pares),len(isolados)
    hs=np.asarray([hashes_rotacao(p['g']) for p in perfis])
    for i in sorted(isolados):
        if cancelar():break
        d=np.count_nonzero(hs!=hs[i,0],axis=2).min(axis=1)
        js=[int(j) for j in np.argsort(d,kind='stable') if j!=i and d[j]<=20][:12]
        for j in js:
            p=tuple(sorted((i,j)))
            if p not in positivos:pares.add(p)
    return sorted(pares),len(isolados)

def perfil_orb(p):
    eq=cv2.createCLAHE(2.,(8,8)).apply(p['g'])
    return cv2.ORB_create(nfeatures=1800,scaleFactor=1.2,nlevels=8,fastThreshold=12).detectAndCompute(eq,None)

def medir_orb(a,b,oa,ob):
    ka,da=oa;kb,db=ob
    def rejeitar(motivo,**kw):
        return dict(estado='insuficiente',metodo='orb_reciproco',geometria=dict(aceito=False,motivo=motivo,**kw))
    if da is None or db is None or min(len(da),len(db))<2:return rejeitar('Descritores insuficientes')
    matcher=cv2.BFMatcher(cv2.NORM_HAMMING)
    def bons(x,y):
        return {m.queryIdx:m.trainIdx for pair in matcher.knnMatch(x,y,k=2) if len(pair)==2 for m,n in [pair] if m.distance<.75*n.distance}
    ba,ab=bons(db,da),bons(da,db)
    pares=[(i,j) for i,j in ba.items() if ab.get(j)==i]
    if len(pares)<30:return rejeitar('Poucos pares recíprocos',pares=len(pares))
    x=np.float32([kb[i].pt for i,j in pares]);y=np.float32([ka[j].pt for i,j in pares])
    cv2.setRNGSeed(42)
    H,mask=cv2.findHomography(x,y,cv2.RANSAC,3.)
    if H is None or mask is None or not np.isfinite(H).all():return rejeitar('Homografia inválida')
    ok=mask.ravel().astype(bool);n=int(ok.sum());ratio=n/len(pares)
    if n<30 or ratio<.65:return rejeitar('Poucos inliers',inliers=n,proporcao=round(ratio,4))
    h,w=b['g'].shape;ha,wa=a['g'].shape
    cb=float(cv2.contourArea(cv2.convexHull(x[ok])))/(h*w)
    ca=float(cv2.contourArea(cv2.convexHull(y[ok])))/(ha*wa)
    err=float(np.median(np.linalg.norm(cv2.perspectiveTransform(x[ok,None,:],H)[:,0]-y[ok],axis=1)))
    def celulas(p,h,w):
        return len({(min(3,max(0,int(v[0]*4/w))),min(3,max(0,int(v[1]*4/h)))) for v in p})
    ga,gb=celulas(y[ok],ha,wa),celulas(x[ok],h,w)
    if not np.isfinite(err):return rejeitar('Erro geométrico inválido')
    r=dict(aceito=True,pares=len(pares),inliers=n,proporcao=round(ratio,4),cobertura_pontos=round(cb,4),
        cobertura_pontos_destino=round(ca,4),erro_mediano_px=round(err,4),celulas_a=ga,celulas_b=gb)
    if min(ca,cb)<.10 or err>2 or min(ga,gb)<6:return rejeitar('Distribuição espacial insuficiente',**{k:v for k,v in r.items() if k!='aceito'})
    r=validar_homografia(a,b,H,r)
    if r['estado']!='vista_equivalente' or r.get('correlacao',0)<.75 or r.get('tinta',0)<.48 or min(r.get('cobertura_a',0),r.get('cobertura_b',0))<.72:
        r['estado']='insuficiente'
    return dict(r,metodo='orb_reciproco')

def terceira_passagem(db,reg,perfis,prioritarios,links,cancelar,progresso,repetir_erros):
    pares,isolados=plano_orb(perfis,prioritarios,links,cancelar)
    d=dict(planejados=len(pares),isolados_antes=isolados,medidos=0,novos=0,retomados=0,erros=0,recuperados=0)
    db.execute('CREATE TABLE IF NOT EXISTS pares_orb(v INTEGER,a TEXT,b TEXT,r TEXT,PRIMARY KEY(v,a,b))')
    perf={}
    progresso(f'Reconciliacao ORB: {len(pares)} pares de capturas isoladas')
    for i,j in pares:
        if cancelar():break
        a,b=reg[i]['sha256'],reg[j]['sha256']
        row=db.execute('SELECT r FROM pares_orb WHERE v=? AND a=? AND b=?',(V_ORB,a,b)).fetchone()
        r=json.loads(row[0]) if row else None
        if r is not None and not (repetir_erros and r['estado']=='erro'):d['retomados']+=1
        else:
            try:
                for k in (i,j):
                    if k not in perf:perf[k]=perfil_orb(perfis[k])
                r=medir_orb(perfis[i],perfis[j],perf[i],perf[j])
            except Exception as e:r=dict(estado='erro',motivo=str(e),metodo='orb_reciproco')
            db.execute('INSERT OR REPLACE INTO pares_orb VALUES(?,?,?,?)',(V_ORB,a,b,json.dumps(r,allow_nan=False)))
            d['novos']+=1
            if d['novos']%25==0:db.commit()
        d['medidos']+=1
        if r['estado']=='erro':d['erros']+=1
        elif r['estado']=='vista_equivalente':
            links.append(dict(a=i,b=j,**r));d['recuperados']+=1
        if d['medidos']%100==0 or d['medidos']==len(pares):
            progresso(f"Reconciliacao ORB: {d['medidos']}/{len(pares)} | {d['recuperados']} equivalencias candidatas")
    db.commit()
    return d

def plano_pares(n,prioritarios,exaustiva=False):
    """Primeiro a busca rápida; depois todos os demais pares, sem duplicatas."""
    primeiros=sorted(set(prioritarios))
    if not exaustiva:return iter(primeiros),len(primeiros)
    vistos=set(primeiros)
    return chain(primeiros,(p for p in combinations(range(n),2) if p not in vistos)),n*(n-1)//2

def reconciliar(base, cancelar=lambda:False, progresso=lambda s:None, exaustiva=False, repetir_erros=False):
    base=Path(base).resolve();out=base/'_ESCRIBA_RETROATIVO';out.mkdir(exist_ok=True)
    cv2.setNumThreads(2)
    reg=[];perfis=[];seen={};erros=[];duplicatas=[];cache_perfis=0
    for f in fontes(base):
        if cancelar():return dict(estado='pausado',fase='inventario')
        try:
            h=digest(f);nome=str(f.relative_to(base))
            if h in seen:duplicatas.append(dict(arquivo=nome,referencia=seen[h]));continue
            p,reuso=perfil_cache(f,h,out);cache_perfis+=int(reuso);seen[h]=nome
            reg.append(dict(sha256=h,arquivo=nome,qualidade=round(p['qualidade'],3),pixels=p['pixels']));perfis.append(p)
            if len(reg)%20==0:progresso(f'Reconciliacao: {len(reg)} imagens indexadas')
        except Exception as e:erros.append(dict(arquivo=str(f),erro=str(e)))
    observados,revisados=rotulos(base,reg)
    for x in reg:
        x['rotulo_observado']=observados.get(x['sha256']);x['face_revisada']=revisados.get(x['sha256'])
    prioritarios=candidatos(perfis,[x['arquivo'] for x in reg],cancelar)
    pares,total=plano_pares(len(reg),prioritarios,exaustiva)
    links=[];cache=0;medidos=0;falhas=0;novos=0;inicio=time.monotonic()
    prioridade=set(prioritarios);alternativas=[];alt_novos=alt_cache=alt_erros=alt_recuperados=0
    orb=dict(planejados=0,medidos=0,novos=0,retomados=0,erros=0,recuperados=0,isolados_antes=0)
    # Não carregar todos os resultados negativos na RAM. O SQLite guarda cada medição.
    progresso(f'Reconciliacao: {total} pares planejados; modo '+('exaustivo' if exaustiva else 'rapido'))
    with closing(sqlite3.connect(out/'reconciliacao.sqlite3',timeout=30)) as db:
        db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA synchronous=FULL')
        db.execute('CREATE TABLE IF NOT EXISTS pares(v INTEGER,a TEXT,b TEXT,r TEXT,PRIMARY KEY(v,a,b))')
        for i,j in pares:
            if cancelar():break
            a,b=reg[i]['sha256'],reg[j]['sha256']
            row=db.execute('SELECT r FROM pares WHERE v=? AND a=? AND b=?',(VERSAO,a,b)).fetchone()
            r=json.loads(row[0]) if row else None
            if r is not None and not (repetir_erros and r['estado']=='erro'):cache+=1
            else:
                try:r=medir(perfis[i],perfis[j])
                except Exception as e:r=dict(estado='erro',motivo=str(e))
                db.execute('INSERT OR REPLACE INTO pares VALUES(?,?,?,?)',(VERSAO,a,b,json.dumps(r,allow_nan=False)))
                novos+=1
                # Limita perda por desligamento abrupto, sem fsync em cada par.
                if novos%25==0:db.commit()
            medidos+=1
            if exaustiva and (i,j) in prioridade and r['estado']=='insuficiente':alternativas.append((i,j))
            if r['estado']=='erro':falhas+=1
            if r['estado']!='insuficiente':links.append(dict(a=i,b=j,**r))
            if medidos%100==0 or medidos==total:
                progresso(f'Reconciliacao: {medidos}/{total} pares ({cache} retomados; {novos} novos; {falhas} erros) | {100*medidos/max(1,total):.2f}%')
        db.commit()
        # Segunda passagem distinta, apenas nos negativos da busca aproximada.
        # Tabela separada: não reescrever o resultado original nem invalidar perfis.
        if exaustiva and not cancelar():
            db.execute('CREATE TABLE IF NOT EXISTS pares_inversos(v INTEGER,a TEXT,b TEXT,r TEXT,PRIMARY KEY(v,a,b))')
            progresso(f'Reconciliacao alternativa: {len(alternativas)} negativos prioritarios; verificando direcao inversa')
            for i,j in alternativas:
                if cancelar():break
                a,b=reg[i]['sha256'],reg[j]['sha256']
                row=db.execute('SELECT r FROM pares_inversos WHERE v=? AND a=? AND b=?',(VERSAO,a,b)).fetchone()
                r=json.loads(row[0]) if row else None
                if r is not None and not (repetir_erros and r['estado']=='erro'):alt_cache+=1
                else:
                    try:r=medir_inverso(perfis[i],perfis[j])
                    except Exception as e:r=dict(estado='erro',motivo=str(e),metodo='sift_direcao_inversa')
                    db.execute('INSERT OR REPLACE INTO pares_inversos VALUES(?,?,?,?)',(VERSAO,a,b,json.dumps(r,allow_nan=False)))
                    alt_novos+=1
                    if alt_novos%25==0:db.commit()
                if r['estado']=='erro':alt_erros+=1
                if r['estado'] in ('vista_equivalente','detalhe_candidato'):
                    links.append(dict(a=i,b=j,**r));alt_recuperados+=1
                n=alt_novos+alt_cache
                if n%100==0 or n==len(alternativas):progresso(f'Reconciliacao alternativa: {n}/{len(alternativas)} | {alt_recuperados} correspondencias candidatas')
            db.commit()
        if exaustiva and not cancelar():
            orb=terceira_passagem(db,reg,perfis,prioritarios,links,cancelar,progresso,repetir_erros)
    # Uma pausa não substitui o relatório consolidado anterior por grupos parciais.
    if cancelar():return dict(estado='pausado',fase='pares',pares_planejados=total,pares_medidos=medidos,pares_retomados=cache,pares_novos=novos)
    # Sem cadeia transitiva: cada membro precisa de evidencia direta com a referencia.
    eq=defaultdict(set);det=defaultdict(list);largura=Counter()
    for r in links:
        a,b=r['a'],r['b']
        if r['estado']=='vista_equivalente':eq[a].add(b);eq[b].add(a)
        elif r['estado']=='detalhe_candidato':
            if r['cobertura_a']<r['cobertura_b']-.15:det[b].append(a);largura[a]+=1
            elif r['cobertura_b']<r['cobertura_a']-.15:det[a].append(b);largura[b]+=1
    ordem=sorted(range(len(reg)),key=lambda i:(-largura[i],-len(eq[i]),-reg[i]['qualidade'],-reg[i]['pixels'],reg[i]['sha256']))
    # Um detalhe com referencia inequivoca pode ser vinculado depois, sem declarar nova face.
    grupos=[];dono={};adiados=[]
    for i in ordem:
        if i in dono:continue
        if det[i] and not eq[i]:adiados.append(i);continue
        g=dict(id='CAND_'+reg[i]['sha256'][:16],referencia=reg[i],vistas=[reg[i]],detalhes=[],face_fisica_confirmada=False,ordem=None);grupos.append(g);dono[i]=len(grupos)-1
        for j in sorted(eq[i]):
            if j not in dono:
                atuais={v['face_revisada'] for v in g['vistas'] if v['face_revisada']}
                robs={v['rotulo_observado'] for v in g['vistas'] if v['rotulo_observado']}
                if (atuais and reg[j]['face_revisada'] and reg[j]['face_revisada'] not in atuais) or (robs and reg[j]['rotulo_observado'] and reg[j]['rotulo_observado'] not in robs):continue
                dono[j]=dono[i];g['vistas'].append(reg[j])
    pendentes=[]
    for i in adiados:
        if i in dono:continue
        destinos={dono[j] for j in det[i] if j in dono and grupos[dono[j]]['referencia']['sha256']==reg[j]['sha256']}
        if len(destinos)==1:
            g=grupos[next(iter(destinos))]
            atuais={v['face_revisada'] for v in g['vistas']+g['detalhes'] if v['face_revisada']}
            robs={v['rotulo_observado'] for v in g['vistas']+g['detalhes'] if v['rotulo_observado']}
            if (atuais and reg[i]['face_revisada'] and reg[i]['face_revisada'] not in atuais) or (robs and reg[i]['rotulo_observado'] and reg[i]['rotulo_observado'] not in robs):
                pendentes.append(dict(**reg[i],motivo='Conflito com rotulo de referencia'))
            else:g['detalhes'].append(reg[i])
        else:pendentes.append(dict(**reg[i],motivo='Sem referencia unica de maior cobertura'))
    # Conflitos intergrupos permanecem explicitos; nao fundir automaticamente.
    ambiguos=[dict(a=reg[r['a']]['sha256'],b=reg[r['b']]['sha256']) for r in links if r['estado']=='vista_equivalente' and r['a'] in dono and r['b'] in dono and dono[r['a']]!=dono[r['b']]]
    for g in grupos:
        membros=g['vistas']+g['detalhes']
        g['rotulos_candidatos']=sorted({v['rotulo_observado'] for v in membros if v['rotulo_observado']})
        g['faces_revisadas_nas_fontes']=sorted({v['face_revisada'] for v in membros if v['face_revisada']})
        # Nenhuma revisao e propagada automaticamente para todos os membros.
    outlinks=[dict(**r,sha_a=reg[r['a']]['sha256'],sha_b=reg[r['b']]['sha256']) for r in links]
    estado='pausado' if cancelar() else 'sem_fontes' if not reg else 'concluido_com_revisao'
    anterior={}
    arquivo=out/'RECONCILIACAO_FACES.json'
    if arquivo.is_file():
        try:
            ant=json.loads(arquivo.read_text(encoding='utf8'))
            anterior={x['sha256']:x['arquivo'] for g in ant['grupos'] for x in g['vistas']+g['detalhes']}
            anterior.update({x['sha256']:x['arquivo'] for x in ant.get('detalhes_sem_referencia',[])})
        except (OSError,ValueError,KeyError,TypeError):pass
    atual={x['sha256']:x['arquivo'] for x in reg}
    delta=dict(anterior=len(anterior),atual=len(atual),ausentes=[dict(sha256=h,arquivo=anterior[h]) for h in sorted(anterior.keys()-atual.keys())],novos=[dict(sha256=h,arquivo=atual[h]) for h in sorted(atual.keys()-anterior.keys())])
    result=dict(versao=VERSAO,estado=estado,faces_fisicas_esperadas=200,faces_confirmadas=len(set(revisados.values())),rotulos_observados=sorted(set(observados.values())),grupos_candidatos=len(grupos),capturas=len(reg),duplicatas_exatas=duplicatas,pares_planejados=total,pares_medidos=medidos,pares_retomados=cache,pares_novos=novos,pares_com_erro=falhas,pares_possiveis=len(reg)*(len(reg)-1)//2,pares_prioritarios=len(prioritarios),alternativa_inversa=dict(planejados=len(alternativas),medidos=alt_novos+alt_cache,novos=alt_novos,retomados=alt_cache,erros=alt_erros,recuperados=alt_recuperados),alternativa_orb=orb,modo_busca='exaustivo' if exaustiva else 'rapido',percentual_pares=round(100*medidos/max(1,len(reg)*(len(reg)-1)//2),4),segundos_comparacao=round(time.monotonic()-inicio,2),inventario_delta=delta,grupos_isolados=sum(len(g['vistas'])+len(g['detalhes'])==1 for g in grupos),perfis_retomados=cache_perfis,grupos=grupos,detalhes_sem_referencia=pendentes,conflitos=ambiguos,links=outlinks,erros=erros,aviso='Grupos de vistas candidatos, nao faces fisicas confirmadas. Nao forcar 200, nao inferir frente/verso ou ordem. Aproximacoes sem correspondencia continuam disponiveis. A cobertura de pares nao comprova identidade fisica; resultados negativos podem incluir falsos negativos.')
    atomic(out/'RECONCILIACAO_FACES.json',result);progresso(f'Reconciliacao: {len(grupos)} grupos candidatos, {len(pendentes)} detalhes pendentes')
    return result
