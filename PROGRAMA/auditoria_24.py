"""100 mil ciclos sintéticos; dez perfis programados, não agentes de IA."""
import random
import time
import json
from escriba.evolucao_temporal import comparar


def face(i, d=0, a=0, n=20, estrato='A'):
    return dict(face=f'f{i}',grupo=f'g{i}',sha256=f'{i:064x}',ordem=i,estrato=estrato,
                revisado=True,oportunidades=n,simples=0,dupla=d,outra=n-d-a,ambigua=a)


def rejeita(rs, corte=10):
    try: comparar(rs,corte)
    except ValueError: return
    raise AssertionError('Entrada indevidamente aceita')


def ciclo(p,rng):
    k=rng.randint(4,12); rs=[face(i,k) for i in (1,2,3)]+[face(i,0) for i in (11,12,13)]
    if p==0:
        rng.shuffle(rs); x=comparar(rs,10)['estratos'][0]; assert x['estado']=='queda_descritiva' and abs(x['delta_dupla'][0]+k/20)<1e-12
    elif p==1:
        campo=rng.choice(['face','grupo','sha256','ordem']); rs[-1][campo]=rs[0][campo]; rejeita(rs)
    elif p==2:
        campo=rng.choice(['dupla','simples','outra','ambigua','oportunidades']); rs[0][campo]=rng.choice([-1,True,1.2,100001,None]); rejeita(rs)
    elif p==3:
        rs[0]['outra']-=1; rejeita(rs)
    elif p==4:
        rs[0]['ordem']=None; rs[1]['revisado']=False; x=comparar(rs,10); assert len(x['excluidos'])==2 and x['estratos'][0]['estado']=='insuficiente'
    elif p==5:
        rs=[face(i,2,2) for i in (1,2,3)]+[face(i,1,3) for i in (11,12,13)]; assert comparar(rs,10)['estratos'][0]['estado']=='indeterminado'
    elif p==6:
        for r in rs[3:]: r['estrato']='B'
        assert all(x['estado']=='insuficiente' for x in comparar(rs,10)['estratos'])
    elif p==7:
        rs[0]=face(1,0,5); x=comparar(rs,10); assert x['excluidos']['f1']==['ambiguidade_alta']
    elif p==8:
        rs[0]=face(1,k,n=100); x=comparar(rs,10)['estratos'][0]; assert abs(x['antes']['dupla_min']-(k/100+2*k/20)/3)<1e-12
    elif p==9:
        campo=rng.choice(['face','grupo','sha256','estrato','revisado']); rs[0][campo]=rng.choice([[],{},None,1,'\u0000']); rejeita(rs)
    else: raise AssertionError('Perfil inválido')


if __name__=='__main__':
    rng=random.Random(24); t=time.perf_counter(); cont=[0]*10
    for i in range(100000):
        p=i%10; ciclo(p,rng); cont[p]+=1
    assert comparar([],10)['estratos']==[] and not comparar([],10)['confirmado']
    rejeita([face(i) for i in range(1,202)])
    for c in (0,200,True,None): rejeita([],c)
    print(json.dumps(dict(ciclos=sum(cont),perfis=cont,falhas=0,segundos=round(time.perf_counter()-t,3))))
