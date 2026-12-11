import copy
import random
import unittest
from escriba.hipoteses_concorrentes import construir


def base():
    return dict(fontes=[dict(id='f', face='p1', grupo='g1', sha256='a'*64, particao='treino', revisado=True),
                        dict(id='v', face='p2', grupo='g2', sha256='b'*64, particao='validacao', revisado=True)],
                simbolos=[dict(id='s')], ocorrencias=[dict(id='o', simbolo='s', fonte='f', regiao='r', revisado=True),
                                                     dict(id='q', simbolo='s', fonte='v', regiao='r', revisado=True)],
                hipoteses=[dict(id='h', simbolo='s', tipo='significado', candidato='água'),
                           dict(id='i', simbolo='s', tipo='significado', candidato='fogo')],
                evidencias=[dict(id='e', hipotese='h', ocorrencia='o', classe='referencia', sinal='favor', origem='ref1', revisado=True)])


class TestHipoteses(unittest.TestCase):
    def test_alternativas(self):
        d = base(); original = copy.deepcopy(d); r = construir(d)
        self.assertEqual(d, original)
        self.assertEqual(r['resultados'][0]['alternativas'], ['i'])
        self.assertFalse(r['traducao_confirmada'])
        self.assertEqual(r, construir(d))

    def test_contagens_e_conflitos(self):
        d = base(); e = d['evidencias'][0]
        d['evidencias'] += [dict(e, id='e2'), dict(e, id='e3', sinal='contra'), dict(e, id='e4', ocorrencia='q', origem='ref2')]
        r = construir(d)['resultados'][0]['particoes']
        self.assertEqual(r['treino']['grupos'], dict(favor=0, contra=0, conflito=1))
        self.assertEqual(r['validacao']['grupos']['favor'], 1)

    def test_vazamento_de_origem(self):
        d = base(); d['evidencias'].append(dict(d['evidencias'][0], id='e2', ocorrencia='q'))
        r = construir(d)
        self.assertEqual(r['inelegiveis'], ['e2'])
        self.assertEqual(r['resultados'][0]['particoes']['validacao']['grupos']['favor'], 0)

    def test_bloqueios(self):
        for campo, valor in [('grupo', 'g1'), ('sha256', 'a'*64), ('face', 'p1')]:
            d = base(); d['fontes'][1][campo] = valor
            with self.assertRaises(ValueError): construir(d)
        d = base(); d['evidencias'][0]['ocorrencia'] = 'ausente'
        with self.assertRaises(ValueError): construir(d)

    def test_inelegiveis(self):
        for campo, valor in [('classe', 'visual'), ('revisado', False)]:
            d = base(); d['evidencias'][0][campo] = valor
            r = construir(d)
            self.assertEqual(r['inelegiveis'], ['e'])
            self.assertEqual(r['resultados'][0]['particoes']['treino']['grupos']['favor'], 0)

    def test_adversarial(self):
        rng = random.Random(22)
        for n in range(10000):
            d = base(); e = d['evidencias'][0]; sinais = {'favor'}
            for j in range(rng.randrange(1, 8)):
                sinal = rng.choice(['favor', 'contra']); sinais.add(sinal)
                d['evidencias'].append(dict(e, id=str(j), sinal=sinal))
            r = construir(d)
            self.assertFalse(r['traducao_confirmada'])
            self.assertEqual(r['resultados'][0]['particoes']['treino']['grupos']['conflito' if len(sinais)>1 else 'favor'], 1)


if __name__ == '__main__': unittest.main()
