"""Testes sintéticos: família completa, cadeia rejeitada, bloqueio por grupo conhecido."""
import sys,tempfile,json,sqlite3
from contextlib import closing
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.familias_experimentais import familias,executar
def row(i,d,face=None):
    return dict(captura=str(i),caixa=[.1,.1,.3,.3],face_candidata=face or str(i),descritor=d.tolist(),origem='original')
a=np.zeros(144,np.float32);a[:20]=1
b=a.copy();b[0]=.8
c=a.copy();c[1]=.9
r=familias([row(1,a),row(2,b),row(3,c)],[])
assert len(r['familias'])==1 and r['pares_medidos']==3,r
assert r['familias'][0]['confirmado'] is False
assert not familias([row(1,a,'F'),row(2,b,'F'),row(3,c,'F')],[])['familias']
assert familias([row(1,a),row(2,b),row(3,c)],[a])['proximos_de_grupos_existentes']==3
x=a.copy();y=a.copy();y[:3]=0;z=y.copy();z[3:5]=0
r=familias([row(1,x),row(2,y),row(3,z)],[])
assert not r['familias'] and r['recusas'].get('cadeia_ou_ambiguidade')==3,r
assert familias([row(1,a)],[],lambda:True)['estado']=='pausado'
with tempfile.TemporaryDirectory() as td:
    p=Path(td)
    with closing(sqlite3.connect(p/'checkpoint.sqlite3')) as db,db:db.execute('CREATE TABLE tarefas(id TEXT PRIMARY KEY,resultado TEXT)')
    with closing(sqlite3.connect(p/'texto_prioritario.sqlite3')) as db,db:db.execute('CREATE TABLE extracao(chave TEXT PRIMARY KEY,resultado TEXT)')
    c=dict(linhas=[]);prior=dict(grupos=[])
    r=executar(p,c,prior,[])
    assert r['familias_novas']==0 and r['rodadas_executadas']==2 and r['traducoes_confirmadas']==0
    assert executar(p,c,prior,[])['retomada']
print('Famílias experimentais: clique, três faces, conflito, pausa e cache OK')
