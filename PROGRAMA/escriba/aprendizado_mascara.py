"""Aprendizado local por frequências de erro em páginas explicitamente revisadas.
Não altera a máscara automaticamente nem infere significado de glifos.
"""
import hashlib
import json
from pathlib import Path
import cv2
import numpy as np
from .laboratorio import save
from .integridade_revisao import conferir_revisao, aprovacao_valida

N = 2 * 8 * 8 * 8


def digest(a):
    a = np.ascontiguousarray(a)
    return hashlib.sha256(str(a.shape).encode()+a.tobytes()).hexdigest()


def carregar(pasta):
    pasta = Path(pasta)
    f = cv2.imread(str(pasta/"folha.png"),0)
    b = cv2.imread(str(pasta/"tinta.png"),0)
    a = cv2.imread(str(pasta/"mascara_revisada.png"),0)
    if any(x is None for x in (f,b,a)) or not f.shape == b.shape == a.shape:
        raise ValueError("Imagens de revisão ausentes ou desalinhadas")
    base, revisada = (b<255).astype(np.uint8), (a<255).astype(np.uint8)
    dados=json.loads((pasta/"revisao_mascara.json").read_text(encoding="utf8"))
    conferir_revisao(base,revisada,dados)
    return f, base, revisada


def chaves(f,b):
    if f.ndim != 2 or f.shape != b.shape:
        raise ValueError("Imagem e máscara desalinhadas")
    g = f.astype(np.float32)
    contraste = cv2.GaussianBlur(g,(0,0),3)-g
    densidade = cv2.boxFilter(b.astype(np.float32),-1,(7,7))
    # Classe original, luminosidade, contraste e densidade de tinta.
    l = np.clip(g.astype(np.int32)//32,0,7)
    c = np.clip(np.floor((contraste+32)/8).astype(np.int32),0,7)
    d = np.clip((densidade*8).astype(np.int32),0,7)
    return ((b.astype(np.int32)*8+l)*8+c)*8+d


def aprovar(pasta):
    f,b,a = carregar(pasta)
    rev = Path(pasta)/"revisao_mascara.json"
    dados = dict(versao=1, folha=digest(f), base=digest(b), revisada=digest(a),
                 revisao=hashlib.sha256(rev.read_bytes()).hexdigest(),
                 escopo="pagina_inteira", aprovado=True)
    save(Path(pasta)/"aprendizado_aprovacao.json",dados)


def exemplo(pasta):
    pasta=Path(pasta)
    f,b,a=carregar(pasta)
    d=json.loads((pasta/"aprendizado_aprovacao.json").read_text(encoding="utf8"))
    if not aprovacao_valida(d):
        raise ValueError("Página não aprovada")
    if (d.get("folha"),d.get("base"),d.get("revisada"),d.get("revisao")) != (
        digest(f),digest(b),digest(a),hashlib.sha256((pasta/"revisao_mascara.json").read_bytes()).hexdigest()):
        raise ValueError("Revisão alterada após aprovação")
    k=chaves(f,b).ravel()
    erro=(a!=b).ravel()
    return d, np.bincount(k,minlength=N), np.bincount(k[erro],minlength=N)


def aprender(livro, alvo):
    total=np.zeros(N,dtype=np.int64)
    erros=total.copy()
    apoio=total.copy()
    vistos=set()
    paginas=0
    livro=Path(livro).resolve()
    alvo=Path(alvo).resolve()
    if alvo.parent!=livro:
        raise ValueError("Página alvo fora do livro")
    f0=cv2.imread(str(alvo/"folha.png"),0)
    b0=cv2.imread(str(alvo/"tinta.png"),0)
    if f0 is None or b0 is None or f0.shape!=b0.shape:
        raise ValueError("Página alvo inválida")
    alvo_f,alvo_b=digest(f0),digest((b0<255).astype(np.uint8))
    for p in sorted(Path(livro).glob("p_*")):
        if p.resolve().parent!=livro or p.resolve()==alvo or not (p/"aprendizado_aprovacao.json").is_file():
            continue
        try:
            d,t,e=exemplo(p)
        except (ValueError,OSError,KeyError,TypeError):
            continue
        if d["folha"]==alvo_f or d["base"]==alvo_b or d["folha"] in vistos or d["base"] in vistos:
            continue
        vistos.update((d["folha"],d["base"]))
        paginas+=1
        total+=t
        erros+=e
        apoio+=(t>=30)&(e>=10)&(e/np.maximum(t,1)>=.8)
    return total,erros,apoio,paginas


def sugerir(livro,alvo):
    total,erros,apoio,paginas=aprender(livro,alvo)
    if paginas<2:
        raise ValueError("Aprove ao menos duas outras páginas distintas deste livro.")
    f=cv2.imread(str(Path(alvo)/"folha.png"),0)
    b=(cv2.imread(str(Path(alvo)/"tinta.png"),0)<255).astype(np.uint8)
    k=chaves(f,b)
    taxa=erros/np.maximum(total,1)
    candidato=(total[k]>=100)&(apoio[k]>=2)&(taxa[k]>=.90)
    # Limite conservador: se a regra abrange área demais, não sugerir.
    if candidato.mean()>.02:
        raise ValueError("Sugestões excedem 2% da folha; revisão manual necessária.")
    return dict(adicionar=candidato&(b==0),remover=candidato&(b>0),
                paginas=paginas,validacao_independente=False)
