"""Controle sintético da etapa combinatória, com grafo de correspondências conhecido."""
import sys
from pathlib import Path
from itertools import combinations
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.combinacoes_glifos import investigar,relacao
def r(f,j,k,x):
    return dict(id=f+'_'+str(j)+'_'+k,ocorrencia=f+'_'+str(j),face_candidata=f,
        sha256_fonte=f,caixa=[0,0,1,1],caixa_grade=[x,5,x+7,15],grupo=None,tipo='componente_desconectado')
rows=[r(f,0,k,x) for f in ['A','B','C','D','E'] for k,x in [('a',2),('b',24)]]
edges=[(a['id'],b['id']) for a,b in combinations(rows,2) if a['id'][-1]==b['id'][-1]]
v=investigar(rows,edges,reserva={'D','E'})
assert len(v['familias_treino'])==2 and v['padroes_testados']==1,v
assert v['partes_classificadas_reserva']==4 and v['padroes_com_evidencia']==1,v
assert v['ocorrencias_reserva_com_evidencia']==2 and len(v['controles'])==19,v
assert all(m['face_candidata'] not in {'D','E'} for g in v['familias_treino'] for m in g['membros'])
# Reserva sem apoio completo não pode completar uma classe.
e=[(a,b) for a,b in edges if not (a=='A_0_a' and b=='D_0_a')]
u=investigar(rows,e,reserva={'D','E'});assert u['partes_classificadas_reserva']==3,u
# Cadeia de treino não cria família, ainda que a reserva combine com todos.
e=[(a,b) for a,b in edges if not (a=='A_0_a' and b=='C_0_a')]
u=investigar(rows,e,reserva={'D','E'});assert len(u['familias_treino'])==1 and u['padroes_testados']==0,u
assert investigar(rows,edges,lambda:True,reserva={'D','E'}) is None
assert investigar([],[])['estado']=='aguarda_evidencia'
print('Combinações gráficas: treino isolado, apoio completo, rejeição de cadeias e controles OK')
