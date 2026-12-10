import sys, random, tempfile
from pathlib import Path
from collections import defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.dicionario import Dicionario
class Mock:
    def __init__(self,base):
        self.base=base; self.docs={'p':[('A','B'),('A',),('A','?'),('B',)]}
        self.groups={'A':{'membros':['p/0-0','p/1-0','p/2-0']},'B':{'membros':['p/0-1','p/3-0']}}
    def paginas(self,b): return list(self.docs)
    def livro(self,b): return {'grupos':self.groups}
    def dados(self,b,p): return {'simbolos':[dict(id=f'{j}-{i}',bloco=0,linha=0,palavra=j) for j,w in enumerate(self.docs[p]) for i,x in enumerate(w)]}
with tempfile.TemporaryDirectory() as tmp:
    base=Path(tmp); (base/'b').mkdir(); lab=Mock(base); d=Dicionario(lab,'b')
    assert d.traduzir('p')['validadas']==0
    d.registrar(['A','B'],'água','pista',.6)
    assert d.traduzir('p')['texto']=='□ □ □ □'
    d.registrar(['A','B'],'água','revisão',.9,'validado_usuario')
    assert d.traduzir('p')['texto']=='água □ □ □'
    d.registrar(['A','B'],'fogo','alternativa',.2)
    assert d.traduzir('p')['unidades'][0]['estado']=='ambiguo'
    d.registrar(['A','B'],'fogo','revisão',.9,'refutado')
    assert d.traduzir('p')['validadas']==1
    lab.groups['A']['membros'].append('outra/0')
    assert d.traduzir('p')['unidades'][0]['estado']=='revisar_grupo'
    assert Dicionario(lab,'b').historico()==d.historico()
    # Attack randomized state transitions, verify no unvalidated content emitted.
    rng=random.Random(78); lab.groups['A']['membros'].pop()
    for i in range(10000):
        # bounded DB history by resetting test records, not production behavior
        with d.con() as c: c.execute('DELETE FROM registros')
        states=[rng.choice(['experimental','validado_usuario','refutado']) for _ in range(rng.randint(1,4))]
        # use single transaction for setup, exercising actual registro methods
        expected={}
        for j,s in enumerate(states):
            meaning=rng.choice(['água','fogo','terra'])
            d.registrar(['A','B'],meaning,'controle',rng.random(),s);expected[meaning]=s
        a=d.traduzir('p')
        ativos=[(m,s) for m,s in expected.items() if s!='refutado']
        ok=len(ativos)==1 and ativos[0][1]=='validado_usuario'
        assert a['validadas']==int(ok)
        assert a['unidades'][0]['estado']=='validado_usuario' if ok else a['unidades'][0]['estado']!='validado_usuario'
        assert a['texto']==((ativos[0][0] if ok else '□')+' □ □ □')
print('10000 casos de estados e controle de tradução aprovados')
