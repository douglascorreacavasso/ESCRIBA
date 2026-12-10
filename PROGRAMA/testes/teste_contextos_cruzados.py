from escriba.contextos_cruzados import investigar,registrar,carregar,fisher
from tempfile import TemporaryDirectory
from random import Random
import math
sha=lambda i:f'{i:064x}'
k=sha(1000)
l={'origem_sha256':sha(0),'inscricoes':[{'id':'S01','chave':k,'conceitos':[{'conceito':'ouro'}]}],'ocorrencias_parciais':[{'origem':k,'sha256':sha(1)}]}
def foto(p,i):return ('foto',dict(pagina=str(p),sha256=sha(i),nota='teste'))
def tema(p,v):return ('tema',dict(pagina=str(p),conceito='ouro',estado=v,nota='teste'))
def ocorr(p,v):return ('ocorrencia',dict(pagina=str(p),inscricao=k,estado=v,nota='teste',sha256=sha(p),caixa=[0,0,1,1]))
rng=Random(87)
for i in range(1000):
    ev=[foto(0,0),foto(0,101),tema(0,'presente'),ocorr(0,'presente_revisado')]; counts=[0]*4
    for p in range(1,9):
        t=rng.choice(['presente','ausente','desconhecido']);o=rng.choice(['presente_revisado','ausente_revisado','incerto']);ev += [foto(p,p),foto(p,p+200),tema(p,t),ocorr(p,o)]
        if t!='desconhecido' and o!='incerto':counts[(0 if t=='presente' else 2)+(o=='ausente_revisado')]+=1
    r=investigar(l,ev);a=r['resultados'][0];assert a['contagens']==counts;assert r['paginas_logicas']==9 and r['fotos']==18;assert a['significado'] is None;assert r['links'][0]['candidatos'][0]['usada_como_presenca'] is False
    x,y,z,w=counts
    if x+y>=2 and z+w>=2:assert math.isclose(a['contraste'],x/(x+y)-z/(z+w)) and 0<=a['p_descritivo']<=1
    else:assert a['contraste'] is None
assert abs(fisher(2,0,0,2)-1/6)<1e-12
assert investigar(l,[foto(1,1),tema(1,'presente'),ocorr(1,'presente_revisado')])['resultados'][0]['contagens']==[0,0,0,0]
with TemporaryDirectory() as p:
    registrar(p,*foto(0,0));registrar(p,*foto(1,1));registrar(p,*tema(1,'presente'));registrar(p,*tema(1,'desconhecido'))
    try:registrar(p,*foto(2,1));raise AssertionError('duplicata aceita')
    except ValueError:pass
    assert len(carregar(p))==4
    assert investigar(l,carregar(p))['resultados'][0]['grupos']['tema_desconhecido']==['1']
print('1000 cenários aleatórios de contraste, deduplicação lógica, exclusão da origem e desconhecidos; persistência aprovada')
