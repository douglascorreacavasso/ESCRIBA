from escriba.executor_investigativo import Executor,executar_tarefa
from escriba.grafo_investigativo import construir
from escriba.lexico_evidencial import chave
from tempfile import TemporaryDirectory
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
import subprocess,sys,os,json,hashlib
import cv2,numpy as np
cv2.setNumThreads(1)
sha=lambda i:f'{i:064x}'
box=[.1,.1,.9,.9]
def grafo(s,d):
    k=chave(s,box);l={'origem_sha256':s,'fonte_narrativa':sha(100),'eventos_elegiveis':[],'inscricoes':[{'id':'S01','chave':k,'caixa':box,'conceitos':[{'conceito':'roubo','evidencias':[]}]}],'ocorrencias_parciais':[{'id':'S01','origem':k,'sha256':d,'caixa':box,'mesma_regiao_da_serie':True}]}
    return construir(l)
with TemporaryDirectory() as p:
    p=Path(p);im=np.full((100,100,3),230,np.uint8);cv2.circle(im,(50,50),25,(20,20,20),3);a=p/'a.png';cv2.imwrite(str(a),im);im[0,0]=0;b=p/'b.png';cv2.imwrite(str(b),im)
    s,d=[hashlib.sha256(f.read_bytes()).hexdigest() for f in (a,b)];g=grafo(s,d)
    e=Executor(p,g,[a]);assert e.executar()==3;assert e.relatorio()['estados']=={'aguarda_evidencia':3};assert e.executar()==0
    f=Executor(p,g,[a,b]);assert e.id!=f.id;assert f.executar(1)==1
    f=Executor(p,g,[a,b]);assert f.executar(100)==2;assert f.executar()==0;assert f.relatorio()['estados']=={'aguarda_evidencia':2,'preanalise_concluida':1}
    assert all(x['resultado']['significado'] is None for x in f.relatorio()['tarefas'])
    # Snapshot novo com cancelamento antes da primeira tarefa.
    g2=deepcopy(g);g2['aviso']+=' controle cancelamento';h=Executor(p,g2,[a,b]);assert h.executar(cancelar=lambda:True)==0;assert h.relatorio()['estados']=={'pendente':3}
    # Processo morre no meio da tarefa antes do commit: rollback SQLite real.
    script='''import sys,json,os\nimport escriba.executor_investigativo as m\ne=m.Executor(sys.argv[1],json.loads(sys.argv[2]),sys.argv[3:])\nm.executar_tarefa=lambda *args:os._exit(73)\ne.passo()'''
    res=subprocess.run([sys.executable,'-c',script,str(p),json.dumps(g2),str(a),str(b)],timeout=30)
    assert res.returncode==73;assert h.relatorio()['estados']=={'pendente':3}
    # Duas instâncias, nenhuma tarefa contabilizada duas vezes.
    with ThreadPoolExecutor(max_workers=2) as pool:
        ns=list(pool.map(lambda _:Executor(p,g2,[a,b]).executar(),range(2)))
    assert sum(ns)==3 and h.executar()==0
    # Arquivo alterado depois de indexar: erro, sem inferência.
    g3=deepcopy(g);g3['aviso']+=' controle alteração';h=Executor(p,g3,[a,b]);b.write_bytes(a.read_bytes());assert h.executar()==3;assert h.relatorio()['estados']['erro']==1;assert h.repetir_erros()==1;assert h.relatorio()['estados']['pendente']==1
    print('OK: faltas, mudança de fontes, retomada, cancelamento, interrupção forçada, concorrência, arquivo alterado e repetição explícita.')
