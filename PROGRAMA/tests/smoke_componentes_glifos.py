"""Partes de símbolos: controles de curvatura, apoio direto e não promoção."""
import sys,cv2,numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.componentes_glifos import extrair,investigar
from escriba.estrutura_glifos import estruturar
# Dois componentes: L característico e reta. Sem referências externas.
s=np.zeros((44,44),np.uint8)
cv2.line(s,(5,5),(5,19),1,1);cv2.line(s,(5,19),(17,19),1,1)
cv2.line(s,(30,24),(30,38),1,1)
q=dict(estrutura=estruturar(s))
ps,c=extrair(q)
assert len(ps)==1 and ps[0]['tipo']=='componente_desconectado' and c['fragmento_simples']==1,(ps,c)
def r(i,g=None):
    return dict(id=str(i),face_candidata=str(i),sha256_fonte=str(i)*64,caixa=[0,0,1,1],grupo=g)
res=investigar([(r(1),q),(r(2),q),(r(3),q)])
assert res['partes_avaliadas']==3 and res['pares_medidos']==3 and res['partes_com_apoio']==3,res
assert res['combinacoes']['estado']=='aguarda_evidencia'
assert all(h['faces_de_apoio']==2 and h['confirmado'] is False for h in res['hipoteses'])
assert investigar([(r(1),q),(r(2),q)])['partes_com_apoio']==0
assert investigar([(r(i,'G'),q) for i in range(1,4)])['pares_medidos']==0
assert investigar([(r(1),q)],lambda:True) is None
assert np.array_equal(q['estrutura']['esqueleto'],estruturar(s)['esqueleto'])
print('Componentes gráficos: L, rejeição de reta, três faces, ausência de promoção e pausa OK')
