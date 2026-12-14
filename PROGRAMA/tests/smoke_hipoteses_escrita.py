"""Controles sintéticos de alternância, lacunas, insuficiência e retomada."""
import sys,tempfile,json,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.hipoteses_escrita import segmentos,testar,executar
rng=random.Random(8)
# Treino e reserva têm sequências alternantes, com vocabulário compartilhado.
rows=[]
for f in ['A','B','C','D']:
    for i in range(12):
        s=tuple(rng.choice('ABC' if j%2==0 else 'XYZ') for j in range(14))
        rows.append((f,str(i),s))
r=testar(rows,{'D'})
assert r['estado']=='executado_exploratorio' and r['alternancia_reserva']==1,r
assert r['media_controle']<.8 and r['permutacoes']==99 and r['fonemas_confirmados']==0,r
assert testar(rows[:2],{'D'})['estado']=='aguarda_evidencia'
assert testar(rows,{'D'},lambda:True)['estado']=='pausado'
c=dict(linhas=[dict(id='L',captura='1:abc:imagem',face_candidata='F',tokens=['A',None,'B'],caixas=[[.1,.1,.2,.2],None,[.3,.1,.4,.2]])])
assert [s for _,_,s in segmentos(c['linhas'],lambda:False)]==[('A',),('B',)]
with tempfile.TemporaryDirectory() as td:
    p=Path(td);old=json.dumps(c)
    a=executar(p,p,c,dict(grupos=[]),[],{})
    assert a['analises_novas']==1 and a['analises_retomadas']==3,a
    b=executar(p,p,c,dict(grupos=[]),[],{})
    assert b['analises_retomadas']==4 and b['fonemas_confirmados']==0 and json.dumps(c)==old
    assert executar(p,p,c,dict(grupos=[]),[],{},lambda:True)['estado']=='pausado'
print('Hipóteses de escrita: alternância sintética, controle, lacunas e retomada OK')
