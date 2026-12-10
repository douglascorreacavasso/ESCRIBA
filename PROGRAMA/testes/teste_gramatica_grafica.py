import unittest,tempfile,hashlib
from pathlib import Path
import cv2,numpy as np
from escriba import gramatica_grafica as g
from escriba.tracos_locais import assinatura
from escriba.recorrencias import registrar,listar


def part(i,x,y,n=15):
    p=[(y,x+j) for j in range(n)]+[(y+k,x+n-1) for k in range(1,n)]
    return dict(assinatura(p),id=i)

def pack(*parts):return dict(parts=list(parts),total_length=sum(p['length'] for p in parts))

class Teste(unittest.TestCase):
    def test_100_translacoes(self):
        for i in range(100):
            n=10+i%10;x=i%13;y=i%17
            a=pack(part(0,0,0,n),part(1,2*n,0,n),part(2,0,2*n,n))
            b=pack(part(10,x,y,n),part(11,x+2*n,y,n),part(12,x,y+2*n,n))
            r=g.comparar(a,b);self.assertEqual(len(r['pares']),3);self.assertEqual(len(r['relacoes']),3);self.assertAlmostEqual(r['cobertura_minima'],1);self.assertEqual(len({p['a'] for p in r['pares']}),3)
    def test_100_controles_espaciais(self):
        for i in range(100):
            n=10+i%10;a=pack(part(0,0,0,n),part(1,2*n,0,n));b=pack(part(10,0,0,n),part(11,0,5*n+i,n))
            self.assertEqual(len(g.comparar(a,b)['pares']),0)
    def test_conexao(self):
        a=part(0,0,0);b=part(1,14,14);c=part(10,20,20);d=part(11,34,34);e=part(12,35,34)
        self.assertEqual(g.coerencia(a,b,c,d)[1],1);self.assertIsNone(g.coerencia(a,b,c,e))
    def test_integracao(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            for i in range(2):
                im=np.full((130,130,3),240,np.uint8);cv2.ellipse(im,(40+i,40),(20,18),0,0,270,(0,0,0),2);cv2.ellipse(im,(90+i,85),(20,18),0,0,270,(0,0,0),2)
                raw=cv2.imencode('.png',im)[1].tobytes();sha=hashlib.sha256(raw).hexdigest();p=base/('p_'+sha)/'original.bin';p.parent.mkdir();p.write_bytes(raw);registrar(base,p,[0,0,1,1],str(i))
            it=listar(base);r=g.investigar(it+it[:1]);self.assertEqual(len(r['pares']),1);self.assertFalse(r['pares'][0]['transferencia_semantica']);self.assertTrue(g.guardar(base,r).is_file());it[0][1].write_bytes(b'alterado');self.assertEqual(len(g.investigar(it)['erros']),1)
if __name__=='__main__':unittest.main()
