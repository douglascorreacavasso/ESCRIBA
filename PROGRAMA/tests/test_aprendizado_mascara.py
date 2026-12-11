import json
import tempfile
import unittest
from pathlib import Path
import cv2
import numpy as np
from escriba import aprendizado_mascara as m
from escriba.integridade_revisao import EditorMascara


class TestAprendizadoMascara(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.livro = Path(self.tmp.name)

    def pagina(self, nome, seed):
        p=self.livro/nome
        p.mkdir()
        rng=np.random.default_rng(seed)
        f=rng.integers(170,240,(48,64),dtype=np.uint8)
        b=np.zeros(f.shape,np.uint8)
        b[seed%8:seed%8+8,8:16]=1
        ed=EditorMascara(b)
        ed.traco('lapis',[(24,13)],1)
        a=ed.atual
        for n,img in (("folha",f),("tinta",255-b*255),("mascara_revisada",255-a*255)):
            self.assertTrue(cv2.imwrite(str(p/(n+".png")),img))
        (p/"revisao_mascara.json").write_text(json.dumps(ed.dados()),encoding="utf8")
        return p

    def test_aprovacao_e_contagem(self):
        p=self.pagina("p_a",1)
        m.aprovar(p)
        _,t,e=m.exemplo(p)
        self.assertEqual(int(t.sum()),48*64)
        self.assertEqual(int(e.sum()),5)

    def test_revisao_desatualizada(self):
        p=self.pagina("p_a",2)
        m.aprovar(p)
        (p/"revisao_mascara.json").write_text("{}",encoding="utf8")
        with self.assertRaises(ValueError):
            m.exemplo(p)

    def test_excluir_alvo_e_nao_aprovadas(self):
        a=self.pagina("p_a",3)
        b=self.pagina("p_b",4)
        self.pagina("p_c",5)
        m.aprovar(a)
        m.aprovar(b)
        _,_,_,n=m.aprender(self.livro,a)
        self.assertEqual(n,1)
        with self.assertRaises(ValueError):
            m.sugerir(self.livro,a)

    def test_sugestao_nao_modifica_arquivos(self):
        a=self.pagina("p_a",1)
        for nome,seed in (("p_b",2),("p_c",3)):
            m.aprovar(self.pagina(nome,seed))
        antes={p.name:p.read_bytes() for p in a.iterdir()}
        try:
            s=m.sugerir(self.livro,a)
        except ValueError as exc:
            self.assertIn("2%",str(exc))
        else:
            self.assertFalse(s["validacao_independente"])
            self.assertFalse((s["adicionar"]&s["remover"]).any())
        depois={p.name:p.read_bytes() for p in a.iterdir()}
        self.assertEqual(antes,depois)

    def test_png_incompativel(self):
        p=self.pagina("p_a",1)
        a=cv2.imread(str(p/"mascara_revisada.png"),0)
        a[0,0]=255-a[0,0]
        self.assertTrue(cv2.imwrite(str(p/"mascara_revisada.png"),a))
        with self.assertRaises(ValueError):
            m.aprovar(p)

    def test_aprovacao_ambigua(self):
        p=self.pagina("p_a",1)
        m.aprovar(p)
        arq=p/"aprendizado_aprovacao.json"
        d=json.loads(arq.read_text(encoding="utf8"))
        d["aprovado"]="false"
        arq.write_text(json.dumps(d),encoding="utf8")
        with self.assertRaises(ValueError):
            m.exemplo(p)


if __name__=="__main__":
    unittest.main()
