"""Sequências observadas; nenhuma atribuição semântica automática."""
from collections import Counter, defaultdict
from .laboratorio import save
import math

def investigar(lab, livro, minimo=2, maximo=4, suporte=2, limite=200):
    if not 2<=minimo<=maximo<=6 or suporte<2 or not 1<=limite<=1000:
        raise ValueError("Parâmetros de investigação inválidos")
    grupos=lab.livro(livro)["grupos"]
    lookup={}
    for g, dados in grupos.items():
        for chave in dados["membros"]:
            if chave in lookup and lookup[chave]!=g:
                raise ValueError("Símbolo em grupos conflitantes: "+chave)
            lookup[chave]=g
    docs=defaultdict(Counter); exemplos=defaultdict(list); total=0; desconhecidos=0
    for pagina in lab.paginas(livro):
        janela=[]; anterior=None
        for s in lab.dados(livro,pagina)["simbolos"]:
            pos=tuple(s[k] for k in ("bloco","linha","palavra"))
            g=lookup.get(pagina+"/"+s["id"])
            total+=1
            if pos!=anterior: janela=[]
            anterior=pos
            if g is None:
                desconhecidos+=1; janela=[]; continue
            janela.append((g,s["id"]))
            janela=janela[-maximo:]
            for n in range(minimo,len(janela)+1):
                seq=tuple(x[0] for x in janela[-n:])
                docs[seq][pagina]+=1
                if len(exemplos[seq])<5:
                    exemplos[seq].append({"pagina":pagina,"simbolos":[x[1] for x in janela[-n:]]})
    candidatas=[{"grupos":list(seq),"paginas":len(c),"contagem":sum(c.values()),"ocorrencias_por_pagina":dict(c),"exemplos":exemplos[seq]} for seq,c in docs.items() if len(c)>=suporte]
    candidatas.sort(key=lambda x:(-x["paginas"],-len(x["grupos"]),-x["contagem"],x["grupos"]))
    return {"total_recortes":total,"nao_agrupados":desconhecidos,"paginas":len(lab.paginas(livro)),"total_candidatas":len(candidatas),"sequencias":candidatas[:limite],"nota":"Sequências visuais, não palavras traduzidas. Limites de palavra dependem da segmentação. Duplicatas antigas devem ser revisadas."}
