"""Investigação de partes gráficas recorrentes, sem inferir fonemas ou traduções."""
import itertools, hashlib, json, uuid
from pathlib import Path
import cv2
import numpy as np
from .revisao_estrutural import mascaras, descritor, comparar
from .zoom_simbolos import recorte
from .laboratorio import save


def partes(crop):
    """Componentes sustentados por pelo menos duas máscaras; caixas locais.
    A unidade é um componente de tinta, não uma letra ou raiz linguística."""
    ms=mascaras(crop); h,w=crop.shape[:2]
    consenso=(sum(m.astype(np.uint8) for m in ms.values())>=2).astype(np.uint8)
    _,labels,stats,_=cv2.connectedComponentsWithStats(consenso,connectivity=8)
    out=[]
    for i,(x,y,bw,bh,area) in enumerate(stats[1:],1):
        if area<max(5,.002*h*w) or min(bw,bh)<3 or max(bw,bh)<.10*min(h,w):continue
        if bw>=.85*w and bh<=.12*h:continue
        if bh>=.85*h and bw<=.12*w:continue
        m=(labels[y:y+bh,x:x+bw]==i).astype(np.uint8)
        # Compare intrinsic shape with a narrow padding, independent of location.
        d=descritor(np.pad(m,2));
        if d is None:continue
        out.append(dict(caixa=[int(x),int(y),int(x+bw),int(y+bh)],area=int(area),perfil=d))
    out=sorted(out,key=lambda p:(-p['area'],p['caixa']))[:16]
    return sorted(out,key=lambda p:p['caixa'])


def pares(a,b,limite=.38,margem=.05):
    """Melhor vizinho mútuo com margem; não faz fusão transitiva."""
    if not a or not b:return []
    custos=np.full((len(a),len(b)),np.inf)
    for i,p in enumerate(a):
        for j,q in enumerate(b):
            da,db=p['perfil'],q['perfil']
            if da['lacunas']!=db['lacunas']:continue
            r=comparar(da,db)
            if r is not None:custos[i,j]=r['custo']
    result=[]
    for i in range(len(a)):
        j=int(np.argmin(custos[i])); c=float(custos[i,j])
        if not np.isfinite(c) or c>limite or int(np.argmin(custos[:,j]))!=i:continue
        alt=min(np.delete(custos[i],j).min(initial=np.inf),np.delete(custos[:,j],i).min(initial=np.inf))
        if alt-c<margem:continue
        result.append(dict(a=i,b=j,custo=round(c,6),margem=None if not np.isfinite(alt) else round(float(alt-c),6),estado='parte_grafica_candidata'))
    return result


def investigar(im,itens,narrativa=None):
    if not 1<=len(itens)<=50:raise ValueError('Selecione 1 a 50 inscrições.')
    nodes=[]; perfis=[]; edges=[]
    for it in itens:
        crop,box=recorte(im,it['legenda'],margem=0)
        ps=partes(crop);perfis.append(ps)
        nodes.append(dict(id=it['id'],caixa=it['legenda'],pixel=box,partes=[dict(id=f"{it['id']}:P{i+1:02}",caixa=[p['caixa'][0]+box[0],p['caixa'][1]+box[1],p['caixa'][2]+box[0],p['caixa'][3]+box[1]],area=p['area']) for i,p in enumerate(ps)],eventos_candidatos=it.get('eventos_candidatos',[]),significado=None,pronuncia=None))
    for i,j in itertools.combinations(range(len(nodes)),2):
        for p in pares(perfis[i],perfis[j]):
            edges.append(dict(origem=nodes[i]['partes'][p['a']]['id'],destino=nodes[j]['partes'][p['b']]['id'],custo=p['custo'],margem=p['margem'],estado=p['estado']))
    return dict(versao=1,nos=nodes,relacoes=edges,narrativa=narrativa,estado='experimental',aviso='Componentes de tinta podem ser fragmentos ou ruído. Relações gráficas não atribuem significados nem sons; não são transitivas.')


def guardar(pasta,r,sha):
    f=Path(pasta)/('raizes_'+uuid.uuid4().hex+'.json');save(f,dict(r,origem_sha256=sha));return f


def cruzar_ocorrencias(im,relatorio,destinos,limite_por_item=12):
    """Reavalia candidatos de um rastreio, com verificação de proveniência.
    destinos: mapa do identificador da página para o arquivo original local."""
    from .zoom_simbolos import ler_nativo
    if not 1<=limite_por_item<=12:raise ValueError('Limite de 1 a 12 por inscrição.')
    saida=[]; erros=[]
    for it in relatorio['inscricoes'][:50]:
        c,_=recorte(im,it['caixa_origem'],margem=0); ps=partes(c)
        for hit in it['ocorrencias'][:limite_por_item]:
            try:
                p=Path(destinos[hit['pagina']]);raw=p.read_bytes()
                if hashlib.sha256(raw).hexdigest()!=hit['sha256']:raise ValueError('Fotografia alterada')
                c2,box=recorte(ler_nativo(p),hit['caixa'],margem=0);qs=partes(c2)
                m=pares(ps,qs)
                # Carry part coordinates for both sides, local to each crop.
                for par in m:
                    par['parte_origem_local']=ps[par['a']]['caixa'];par['parte_destino_local']=qs[par['b']]['caixa']
                saida.append(dict(id=it['id'],pagina=hit['pagina'],sha256=hit['sha256'],caixa=hit['caixa'],caixa_origem=it['caixa_origem'],partes_origem=len(ps),partes_destino=len(qs),pares=m,alertas=hit.get('alertas',[]),significado=None,pronuncia=None))
            except (KeyError,OSError,ValueError,cv2.error) as e:erros.append(dict(id=it['id'],pagina=hit.get('pagina'),erro=str(e)))
    return dict(avaliacoes=saida,erros=erros,estado='experimental',aviso='Não é busca exaustiva: reavalia apenas as primeiras janelas de um rastreio existente.')
