"""Controles da fase textual: reciprocidade, ordem espacial e exportação."""
import sys,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.correlacao_textual import correlacionar,executar
from escriba.exportacao import exportar
A=[.1,.2,.15,.25];B=[.16,.2,.21,.25];L=[.08,.18,.3,.27]
def cap(k,h):
    return {'id':k,'sha256_fonte':h,'frame':None,'resultado':{'estado':'preanalise_concluida','descritores':[{'caixa':b,'descritor':[1,0]} for b in (A,B)],'candidatos':[{'tipo':'texto','caixa':L}]}}
cs=[cap('a','ha'),cap('b','hb'),cap('zoom','hz')]
rr={'grupos':[{'id':'F1','referencia':{'sha256':'ha'}},{'id':'F2','referencia':{'sha256':'hb'}}],'conflitos':[]}
def edge(a,b,ba,bb,d=.1):
    return dict(origem=a,destino=b,caixa_origem=ba,caixa_destino=bb,custo=d)
pairs=[edge(a,b,x,x) for a,b in [('a','b'),('b','a'),('a','zoom'),('zoom','a')] for x in (A,B)]
r=correlacionar(cs,pairs,rr)
assert r['referencias_analisadas']==2 and r['grupos_graficos']==2 and r['sequencias_recorrentes']==1,r
assert r['sequencias'][0]['faces_candidatas']==2 and r['traducoes_confirmadas']==0
assert correlacionar(cs,[edge('a','b',A,A)],rr)['grupos_graficos']==0
assert correlacionar(cs,pairs,dict(rr,conflitos=[{'a':'ha','b':'hb'}]))['grupos_graficos']==0
assert correlacionar(cs,pairs,rr,lambda:True)['estado']=='pausado'
with tempfile.TemporaryDirectory() as td:
    root=Path(td);base=root/'acervo';out=base/'_ESCRIBA_RETROATIVO';out.mkdir(parents=True)
    for n,v in [('capturas.json',cs),('recorrencias.json',pairs),('RECONCILIACAO_FACES.json',rr)]:
        (out/n).write_text(json.dumps(v),encoding='utf8')
    assert executar(out)['sequencias_recorrentes']==1
    assert executar(out)['sequencias_recorrentes']==1
    repo=root/'repo';(repo/'PROGRAMA').mkdir(parents=True);(repo/'PROGRAMA'/'main.py').touch();(repo/'TREINAMENTO').mkdir()
    p=exportar(base,repo)
    assert (p/'CORRELACOES_TEXTUAIS.json').is_file()
    assert len(json.loads((p/'MANIFESTO_EXPORTACAO.json').read_text())['arquivos'])==4
print('Correlacao, controles negativos, checkpoint e exportacao: OK')
