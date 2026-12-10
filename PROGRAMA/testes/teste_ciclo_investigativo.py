from escriba.ciclo_investigativo import Ciclo,dependencias
from escriba.grafo_investigativo import construir
from escriba.lexico_evidencial import chave
from tempfile import TemporaryDirectory
from pathlib import Path
from copy import deepcopy
import hashlib,cv2,numpy as np
cv2.setNumThreads(1)
box=[.1,.1,.9,.9]
with TemporaryDirectory() as p:
    p=Path(p);im=np.full((100,100,3),230,np.uint8);cv2.circle(im,(50,50),25,(20,20,20),3);a=p/'a.png';cv2.imwrite(str(a),im);im[0,0]=0;b=p/'b.png';cv2.imwrite(str(b),im)
    s,d=[hashlib.sha256(f.read_bytes()).hexdigest() for f in (a,b)];k=chave(s,box)
    l={'origem_sha256':s,'fonte_narrativa':'f'*64,'eventos_elegiveis':[],'inscricoes':[{'id':'S01','chave':k,'caixa':box,'conceitos':[{'conceito':'roubo','evidencias':[]}]}],'ocorrencias_parciais':[{'id':'S01','origem':k,'sha256':d,'caixa':box,'mesma_regiao_da_serie':True}]}
    g=construir(l);c=Ciclo(p);c.atualizar(g,[a]);assert c.rodar()==3;assert c.rodar()==0;assert not c.relatorio()['novas_tarefas']
    c=Ciclo(p);c.atualizar(g,[a,b]);assert c.rodar()==1;assert len(c.relatorio()['novas_tarefas'])==1;assert c.rodar()==0
    t=next(t for t in g['fila'] if t['tipo']=='revisar_inscricao_inteira');base=dependencias(g,t,c.fs)
    for i in range(1000):
        g2=deepcopy(g);g2['aviso']=str(i);t2=dict(t,prioridade=i,pagina=str(i),motivo=str(i));assert dependencias(g2,t2,c.fs)==base
        assert dependencias(g2,t2,{s:a})!=base
    # semantic revision leaves graphic result in cache, and changes human-context tasks.
    g2=deepcopy(g);g2['hipoteses'][0]['estado']='pista_usuario_nao_confirmada';c.atualizar(g2,[a,b]);assert c.rodar(cancelar=lambda:True)==0;assert c.rodar()==2;assert c.rodar()==0
    assert all(x['resultado']['significado'] is None for x in c.relatorio()['tarefas']);assert c.relatorio()['novas_tarefas'][0]['estado']=='aguarda_evidencia'
    print('OK 1000 controles de dependências; retomada, foto adicionada, revisão contextual, cancelamento e geração de tarefa.')
