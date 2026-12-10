from escriba.lexico_evidencial import construir,salvar,listar,revisar,avaliar,chave
from tempfile import TemporaryDirectory
from copy import deepcopy
sha='a'*64
r={'origem_sha256':sha,'nos':[{'id':'S01','caixa':[0,0,.4,1],'eventos_candidatos':['E0','E1','E1'],'partes':[{'id':'p1'}]},{'id':'S02','caixa':[.4,0,1,1],'eventos_candidatos':[],'partes':[{'id':'p2'}]}],'relacoes':[{'origem':'p1','destino':'p2'}],'narrativa':{'eventos':[{'id':'E0','fase':'antecedente_ou_marco','mal_candidato':True,'conceitos':['ouro'],'texto':'ouro'},{'id':'E1','fase':'apos_marco','mal_candidato':True,'conceitos':['roubo'],'texto':'roubo'}]}}
a=construir(r); assert [c['conceito'] for c in a['inscricoes'][0]['conceitos']]==['roubo'];assert not a['inscricoes'][1]['conceitos'];assert len(a['inscricoes'][0]['conceitos'][0]['evidencias'])==1
assert not a['relacoes_graficas'][0]['transferencia_semantica']
with TemporaryDirectory() as t:
    assert salvar(t,a)==salvar(t,a) and len(listar(t))==1
    k=a['inscricoes'][0]['chave'];revisar(t,k,'roubo','pista','contexto');revisar(t,k,'roubo','rejeitado','correção');b=avaliar(t,a);assert b['inscricoes'][0]['conceitos'][0]['estado']=='rejeitado_usuario';assert len(b['inscricoes'][0]['historico'])==2
    assert b['inscricoes'][0]['significado'] is None
    revisar(t,k,'traição','pista','relato');assert any(c['conceito']=='traicao' for c in avaliar(t,a)['inscricoes'][0]['conceitos'])
for i in range(1000):
    z=deepcopy(r);z['nos'][0]['eventos_candidatos']=['E0']*(i%5)+['E1']*(1+i%7);b=construir(z);assert len(b['inscricoes'][0]['conceitos'][0]['evidencias'])==1 and not b['inscricoes'][1]['conceitos'];assert all(x['significado'] is None for x in b['inscricoes'])
print('1000 controles de duplicidade, contexto, não propagação e ausência de tradução; persistência e revisões aprovadas')
