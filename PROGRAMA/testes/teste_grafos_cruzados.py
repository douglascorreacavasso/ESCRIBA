from escriba.grafos_cruzados import cruzar,guardar,ler_grafos,listar_grafos
from escriba.grafo_investigativo import construir
from escriba.lexico_evidencial import chave
from copy import deepcopy
from random import Random
from tempfile import TemporaryDirectory
from pathlib import Path
rng=Random(87)
box=[.1,.2,.3,.4]
def grafo(i,j):
    s=f'{i:064x}';k=chave(s,box)
    return construir(dict(origem_sha256=s,fonte_narrativa=f'{i+999:064x}',eventos_elegiveis=[],inscricoes=[dict(id='S01',chave=k,caixa=box,conceitos=[dict(conceito='roubo')])],ocorrencias_parciais=[dict(id='S01',origem=k,sha256=f'{j:064x}',caixa=box,mesma_regiao_da_serie=True)]))
for _ in range(1000):
    i=rng.randrange(1,100); j=rng.randrange(101,200);a=grafo(i,j);b=grafo(i+200,j);q=rng.randrange(1,5)
    r=cruzar([a]*q+[b]);s=r['resumo'];assert s['duplicatas']==q-1 and s['grafos_distintos']==2 and s['relatos_distintos']==2 and s['pontes']==1 and s['hipoteses_distintas']==2
    assert r['pontes'][0]['transferencia_semantica'] is False and s['significados_confirmados']==0
    assert cruzar([b]+[a]*q)==r
    f=grafo(j,j+300);r=cruzar([a,f]);assert r['resumo']['pontes']==1 and r['pontes'][0]['tipo']=='recorte_exato_cadastrado'
    c=deepcopy(a);c['hipoteses'][0]['estado']='rejeitado_usuario';r=cruzar([a,c]);assert r['resumo']['conflitos']==1 and r['resumo']['hipoteses_distintas']==1 and not r['pontes']
    d=deepcopy(a);reg=next(x['id'] for x in d['nos'] if x['tipo']=='inscricao');p='pagina:7';d['nos'].append(dict(id=p,tipo='pagina_logica'));d['arestas'].append(dict(origem=p,destino=reg,tipo='observacao_revisada',estado='presente'));e=deepcopy(d);e['arestas'][-1]['estado']='ausente';r=cruzar([d,e]);assert r['resumo']['conflitos']==1 and r['fila'][0]['prioridade']==100
with TemporaryDirectory() as p:
    r=cruzar([a,b]);assert guardar(p,r).is_file();assert not listar_grafos(p)
    try:cruzar([]);raise AssertionError()
    except ValueError:pass
    bad=deepcopy(a);bad['arestas'][0]['origem']='inexistente'
    try:cruzar([bad]);raise AssertionError()
    except ValueError:pass
print('1000/1000: duplicidade, pontes, divergências de revisão, presença/ausência, ordem e não transferência semântica; persistência OK')
