"""Testes sintéticos da análise concorrente, sem afirmar tradução."""
import sys,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.gramatica_concorrente import testar,executar
def linha(f,i,t):
    return dict(id=f+'-'+str(i),face_candidata=f,captura='1:'+f+':imagem',tokens=t,
        caixas=[[j*.1,.1,(j+1)*.1,.2] for j in range(len(t))])
# Mesma raiz em três formas de treino, novo contexto na reserva.
ls=[linha('A',1,['P','R','S','X']),linha('B',1,['P','R','S','Y']),
    linha('C',1,['Q','R','S','Z']),linha('D',1,['P','R','S','W']),
    linha('D',2,['P','R','S','X'])]
r=testar(ls,{'D'})
assert r['duplicadas_excluidas']==1 and r['reserva_testada']==1,r
assert r['afixos_com_evidencia']>0 and r['raizes_com_evidencia']>0,r
assert len(r['controles'])==19 and r['metrica_raizes']['unidades_com_evidencia']==1
assert testar(ls,{'D'},lambda:True)['estado']=='pausado'
with tempfile.TemporaryDirectory() as td:
    p=Path(td);c={'linhas':ls};prior={'grupos':[]};antes=json.dumps(c)
    x=executar(p,c,prior,[],{})
    assert x['analises_novas']==1 and x['analises_retomadas']==3 and len(x['cenarios'])==4,x
    y=executar(p,c,prior,[],{})
    assert y['analises_retomadas']==4 and y['traducoes_confirmadas']==0
    assert json.dumps(c)==antes
    old=(p/'GRAMATICA_CONCORRENTE.json').read_bytes()
    assert executar(p,c,prior,[],{},lambda:True)['estado']=='pausado'
    assert (p/'GRAMATICA_CONCORRENTE.json').read_bytes()==old
print('Gramática concorrente: formas inéditas, raízes, afixos, 19 controles e cache OK')
