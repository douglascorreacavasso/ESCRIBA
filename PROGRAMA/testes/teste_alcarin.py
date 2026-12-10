"""Controle técnico: fonte de teste latina remapeada, nunca referência linguística."""
import sys,tempfile
from pathlib import Path
from fontTools.ttLib import TTFont
from escriba.alcarin import CODIGOS,MARCAS,verificar,importar_alcarin,mapa_alcarin
from escriba.referencia_fonetica import buscar_referencias
import cv2
def rejeitar(f):
    try: verificar(f)
    except ValueError: return
    raise AssertionError("Fonte incompatível aceita")
with tempfile.TemporaryDirectory() as t:
    p=Path(t); original=Path(sys.argv[1])
    rejeitar(original)
    with TTFont(str(original)) as font:
        cmap=font.getBestCmap()
        # Força mapa privado de controle e nome interno apenas para teste do fluxo.
        for i,cp in enumerate(CODIGOS.values()):
            for sub in font["cmap"].tables:
                if sub.isUnicode() and sub.format in (4,12):
                    sub.cmap[cp]=cmap[65+i]
        for n in font["name"].names:
            if n.nameID in (1,4,6,16):
                n.string="Alcarin Tengwar TESTE SINTETICO".encode(n.getEncoding())
        f=p/"fixture.ttf";font.save(str(f))
        assert verificar(f)["letras_presentes"]==15
        assert verificar(f)["marcas_presentes"]==0
        res=importar_alcarin(p/"refs",f)
        assert len(res["importados"])==30 and not res["recusados"]
        assert len(set(res["importados"]))==30
        im=cv2.imread(str(p/"refs"/(res["importados"][0]+".png")),0)
        matches=buscar_referencias(p/"refs",im)
        assert matches and all(m["pronuncia_confirmada"] is None for m in matches)
        assert importar_alcarin(p/"refs",f)["importados"]==res["importados"]
        for sub in font["cmap"].tables:
            if sub.isUnicode():sub.cmap.pop(0xE000,None)
        f2=p/"incompleta.ttf";font.save(str(f2))
        rejeitar(f2)
    assert len(mapa_alcarin())==30 and len(MARCAS)==10
print("OK: perfil Alcarin, rejeição de família e cmap incompleto, 30 registros, idempotência, hipóteses preservadas; fixture não autêntica.")
