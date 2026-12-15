"""Grafo: proveniência, divergência, prioridade, cache e exclusão de relatório antigo."""
import sys,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.grafo_evidencias import construir,executar
sha='a'*64;cap='1:'+sha+':imagem';b=[.2,.1,.3,.2]
rr=dict(grupos=[dict(id='F',referencia=dict(sha256=sha,arquivo='p.png'))])
c=dict(linhas=[dict(id='L',captura=cap,face_candidata='F',tokens=['A',None,'B',None],caixas=[[.1,.1,.2,.2],b,[.3,.1,.4,.2],None])])
p=lambda g:dict(captura=cap,caixa=b,grupo_candidato=g,confirmado=False)
prior=dict(grupos=[dict(id='A'),dict(id='B')],variantes_caligraficas=dict(propostas=[p('A')]))
rel=dict(texto_prioritario=prior,leitura_multivista=dict(propostas=[p('B')]))
old=json.dumps(c)
r=construir(rr,c,rel);assert r['contagens_fila']['conflito']['total']==1,r
assert r['recusas']['lacunas_espaciais']==1 and r['traducoes_confirmadas']==0
ids={x['id'] for x in r['nos']}
assert all(e['origem'] in ids and e['destino'] in ids for e in r['arestas'])
assert json.dumps(c)==old and construir(rr,c,rel,lambda:True) is None
with tempfile.TemporaryDirectory() as td:
    out=Path(td);(out/'TEXTOS_PRIORITARIOS.json').write_text(json.dumps(prior))
    (out/'LEITURA_MULTIVISTA.json').write_text(json.dumps(rel['leitura_multivista']))
    a=executar(out,rr,c,{'texto_prioritario':{'estado':'concluido_com_revisao'}})
    assert 'conflito' not in a['contagens_fila'] and a['contagens_fila']['revisar_proposta']['total']==1,a
    assert 'leitura_multivista' in a['etapas_ausentes']
    assert executar(out,rr,c,{'texto_prioritario':{'estado':'concluido_com_revisao'}})['retomada']
    prior['retomadas']=99;prior['correlacao_retomada']=True
    (out/'TEXTOS_PRIORITARIOS.json').write_text(json.dumps(prior))
    assert executar(out,rr,c,{'texto_prioritario':{'estado':'concluido_com_revisao'}})['retomada']
    z=executar(out,rr,c,{'texto_prioritario':{'estado':'concluido_com_revisao'},'leitura_multivista':{'estado':'executado_exploratorio'}})
    assert not z['retomada'] and z['contagens_fila']['conflito']['total']==1,z
print('Grafo de evidências: conflito, proveniência, cache e isolamento de relatórios OK')
