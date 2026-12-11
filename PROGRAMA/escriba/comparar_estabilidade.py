"""Robustez de pares gráficos entre duas visualizações. Não atribui letras."""
import numpy as np

def pares_estaveis(matrizes, colunas, limiar=.80, top=3):
    m=np.asarray(matrizes,dtype=float); c=np.asarray(colunas)
    if c.ndim!=1 or len(c)==0 or c.dtype.kind not in "iufUS" or (c.dtype.kind in "iuf" and not np.isfinite(c).all()) or not isinstance(top,(int,np.integer)) or isinstance(top,(bool,np.bool_)) or m.ndim!=3 or m.shape[0]<2 or m.shape[1:]!=(len(c),len(c)) or not np.isfinite(m).all() or np.any((m<0)|(m>1)) or not np.allclose(m,m.transpose(0,2,1)) or not 0<=limiar<=1 or top<1:
        raise ValueError('Matrizes de similaridade inválidas')
    permitidos=c[:,None]!=c[None,:]; votos=np.zeros(permitidos.shape,dtype=int)
    for a in m:
        for i in range(len(c)):
            js=np.flatnonzero(permitidos[i] & (a[i]>=limiar))
            js=js[np.argsort(-a[i,js],kind='stable')[:top]]
            votos[i,js]+=1
    ok=(votos==len(m)) & (votos.T==len(m))
    return [(int(i),int(j),float(m[:,i,j].min())) for i,j in zip(*np.where(np.triu(ok,1)))]

def recorrencia(matrizes, colunas, posicoes, limiar=.75, repeticoes=999, seed=16):
    """Compara pares adjacentes entre colunas. Permuta ordem dentro de cada coluna."""
    m=np.asarray(matrizes,float); c=np.asarray(colunas); p=np.asarray(posicoes)
    if p.shape!=c.shape or p.dtype.kind not in 'iu' or np.any(p<0) or not isinstance(repeticoes,(int,np.integer)) or isinstance(repeticoes,(bool,np.bool_)) or not 1<=repeticoes<=100000: raise ValueError('Posições ou repetições inválidas')
    pares_estaveis(m,c,limiar)
    grupos=[np.flatnonzero(c==v) for v in np.unique(c)]
    grupos=[g[np.argsort(p[g])] for g in grupos]
    if any(len(np.unique(p[g]))!=len(g) for g in grupos): raise ValueError('Posições duplicadas')
    if any(np.any(np.diff(p[g].astype(object))!=1) for g in grupos): raise ValueError('Lacuna de posição')
    q=m.min(axis=0)>=limiar
    def contar(gs):
        a=np.concatenate([g[:-1] for g in gs]); b=np.concatenate([g[1:] for g in gs]); cross=c[a,None]!=c[a][None,:]
        return int(np.count_nonzero(np.triu(cross & q[a[:,None],a] & q[b[:,None],b],1)))
    obs=contar(grupos); rng=np.random.default_rng(seed)
    null=np.array([contar([rng.permutation(g) for g in grupos]) for _ in range(repeticoes)])
    return dict(observado=obs,media_nula=float(null.mean()),percentil95=float(np.percentile(null,95)),p=float((1+(null>=obs).sum())/(repeticoes+1)),confirmado=False)
