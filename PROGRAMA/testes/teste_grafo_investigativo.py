from escriba.grafo_investigativo import construir,compativel,reconstruir,guardar
from escriba.lexico_evidencial import chave,salvar,revisar
from tempfile import TemporaryDirectory
from copy import deepcopy
from random import Random
import json
rng=Random(87)
sha=lambda i:f'{i:064x}'
box=[.1,.2,.3,.4]; k=chave(sha(1),box)
e={'id':'E1','texto':'Houve roubo','intervalo':[0,11]}
l={'origem_sha256':sha(1),'fonte_narrativa':sha(100),'eventos_elegiveis':[e],'inscricoes':[{'id':'S01','chave':k,'caixa':box,'conceitos':[{'conceito':'roubo','evidencias':[{'evento':'E1','fonte_narrativa':sha(100)}]}]}]}
a={'origem':{'sha256':sha(1)},'eventos':[e],'inscricoes':[{'id':'S01','legenda':box,'eventos':['E1'],'conceitos':['roubo'],'lacuna_possivel':True}],'cenarios':[{'direcao':'direta','arranjos':1},{'direcao':'inversa','arranjos':1}]}
for i in range(1000):
    x=deepcopy(l);q=[];esperados=set()
    for _ in range(rng.randrange(1,12)):
        z=rng.randrange(1,6);v={'id':'S01','origem':k,'sha256':sha(z),'caixa':box,'mesma_regiao_da_serie':rng.choice([True,False])};q.append(v)
        if z!=1 and v['mesma_regiao_da_serie']:esperados.add(chave(sha(z),box))
    x['ocorrencias_parciais']=q+q
    c={'links':[{'candidatos':q+q}],'resultados':[]}
    r=construir(x,c,a);rr=construir(x,c,a);assert r==rr
    assert r['resumo']['ocorrencias_parciais']==len(esperados)
    assert r['resumo']['relatos_distintos']==1 and r['resumo']['significados_confirmados']==0
    assert len(r['hipoteses'])==1 and r['hipoteses'][0]['significado'] is None and r['hipoteses'][0]['contraste'] is None
    ids={n['id'] for n in r['nos']};assert all(y['origem'] in ids and y['destino'] in ids for y in r['arestas'])
    assert all(not y['transferencia_semantica'] for y in r['arestas'] if y['tipo']=='semelhanca_parcial')
    assert len({t['id'] for t in r['fila']})==len(r['fila'])
    assert [t['prioridade'] for t in r['fila']]==sorted([t['prioridade'] for t in r['fila']],reverse=True)
    bad=deepcopy(a);bad['eventos'][0]['texto']='Outro';assert not compativel(x,bad)
    try:construir(x,c,bad);raise AssertionError('relato incompatível aceito')
    except ValueError:pass
with TemporaryDirectory() as p:
    i=salvar(p,l);r=reconstruir(p,i,a);assert r['hipoteses'][0]['estado']=='contextual_nao_localizado'
    revisar(p,k,'roubo','rejeitado','controle');r=reconstruir(p,i,a);assert r['hipoteses'][0]['estado']=='rejeitado_usuario'
    assert json.loads(guardar(p,r).read_text(encoding='utf8'))==r
print('1000/1000: deduplicação, rastreabilidade, não propagação, determinismo, incompatibilidade e fila; revisão SQLite e persistência OK')
