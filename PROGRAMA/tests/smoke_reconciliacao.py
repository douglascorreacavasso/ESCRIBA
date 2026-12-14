"""Smoke test de reconciliacao usando imagens sinteticas com verdade conhecida."""
import sys,tempfile,json
from pathlib import Path
import cv2,numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.reconciliacao_automatica import reconciliar,perfil,medir

def pagina(seed):
    rng=np.random.default_rng(seed)
    a=np.full((650,480,3),235,np.uint8)
    for i in range(110):
        x,y=map(int,rng.integers([20,20],[445,620]))
        cv2.putText(a,chr(65+int(rng.integers(26))),(x,y),cv2.FONT_HERSHEY_SIMPLEX,float(rng.uniform(.35,.85)),(20,30,40),int(rng.integers(1,3)),cv2.LINE_AA)
        cv2.line(a,(x,y),(x+int(rng.integers(-12,13)),y+int(rng.integers(3,18))),(40,40,40),1)
    return a

with tempfile.TemporaryDirectory() as td:
    p=Path(td);a=pagina(52);b=pagina(99)
    M=cv2.getRotationMatrix2D((240,325),2.,.98)
    v=cv2.warpAffine(a,M,(480,650),borderValue=(235,235,235))
    for nome,im in [('a.png',a),('b.png',b),('vista.png',v),('detalhe.png',a[100:530,65:410])]:
        assert cv2.imwrite(str(p/nome),im)
    (p/'duplicada.png').write_bytes((p/'a.png').read_bytes())
    x=medir(perfil(p/'a.png'),perfil(p/'vista.png'))
    y=medir(perfil(p/'a.png'),perfil(p/'b.png'))
    z=medir(perfil(p/'a.png'),perfil(p/'detalhe.png'))
    assert x['estado']=='vista_equivalente',x
    assert y['estado']=='insuficiente',y
    assert z['estado']=='detalhe_candidato',z
    r=reconciliar(p)
    assert r['capturas']==4 and len(r['duplicatas_exatas'])==1,r
    assert r['faces_confirmadas']==0 and r['pares_medidos']==r['pares_planejados'],r
    assert any(len(g['vistas'])>=2 for g in r['grupos']),r
    r2=reconciliar(p)
    assert r2['perfis_retomados']==4 and r2['pares_retomados']==r2['pares_medidos'],r2
    assert r2['grupos_candidatos']==r['grupos_candidatos']
    print(json.dumps(dict(vista=x,controle=y,detalhe=z,capturas=r['capturas'],grupos=r['grupos_candidatos'],pares=r['pares_medidos'],retomadas=r2['pares_retomados'],perfis_retomados=r2['perfis_retomados']),ensure_ascii=False))

# O modo intensivo não depende da busca aproximada para cobertura.
from escriba import reconciliacao_automatica as ra
pp,n=ra.plano_pares(5,[(0,4),(0,4),(1,3)],True)
pp=list(pp);assert n==10 and len(pp)==len(set(pp))==10 and pp[:2]==[(0,4),(1,3)]
with tempfile.TemporaryDirectory() as td:
    p=Path(td)
    for i in range(4):assert cv2.imwrite(str(p/f'{i}.png'),pagina(i+10))
    orig=ra.candidatos;ra.candidatos=lambda *a:[]
    try:
        r=ra.reconciliar(p,exaustiva=True)
        assert r['pares_possiveis']==r['pares_medidos']==r['pares_novos']==6 and r['percentual_pares']==100,r
        assert r['pares_prioritarios']==0 and r['faces_confirmadas']==0
        r2=ra.reconciliar(p,exaustiva=True)
        assert r2['pares_retomados']==6 and r2['pares_novos']==0 and not r2['inventario_delta']['ausentes'],r2
        old=(p/'_ESCRIBA_RETROATIVO'/'RECONCILIACAO_FACES.json').read_bytes()
        # Pausar dentro da comparação deve manter o relatório consolidado.
        stop=[False]
        def progresso(s):
            if '6 pares planejados' in s:stop[0]=True
        r3=ra.reconciliar(p,lambda:stop[0],progresso,exaustiva=True)
        assert r3['estado']=='pausado' and (p/'_ESCRIBA_RETROATIVO'/'RECONCILIACAO_FACES.json').read_bytes()==old
        (p/'3.png').unlink();r4=ra.reconciliar(p,exaustiva=True)
        assert len(r4['inventario_delta']['ausentes'])==1 and r4['pares_medidos']==3
    finally:ra.candidatos=orig
print('Busca exaustiva, prioridade, retomada, pausa e inventário: OK')

# Segunda passagem independente no cache, sem promover confirmação física.
with tempfile.TemporaryDirectory() as td:
    p=Path(td)
    for i in range(2):assert cv2.imwrite(str(p/f'{i}.png'),pagina(i+100))
    orig,med,inv=ra.candidatos,ra.medir,ra.medir_inverso
    ra.candidatos=lambda *a:[(0,1)]
    ra.medir=lambda *a:dict(estado='insuficiente')
    ra.medir_inverso=lambda *a:dict(estado='vista_equivalente',metodo='sift_direcao_inversa',cobertura_a=.9,cobertura_b=.9)
    try:
        r=ra.reconciliar(p,exaustiva=True)
        assert r['alternativa_inversa']['recuperados']==1 and r['alternativa_inversa']['novos']==1 and r['grupos_candidatos']==1,r
        assert r['faces_confirmadas']==0 and r['pares_medidos']==1
        r2=ra.reconciliar(p,exaustiva=True)
        assert r2['alternativa_inversa']['retomados']==1 and r2['pares_retomados']==1,r2
        ra.medir_inverso=inv;ra.medir=lambda *a:dict(estado='detalhe_candidato',cobertura_a=.2,cobertura_b=.9)
        t=ra.medir_inverso(None,None);assert t['cobertura_a']==.9 and t['cobertura_b']==.2
    finally:ra.candidatos,ra.medir,ra.medir_inverso=orig,med,inv
print('Segunda passagem direcional: seleção, cache e orientação OK')

# Visão real com imagens sintéticas e rotação forte; SIFT simulado apenas na integração.
with tempfile.TemporaryDirectory() as td:
    p=Path(td);a=pagina(712);b=pagina(999)
    assert cv2.imwrite(str(p/'a.png'),a)
    assert cv2.imwrite(str(p/'b.png'),cv2.rotate(a,cv2.ROTATE_90_CLOCKWISE))
    assert cv2.imwrite(str(p/'c.png'),b)
    ps=[perfil(p/n) for n in ('a.png','b.png','c.png')]
    os=[ra.perfil_orb(x) for x in ps]
    x=ra.medir_orb(ps[0],ps[1],os[0],os[1]);y=ra.medir_orb(ps[0],ps[2],os[0],os[2])
    assert x['estado']=='vista_equivalente',x
    assert y['estado']=='insuficiente',y
    pares,n=ra.plano_orb(ps,[],[]);assert (0,1) in pares and n==3
    orig,med,inv=ra.candidatos,ra.medir,ra.medir_inverso
    ra.candidatos=lambda *a:[]
    ra.medir=lambda *a:dict(estado='insuficiente')
    ra.medir_inverso=ra.medir
    try:
        r=ra.reconciliar(p,exaustiva=True);assert r['alternativa_orb']['recuperados']>=1,r
        assert r['faces_confirmadas']==0 and any(v.get('metodo')=='orb_reciproco' for v in r['links'])
        r2=ra.reconciliar(p,exaustiva=True)
        assert r2['alternativa_orb']['retomados']==r['alternativa_orb']['medidos'] and r2['alternativa_orb']['novos']==0,r2
    finally:ra.candidatos,ra.medir,ra.medir_inverso=orig,med,inv
print('ORB: rotação de 90 graus, controle negativo, recuperação e cache OK')
