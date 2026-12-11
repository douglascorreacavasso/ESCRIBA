"""Auditoria deterministica por perfis, com oraculo exaustivo em linhas curtas."""
import random
import json
import time
from escriba.segmentacao_concorrente import analisar


def rejeita(*args):
    try: analisar(*args)
    except ValueError: return
    raise AssertionError('Aceitou entrada invalida')


def oraculo(u, c, custo):
    def visitar(i):
        if i == len(u): return [(0, ())]
        op = [(i+1,'lacuna' if u[i] is None else 'desconhecido','',0 if u[i] is None else custo)]
        op += [(b,'candidato',s,v) for a,b,s,v in c if a==i]
        return [(v+w,((i,j,t,s,v),)+p) for j,t,s,v in op for w,p in visitar(j)]
    return sorted(visitar(0))


def ciclo(p, r):
    n=r.randint(1,6); u=['a']*n; c=[]
    if p in (0,1,2):
        for i in range(n):
            for j in range(i+1,n+1):
                if r.random()<.25: c.append((i,j,f's{i}-{j}',r.randrange(6)))
        k=r.randint(1,8); custo=r.randrange(6); ref=oraculo(u,c,custo)
        a=analisar(u,c,(),k,custo)
        assert a['total']==len(ref) and a['truncado']==(len(ref)>k)
        assert [(x['custo'],tuple(map(tuple,x['segmentos']))) for x in a['caminhos']]==ref[:k]
        if p==1:
            r.shuffle(c); assert a==analisar(u,c,(),k,custo)
        if p==2: assert not a['confirmado']
    elif p==3:
        i=r.randrange(n); u[i]=None; rejeita(u,[(i,i+1,'x',0)])
        a=analisar(u,[]); assert a['caminhos'][0]['segmentos'][i][2]=='lacuna'
    elif p==4:
        n=max(n,2); u=['a']*n; i=r.randint(1,n-1); rejeita(u,[(0,n,'x',0)],[i])
        assert analisar(u,[(0,i,'x',0)],[i])['total']==2
    elif p==5:
        c=[(0,1,'x',r.randrange(5))]; rejeita(u,c+c)
    elif p==6:
        v=r.choice([None,True,{},[],float('nan'),-1,1000001]); rejeita(u,[(0,1,'x',v)])
    elif p==7:
        v=r.choice(['',' x','x\u200b','e\u0301',[],None]); rejeita(u,[(0,1,v,0)])
    elif p==8:
        v=r.choice([True,-1,n+1,{},None]); rejeita(u,[(v,1,'x',0)])
    else:
        a=analisar(u,[],(),r.randint(1,16),0); assert a['total']==1 and a['caminhos'][0]['custo']==0
        assert all(x[2]=='desconhecido' for x in a['caminhos'][0]['segmentos'])


if __name__=='__main__':
    r=random.Random(25); t=time.perf_counter(); cont=[0]*10
    rejeita(['a']*257,[]); rejeita(['a'],[(0,1,'x',0)]*4097)
    rejeita(['a'],[],(),17); rejeita(['a','a'],[],[1,1])
    u=['a']*256; a=analisar(u,[(i,i+1,'x',0) for i in range(256)],(),1,0)
    assert a['total']==2**256 and a['truncado']
    for i in range(100000):
        p=i%10; ciclo(p,r); cont[p]+=1
    print(json.dumps(dict(ciclos=sum(cont),perfis=cont,adicionais=5,falhas=0,segundos=round(time.perf_counter()-t,3))))
