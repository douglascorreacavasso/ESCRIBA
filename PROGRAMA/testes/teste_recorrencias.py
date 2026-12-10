import unittest,tempfile,hashlib
from pathlib import Path
import cv2,numpy as np
from escriba.recorrencias import investigar,contrastar,preparar,registrar,listar,guardar
from escriba.grafos_cruzados import cruzar

class Teste(unittest.TestCase):
    def test_formas(self):
        for i in range(100):
            im=np.full((96,96,3),240,np.uint8)
            cv2.line(im,(25+i%9,20),(25+i%9,76),(20,20,20),3+i%3)
            cv2.line(im,(25+i%9,20),(70,20),(20,20,20),3+i%3)
            a=preparar(im);r=contrastar(a,a)
            self.assertEqual(r['estado'],'proximo_experimental');self.assertAlmostEqual(r['distancia'],0)
            self.assertEqual(contrastar(a,{})['estado'],'insuficiente')
    def test_investigacao(self):
        with tempfile.TemporaryDirectory() as td:
            base=Path(td);it=[]
            for i in range(3):
                im=np.full((100,100,3),240,np.uint8);cv2.line(im,(20+i,20),(20+i,80),(0,0,0),4);cv2.line(im,(20+i,20),(75,20),(0,0,0),4)
                raw=cv2.imencode('.png',im)[1].tobytes();sha=hashlib.sha256(raw).hexdigest();p=base/('p_'+sha)/'original.bin';p.parent.mkdir();p.write_bytes(raw)
                registrar(base,p,[0,0,1,1],str(i//2), 'controle_visual' if i==2 else 'inscricao')
            it=listar(base);r=investigar(it+it[:1]);self.assertEqual(r['resumo']['comparacoes'],2);self.assertEqual(r['resumo']['regioes'],3);self.assertEqual(r['resumo']['paginas'],2)
            self.assertEqual(r['resumo']['controles'],2);self.assertEqual(r['resumo']['significados_confirmados'],0);self.assertTrue(all(not x['transferencia_semantica'] for x in r['pares']))
            self.assertTrue(guardar(base,r).is_file());self.assertEqual(cruzar(r['grafos'])['resumo']['fotografias_distintas'],3)
            bad=dict(it[0][0],pagina='outro');self.assertRaises(ValueError,investigar,it+[(bad,it[0][1])])
            it[0][1].write_bytes(b'alterado');self.assertEqual(len(investigar(it)['erros']),1)
if __name__=='__main__':unittest.main()
