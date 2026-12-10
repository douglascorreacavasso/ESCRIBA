
"""Regiões de evidência independentes do dicionário, com origem e hipóteses."""
import hashlib,json,base64,io,math,uuid
from pathlib import Path
from PIL import Image
from .laboratorio import save

def regiao(path,pagina,caixa,classe,observacao):
    path=Path(path);raw=path.read_bytes();sha=hashlib.sha256(raw).hexdigest()
    if len(caixa)!=4 or not all(math.isfinite(v) for v in caixa):raise ValueError("Caixa inválida")
    x,y,X,Y=caixa
    if not (0<=x<X<=1 and 0<=y<Y<=1):raise ValueError("Caixa inválida")
    with Image.open(io.BytesIO(raw)) as im:
        if im.width*im.height>25_000_000:raise ValueError("Imagem grande demais")
        b=(round(x*im.width),round(y*im.height),round(X*im.width),round(Y*im.height))
        if min(b[2]-b[0],b[3]-b[1])<3:raise ValueError("Caixa pequena")
        crop=im.crop(b).convert("RGB");crop.thumbnail((480,480));out=io.BytesIO();crop.save(out,format="PNG")
    ident=hashlib.sha256((sha+json.dumps(caixa)).encode()).hexdigest()[:24]
    return dict(id=ident,pagina=str(pagina),arquivo=path.name,sha256=sha,caixa=list(caixa),classe=classe,observacao=observacao,miniatura=base64.b64encode(out.getvalue()).decode(),estado="candidato",significado=None,pronuncia=None)

def validar(d):
    if d.get("schema")!=1 or not isinstance(d.get("regioes"),list) or len(d["regioes"])>1000:raise ValueError("Formato inválido")
    ids=set()
    for r in d["regioes"]:
        if r["id"] in ids:raise ValueError("Região duplicada")
        ids.add(r["id"]);x,y,X,Y=r["caixa"]
        if not (0<=x<X<=1 and 0<=y<Y<=1):raise ValueError("Caixa inválida")
        if r.get("significado") is not None or r.get("pronuncia") is not None or r.get("estado")!="candidato":raise ValueError("Leitura não validada")
        if len(r["sha256"])!=64 or any(c not in "0123456789abcdef" for c in r["sha256"]):raise ValueError("SHA inválido")
        if len(r["miniatura"])>2_000_000:raise ValueError("Miniatura grande")
        with Image.open(io.BytesIO(base64.b64decode(r["miniatura"],validate=True))) as im:
            if im.format!="PNG" or max(im.size)>480:raise ValueError("Miniatura inválida")
            im.verify()
    for h in d.get("relacoes",[]):
        if not h["regioes"] or not set(h["regioes"])<=ids or h.get("estado")!="hipotese":raise ValueError("Relação inválida")
    return d

def importar(path,pasta):
    path=Path(path)
    if path.stat().st_size>60_000_000:raise ValueError("Atlas grande demais")
    raw=path.read_bytes();d=validar(json.loads(raw))
    p=Path(pasta)/("evidencias_"+hashlib.sha256(raw).hexdigest()[:24]+".json")
    if not p.exists():save(p,d)
    return p,d

def anotar(pasta,atlas,ident,texto):
    if ident not in {r["id"] for r in atlas["regioes"]}:raise ValueError("Região ausente")
    if not texto.strip() or len(texto)>4000:raise ValueError("Anotação inválida")
    p=Path(pasta)/("nota_evidencia_"+uuid.uuid4().hex+".json")
    save(p,dict(regiao=ident,hipotese=texto,estado="hipotese_usuario"))
    return p
