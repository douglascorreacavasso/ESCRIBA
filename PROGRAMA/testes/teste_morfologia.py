import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tempfile
from pathlib import Path
import cv2,numpy as np
from escriba.morfologia import descrever,analisar_pagina,pista_fonetica
from escriba.laboratorio import Laboratorio,save
a=np.full((70,70),255,np.uint8)
cv2.circle(a,(30,35),15,0,3);cv2.circle(a,(60,8),3,0,-1)
d=descrever(a)
assert len(d['componentes'])==2 and d['lacunas']==1
assert descrever(np.full((20,20),255,np.uint8)) is None
with tempfile.TemporaryDirectory() as t:
    lab=Laboratorio(t);b=lab.novo('teste');p='p_test';folder=lab.base/b/p;folder.mkdir()
    cv2.imwrite(str(folder/'a.png'),a)
    save(folder/'simbolos.json',{'simbolos':[{'id':'a','arquivo':'a.png'},{'id':'b','arquivo':'a.png'}]})
    r=analisar_pagina(lab,b,p)
    assert len(r['glifos'])==2 and r['total_componentes_classificados']==4
    assert r==analisar_pagina(lab,b,p)
    l=lab.livro(b);l['grupos']['G1']={};save(lab.base/b/'livro.json',l)
    assert pista_fonetica(lab,b,'G1','ka',.2)['estado']=='experimental'
    try:pista_fonetica(lab,b,'G1','ka',1)
    except ValueError:pass
    else:raise AssertionError('peso inválido aceito')
print('M3B OK')
