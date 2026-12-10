from escriba.conceitos_contextuais import analisar_texto, investigar, revisar, guardar
import tempfile, random, json
rng=random.Random(87)
for i in range(1000):
    word,c=rng.choice([('furto','roubo'),('deslealdade','traicao'),('assassinato','morte'),('temor','medo'),('luminosidade','luz')])
    if i%5==0: s=f'O relato menciona {word}.'; estado='mencao_contextual'
    elif i%5==1:s=f'Não houve {word}.';estado='escopo_revisar'
    elif i%5==2:s=f'Talvez houve {word}.';estado='escopo_revisar'
    elif i%5==3:s=f'O relato menciona super{word}.';estado=None
    else:s=f'Houve {word}?';estado='escopo_revisar'
    r=analisar_texto(s);m=[m for p in r['perfis'] for m in p['mencoes'] if any(x['conceito']==c for x in m['candidatos'])]
    assert len(m)==int(estado is not None),(s,m)
    if m:
        assert m[0]['estado']==estado and s[slice(*m[0]['intervalo'])]==word and m[0]['significado_glifo'] is None
    assert r['significados_confirmados']==0
assert not analisar_texto('O material ficou sobre a mesa.')['perfis'][0]['mencoes']
r=analisar_texto('O reino sofreu invasão. Por isso, houve ataque.');assert len(r['relacoes'])==1
assert not analisar_texto('Talvez houve invasão. Por isso, houve ataque.')['relacoes']
assert not analisar_texto('Houve invasão. Por isso houve ataque?')['relacoes']
assert not analisar_texto('Houve invasão. Depois houve ataque.')['relacoes']
with tempfile.TemporaryDirectory() as d:
    revisar(d,'deslealdade','ruptura','propor','Hipótese de teste');r=analisar_texto('Deslealdade.',d)
    assert r['perfis'][0]['mencoes'][0]['estado']=='ambiguo'
    revisar(d,'deslealdade','ruptura','rejeitar','Correção de teste');r=analisar_texto('Deslealdade.',d)
    assert r['perfis'][0]['mencoes'][0]['estado']=='mencao_contextual' and len(r['revisoes_vocabulario'])==2
    revisar(d,'deslealdade','traicao','rejeitar','Correção de teste');assert not analisar_texto('Deslealdade.',d)['perfis'][0]['mencoes']
    revisar(d,'selo azul','conexao','propor','Hipótese de teste');r=analisar_texto('Selo azul.',d);assert r['perfis'][0]['mencoes'][0]['candidatos'][0]['origem']=='pista_usuario'
    assert json.loads(guardar(d,r).read_text(encoding='utf8'))==r
s='Traição.';r=analisar_texto(s);m=r['perfis'][0]['mencoes'][0];assert s[slice(*m['intervalo'])]=='Traição'
try:investigar([dict(id='x',texto='roubo',intervalo=[0,5])],'morte');raise AssertionError('fonte inválida aceita')
except ValueError:pass
print('1000/1000 controles lexicais; escopo, fonte, Unicode, conectores e revisão persistente OK')
