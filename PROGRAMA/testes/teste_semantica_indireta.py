import random, json, tempfile
from escriba.semantica_indireta import analisar_evento, complementar
from escriba.alinhamento_narrativo import investigar, guardar
rng=random.Random(873)
for i in range(1000):
    rel=rng.choice(['Sua mulher','Sua esposa','Seu marido','Seu filho','Sua filha','Seu amigo'])
    verb=rng.choice(['matou','assassinou','roubou','furtou','atacou'])
    obj=rng.choice(['o','a']); motivo=rng.choice(['para ficar com','para obter','para herdar','por interesse'])
    bens=rng.choice(['o ouro','a fortuna','o cofre','o dinheiro','a herança','os bens'])
    modo=i%5
    if modo==0: txt=f'{rel} {obj} {verb} {motivo} {bens}'
    elif modo==1: txt=f'{rel} não {obj} {verb} {motivo} {bens}'
    elif modo==2: txt=f'Talvez {rel.lower()} {obj} {verb} {motivo} {bens}'
    elif modo==3: txt=f'{rel} {verb} um desconhecido {motivo} {bens}'
    else: txt=f'{rel} {obj} {verb} por acidente'
    off=rng.randrange(10000)
    e=dict(id='e',texto=txt,intervalo=[off,off+len(txt)],conceitos=[],fase='apos_marco')
    r=analisar_evento(e); cs={x['conceito'] for x in r['inferencias']}
    assert ('traicao' in cs)==(modo==0),(txt,r)
    assert ('interesse_material' in cs)==(modo in (0,3)),(txt,r)
    assert r['significado'] is None and r['pronuncia'] is None and e['conceitos']==[]
    for x in r['inferencias']:
        for y in x['evidencias']:
            a,b=y['intervalo']; assert txt[a-off:b-off]==y['texto']
print('1000/1000 casos controlados: 200 positivos, 800 negativos para traição; escopo, motivo, vínculo e offsets')
# Pista contextual não remove arranjos, não vira significado e preserva literal.
txt='Sua mulher o matou para ficar com o cofre'
r={'serie':{'itens':[{'id':str(i),'posicao_visual':i,'figura':[.1,.1,.2,.2],'legenda':[.1,.2,.2,.3]} for i in range(3)]},'narrativa':{'eventos':[{'id':'a','fase':'apos_marco','mal_candidato':True,'intervalo':[0,5],'conceitos':['roubo']},{'id':'b','fase':'apos_marco','mal_candidato':True,'intervalo':[6,6+len(txt)],'texto':txt,'conceitos':['morte']}]}}
o=investigar(r,pista_final='traicao');assert all(x['compativeis_literalmente']==0 for x in o['pista_final_diagnostico']['cenarios']);assert sum(x['compativeis_por_inferencia'] for x in o['semantica_indireta']['diagnostico_pista'])==8
assert all(x['significado'] is None for x in o['inscricoes']);assert o['eventos'][1]['conceitos']==['morte']
with tempfile.TemporaryDirectory() as d:
    f=guardar(d,o); assert json.loads(f.read_text(encoding='utf8'))==o
print('Integração narrativa e persistência OK')
