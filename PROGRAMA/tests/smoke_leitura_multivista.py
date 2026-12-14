"""Exercita assinatura multivista, associação com dois apoios e conflito."""
import sys,tempfile,zipfile,hashlib,json
from pathlib import Path
import cv2,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.leitura_multivista import descritor,alvos,combinar
from escriba.livro_digital import digest
from escriba.texto_prioritario import investigar_variantes
from escriba.correlacao_textual import caixa
B=[.1,.1,.9,.9];b=caixa(B);sha='1'*64;ident='1:'+sha+':imagem'
m=np.zeros((40,40),np.uint8);cv2.line(m,(10,8),(10,32),255,3);cv2.line(m,(10,32),(30,32),255,3)
ok,buf=cv2.imencode('.png',m);assert ok
r=dict(estado='recuperado_candidato',confirmado=False,fontes=['2'*64,'3'*64],iou_vistas=.95,dimensoes=[40,40],mascara='m.png',pixels_tinta=int((m>0).sum()),sha256_mascara=hashlib.sha256((m>0).astype(np.uint8).tobytes()).hexdigest(),ocorrencia=digest([sha,b])[:24],caixa=B,grupo=None)
c=dict(linhas=[dict(id='L',face_candidata='F',captura=ident,tokens=[None,None],caixas=[B,None])])
meta=dict(faces=[dict(sha256_referencia=sha,face_candidata='F',apoios=[dict(sha256=x,aceito=True) for x in r['fontes']],recuperados=[r])])
with tempfile.TemporaryDirectory() as td:
    p=Path(td)/'m.zip'
    with zipfile.ZipFile(p,'w') as z:z.writestr('m.png',buf.tobytes())
    with zipfile.ZipFile(p) as z:
        d=descritor(z,r);assert len(d)==144
        try:descritor(z,dict(r,sha256_mascara='0'*64))
        except ValueError:pass
        else:raise AssertionError('Máscara alterada aceita')
        caps={}
        for n,f in [('a','F2'),('b','F3')]:
            caps[n]=dict(id=n,face_candidata=f,resultado=dict(descritores=[dict(caixa=B,descritor=d)]))
        rows,cont,erros=alvos(c,meta,z,caps,lambda:False)
        assert len(rows)==1 and cont['descritores']==1 and not erros
    grupos=[dict(id='A',membros=[dict(captura=n,face_candidata=f,caixa=B) for n,f in [('a','F2'),('b','F3')]]),dict(id='C',membros=[])]
    v=investigar_variantes(list(caps.values()),grupos);assert len(v['propostas'])==1 and v['propostas'][0]['grupo_candidato']=='A',v
    prior=dict(grupos=grupos)
    old=json.dumps(c,sort_keys=True)
    _,a,alt,cmp=combinar(c,prior,v['propostas'])
    assert alt['linhas'][0]['tokens']==['A',None] and cmp['acrescimos']==1
    prior['variantes_caligraficas']=dict(propostas=[dict(v['propostas'][0],grupo_candidato='C')])
    _,a,alt,cmp=combinar(c,prior,v['propostas'])
    assert alt['linhas'][0]['tokens']==[None,None] and cmp['conflitos_reabertos']==1
    assert json.dumps(c,sort_keys=True)==old
print('Leitura multivista: assinatura real de máscara sintética, dois apoios, conflitos e isolamento OK')
