import unittest
from escriba.assinaturas_distintivas import Indice,auditar
from escriba.tracos_locais import assinatura
from escriba.recorrencias import MODOS

def part(i,x,y,n):
    return dict(assinatura([(y,x+j) for j in range(n)]+[(y+k,x+n-1) for k in range(1,n)]),id=i)
def pack(*p):return {m:dict(parts=list(p),total_length=sum(x['length'] for x in p)) for m in MODOS}
def fixture(n,delta=0):
    ns={k:dict(pagina=k,sha256=k) for k in 'abcdef'}
    p=lambda x,y:pack(part(0,x,y,n),part(1,x+2*n,y,n))
    ps={k:p(delta,delta) for k in ns};ps['f']=pack(part(0,0,0,n),part(1,0,10*n,n));return ns,ps
class Teste(unittest.TestCase):
    def test_frequencia_pagina(self):
        for i in range(100):
            ns,ps=fixture(20+i%11,i%9);ix=Indice(ns,ps,MODOS[0]);r=ix.perfil('a',[0,1],'b')
            self.assertEqual(r['n'],4);self.assertEqual([c['frequencia'] for c in r['curvas']],[4,4]);self.assertEqual(r['motivos'][0]['frequencia'],3)
            self.assertGreater(r['raridade_motivos'],r['raridade_curvas'])
            ns['copy']=dict(pagina='c',sha256='copy');ps['copy']=ps['c'];ns['a2']=dict(pagina='a',sha256='a2');ps['a2']=ps['a'];ns['b2']=dict(pagina='b',sha256='b2');ps['b2']=ps['b']
            self.assertEqual(Indice(ns,ps,MODOS[0]).perfil('a',[0,1],'b'),r)
    def test_amostra_insuficiente(self):
        ns,ps=fixture(22);ns={k:ns[k] for k in 'abc'};ps={k:ps[k] for k in ns}
        r=dict(pares=[dict(origem='a',destino='b',tratamentos={m:dict(pares=[dict(a=0,b=0),dict(a=1,b=1)],escore=.5) for m in MODOS})]);auditar(r,ns,ps)
        for v in r['pares'][0]['tratamentos'].values():self.assertEqual(v['distintividade']['estado'],'amostra_insuficiente');self.assertEqual(v['distintividade']['escore'],.5)
    def test_rare_vs_common(self):
        ns,ps=fixture(23);x=Indice(ns,ps,MODOS[0]).perfil('a',[0,1],'b')
        for k in 'cde':ps[k]=ps['f']
        y=Indice(ns,ps,MODOS[0]).perfil('a',[0,1],'b');self.assertGreater(y['raridade_motivos'],x['raridade_motivos']);self.assertEqual(y['raridade_curvas'],0)
    def test_zero_externo(self):
        ns,ps=fixture(20);ns={k:ns[k] for k in 'ab'};ps={k:ps[k] for k in ns};r=Indice(ns,ps,MODOS[0]).perfil('a',[0,1],'b');self.assertEqual(r['n'],0);self.assertEqual(r['raridade_motivos'],0)
if __name__=='__main__':unittest.main()
