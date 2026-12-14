"""Controles sintéticos para localização, contraste e lacunas."""
import sys,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.pistas_contextuais import investigar,executar
B=[.1,.1,.2,.2];C=[.2,.1,.3,.2];D=[.3,.1,.4,.2]
def grupo(i,labels):
    return dict(id=str(i),referencia=dict(sha256=str(i)*64,arquivo=str(i)+'.png'),rotulos_candidatos=labels)
def linha(i,t,b):
    return dict(id='L'+str(i),captura='1:'+str(i)*64+':imagem',face_candidata=str(i),tokens=t,caixas=b)
rr=dict(grupos=[grupo(1,['12']),grupo(2,[]),grupo(3,['85']),grupo(4,['88','12']),grupo(5,[])])
c=dict(linhas=[linha(1,['A','B',None,'C'],[B,C,None,D]),linha(2,['A','B'],[B,C]),linha(5,['X','Y'],[B,C])])
r=investigar(c,rr)
sol=next(x for x in r['temas'] if x['id']=='sol')
assert len(sol['localizacoes'])==1 and len(sol['localizacoes_ambiguas'])==1
assert sol['grupos_alvo_com_unidades']==1 and sol['grupos_contraste_com_unidades']==2
assert any(x['sequencia']==['A','B'] and x['tipo']=='recorrente' for x in sol['candidatos'])
assert not any(x['sequencia']==['B','C'] for x in sol['candidatos'])
assert next(x for x in r['temas'] if x['id']=='processador')['estado']=='sem_unidades_graficas'
assert next(x for x in r['temas'] if x['id']=='holograma')['estado']=='rotulo_nao_localizado'
assert next(x for x in r['temas'] if x['id']=='partituras')['estado']=='rotulo_nao_informado'
assert all(x['significado'] is None for t in r['temas'] for x in t['candidatos'])
with tempfile.TemporaryDirectory() as td:
    p=Path(td);old=json.dumps(c,sort_keys=True)
    prior=dict(grupos=[])
    a=executar(p,p,rr,c,prior,[])
    assert a['traducoes_confirmadas']==0 and not a['retomada']
    assert executar(p,p,rr,c,prior,[])['retomada']
    assert json.dumps(c,sort_keys=True)==old
    assert executar(p,p,rr,c,prior,[],lambda:True)['estado']=='pausado' or (p/'PISTAS_CONTEXTUAIS.json').is_file()
print('Pistas contextuais: rótulos ausentes, ambíguos, lacunas, contraste e cache OK')
