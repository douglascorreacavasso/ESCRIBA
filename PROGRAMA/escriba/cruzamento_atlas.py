"""Busca interpaginas, sem inferir equivalencia linguistica."""
import math
import cv2
from .atlas import construir
from .comparacao_atlas import perfil, comparar

def resumo_tema(alvo, controles, acertos):
    a=set(alvo); b=set(controles)
    if not a or not b or a & b: raise ValueError("Conjuntos de paginas devem ser distintos e nao vazios")
    hits=set(acertos)
    if not hits <= a|b: raise ValueError("Ocorrencia fora do universo")
    x=len(a&hits); y=len(b&hits)
    return {"alvo":x,"total_alvo":len(a),"controle":y,"total_controle":len(b),
            "contraste":x/len(a)-y/len(b),"hipotese":None}

def preparar(mask,pagina):
    d=construir(mask,pagina)
    _,labels=cv2.connectedComponents((mask>0).astype("uint8"),connectivity=8)
    return d,labels

def busca(alvo, origem, paginas, limiar=1.25, limite=3):
    """paginas: iteravel de (atlas, labels). Um resultado por pagina para frequencia."""
    if not 0<=limiar<=2.5 or not 1<=limite<=12: raise ValueError("Parametros invalidos")
    def extrair(c,l):
        x,y,w,h=c["bbox"]
        return perfil(l[y:y+h,x:x+w]==c["id"])
    a=extrair(alvo,origem[1])
    vistos={origem[0]["sha_mascara"]}; nomes={origem[0]["pagina"]}
    out=[]
    for d,l in paginas:
        if d["pagina"] in nomes or d["sha_mascara"] in vistos: continue
        vistos.add(d["sha_mascara"]);nomes.add(d["pagina"])
        pares=[]
        for c in d["componentes"]:
            if c["tipo"]!=alvo["tipo"] or c["lacunas"]!=alvo["lacunas"]:continue
            if abs(math.log(c["proporcao"]/alvo["proporcao"]))>.35:continue
            if abs(c["densidade"]-alvo["densidade"])>.25:continue
            try: dist=comparar(a,extrair(c,l))
            except ValueError:continue
            if dist is not None and dist<=limiar:
                pares.append({"id_atlas":c["id_atlas"],"bbox":c["bbox"],"distancia":dist})
        pares.sort(key=lambda x:(x["distancia"],x["id_atlas"]))
        out.append({"pagina":d["pagina"],"quantidade":len(pares),"candidatos":pares[:limite],"leitura":None})
    return out
