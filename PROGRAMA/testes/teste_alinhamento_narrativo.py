import itertools, random, json, tempfile
from escriba.alinhamento_narrativo import alinhar, investigar, guardar
rng=random.Random(872)
for trial in range(1000):
    n=rng.randint(1,7);m=rng.randint(1,5)
    ids=list(range(n));ev=list(range(m))
    modo=rng.choice(['lacuna','desdobramento']);direcao=rng.choice(['direta','inversa'])
    restr={rng.randrange(n):rng.randrange(m)} if rng.random()<.4 else {}
    r=alinhar(ids,ev,modo,direcao,restr)
    seq=ids if direcao=='direta' else ids[::-1]
    # Independent enumeration via choosing gap positions or event run boundaries.
    if modo=='lacuna':
        arr=[]
        for pos in itertools.combinations(range(n),m):
            v=[None]*n
            for j,k in enumerate(pos):v[k]=j
            arr.append(v)
    else:
        arr=[]
        for cuts in itertools.combinations(range(1,n),m-1):
            b=(0,)+cuts+(n,)
            arr.append([j for j in range(m) for _ in range(b[j+1]-b[j])])
    arr=[v for v in arr if all(v[seq.index(k)]==x for k,x in restr.items())]
    assert r['arranjos']==len(arr),(trial,r,arr)
    for i,k in enumerate(seq):
        expect={}
        for a in arr:expect[a[i]]=expect.get(a[i],0)+1
        assert {x['evento']:x['arranjos'] for x in r['posicoes'][k]}==expect
    assert r['significado'] is None and r['pronuncia'] is None
print('1000/1000 alinhamentos contra enumerador independente')

r={'serie':{'itens':[{'id':str(i),'posicao_visual':i,'figura':[.1,.1,.2,.2],'legenda':[.1,.2,.2,.3]} for i in range(3)]},
'narrativa':{'eventos':[{'id':'a','fase':'antes_marco','mal_candidato':True,'intervalo':[0,1],'conceitos':['ganancia']},{'id':'b','fase':'apos_marco','mal_candidato':True,'intervalo':[2,3],'conceitos':['roubo']},{'id':'c','fase':'apos_marco','mal_candidato':True,'intervalo':[4,5],'conceitos':['morte']}]}}
out=investigar(r,pista_final='traicao')
assert len(out['eventos'])==2 and all(a['papel']=='rotulo_espacial_candidato' for a in out['inscricoes'])
assert all(s['compativeis_literalmente']==0 for s in out['pista_final_diagnostico']['cenarios'])
assert all(a['significado'] is None for a in out['inscricoes'])
with tempfile.TemporaryDirectory() as d:
    path=guardar(d,out)
    assert json.loads(path.read_text(encoding='utf8'))==out
print('Diagnóstico de pista, exclusão de antecedentes e persistência OK')
