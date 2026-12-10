import tempfile,sys
from pathlib import Path
from escriba.importacao_glifos import importar
from escriba.referencia_fonetica import buscar_referencias
import cv2
# Fonte de teste fornecida por argumento, não distribuída.
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)
    mapa=[{"nome":"ando","modo":m,"codigo":65,"origem":"fixture latina, NÃO Tengwar"} for m in ("quenya","sindarin_tehtar")]
    r=importar(p,sys.argv[1],mapa+[{"nome":"ando","modo":"quenya","codigo":0x10ffff,"origem":"controle negativo"}])
    assert len(r["importados"])==2 and len(r["recusados"])==1
    im=cv2.imread(str(p/(r["importados"][0]+".png")),0)
    res=buscar_referencias(p,im)
    assert {x["valor"] for x in res}=={"d","nd"}
    assert all(x["pronuncia_confirmada"] is None for x in res)
    for cp in (-1,0xd800,0x110000,True):
        try: importar(p,sys.argv[1],[dict(mapa[0],codigo=cp)])
        except ValueError: pass
        else: raise AssertionError("Código inválido")
print("OK: importação local, controle negativo, modos e validação")
