"""Referências explícitas por modo; comparação visual não confirma leitura."""
from pathlib import Path
import json, hashlib
import cv2
from .comparacao_atlas import perfil, comparar
from .laboratorio import save
NOMES=("tinco","parma","calma","quesse","ando","umbar","anga","ungwe","numen","malta","romen","lambe","silme","silme_nuquerna","hyarmen")
MODOS={"quenya":("t","p","k","kw","nd","mb","ng","ngw","n","m","r","l","s","s","h"),
       "sindarin_tehtar":("t","p","ch","k","d","b","j","g","n","m","r","l","s","s","h")}
FONTE="https://www.tecendil.com/tengwar-handbook/"
FONTES={"quenya":"https://at.boktypografen.se/teng_quenya.htm","sindarin_tehtar":"https://cdn.matt3o.com/uploads/files/TengwarHelp.pdf#page=14"}
def leitura(nome,modo):
    if nome not in NOMES or modo not in MODOS: raise ValueError("Referência ou modo não cadastrado")
    return MODOS[modo][NOMES.index(nome)]
def cadastrar(base,arquivo,nome,modo,fonte):
    valor=leitura(nome,modo)
    if not fonte.strip(): raise ValueError("Informe a origem da imagem de referência")
    if Path(arquivo).stat().st_size>10_000_000: raise ValueError("Imagem muito grande")
    raw=Path(arquivo).read_bytes()
    if len(raw)>10_000_000: raise ValueError("Imagem muito grande")
    import numpy as np
    img=cv2.imdecode(np.frombuffer(raw,dtype=np.uint8),cv2.IMREAD_GRAYSCALE)
    if img is None or img.size>4_000_000: raise ValueError("Imagem inválida ou muito grande")
    _,m=cv2.threshold(img,0,255,cv2.THRESH_BINARY_INV+cv2.THRESH_OTSU)
    if m.mean()>127: raise ValueError("Use um glifo escuro isolado sobre fundo claro")
    perfil(m)
    base=Path(base);base.mkdir(parents=True,exist_ok=True)
    ident=hashlib.sha256(raw+repr((nome,modo,fonte)).encode()).hexdigest()
    if not cv2.imwrite(str(base/(ident+".png")),m): raise OSError("Falha ao gravar referência")
    save(base/(ident+".json"),{"id":ident,"nome":nome,"modo":modo,"valor":valor,"fonte_imagem":fonte,"fonte_leitura":FONTES[modo]})
    return ident
def buscar_referencias(base,mask,limiar=1.25):
    if not 0<=limiar<=2.5: raise ValueError("Limiar inválido")
    a=perfil(mask); out=[]
    for f in sorted(Path(base).glob("*.json")):
        r=json.loads(f.read_text(encoding="utf-8"))
        m=cv2.imread(str(f.with_suffix(".png")),0)
        if m is None: continue
        try: d=comparar(a,perfil(m))
        except ValueError: continue
        if d is not None and d<=limiar:
            out.append({**r,"distancia":d,"estado":"hipotese_visual","pronuncia_confirmada":None})
    return sorted(out,key=lambda r:(r["distancia"],r["id"]))[:12]
