"""OCR e tradução local; nenhum instalador ou download automático."""
import csv, io, shutil, subprocess, uuid, time
from pathlib import Path
from .laboratorio import save

def executar(args, timeout=120):
    exe=shutil.which("tesseract")
    if not exe: raise RuntimeError("Instale o Tesseract e configure PATH manualmente.")
    p=subprocess.run([exe,*args],capture_output=True,encoding="utf8",errors="replace",timeout=timeout)
    if p.returncode: raise RuntimeError(p.stderr.strip() or "Falha no OCR")
    return p.stdout

def idiomas():
    return executar(["--list-langs"],15).splitlines()[1:]

def reconhecer(path, lingua, psm=3):
    if any(x not in idiomas() for x in lingua.split("+")): raise ValueError("Pacote OCR não instalado.")
    if psm not in (3,6,7,11): raise ValueError("Modo inválido")
    raw=executar([str(path),"stdout","-l",lingua,"--psm",str(psm),"tsv"])
    words=[]
    for row in csv.DictReader(io.StringIO(raw),delimiter="\t"):
        if row.get("text","").strip() and row.get("level")=="5":
            words.append(dict(texto=row["text"],confianca=float(row["conf"]),caixa=[int(row[k]) for k in ("left","top","width","height")],linha=[int(row[k]) for k in ("page_num","block_num","par_num","line_num")]))
    lines={}
    for w in words: lines.setdefault(tuple(w["linha"]),[]).append(w["texto"])
    return dict(texto="\n".join(" ".join(v) for v in lines.values()),palavras=words,idioma=lingua,estado="ocr_nao_revisado")

def traduzir(texto, origem):
    if origem=="pt": return texto
    try:
        from argostranslate import translate
    except ImportError: raise RuntimeError("Argos Translate não instalado. Instale manualmente, sem download automático pelo Escriba.")
    langs=translate.get_installed_languages()
    a=next((x for x in langs if x.code==origem),None)
    b=next((x for x in langs if x.code=="pt"),None)
    if not a or not b: raise RuntimeError("Pacotes locais de origem e português indisponíveis.")
    t=a.get_translation(b)
    if t is None: raise RuntimeError("Rota de tradução local indisponível.")
    return t.translate(texto)

def registrar(pasta, resultado):
    pasta=Path(pasta)/"ocr"; pasta.mkdir(exist_ok=True)
    path=pasta/(uuid.uuid4().hex+".json")
    save(path,{**resultado,"data":time.time()})
    return path
