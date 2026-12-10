import tempfile
from pathlib import Path
import cv2,numpy as np
from escriba.referencia_fonetica import *
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp); a=np.full((80,80),255,np.uint8)
    cv2.line(a,(20,10),(20,65),0,3)
    cv2.ellipse(a,(32,30),(12,12),0,270,450,0,3)
    cv2.imwrite(str(p/"a.png"),a)
    for modo in MODOS: cadastrar(p/"refs",p/"a.png","ando",modo,"fixture sintética")
    res=buscar_referencias(p/"refs",255-a)
    assert len(res)==2 and {r["valor"] for r in res}=={"d","nd"}
    assert all(r["pronuncia_confirmada"] is None for r in res)
    for nome in NOMES:
        for modo in MODOS: assert leitura(nome,modo)
    for nome,modo in [("fake","quenya"),("ando","fake")]:
        try: leitura(nome,modo)
        except ValueError: pass
        else: raise AssertionError("Entrada inválida aceita")
    print("OK: referências sintéticas, modos separados, nenhuma pronúncia confirmada")
