"""Fac-símile vetorial experimental, com posições e origem rastreáveis.
O papel decorativo não é evidência. Não completa traços ou atribui leitura.
"""
import hashlib,json,sqlite3,random,zipfile,html
from pathlib import Path,PureWindowsPath
from contextlib import closing
from collections import defaultdict,Counter
import cv2,numpy as np
from .correlacao_textual import caixa
from .retroativo import gravar

VERSAO=2
ARQUIVO='LIVRO_DIGITAL.zip'
INDICE='LIVRO_DIGITAL.json'
CATALOGO='CATALOGO_SIMBOLOS.json'

def canon(x):
    return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)

def digest(x):
    return hashlib.sha256(canon(x).encode()).hexdigest()

def fonte(base,ref):
    rel=PureWindowsPath(ref['arquivo'])
    if rel.is_absolute() or rel.drive or '..' in rel.parts:raise ValueError('Caminho da fonte inválido')
    p=base.joinpath(*rel.parts).resolve()
    if not p.is_relative_to(base):raise ValueError('Fonte fora do acervo')
    data=p.read_bytes()
    if hashlib.sha256(data).hexdigest()!=ref['sha256']:raise ValueError('Fonte alterada')
    return data

def rastrear(g):
    """Dois limiares; interseção conservadora, sem inventar tinta.
    Vetores são contornos de pixels nativos ou reduzidos, nunca caligrafia gerada.
    """
    if min(g.shape)<9:return dict(estado='resolucao_insuficiente'),None
    if max(g.shape)>384:
        s=384/max(g.shape)
        g=cv2.resize(g,(max(1,round(g.shape[1]*s)),max(1,round(g.shape[0]*s))),interpolation=cv2.INTER_AREA)
    if min(g.shape)<9:return dict(estado='resolucao_insuficiente'),None
    if np.percentile(g,99)-np.percentile(g,1)<15:return dict(estado='contraste_insuficiente'),None
    _,a=cv2.threshold(g,0,255,cv2.THRESH_BINARY_INV|cv2.THRESH_OTSU)
    k=min(31,(min(g.shape)//2)*2-1)
    z=cv2.adaptiveThreshold(g,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,k,7)
    a,z=a>0,z>0;m=a&z
    iou=float(m.sum()/max(1,(a|z).sum()));ocup=float(m.mean())
    info=dict(iou_metodos=round(iou,5),ocupacao=round(ocup,5),resolucao=[int(g.shape[1]),int(g.shape[0])])
    if iou<.65:return dict(info,estado='mascaras_divergentes'),None
    if not .02<=ocup<=.65 or m.sum()<10:return dict(info,estado='ocupacao_inadequada'),None
    mask=m.astype(np.uint8)
    # Vetor exato da máscara consensual: cada trecho horizontal é um retângulo
    # unitário, sem suavizar nem fechar lacunas. Coordenadas locais inteiras.
    comandos=[]
    for y,row in enumerate(mask):
        dif=np.diff(np.r_[0,row.astype(np.int16),0])
        for x,X in zip(np.flatnonzero(dif==1),np.flatnonzero(dif==-1)):
            n=int(X-x);comandos.append(f'M{x} {y}h{n}v1h-{n}z')
    if len(comandos)>20000:return dict(info,estado='complexidade_excedida'),None
    return dict(info,estado='vetorizado_candidato',caminho=''.join(comandos),
        sha256_mascara=hashlib.sha256(mask.tobytes()).hexdigest(),
        pixels_tinta=int(mask.sum())),mask

def pagina(im,g,linhas):
    h,w=im.shape[:2];sha=g['referencia']['sha256'];ident='1:'+sha+':imagem'
    cinza=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
    scale=min(1.,1400/max(h,w));W,H=max(1,round(w*scale)),max(1,round(h*scale))
    # Fundo azul suave e respingos por SHA, determinísticos e independentes da tinta.
    preview=np.full((H,W,3),(249,243,229),np.uint8)
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
         '<rect width="100%" height="100%" fill="#e5f3f9"/>']
    rng=random.Random(sha)
    for _ in range(45):
        x,y=rng.random()*w,rng.random()*h;r=rng.uniform(.001,.009)*min(w,h)
        svg.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="#357bb5" opacity=".19"/>')
        cv2.circle(preview,(round(x*W/w),round(y*H/h)),max(1,round(r*scale)),(236,220,198),-1)
    items=[];seen=set();cont=Counter();geom=Counter()
    for l in linhas:
        if l['captura']!=ident:raise ValueError('Linha não corresponde à referência')
        for i,(t,b) in enumerate(zip(l['tokens'],l['caixas'])):
            if b is None:cont['lacunas_espaciais']+=1;continue
            b=caixa(b)
            if b is None:continue
            if b in seen:continue
            seen.add(b);x,y,X,Y=b
            x0,y0=int(x*w),int(y*h);x1,y1=min(w,int(np.ceil(X*w))),min(h,int(np.ceil(Y*h)))
            a,m=rastrear(cinza[y0:y1,x0:x1])
            row=dict(id=digest([sha,b])[:24],linha=l['id'],indice=i,caixa=list(b),grupo=t,
                pixels=[x0,y0,x1,y1],confirmado=False,significado=None,**{k:v for k,v in a.items() if k!='caminho'})
            cont[a['estado']]+=1;geom['agrupados' if t is not None else 'sem_grupo']+=1
            if m is not None:
                mh,mw=m.shape;sx=(x1-x0)/mw;sy=(y1-y0)/mh
                svg.append(f'<path id="g-{row["id"]}" data-grupo="{html.escape(str(t or ""),quote=True)}" fill="#153553" transform="translate({x0} {y0}) scale({sx:.12g} {sy:.12g})" d="{a["caminho"]}"/>')
                px,py=int(x0*W/w),int(y0*H/h);pX,pY=min(W,int(np.ceil(x1*W/w))),min(H,int(np.ceil(y1*H/h)))
                if pX>px and pY>py:
                    mm=cv2.resize(m,(pX-px,pY-py),interpolation=cv2.INTER_NEAREST)>0
                    preview[py:pY,px:pX][mm]=(83,53,21)
                geom['vetorizados_agrupados' if t is not None else 'vetorizados_sem_grupo']+=1
            items.append(row)
    svg.append('</svg>')
    ok,buf=cv2.imencode('.png',preview)
    if not ok:raise ValueError('Falha na prévia do livro')
    meta=dict(face_candidata=g['id'],sha256_fonte=sha,arquivo_fonte=g['referencia']['arquivo'],
        rotulos=g.get('rotulos_candidatos',[]),face_confirmada=g.get('face_fisica_confirmada',False),
        largura=w,altura=h,estados=dict(cont),geometria=dict(geom),simbolos=items,
        aviso='Posições relativas à fotografia de referência, não à página retificada. Fundo decorativo. Regiões recusadas permanecem vazias; não é tradução.')
    return meta,'\n'.join(svg).encode('utf8'),buf.tobytes()

def catalogar(paginas):
    """Índice de ocorrências, não inventário de grafemas confirmados."""
    familias=defaultdict(list);independentes=[];vistos=set()
    for meta,stem in paginas:
        for a in meta['simbolos']:
            if a['id'] in vistos:raise ValueError('Ocorrência repetida no catálogo')
            vistos.add(a['id'])
            row=dict(a,face_candidata=meta['face_candidata'],sha256_fonte=meta['sha256_fonte'],
                rotulos=meta['rotulos'],pagina_dados=stem+'.json',pagina_svg=stem+'.svg',
                elemento_svg='g-'+a['id'] if a['estado']=='vetorizado_candidato' else None)
            if a['grupo'] is None:independentes.append(row)
            else:familias[a['grupo']].append(row)
    grupos=[]
    for g,rows in sorted(familias.items()):
        validas=[x for x in rows if x['elemento_svg']]
        validas.sort(key=lambda x:(-x.get('iou_metodos',0),-x.get('pixels_tinta',0),x['id']))
        grupos.append(dict(grupo=g,ocorrencias=len(rows),faces_candidatas=len({x['face_candidata'] for x in rows}),
            vetorizados=len(validas),exemplar_candidato=validas[0]['id'] if validas else None,
            registros=rows,confirmado=False,significado=None))
    return dict(versao=VERSAO,ocorrencias=len(vistos),familias_candidatas=len(grupos),
        sem_grupo=len(independentes),grupos=grupos,independentes=independentes,
        aviso='Exemplar gráfico é apenas candidato; identificadores de ocorrência são derivados da fonte e caixa. Grupos podem mudar em nova análise.')

def gerar(base,out,rr,c,cancelar=lambda:False,progresso=lambda s:None):
    base=Path(base).resolve();out=Path(out);linhas=defaultdict(list)
    for l in c['linhas']:linhas[l['face_candidata']].append(l)
    tmp=out/(ARQUIVO+'.tmp');rows=[];erros=[];tot=Counter();geo=Counter();cache=0;paginas_catalogo=[]
    try:
        with closing(sqlite3.connect(out/'livro_digital.sqlite3',timeout=30)) as db, zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
            db.execute('CREATE TABLE IF NOT EXISTS paginas(chave TEXT PRIMARY KEY, meta TEXT, svg BLOB, png BLOB)')
            for g in rr['grupos']:
                if cancelar():return dict(estado='pausado')
                ref=g['referencia'];gid=g['id'];ls=linhas[gid]
                # SHA da fonte verificado mesmo quando o desenho está em cache.
                try:
                    data=fonte(base,ref)
                    key=digest([VERSAO,gid,ref['sha256'],g.get('rotulos_candidatos',[]),g.get('face_fisica_confirmada',False),ls])
                    r=db.execute('SELECT meta,svg,png FROM paginas WHERE chave=?',(key,)).fetchone()
                    if r:meta=json.loads(r[0]);svg,png=r[1:];cache+=1
                    else:
                        im=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR)
                        if im is None or im.shape[0]*im.shape[1]>25_000_000:raise ValueError('Imagem inválida ou grande')
                        meta,svg,png=pagina(im,g,ls)
                        with db:db.execute('INSERT OR REPLACE INTO paginas VALUES(?,?,?,?)',(key,canon(meta),svg,png))
                    stem='paginas/'+hashlib.sha256(gid.encode()).hexdigest()[:24]
                    z.writestr(stem+'.svg',svg);z.writestr(stem+'.png',png);z.writestr(stem+'.json',canon(meta))
                    paginas_catalogo.append((meta,stem))
                    tot.update(meta['estados']);geo.update(meta['geometria'])
                    rows.append(dict(face_candidata=gid,sha256_fonte=ref['sha256'],rotulos=meta['rotulos'],
                        svg=stem+'.svg',png=stem+'.png',dados=stem+'.json',simbolos=len(meta['simbolos']),
                        vetorizados=meta['estados'].get('vetorizado_candidato',0),face_confirmada=meta['face_confirmada']))
                except (OSError,ValueError,cv2.error) as e:erros.append(dict(face_candidata=gid,motivo=str(e)))
                if len(rows)%20==0:progresso(f'Livro digital: {len(rows)} faces candidatas reconstruídas')
            if cancelar():return dict(estado='pausado')
            n=sum(geo.values())-geo['vetorizados_agrupados']-geo['vetorizados_sem_grupo']
            resumo=dict(versao=VERSAO,estado='executado_com_pendencias' if erros else 'executado_exploratorio',
                faces_candidatas=len(rows),faces_confirmadas=sum(x['face_confirmada'] for x in rows),
                faces_esperadas=rr.get('faces_fisicas_esperadas',200),regioes=n,
                vetorizados=tot['vetorizado_candidato'],estados=dict(tot),geometria=dict(geo),erros=erros,
                percentual_vetorizado=round(100*tot['vetorizado_candidato']/max(1,n),2),
                paginas=rows,nota='Índice de vistas candidatas, não ordem física. SVG em coordenadas da fonte; PNG é prévia. Respingos decorativos. Vetorização não é reconhecimento ou tradução.')
            cat=catalogar(paginas_catalogo)
            resumo['catalogo']=dict(ocorrencias=cat['ocorrencias'],familias_candidatas=cat['familias_candidatas'],sem_grupo=cat['sem_grupo'])
            z.writestr(CATALOGO,canon(cat))
            z.writestr('INDICE.json',canon(resumo))
        tmp.replace(out/ARQUIVO)
        gravar(out/CATALOGO,cat)
        gravar(out/INDICE,resumo)
        return dict({k:v for k,v in resumo.items() if k!='paginas'},retomadas=cache)
    finally:tmp.unlink(missing_ok=True)
