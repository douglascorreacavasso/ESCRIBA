"""Importação local de glifos de uma fonte fornecida pelo operador.
Mapeamento explícito: não pressupõe codificação universal de Tengwar.
"""
import json, tempfile, hashlib
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from fontTools.ttLib import TTFont, TTLibError
from .referencia_fonetica import cadastrar, leitura

def inspecionar_fonte(fonte):
    fonte=Path(fonte)
    if fonte.stat().st_size>25_000_000: raise ValueError("Fonte acima de 25 MB")
    try:
        with TTFont(str(fonte),lazy=True) as t:
            cmap=t.getBestCmap() or {}
            nomes=[n.toUnicode() for n in t["name"].names if n.nameID in (1,4,6,16)]
            return {"codigos":{cp for cp,gl in cmap.items() if gl!=".notdef" and t.getGlyphID(gl)!=0},
                    "nomes":sorted(set(nomes))}
    except (TTLibError, KeyError, UnicodeError, OSError) as e:
        raise ValueError("Fonte inválida ou sem tabela de caracteres") from e

def importar(base, fonte, mapa):
    fonte=Path(fonte)
    if fonte.stat().st_size>25_000_000: raise ValueError("Fonte acima de 25 MB")
    if not isinstance(mapa,list) or not 1<=len(mapa)<=500: raise ValueError("Mapa deve conter 1 a 500 registros")
    for r in mapa:
        leitura(r["nome"],r["modo"])
        cp=r["codigo"]
        if type(cp) is not int or not 0<=cp<=0x10ffff or 0xd800<=cp<=0xdfff: raise ValueError("Código inválido")
        if not isinstance(r.get("origem"),str) or not r["origem"].strip(): raise ValueError("Origem obrigatória")
    codigos=inspecionar_fonte(fonte)["codigos"]
    font=ImageFont.truetype(str(fonte),128)
    digest=hashlib.sha256(fonte.read_bytes()).hexdigest()
    # A tabela cmap identifica os códigos realmente disponíveis.
    def render(cp):
        ch=chr(cp)
        box=font.getbbox(ch)
        w,h=box[2]-box[0],box[3]-box[1]
        if not 0<w<=1024 or not 0<h<=1024: raise ValueError("Glifo vazio ou excessivo")
        im=Image.new("L",(w+16,h+16),255)
        ImageDraw.Draw(im).text((8-box[0],8-box[1]),ch,font=font,fill=0)
        if im.getextrema()[0]==255: raise ValueError("Glifo sem tinta")
        return im
    out=[]; recusados=[]
    with tempfile.TemporaryDirectory() as tmp:
        for r in mapa:
            try:
                if r["codigo"] not in codigos: raise ValueError("Código ausente no cmap")
                im=render(r["codigo"])
                path=Path(tmp)/"glifo.png";im.save(path)
                origem=f'{r["origem"]} | SHA256={digest} | U+{r["codigo"]:04X}'
                out.append(cadastrar(base,path,r["nome"],r["modo"],origem))
            except ValueError as e: recusados.append({"registro":r,"motivo":str(e)})
    return {"importados":out,"recusados":recusados,"pronuncia_confirmada":None}

def ler_mapa(path):
    path=Path(path)
    if path.stat().st_size>500_000: raise ValueError("Mapa muito grande")
    return json.loads(path.read_text(encoding="utf-8"))
