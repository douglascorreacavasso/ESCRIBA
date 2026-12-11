"""50 mil ciclos sintéticos determinísticos, sem agentes de IA independentes."""
import random
import time
import json
from escriba.hipoteses_concorrentes import construir
from escriba.identidade_faces import inventariar


def base():
    return dict(fontes=[dict(id='f', face='p1', grupo='g1', sha256='a'*64, particao='treino', revisado=True),
                        dict(id='v', face='p2', grupo='g2', sha256='b'*64, particao='validacao', revisado=True)],
                simbolos=[dict(id='s')], ocorrencias=[dict(id='o', simbolo='s', fonte='f', regiao='r', revisado=True),
                                                     dict(id='q', simbolo='s', fonte='v', regiao='r', revisado=True)],
                hipoteses=[dict(id='h', simbolo='s', tipo='significado', candidato='água'),
                           dict(id='i', simbolo='s', tipo='significado', candidato='fogo')],
                evidencias=[dict(id='e', hipotese='h', ocorrencia='o', classe='referencia', sinal='favor', origem='ref1', revisado=True)])


def rejeita(fn, x):
    try: fn(x)
    except ValueError: return
    raise AssertionError('Entrada indevidamente aceita')


def ciclo(p, rng):
    d = base(); e = d['evidencias'][0]
    if p == 0:
        sinais = {'favor'}
        for j in range(rng.randrange(1, 6)):
            s = rng.choice(['favor', 'contra']); sinais.add(s); d['evidencias'].append(dict(e, id=str(j), sinal=s))
        r = construir(d); g = r['resultados'][0]['particoes']['treino']['grupos']
        assert sum(g.values()) == 1 and g['conflito' if len(sinais)>1 else 'favor'] == 1
    elif p == 1:
        d['evidencias'].append(dict(e, id='z', ocorrencia='q')); rng.shuffle(d['evidencias'])
        r = construir(d); assert r['motivos_inelegibilidade']['z'] == ['origem_ja_vista']
    elif p == 2:
        k = rng.choice(['grupo', 'face', 'sha256']); d['fontes'][1][k] = d['fontes'][0][k]; rejeita(construir, d)
    elif p == 3:
        k = rng.choice(['hipotese','ocorrencia','origem','classe','sinal']); e[k] = rng.choice([None, [], {}, 1, '\u200b', ' x ']); rejeita(construir, d)
    elif p == 4:
        k = rng.choice(['fontes','simbolos','ocorrencias','hipoteses','evidencias']); d[k].append(dict(d[k][0])); rejeita(construir,d)
    elif p == 5:
        d['extra'] = rng.choice([float('nan'),float('inf'), '\ud800', 1<<300, {1:'x'}]); rejeita(construir,d)
    elif p == 6:
        e['revisado'] = rng.choice([1, False, None, 'true']); r=construir(d); assert 'sem_revisao' in r['motivos_inelegibilidade']['e']
    elif p == 7:
        d['hipoteses'][1]['candidato'] = rng.choice(['ÁGUA','Água','água']); rejeita(construir,d)
    elif p == 8:
        a = dict(id='a',sha256='a'*64,dhash='0'*16,face='f1',ordem=1,revisado=True)
        b = dict(a,id='b',sha256='b'*64,dhash=f'{1<<rng.randrange(64):016x}',face=None,ordem=None,revisado=False)
        r = inventariar([a,b]); assert r['faces_revisadas']==1 and r['pendentes']==['b'] and len(r['sugestoes'])==1
    elif p == 9:
        a = dict(id='a',sha256='a'*64,face='f1',ordem=1,revisado=True)
        b = dict(a,id='b',face='f2'); b[rng.choice(['ordem','sha256'])] = 2 if rng.randrange(2) else None
        # Controlar cada conflito explicitamente, sem depender da mutação acima.
        b = dict(a,id='b',face='f2',ordem=2) if rng.randrange(2) else dict(a,id='b',face='f2',sha256='b'*64)
        rejeita(inventariar,[a,b])
    else: raise AssertionError('Perfil desconhecido')


def adicionais():
    d=base(); d['extra']=[]; d['extra'].append(d['extra']); rejeita(construir,d)
    d=base(); d['hipoteses'] += [dict(id=f'x{i}',simbolo='s',tipo='significado',candidato=f'x{i}') for i in range(63)]; rejeita(construir,d)
    d=base(); d['simbolos'] *= 20001; rejeita(construir,d)
    d=base(); d['simbolos'].append(dict(id='t')); d['ocorrencias'].append(dict(d['ocorrencias'][0],id='z',simbolo='t')); rejeita(construir,d)
    d=base(); r=construir(d); assert r['resultados'][0]['alternativas']==['i'] and not r['traducao_confirmada'] and r==construir(d)
    a=dict(id='a',sha256='a'*64,face='f',revisado=True,ordem=3); b=dict(a,id='b',ordem=None); r=inventariar([a,b]); assert len(r['grupos_exatos'])==1 and r['ordem_revisada']==[(3,'f')]
    rejeita(inventariar,[dict(a,ordem=201)])
    rejeita(inventariar,[dict(a,dhash='z'*16)])
    rejeita(inventariar,[a]*1001)
    # Verificar que o resultado não compartilha referências com a entrada.
    r=construir(d); r['registros']['simbolos'][0]['id']='alterado'; assert d['simbolos'][0]['id']=='s'


if __name__=='__main__':
    rng=random.Random(23); inicio=time.perf_counter(); cont=[0]*10
    adicionais()
    for i in range(50000):
        p=i%10; ciclo(p,rng); cont[p]+=1
    print(json.dumps(dict(ciclos=sum(cont),perfis=cont,adicionais=10,falhas=0,segundos=round(time.perf_counter()-inicio,3))))
