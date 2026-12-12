"""Segmentação gráfica experimental: cortes alternativos, nunca novos tokens."""
from pathlib import Path
from collections import Counter
from contextlib import closing
import hashlib,json,sqlite3
import cv2,numpy as np
from .correlacao_textual import caixa

VERSAO=1

def selecionar(r):
    linhas=sorted({caixa(x['caixa']) for x in r.get('candidatos',[]) if x['tipo']=='texto'}-{None})
    alvos=set()
    for x in r.get('candidatos',[]):
        if x['tipo']!='indefinido':continue
        b=caixa(x['caixa'])
        if not b:continue
        cx,cy=(b[0]+b[2])/2,(b[1]+b[3])/2
        if any(l[0]<=cx<=l[2] and l[1]<=cy<=l[3] and b[3]-b[1]<=1.25*(l[3]-l[1]) for l in linhas):
            alvos.add(b)
    return sorted(alvos)

def propor(im,b):
    """Compara projeções de Otsu e adaptativa. O corte é só uma hipótese visual."""
    h,w=im.shape[:2];x,y,X,Y=b
    x0,y0=int(x*w),int(y*h);x1,y1=min(w,int(np.ceil(X*w))),min(h,int(np.ceil(Y*h)))
    crop=im[y0:y1,x0:x1]
    if min(crop.shape[:2])<12:return dict(estado='resolucao_insuficiente',alternativas=[])
    g=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
    if g.shape[1]<1.2*g.shape[0]:return dict(estado='nao_alongado_horizontal',alternativas=[])
    if max(g.shape)>320:
        s=320/max(g.shape)
        g=cv2.resize(g,(max(1,round(g.shape[1]*s)),max(1,round(g.shape[0]*s))),interpolation=cv2.INTER_AREA)
    if min(g.shape)<12:return dict(estado='resolucao_insuficiente',alternativas=[])
    if np.percentile(g,99)-np.percentile(g,1)<15:return dict(estado='contraste_insuficiente',alternativas=[])
    _,a=cv2.threshold(g,0,255,cv2.THRESH_BINARY_INV|cv2.THRESH_OTSU)
    k=min(31,(min(g.shape)//2)*2-1)
    z=cv2.adaptiveThreshold(g,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,k,7)
    a,z=a>0,z>0
    if np.count_nonzero(a&z)/max(1,np.count_nonzero(a|z))<.70:return dict(estado='binarizacoes_divergentes',alternativas=[])
    H,W=g.shape
    # Ambas as metades precisam conter tinta suficiente e amplitude vertical.
    # Cada método deve encontrar um vale relativo aos picos de ambos os lados.
    proj=[m.sum(axis=0).astype(float) for m in (a,z)]
    candidatos=[]
    for c in range(max(3,int(.2*W)),min(W-3,int(.8*W)+1)):
        scores=[]
        for m,v in zip((a,z),proj):
            left,right=m[:,:c],m[:,c:]
            if min(left.sum(),right.sum())<.15*m.sum():break
            if min(np.count_nonzero(left.any(axis=1)),np.count_nonzero(right.any(axis=1)))<.30*H:break
            span=max(3,W//5)
            lp=v[max(0,c-span):c].max();rp=v[c:min(W,c+span)].max()
            if min(lp,rp)<.25*H:break
            score=float(v[c-1:c+1].mean()/min(lp,rp))
            if score>.35:break
            scores.append(score)
        if len(scores)==2:candidatos.append((max(scores),c,scores))
    alternativas=[];escolhidos=[]
    for score,c,scores in sorted(candidatos,key=lambda t:(t[0],abs(t[1]-W/2),t[1])):
        if any(abs(c-q)<max(3,round(W*.10)) for q in escolhidos):continue
        corte=round((x0+c/W*(x1-x0))/w,7)
        if not x<corte<X:continue
        escolhidos.append(c)
        alternativas.append(dict(corte_x=corte,caixas=[[x,y,corte,Y],[corte,y,X,Y]],custo=round(score,5),
            custos_metodos=[round(v,5) for v in scores],confirmado=False,significado=None))
        if len(alternativas)==3:break
    return dict(estado='cortes_candidatos' if alternativas else 'sem_vale_consensual',alternativas=alternativas,
        original_preservado=True)

def investigar(base,caps,grupos,out,cancelar=lambda:False,progresso=lambda s:None):
    base=Path(base).resolve();out=Path(out)
    refs={g['referencia']['sha256']:g['referencia'] for g in grupos}
    itens=[];erros=[];estados=Counter();total=avaliados=retomadas=0
    with closing(sqlite3.connect(out/'texto_prioritario.sqlite3',timeout=30)) as db:
        db.execute('CREATE TABLE IF NOT EXISTS segmentacao_grafica(chave TEXT PRIMARY KEY,resultado TEXT)')
        for cap in caps:
            if cancelar():return dict(estado='pausado')
            alvos=selecionar(cap['resultado']);total+=len(alvos)
            if not alvos:continue
            meta=refs[cap['sha256_fonte']]
            key=str(VERSAO)+':'+hashlib.sha256(json.dumps([cap['id'],meta['sha256'],alvos],separators=(',',':')).encode()).hexdigest()
            row=db.execute('SELECT resultado FROM segmentacao_grafica WHERE chave=?',(key,)).fetchone()
            if row:
                batch=json.loads(row[0]);retomadas+=len(alvos)
            else:
                try:
                    path=(base/meta['arquivo']).resolve()
                    if not path.is_relative_to(base):raise ValueError('Caminho fora do acervo')
                    data=path.read_bytes()
                    if hashlib.sha256(data).hexdigest()!=meta['sha256']:raise ValueError('Fonte mudou')
                    im=cv2.imdecode(np.frombuffer(data,np.uint8),cv2.IMREAD_COLOR)
                    if im is None or im.shape[0]*im.shape[1]>25_000_000:raise ValueError('Imagem invalida')
                    batch=[]
                    for b in alvos:
                        if cancelar():return dict(estado='pausado')
                        batch.append(dict(caixa=list(b),**propor(im,b)))
                    with db:db.execute('INSERT OR REPLACE INTO segmentacao_grafica VALUES(?,?)',(key,json.dumps(batch,separators=(',',':'))))
                except (OSError,ValueError,cv2.error) as e:
                    erros.append(dict(captura=cap['id'],alvos=len(alvos),motivo=str(e)));continue
            for r in batch:
                estados[r['estado']]+=1
                if r['alternativas']:itens.append(dict(captura=cap['id'],sha256_fonte=meta['sha256'],**r))
            avaliados+=len(batch)
            progresso(f'Segmentação gráfica: {avaliados} regiões avaliadas; {len(itens)} com propostas')
    return dict(estado='executado_com_pendencias' if erros else 'executado_exploratorio',alvos=total,avaliados=avaliados,
        retomadas=retomadas,estados=dict(estados),regioes_com_propostas=len(itens),alternativas=sum(len(i['alternativas']) for i in itens),
        erros=erros,itens=itens,nota='Cortes verticais candidatos em regiões alongadas horizontalmente; sem alteração de caixas, grupos ou corpus. Limiares exploratórios; não determina direção da escrita, fonemas ou traduções.')
