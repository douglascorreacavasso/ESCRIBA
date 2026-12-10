import cv2,numpy as np,tempfile,json
from pathlib import Path
from escriba.narrativas import detectar_serie,extrair_eventos,investigar,guardar

def imagem(n):
    a=np.full((200,800,3),230,np.uint8)
    for x in np.linspace(45,755,n).astype(int):
        cv2.ellipse(a,(x,52),(15,31),0,0,360,(25,25,25),4)
        cv2.line(a,(x,24),(x,81),(25,25,25),3)
        cv2.line(a,(x-8,115),(x+8,155),(25,25,25),3)
    return a
text='O rei desejava ouro. Uma tempestade de ouro cobriu o reino. Os vizinhos invadiram. Atacaram o reino. O povo o culpou. A família tentou roubá-lo. O filho o traiu. O filho foi morto. A esposa o matou.'
marco='Uma tempestade de ouro cobriu o reino.'
for i in range(2,10):
    a=imagem(i); old=a.copy();r=detectar_serie(a,[0,0,1,1],i);assert len(r['itens'])==i,r
    assert np.array_equal(a,old)
    assert detectar_serie(a,[0,0,1,1],i+1)['itens']==[]
    for x,y in zip(r['itens'],r['itens'][1:]):assert x['legenda'][2]<=y['legenda'][0]
r=investigar(imagem(7),[0,0,1,1],7,text,marco,ordem='esquerda_direita');e=r['narrativa']['eventos']; post=[x for x in e if x['fase']=='apos_marco'];assert len(post)==7
assert all('desejo' not in x['conceitos'] for x in post)
assert all(text[x['intervalo'][0]:x['intervalo'][1]]==x['texto'] for x in e)
assert all(x['significado'] is None and x['pronuncia'] is None for x in r['serie']['itens'])
assert r['serie']['itens'][0]['janela_ordinal_condicional']==[post[0]['id']]
q=investigar(imagem(7),[0,0,1,1],7,text,marco,ordem='direita_esquerda');assert q['serie']['itens'][0]['janela_ordinal_condicional']==[post[-1]['id']]
assert extrair_eventos(text+' '+marco,marco)['estado_marco']=='ausente_ou_ambiguo'
assert all(x['fase']=='indeterminada' for x in extrair_eventos(text,'ausente')['eventos'])
with tempfile.TemporaryDirectory() as d:
    p=guardar(d,r,{'pagina':'p1'});q=guardar(d,r,{'pagina':'p1'});assert p!=q and json.loads(p.read_text())['associacoes_confirmadas']==[]
print('OK: oito tamanhos de série, divergências de quantidade, limites de legenda, fonte intacta, ordem, marco ambíguo, persistência')

r=investigar(imagem(7),[0,0,1,1],7,text+' Ela disse que o amava.',marco,ordem='esquerda_direita',somente_males=True,pistas='Último talvez traição');assert r['total_eventos_candidatos']==7 and r['pistas_usuario']=='Último talvez traição'
assert not r['narrativa']['eventos'][-1]['mal_candidato']
