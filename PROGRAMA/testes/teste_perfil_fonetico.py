import cv2,numpy as np, tempfile, json
from pathlib import Path
from escriba.perfil_fonetico import geometria,analisar,comparar,investigar,guardar
cv2.setNumThreads(1)
# Horizontal, vertical, diagonal, loop, branch and disconnected dots.
m=np.zeros((48,48),np.uint8);m[24,7:41]=1
h=geometria(m);v=geometria(m.T)
assert h['extremidades']==v['extremidades']==2
assert h['orientacao_axial']==[1.,0.,0.,0.] and v['orientacao_axial']==[0.,0.,1.,0.]
loop=np.zeros_like(m);cv2.circle(loop,(24,24),12,1,1)
assert geometria(loop)['lacunas']==1
branch=m.copy();branch[8:25,24]=1
assert geometria(branch)['juncoes']==1 and geometria(branch)['extremidades']==3
# deterministic independent geometry, varying lengths and positions.
rng=np.random.default_rng(8708)
for _ in range(1000):
    side=int(rng.integers(12,49));length=int(rng.integers(3,side-2));x=int(rng.integers(1,side-length));y=int(rng.integers(1,side-1))
    a=np.zeros((side,side),np.uint8);a[y,x:x+length]=1
    g=geometria(a);assert g['pixels_esqueleto']==length and g['extremidades']==2 and g['juncoes']==0
    assert g['orientacao_axial']==[1.,0.,0.,0.] and g['pronuncia'] is None and g['ordem_tracado'] is None
    z=geometria(a.T);assert z['orientacao_axial']==[0.,0.,1.,0.] and z['extremidades']==2
# photograph-like inputs and complete persistence.
im=np.full((100,100,3),240,np.uint8);cv2.line(im,(48,45),(48,75),(15,15,15),4);cv2.circle(im,(48,28),3,(15,15,15),-1)
orig=im.copy();r=analisar(im);assert np.array_equal(im,orig);assert r['pronuncia'] is None and r['significado'] is None
assert any(m['lado']=='superior' for m in r['marcas_posicionais']);assert comparar(r,r)['distancia']==0
assert analisar(np.full_like(im,240))['pronuncia'] is None
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)/'img.png';cv2.imwrite(str(p),im)
    rr=investigar(p,[{'id':'a','legenda':[0,0,1,1]}]);assert rr['inscricoes'][0]['caixa_pixel']==[0,0,100,100]
    f=guardar(tmp,rr);assert json.loads(f.read_text())==rr
print('1000 cenários horizontais/verticais, topologia, preservação, marcas e persistência aprovados')
from escriba.perfil_fonetico import cruzar_rastreio
from escriba.referencia_fonetica import cadastrar,MODOS
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)/'src.png';q=Path(tmp)/'dest.png';cv2.imwrite(str(p),im);cv2.imwrite(str(q),im)
    a=investigar(p,[{'id':'a','legenda':[0,0,1,1]}]);sha=a['origem_sha256']
    rast={'origem_sha256':sha,'inscricoes':[{'id':'a','caixa_origem':[0,0,1,1],'ocorrencias':[{'pagina':'q','sha256':sha,'caixa':[0,0,1,1]},{'pagina':'q','sha256':'invalid','caixa':[0,0,1,1]}]}]}
    out=cruzar_rastreio(a,rast,{'q':q});assert len(out['contraste_janelas'])==len(out['erros'])==1
    assert out['contraste_janelas'][0]['comparacao']['distancia']==0
    try:cruzar_rastreio(a,dict(rast,origem_sha256='outro'),{'q':q})
    except ValueError:pass
    else:raise AssertionError('Origem incompatível aceita')
    # Synthetic references only, exercise whole inscription and separate modes.
    for modo in MODOS:cadastrar(Path(tmp)/'refs',p,'ando',modo,'controle sintético')
    f=analisar(im,Path(tmp)/'refs');assert f['pronuncia'] is None and f['significado'] is None
    assert f['estado_referencias']=='candidatos_visuais' and {r['valor'] for r in f['referencias']}=={'d','nd'}
print('Cruzamento por hash e integração de referência por modo aprovados')
