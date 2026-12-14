"""Recuperação de regiões recusadas no livro digital por concordância multivista.
Nunca altera o livro original, grupos ou transcrições. Apoios são vistas candidatas.
"""
import hashlib,json,zipfile,sqlite3
from contextlib import closing
from collections import Counter
from pathlib import Path
import cv2,numpy as np
from .livro_digital import fonte,rastrear,canon,digest,ARQUIVO as LIVRO
from .fotografias import alinhar,caracteristicas
from .retroativo import gravar

VERSAO=1
ARQUIVO='RECUPERACAO_MULTIVISTA.zip'
INDICE='RECUPERACAO_MULTIVISTA.json'

def imagem(base,r):
    im=cv2.imdecode(np.frombuffer(fonte(base,r),np.uint8),cv2.IMREAD_COLOR)
    if im is None or im.shape[0]*im.shape[1]>25_000_000:raise ValueError('Imagem inválida')
    h,w=im.shape[:2];s=min(1.,1200/max(h,w))
    return cv2.resize(im,(max(1,round(w*s)),max(1,round(h*s))),interpolation=cv2.INTER_AREA) if s<1 else im

def registrar(ref,src,carac):
    H,r=alinhar(ref,src,carac)
    if H is None or r.get('inliers',0)<30 or r.get('proporcao',0)<.55 or r.get('cobertura_pontos',0)<.10 or r.get('erro_mediano_px',999)>2.:
        return None,dict(r,aceito=False)
    h,w=ref.shape[:2];a=cv2.cvtColor(ref,cv2.COLOR_BGR2GRAY);b=cv2.cvtColor(src,cv2.COLOR_BGR2GRAY)
    g=cv2.warpPerspective(b,H,(w,h))
    valid=cv2.warpPerspective(np.ones(b.shape,np.uint8),H,(w,h),flags=cv2.INTER_NEAREST)
    valid=cv2.erode(valid,np.ones((9,9),np.uint8))>0
    if valid.mean()<.35:return None,dict(r,aceito=False,motivo='Cobertura insuficiente')
    def alta(x):return x.astype(np.float32)-cv2.GaussianBlur(x,(0,0),3).astype(np.float32)
    x,y=alta(a)[valid],alta(g)[valid]
    if min(x.std(),y.std())<1:return None,dict(r,aceito=False,motivo='Tinta insuficiente')
    cor=float(np.mean((x-x.mean())*(y-y.mean()))/(x.std()*y.std()))
    if not np.isfinite(cor) or cor<.45:return None,dict(r,aceito=False,motivo='Tinta discordante')
    return (g,valid),dict(r,aceito=True,correlacao_tinta=round(cor,5),homografia_reduzida=H.tolist(),dimensoes_ref=[w,h],dimensoes_src=[b.shape[1],b.shape[0]])

def consenso(apoios,b):
    """Duas vistas distintas precisam concordar; não preencher por interpolação."""
    candidatos=[]
    for sha,g,v in apoios:
        h,w=g.shape;x,y,X,Y=b
        p=[int(x*w),int(y*h),min(w,int(np.ceil(X*w))),min(h,int(np.ceil(Y*h)))]
        x,y,X,Y=p
        if X<=x or Y<=y or not v[y:Y,x:X].all():continue
        r,m=rastrear(g[y:Y,x:X])
        if m is not None:candidatos.append((sha,m))
    pares=[]
    for i,(a,m) in enumerate(candidatos):
        for b,n in candidatos[i+1:]:
            if a==b or m.shape!=n.shape:continue
            inter=(m>0)&(n>0);uniao=(m>0)|(n>0)
            q=float(inter.sum()/max(1,uniao.sum()))
            if q>=.82 and inter.sum()>=10 and .02<=inter.mean()<=.65:
                pares.append((q,a,b,inter.astype(np.uint8)))
    if not pares:return None
    q,a,b,m=max(pares,key=lambda p:(p[0],p[1],p[2]))
    return dict(fontes=[a,b],iou_vistas=round(q,5),dimensoes=[m.shape[1],m.shape[0]],
        pixels_tinta=int(m.sum()),sha256_mascara=hashlib.sha256(m.tobytes()).hexdigest(),
        estado='recuperado_candidato',confirmado=False,significado=None),m

def por_face(base,g,meta,refs):
    ref=imagem(base,g['referencia']);carac=caracteristicas(ref);apoios=[];registros=[]
    for r in refs:
        try:
            src=imagem(base,r)
            a,info=registrar(ref,src,carac)
            registros.append(dict(sha256=r['sha256'],**info))
            if a is not None:apoios.append((r['sha256'],*a))
        except (OSError,ValueError,cv2.error) as e:registros.append(dict(sha256=r['sha256'],aceito=False,motivo=str(e),erro=True))
    rows=[];blobs={}
    alvos=[r for r in meta['simbolos'] if r['estado']!='vetorizado_candidato']
    for r in alvos:
        x=consenso(apoios,r['caixa'])
        if x is None:continue
        info,m=x;ok,buf=cv2.imencode('.png',m*255)
        if not ok:raise ValueError('Falha ao codificar máscara')
        nome='mascaras/'+r['id']+'.png'
        blobs[nome]=buf.tobytes()
        rows.append(dict(ocorrencia=r['id'],caixa=r['caixa'],pixels=r['pixels'],grupo=r['grupo'],
            estado_original=r['estado'],mascara=nome,**info))
    return dict(face_candidata=g['id'],sha256_referencia=g['referencia']['sha256'],alvos=len(alvos),
        apoios=registros,recuperados=rows),blobs

def executar(base,out,rr,cancelar=lambda:False,progresso=lambda s:None):
    base=Path(base).resolve();out=Path(out);tmp=out/(ARQUIVO+'.tmp')
    grupos={g['id']:g for g in rr['grupos']};rows=[];erros=[];cache=0;alvos=0;sem_apoio=0;recuperados=0
    try:
        with zipfile.ZipFile(out/LIVRO) as livro,zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z,closing(sqlite3.connect(out/'multivista.sqlite3')) as db:
            db.execute('CREATE TABLE IF NOT EXISTS faces(chave TEXT PRIMARY KEY,meta TEXT,mascaras BLOB)')
            import io
            for p in json.loads(livro.read('INDICE.json'))['paginas']:
                if cancelar():return dict(estado='pausado')
                g=grupos[p['face_candidata']];meta=json.loads(livro.read(p['dados']))
                n=sum(r['estado']!='vetorizado_candidato' for r in meta['simbolos']);alvos+=n
                if not n:continue
                ref=g['referencia'];refs=[];seen={ref['sha256']}
                # Limite por face para uso local de memória; só vistas equivalentes, não detalhes.
                for r in sorted(g['vistas'],key=lambda x:(-x.get('qualidade',0),x['sha256'])):
                    if r['sha256'] not in seen:refs.append(r);seen.add(r['sha256'])
                refs=refs[:6]
                if len(refs)<2:sem_apoio+=n;continue
                try:
                    # Verificar fontes também ao retomar; não reaproveitar arquivo alterado.
                    for r in [ref]+refs:fonte(base,r)
                    k=digest([VERSAO,meta,[(r['sha256'],r['arquivo']) for r in refs]])
                    old=db.execute('SELECT meta,mascaras FROM faces WHERE chave=?',(k,)).fetchone()
                    if old:
                        row=json.loads(old[0]);cache+=1
                        with zipfile.ZipFile(io.BytesIO(old[1])) as zz:blobs={a:zz.read(a) for a in zz.namelist()}
                    else:
                        row,blobs=por_face(base,g,meta,refs)
                        b=io.BytesIO()
                        with zipfile.ZipFile(b,'w',zipfile.ZIP_DEFLATED) as zz:
                            for a,data in blobs.items():zz.writestr(a,data)
                        if not any(r.get('erro') for r in row['apoios']):
                            with db:db.execute('INSERT OR REPLACE INTO faces VALUES(?,?,?)',(k,canon(row),b.getvalue()))
                    for a,data in blobs.items():z.writestr(a,data)
                    rows.append(row);recuperados+=len(row['recuperados'])
                    for r in row['apoios']:
                        if r.get('erro'):erros.append(dict(face_candidata=g['id'],motivo=r['motivo'],sha256=r['sha256']))
                except (OSError,ValueError,cv2.error) as e:erros.append(dict(face_candidata=g['id'],motivo=str(e)))
                if len(rows)%10==0:progresso(f'Multivista: {len(rows)} faces investigadas; {recuperados} regiões candidatas recuperadas')
            if cancelar():return dict(estado='pausado')
            d=dict(versao=VERSAO,estado='executado_com_pendencias' if erros else 'executado_exploratorio',
                alvos=alvos,sem_duas_vistas=sem_apoio,faces_investigadas=len(rows),regioes_recuperadas=recuperados,
                retomadas=cache,erros=erros,faces=rows,traducoes_confirmadas=0,
                aviso='Máscaras alternativas nas caixas da referência reduzida; duas vistas concordantes não confirmam identidade física, grafema ou significado. Livro automático intacto.')
            z.writestr(INDICE,canon(d))
        tmp.replace(out/ARQUIVO);gravar(out/INDICE,d)
        return {k:v for k,v in d.items() if k!='faces'}
    finally:tmp.unlink(missing_ok=True)
