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
