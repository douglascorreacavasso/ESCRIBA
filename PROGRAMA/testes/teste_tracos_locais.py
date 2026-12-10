import unittest,tempfile,hashlib
from pathlib import Path
import cv2,numpy as np
from escriba.tracos_locais import caminhos,assinatura,distancia,preparar,comparar,investigar,guardar
from escriba.recorrencias import registrar,listar

class Teste(unittest.TestCase):
    def test_100_grafos(self):
        rng=np.random.default_rng(813)
        for i in range(100):
            m=(rng.random((15+i%5,18))<(.12+i%5*.1)).astype(np.uint8);original=m.copy()
            p,e,d=caminhos(m);observed=[tuple(sorted((a,b))) for v in p for a,b in zip(v,v[1:])]
            expected=set();pts=set(map(tuple,np.argwhere(m)))
            for y,x in pts:
                for dy,dx in [(0,1),(1,0),(1,1),(1,-1)]:
                    q=y+dy,x+dx
                    if q in pts and (not(dy and dx) or ((y+dy,x) not in pts and (y,x+dx) not in pts)):expected.add(tuple(sorted(((y,x),q))))
            self.assertEqual(set(observed),expected);self.assertEqual(len(observed),e);self.assertEqual(e,len(expected));self.assertTrue(np.array_equal(m,original))
    def test_100_curvas(self):
        for i in range(100):
            p=[(0,j) for j in range(10+i%10)]+[(k,9+i%10) for k in range(1,11)]
            a=assinatura(p);b=assinatura([(y+20,x+15) for y,x in reversed(p)])
            self.assertTrue(a['curved']);self.assertLess(distancia(a,b),1e-10)
            self.assertFalse(assinatura([(0,j) for j in range(20)])['curved'])
    def test_ciclo(self):
        m=np.zeros((40,40),np.uint8);cv2.rectangle(m,(5,5),(30,30),1,1)
        paths,e,d=caminhos(m);self.assertEqual(len(paths),1);self.assertEqual(paths[0][0],paths[0][-1]);self.assertEqual(e,100)
        a=assinatura(paths[0]);b=assinatura(paths[0][25:-1]+paths[0][:26]);self.assertLess(distancia(a,b),1e-10)
    def test_controles(self):
        m=np.zeros((100,100),np.uint8);cv2.line(m,(10,10),(90,10),1,1);a=preparar(m);self.assertFalse(a['parts']);self.assertEqual(comparar(a,a)['cobertura_minima'],0)
        cv2.rectangle(m,(30,30),(80,80),1,1);m[96,96]=1;a=preparar(m);b=comparar(a,a);self.assertGreater(b['cobertura_minima'],0);self.assertEqual(len({p['a'] for p in b['pares']}),len(b['pares']));self.assertEqual(len({p['b'] for p in b['pares']}),len(b['pares']))
    def test_integracao(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            for i in range(2):
                im=np.full((100,100,3),240,np.uint8);cv2.circle(im,(50+i,50),25,(0,0,0),3+i);raw=cv2.imencode('.png',im)[1].tobytes();sha=hashlib.sha256(raw).hexdigest();p=base/('p_'+sha)/'original.bin';p.parent.mkdir();p.write_bytes(raw);registrar(base,p,[0,0,1,1],str(i))
            it=listar(base);r=investigar(it+it[:1]);self.assertEqual(len(r['pares']),1);self.assertFalse(r['pares'][0]['transferencia_semantica']);self.assertTrue(guardar(base,r).is_file());it[0][1].write_bytes(b'alterado');self.assertEqual(len(investigar(it)['erros']),1)
if __name__=='__main__':unittest.main()
