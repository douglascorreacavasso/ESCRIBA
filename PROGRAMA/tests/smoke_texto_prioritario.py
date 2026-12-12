"""Teste de integração com checkpoint legado, imagens e retomada."""
import sys,tempfile,json,sqlite3,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from escriba.texto_prioritario import executar,selecionar
from escriba.mesa_traducao import assinatura
A=[.10,.20,.18,.30];B=[.20,.20,.28,.30];C=[.70,.70,.90,.95];L=[.08,.18,.35,.32]
with tempfile.TemporaryDirectory() as td:
    base=Path(td);out=base/'_ESCRIBA_RETROATIVO';out.mkdir()
    groups=[]
    db=sqlite3.connect(out/'checkpoint.sqlite3')
    db.execute('CREATE TABLE tarefas(id TEXT PRIMARY KEY,resultado TEXT NOT NULL)')
    for i in range(2):
        im=np.full((400,400,3),255,np.uint8)
        cv2.line(im,(45,85),(65,115),(0,0,0),4)
        cv2.circle(im,(95,100),10,(0,0,0),3)
        im[0,0]=i # distinct source bytes
        p=base/f'{i}.png';cv2.imwrite(str(p),im);h=hashlib.sha256(p.read_bytes()).hexdigest()
        r={'estado':'preanalise_concluida','candidatos':[{'tipo':'indefinido','caixa':x} for x in (A,B,C)]+[{'tipo':'texto','caixa':L}], 'descritores':[{'caixa':A,'descritor':assinatura(im,A)}]}
        assert len(selecionar(r))==2
        db.execute('INSERT INTO tarefas VALUES(?,?)',('1:'+h+':imagem',json.dumps(r)))
        groups.append({'id':f'F{i}','referencia':{'sha256':h,'arquivo':p.name,'pixels':160000,'qualidade':10},'rotulos_candidatos':[str(i+1)]})
    db.commit();db.close()
    (out/'RECONCILIACAO_FACES.json').write_text(json.dumps({'estado':'concluido_com_revisao','grupos':groups,'conflitos':[]}),encoding='utf8')
    r=executar(base,out)
    assert r['referencias']==2 and r['descritores_textuais']==4,r
    assert r['descritores_reaproveitados']==2 and r['consultas']==4,r
    assert r['grupos_graficos']==2 and r['sequencias_recorrentes']==1,r
    assert r['sequencias'][0]['prioridade']=='contraste_rotulos_distintos'
    assert r['traducoes_confirmadas']==0 and not r['correlacao_retomada']
    r2=executar(base,out)
    assert r2['retomadas']==2 and r2['sequencias']==r['sequencias']
    assert r2['correlacao_retomada'] and r2['chave_correlacao']==r['chave_correlacao']
    assert r2['variantes_caligraficas']==r['variantes_caligraficas']
    assert r2['recuperacao_descritores']['alvos']==0
    p=out/'RECONCILIACAO_FACES.json';rr=json.loads(p.read_text(encoding='utf8'))
    # A reconciliação real atualiza estes contadores na segunda execução.
    rr.update(pares_retomados=1,perfis_retomados=2)
    p.write_text(json.dumps(rr),encoding='utf8')
    r_cache=executar(base,out)
    assert r_cache['correlacao_retomada'] and r_cache['chave_correlacao']==r['chave_correlacao'],r_cache
    assert r_cache['variantes_caligraficas']==r['variantes_caligraficas']
    # Uma alteração de evidência continua a invalidar o checkpoint.
    rr['grupos'][0]['rotulos_candidatos']=['12'];p.write_text(json.dumps(rr),encoding='utf8')
    r3=executar(base,out);assert not r3['correlacao_retomada'] and r3['retomadas']==2
    assert executar(base,out,lambda:True)['estado']=='pausado'
print('Extração seletiva, retomada, contraste de rótulos e pausa: OK')


# Variantes: dois suportes diretos, grupo concorrente, alvo já agrupado e pausa.
from escriba.texto_prioritario import investigar_variantes
z=np.zeros((12,12),np.float32);z[2:10,3:5]=1;z[8:10,3:10]=1
b=[.1,.1,.4,.4]
def cap(i,face,arr):
    return dict(id=i,face_candidata=face,resultado={'descritores':[{'caixa':b,'descritor':arr.ravel().tolist()}]})
def grupo(g,items):
    return dict(id=g,membros=[dict(captura=c['id'],caixa=b,face_candidata=c['face_candidata']) for c in items])
a=cap('a','F1',z);c=cap('c','F2',z);q=cap('q','F3',z)
rows=[a,c,q];gs=[grupo('G1',[a,c])]
v=investigar_variantes(rows,gs)
assert v['alvos']==1 and v['avaliados']==1 and len(v['propostas'])==1,v
p=v['propostas'][0]
assert p['grupo_candidato']=='G1' and not p['confirmado'] and p['significado'] is None
assert len({x['face_candidata'] for x in p['suportes']})==2
assert len(gs[0]['membros'])==2
same=cap('q','F1',z)
assert not investigar_variantes([a,c,same],gs)['propostas']
d=cap('d','F4',z);e=cap('e','F5',z)
v=investigar_variantes(rows+[d,e],gs+[grupo('G2',[d,e])])
assert v['ambiguos']==1 and not v['propostas'],v
other=cap('q','F3',np.flip(z,axis=0).copy())
assert not investigar_variantes([a,c,other],gs)['propostas']
assert investigar_variantes(rows,gs,lambda:True)['estado']=='pausado'
print('Variantes: suporte direto, ambiguidade, exclusão da própria face e pausa: OK')

# Retomada de uma pesquisa interrompida, sem repetir o alvo concluído.
with sqlite3.connect(':memory:') as db:
    q2=cap('z','F6',z)
    calls=[0]
    def stop():
        calls[0]+=1
        return calls[0]>1
    paused=investigar_variantes(rows+[q2],gs,stop,db=db,chave_cache='fixture')
    assert paused['estado']=='pausado' and paused['avaliados']==1
    resumed=investigar_variantes(rows+[q2],gs,db=db,chave_cache='fixture')
    assert resumed['retomadas']==1 and resumed['avaliados']==2 and len(resumed['propostas'])==2
    assert resumed['propostas']==investigar_variantes(rows+[q2],gs)['propostas']
print('Checkpoint das variantes: OK')

# Recuperação isolada: duas binarizações, caixa ausente, controles negativos.
from escriba.texto_prioritario import alvos_sem_descritor,recuperar_descritor,recuperar_ausentes
im=np.full((100,100,3),235,np.uint8)
cv2.line(im,(30,25),(30,75),(20,20,20),4)
cv2.line(im,(30,75),(65,75),(20,20,20),4)
box=[.1,.1,.9,.9]
d=recuperar_descritor(im,box)
assert d['estado']=='descritor_candidato' and len(d['descritor'])==144 and not d['confirmado'],d
assert recuperar_descritor(np.full_like(im,235),box)['estado']=='contraste_insuficiente'
assert recuperar_descritor(im,(0,0,.03,.03))['estado']=='resolucao_insuficiente'
rr={'candidatos':[{'tipo':'texto','caixa':[0,0,1,1]},{'tipo':'indefinido','caixa':box}], 'descritores':[]}
assert alvos_sem_descritor(rr)==[tuple(box)]
with tempfile.TemporaryDirectory() as td:
    base=Path(td);out=base/'resultados';out.mkdir();p=base/'a.png';cv2.imwrite(str(p),im)
    h=hashlib.sha256(p.read_bytes()).hexdigest();caps=[dict(id='1:'+h+':imagem',sha256_fonte=h,resultado=rr)]
    groups=[dict(referencia=dict(sha256=h,arquivo='a.png'))]
    x=recuperar_ausentes(base,caps,groups,out,lambda:False,lambda s:None)
    y=recuperar_ausentes(base,caps,groups,out,lambda:False,lambda s:None)
    assert x['recuperados']==1 and y['retomadas']==1 and x['itens']==y['itens'],(x,y)
    assert not rr['descritores']
    # A raiz relativa ou com alias deve ser normalizada antes da verificação.
    x2=recuperar_ausentes(base/'..'/base.name,caps,groups,out,lambda:False,lambda s:None)
    assert x2['retomadas']==1 and x2['itens']==x['itens'],x2
    # Uma fonte fora da raiz deve ser rejeitada (banco novo, sem cache).
    out2=base/'outro';out2.mkdir()
    fora=[dict(referencia=dict(sha256=h,arquivo='../a.png'))]
    bad=recuperar_ausentes(base,caps,fora,out2,lambda:False,lambda s:None)
    assert bad['avaliados']==0 and bad['erros'][0]['motivo']=='Caminho fora do acervo',bad
    assert recuperar_ausentes(base,caps,groups,out,lambda:True,lambda s:None)['estado']=='pausado'
print('Recuperação exploratória de descritores e checkpoint: OK')

# Segmentação gráfica: traços ligados, controle negativo e preservação das caixas.
from escriba.segmentacao_grafica import propor,investigar as investigar_segmentacao_grafica
im=np.full((80,160,3),255,np.uint8)
cv2.rectangle(im,(25,15),(55,65),(0,0,0),4)
cv2.rectangle(im,(105,15),(135,65),(0,0,0),4)
cv2.line(im,(55,40),(105,40),(0,0,0),2)
box=(.05,.05,.95,.95)
x=propor(im,box)
assert x['estado']=='cortes_candidatos' and len(x['alternativas'])<=3,x
assert .45<x['alternativas'][0]['corte_x']<.55,x
assert all(box[0]<v['corte_x']<box[2] and not v['confirmado'] and v['significado'] is None for v in x['alternativas']),x
assert [v['custo'] for v in x['alternativas']]==sorted(v['custo'] for v in x['alternativas']),x
assert all(v['caixas'][0][2]==v['caixas'][1][0] and v['caixas'][0][0]==box[0] and v['caixas'][1][2]==box[2] for v in x['alternativas'])
assert propor(np.full_like(im,255),box)['estado']=='contraste_insuficiente'
solid=np.full_like(im,255);cv2.rectangle(solid,(20,20),(140,60),(0,0,0),-1)
assert not propor(solid,box)['alternativas']
rr={'candidatos':[{'tipo':'texto','caixa':[0,0,1,1]},{'tipo':'indefinido','caixa':list(box)}],'descritores':[]}
before=json.dumps(rr,sort_keys=True)
with tempfile.TemporaryDirectory() as td:
    base=Path(td);out=base/'resultados';out.mkdir();p=base/'a.png';cv2.imwrite(str(p),im)
    h=hashlib.sha256(p.read_bytes()).hexdigest();caps=[dict(id='1:'+h+':imagem',sha256_fonte=h,resultado=rr)]
    groups=[dict(referencia=dict(sha256=h,arquivo='a.png'))]
    x=investigar_segmentacao_grafica(base,caps,groups,out)
    y=investigar_segmentacao_grafica(base,caps,groups,out)
    assert x['regioes_com_propostas']==1 and y['retomadas']==1 and x['itens']==y['itens'],(x,y)
    assert investigar_segmentacao_grafica(base,caps,groups,out,lambda:True)['estado']=='pausado'
assert json.dumps(rr,sort_keys=True)==before
print('Cortes gráficos concorrentes, negativos e retomada: OK')
