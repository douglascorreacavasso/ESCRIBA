import json
import unittest
import numpy as np
from escriba.particao_glifos import Particao

class TestParticao(unittest.TestCase):
    def setUp(self):
        self.b=np.zeros((24,32),np.uint8)
        self.b[4:8,4:8]=1
        self.b[12:15,4:8]=1
        self.b[4:8,16:26]=1
        self.p=Particao(self.b)
        self.ids=[int(x) for x in np.unique(self.p.rotulos) if x]

    def tinta(self):
        np.testing.assert_array_equal(self.p.rotulos>0,self.b>0)
        self.assertEqual(sum(g['pixels'] for g in self.p.dados()['grupos']),int(self.b.sum()))

    def test_unir(self):
        self.p.editar('unir',[self.ids[0],self.ids[2]])
        self.assertEqual(len(self.p.dados()['grupos']),2)
        self.tinta()

    def test_separar(self):
        self.p.editar('separar',[int(self.p.rotulos[5,18])],[(21,0),(21,23)])
        self.assertEqual(len(self.p.dados()['grupos']),4)
        self.tinta()

    def test_desfazer_refazer(self):
        self.p.editar('unir',self.ids[:2]); r=self.p.rotulos.copy()
        self.p.desfazer(); np.testing.assert_array_equal(self.p.rotulos,self.p.original)
        self.p.refazer(); np.testing.assert_array_equal(self.p.rotulos,r)

    def test_restaurar(self):
        self.p.editar('unir',self.ids[:2])
        outra=Particao(self.b); outra.carregar(json.loads(json.dumps(self.p.dados())))
        np.testing.assert_array_equal(outra.rotulos,self.p.rotulos)

    def test_mascara_alterada(self):
        b=self.b.copy(); b[0,0]=1
        with self.assertRaises(ValueError): Particao(b).carregar(self.p.dados())

    def test_linha_invalida(self):
        with self.assertRaises(ValueError): self.p.editar('separar',[self.ids[0]],[(0,0),(0,23)])
        self.assertEqual(self.p.pos,0)
        self.tinta()

if __name__=='__main__': unittest.main()
