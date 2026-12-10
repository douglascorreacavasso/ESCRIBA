import unittest
import numpy as np
from escriba import reconhecimento_adaptativo as a
from escriba.tracos_locais import assinatura

def part(i,x,y,n):
    return dict(assinatura([(y,x+j) for j in range(n)]+[(y+k,x+n-1) for k in range(1,n)]),id=i)
def pack(*p):return dict(parts=list(p),total_length=sum(x['length'] for x in p))
class Teste(unittest.TestCase):
    def test_deslocamento(self):
        for i in range(100):
            n=20+i%9;x=i%17;y=i%11
            p=pack(part(0,0,0,n),part(1,2*n,0,n))
            q=pack(part(2,x,y,n),part(3,x+2*n,y+round(.75*n),n))
            r=a.comparar(p,q);self.assertEqual(len(r['pares']),2);self.assertEqual(len(r['estrito']['pares']),0);self.assertGreater(r['escore'],0)
    def test_controles(self):
        for i in range(100):
            n=20+i%9;p=pack(part(0,0,0,n),part(1,2*n,0,n));q=pack(part(2,0,0,n),part(3,0,5*n+i,n))
            self.assertEqual(len(a.comparar(p,q)['pares']),0)
    def test_lacuna(self):
        for n in range(20,40):
            p=pack(part(0,0,0,n),part(1,n-1,n-1,n));q=pack(part(2,0,0,n),part(3,n,n-1,n))
            r=a.comparar(p,q);self.assertEqual(len(r['pares']),2);self.assertEqual(r['conexoes_incerta'],1);self.assertEqual(len(r['estrito']['pares']),0)
    def test_identico(self):
        p=pack(part(0,0,0,20),part(1,40,0,20));r=a.comparar(p,p);self.assertAlmostEqual(r['escore'],1);self.assertEqual(len(r['pares']),2);self.assertFalse(r['transferencia_semantica'])
if __name__=='__main__':unittest.main()
