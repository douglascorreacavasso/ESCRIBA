"""Validação local do corpus de vídeo ESCRIBA, etapa 11.

Uso: python PROGRAMA/escriba/validar_corpus_video.py caminho/Escriba_11_Corpus_Treinamento.zip
Apenas leitura. O corpus experimental nunca vira alfabeto ou tradução automaticamente.
"""
import argparse
import hashlib
import json
import zipfile
from collections import Counter
from pathlib import PurePosixPath


def validar(caminho):
    with zipfile.ZipFile(caminho) as z:
        nomes=z.namelist()
        if len(nomes)!=len(set(nomes)):
            raise ValueError("ZIP com entradas duplicadas")
        for n in nomes:
            p=PurePosixPath(n)
            if p.is_absolute() or ".." in p.parts or "\\" in n:
                raise ValueError("Caminho inválido no ZIP")
        if sum(i.file_size for i in z.infolist())>1_000_000_000:
            raise ValueError("Corpus descompactado excede o limite")
        falha=z.testzip()
        if falha:
            raise ValueError("Falha de integridade: "+falha)
        d=json.loads(z.read("inventario.json"))
        registros=d["registros"]
        ids=set()
        tipos=Counter()
        total=0
        for r in registros:
            if r["id"] in ids:
                raise ValueError("Registro duplicado")
            ids.add(r["id"])
            tipos[r["tipo"]]+=1
            if r.get("confirmado") is not False or r.get("treino_supervisionado") is not False:
                raise ValueError("Estado incompatível com corpus provisório")
            if hashlib.sha256(z.read(r["arquivo"])).hexdigest()!=r["sha256"]:
                raise ValueError("Imagem alterada: "+r["id"])
            if "componentes" in r:
                comps=json.loads(z.read(str(PurePosixPath(r["arquivo"]).parent/"componentes.json")))
                if len(comps)!=r["componentes"]:
                    raise ValueError("Contagem inconsistente")
                w,h=r["resolucao"]
                for c in comps:
                    x,y,X,Y=c["bbox"]
                    if not (0<=x<X<=w and 0<=y<Y<=h):
                        raise ValueError("Componente fora da imagem")
                total+=len(comps)
        if total!=d["totais"]["componentes"]:
            raise ValueError("Total de componentes inconsistente")
        return dict(registros=len(ids),tipos=dict(tipos),componentes=total,
                    faces_unicas_confirmadas=None,traducao_confirmada=False,
                    treino_supervisionado=False)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("zip")
    print(json.dumps(validar(p.parse_args().zip),ensure_ascii=False,indent=2))
