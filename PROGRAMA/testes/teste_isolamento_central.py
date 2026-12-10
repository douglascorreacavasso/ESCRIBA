import unittest,tempfile,hashlib
from pathlib import Path
import cv2,numpy as np
from escriba.isolamento_central import separar,preparar,contraste,investigar,guardar
from escriba.recorrencias import registrar,listar

class Teste(unittest.TestCase):
    def test_100_molduras(self):
        for i in range(100):
            h=100+i%9;w=110+i%13
            symbol=np.zeros((h,w),np.uint8)
            cv2.line(symbol,(35+i%6,30),(35+i%6,70),1,2+i%3)
            cv2.line(symbol,(35+i%6,30),(70,40),1,2+i%3)
            cv2.circle(symbol,(70,64),2,1,-1)
            frame=np.zeros_like(symbol);cv2.line(frame,(0,2),(w-1,2),1,1)
            m=symbol|frame;before=m.copy();z,r,info=separar(m)
            self.assertTrue(np.array_equal(z,symbol));self.assertTrue(np.array_equal(r,frame));self.assertTrue(np.array_equal(m,before))
            self.assertEqual(info['pixels_removidos'],int(frame.sum()))
            z,r,_=separar(symbol);self.assertTrue(np.array_equal(z,symbol));self.assertFalse(r.any())
    def test_protecao(self):
        m=np.zeros((100,100),np.uint8);cv2.line(m,(0,4),(99,4),1,2);cv2.line(m,(50,4),(50,70),1,2)
        z,r,_=separar(m);self.assertTrue(np.array_equal(z,m));self.assertFalse(r.any())
        m[:]=0;cv2.line(m,(0,4),(99,4),1,2);z,r,_=separar(m);self.assertTrue(np.array_equal(z,m))
    def test_integra(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            for i in range(3):
                im=np.full((120,120,3),240,np.uint8);cv2.line(im,(40+i,30),(40+i,85),(0,0,0),3+i);cv2.line(im,(40+i,30),(80,45),(0,0,0),3+i)
                raw=cv2.imencode('.png',im)[1].tobytes();sha=hashlib.sha256(raw).hexdigest();p=base/('p_'+sha)/'original.bin';p.parent.mkdir();p.write_bytes(raw);registrar(base,p,[0,0,1,1],str(i))
                a,_,_=preparar(im);r=contraste(a,a);self.assertTrue(all(v['distancia']==0 for v in r.values()))
            it=listar(base);r=investigar(it+it[:1]);self.assertEqual(r['resumo']['comparacoes'],3);self.assertTrue(all(not p['transferencia_semantica'] for p in r['pares']));self.assertTrue(guardar(base,r).is_file());it[0][1].write_bytes(b'alterado');self.assertEqual(len(investigar(it)['erros']),1)
if __name__=='__main__':unittest.main()
