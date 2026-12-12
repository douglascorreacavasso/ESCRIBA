"""Testa corpus com lacunas, controles, bloqueios e retomada da fila."""
import sys,tempfile,json,sqlite3,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba import linguistica_autonoma as la
from escriba import ia_planejador as ia
A=[.10,.20,.18,.30];B=[.20,.20,.28,.30];C=[.30,.20,.38,.30];L=[.08,.18,.40,.32]
with tempfile.TemporaryDirectory() as td:
    base=Path(td);out=base/'_ESCRIBA_RETROATIVO';out.mkdir()
    ia.raiz_usuario=lambda:base
    groups=[];glyphs={'A':[],'C':[]}
    old=sqlite3.connect(out/'checkpoint.sqlite3');old.execute('CREATE TABLE tarefas(id TEXT PRIMARY KEY,resultado TEXT)')
    db=sqlite3.connect(out/'texto_prioritario.sqlite3');db.execute('CREATE TABLE extracao(chave TEXT PRIMARY KEY,resultado TEXT)')
    for i,label in enumerate(('12','21')):
        h=str(i+1)*64;ident='1:'+h+':imagem'
        r={'estado':'preanalise_concluida','candidatos':[{'tipo':'indefinido','caixa':x} for x in (A,B,C)]+[{'tipo':'texto','caixa':L}],'descritores':[]}
        raw=json.dumps(r);old.execute('INSERT INTO tarefas VALUES(?,?)',(ident,raw))
        db.execute('INSERT INTO extracao VALUES(?,?)',(f'{la.V_TEXTO}:{ident}:'+hashlib.sha256(raw.encode()).hexdigest(),raw))
        groups.append({'id':f'F{i}','referencia':{'sha256':h},'rotulos_candidatos':[label]})
        for k,b in [('A',A),('C',C)]:glyphs[k].append({'captura':ident,'caixa':b})
    old.commit();old.close();db.commit();db.close()
    (out/'RECONCILIACAO_FACES.json').write_text(json.dumps({'grupos':groups}),encoding='utf8')
    (out/'TEXTOS_PRIORITARIOS.json').write_text(json.dumps({'estado':'concluido_com_revisao','grupos':[{'id':k,'membros':v} for k,v in glyphs.items()]}),encoding='utf8')
    r=la.executar(base,out)
    assert r['estado']=='fila_linguistica_com_pendencias' and r['linhas_provisorias']==2 and r['traducoes_confirmadas']==0,r
    assert set(r['etapas'])==set(ia.ACOES) and all(x['estado']=='motor_deterministico' for x in r['planejador']),r
    c=la.load(out/'CORPUS_PROVISORIO.json');assert all(x['tokens']==['A',None,'C'] for x in c['linhas']),c
    assert r['etapas']['frequencias']['motivos']==[],r
    assert r['etapas']['validacao']['estado']=='aguarda_evidencia'
    assert la.executar(base,out)['retomadas']==4
    assert la.executar(base,out,lambda:True)['estado']=='pausado'
    cc={'linhas':[{'tokens':['A','B','A','B','A','B'],'face_candidata':f'F{i}','rotulos':[]} for i in range(20)]}
    assert la.estrutura(cc,lambda:False)['permutacoes']==99
    assert la.estrutura(cc,lambda:True)['estado']=='pausado'
print('Fila linguística, lacunas, bloqueios, retomada, controle por permutação: OK')
