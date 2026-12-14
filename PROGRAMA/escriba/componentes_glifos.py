"""Partes estáticas de glifos: hipóteses gráficas sem segmentação linguística.
Recortes em grade normalizada, nunca alteram a máscara original.
"""
from collections import Counter,defaultdict
import cv2,numpy as np
from .estrutura_glifos import estruturar,distancia,elegivel
from .livro_digital import digest
from .combinacoes_glifos import investigar as investigar_combinacoes

MAX_PARTES=1024
MAX_POR_GLIFO=6

def extrair(q):
    s=q.get('estrutura')
    if s is None:return [],dict(esqueleto_ausente=1)
    m=s['esqueleto'].copy();total=int(m.sum())
    z=np.pad(m,1)
    v=[z[:-2,1:-1],z[:-2,2:],z[1:-1,2:],z[2:,2:],
       z[2:,1:-1],z[2:,:-2],z[1:-1,:-2],z[:-2,:-2]]
    t=sum((a==0)&(b==1) for a,b in zip(v,v[1:]+v[:1]))
    jun=(m>0)&(t>=3)
    n,labels=cv2.connectedComponents(m,connectivity=8)
    cortes=m.copy();cortes[jun]=0
    _,partes=cv2.connectedComponents(cortes,connectivity=8)
    itens=[];cont=Counter()
    for i in range(1,int(partes.max())+1):
        yy,xx=np.where(partes==i);npx=len(xx)
        frac=npx/max(1,total)
        if npx<8 or not .12<=frac<=.80:
            cont['curto_ou_dominante']+=1;continue
        x,y,X,Y=int(xx.min()),int(yy.min()),int(xx.max()+1),int(yy.max()+1)
        # Uma reta simples é pouco discriminativa; guardar contagem, não promover motivo.
        cov=np.cov(np.stack([xx,yy]))
        ev=np.linalg.eigvalsh(cov)
        if ev[-1]<=0 or ev[0]/ev[-1]<.035:
            cont['fragmento_simples']+=1;continue
        a=(partes[y:Y,x:X]==i).astype(np.uint8)
        # Escala isotrópica; rasterização por coordenadas preserva conectividade
        # melhor que interpolação de uma linha de um pixel; espessamento só na cópia.
        h,w=a.shape;scale=28/max(h,w)
        b=cv2.resize(a,(max(1,round(w*scale)),max(1,round(h*scale))),interpolation=cv2.INTER_NEAREST)
        zz=np.zeros((36,36),np.uint8);dy,dx=(36-b.shape[0])//2,(36-b.shape[1])//2
        zz[dy:dy+b.shape[0],dx:dx+b.shape[1]]=b
        st=estruturar(zz)
        if st is None:
            cont['normalizacao_inviavel']+=1;continue
        original=int(labels[yy[0],xx[0]])
        inteiro=int((labels==original).sum())==npx
        tipo='componente_desconectado' if inteiro and n>2 else 'segmento_entre_juncoes'
        itens.append(dict(caixa_grade=[x,y,X,Y],tipo=tipo,pixels=npx,fracao=round(frac,6),
            proporcao=round(w/h,6),estrutura=st))
    itens.sort(key=lambda r:(-r['pixels'],r['caixa_grade']))
    cont['fora_limite_glifo']=max(0,len(itens)-MAX_POR_GLIFO)
    return itens[:MAX_POR_GLIFO],dict(cont)

def investigar(entradas,cancelar=lambda:False,progresso=lambda s:None,corpus=None):
    rows=[];cont=Counter()
    for r,q in entradas:
        if cancelar():return None
        ps,c=extrair(q);cont.update(c)
        for a in ps:
            ident=digest([r['id'],a['caixa_grade'],a['tipo']])[:24]
            rows.append(dict(a,id=ident,ocorrencia=r['id'],face_candidata=r['face_candidata'],
                sha256_fonte=r['sha256_fonte'],caixa=r['caixa'],grupo=r['grupo']))
    rows.sort(key=lambda a:digest(a['id']))
    total=len(rows);rows=rows[:MAX_PARTES]
    pares=aceitos=0;matches=defaultdict(dict);arestas=[]
    def publico(r):return {k:v for k,v in r.items() if k!='estrutura'}
    for i,a in enumerate(rows):
        if cancelar():return None
        for b in rows[i+1:]:
            if a['face_candidata']==b['face_candidata'] or a['ocorrencia']==b['ocorrencia'] or a['tipo']!=b['tipo']:continue
            # Repetições do mesmo glifo conhecido não demonstram motivo compartilhado.
            if a['grupo'] is not None and a['grupo']==b['grupo']:continue
            if min(a['proporcao'],b['proporcao'])/max(a['proporcao'],b['proporcao'])<.75:continue
            if abs(a['fracao']-b['fracao'])>.25:continue
            pares+=1
            d=distancia(a['estrutura'],b['estrutura'])
            if not elegivel(d) or d['distancia_esqueleto']>.018:continue
            aceitos+=1;arestas.append((a['id'],b['id']))
            for x,y in ((a,b),(b,a)):
                f=y['face_candidata'];v=dict(publico(y),**d)
                ant=matches[x['id']].get(f)
                def rank(z):return (z['distancia_esqueleto'],z['distancia_orientacoes'],z['id'])
                if ant is None or rank(v)<rank(ant):matches[x['id']][f]=v
        if (i+1)%100==0:progresso(f'Partes de símbolos: {i+1}/{len(rows)} fragmentos avaliados')
    hip=[]
    for a in rows:
        bs=list(matches[a['id']].values())
        if len(bs)<2:continue
        bs.sort(key=lambda v:(v['distancia_esqueleto'],v['distancia_orientacoes'],v['id']))
        hip.append(dict(publico(a),faces_de_apoio=len(bs),apoios=bs[:5],confirmado=False,significado=None))
    regras=investigar_combinacoes(rows,arestas,cancelar,progresso,corpus=corpus)
    if regras is None:return None
    return dict(estado='executado_exploratorio' if rows else 'aguarda_fragmentos',
        combinacoes=regras,
        partes_extraidas=total,partes_avaliadas=len(rows),fora_orcamento=max(0,total-MAX_PARTES),
        pares_medidos=pares,pares_candidatos=aceitos,partes_com_apoio=len(hip),recusas=dict(cont),
        hipoteses=hip,
        aviso='Partes de esqueleto em grade 44x44, não recortes de página nem raízes linguísticas. Apoios diretos de duas outras faces candidatas; não há fusão transitiva ou inferência de som. Faces candidatas podem representar a mesma face física.')
