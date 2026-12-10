import sys,tempfile,shutil,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.ocr_local import idiomas,reconhecer,traduzir,registrar
from PIL import Image,ImageDraw,ImageFont
with tempfile.TemporaryDirectory() as d:
    p=Path(d); assert traduzir("texto","pt")=="texto"
    a=registrar(p,{"texto":"teste"}); b=registrar(p,{"texto":"teste"})
    assert a!=b and json.loads(a.read_text())["texto"]=="teste"
    if shutil.which("tesseract") and "eng" in idiomas():
        im=Image.new("RGB",(1000,160),"white")
        font=ImageFont.truetype("DejaVuSans.ttf",48)
        ImageDraw.Draw(im).text((25,30),"HELLO WORLD 123",font=font,fill="black")
        im.save(p/"test.png")
        r=reconhecer(p/"test.png","eng",7)
        assert "HELLO WORLD 123" in r["texto"],r
        print("OCR real:",r["texto"])
    else: print("OCR não executado: dependência ausente")
print("OK")
