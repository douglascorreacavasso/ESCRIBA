"""Perfil de codificação específico de Alcarin, sem baixar ou distribuir fontes."""
from .importacao_glifos import importar, inspecionar_fonte
from .referencia_fonetica import MODOS
ORIGEM="https://github.com/Tosche/Alcarin-Tengwar/tree/main/Character%20mapping"
CODIGOS=dict(zip(("tinco","parma","calma","quesse","ando","umbar","anga","ungwe","numen","malta","romen","lambe","silme","silme_nuquerna","hyarmen"),
                 (0xE000,0xE001,0xE002,0xE003,0xE004,0xE005,0xE006,0xE007,0xE010,0xE011,0xE020,0xE022,0xE024,0xE025,0xE028)))
MARCAS={"tres_pontos_acima":0xE040,"ponto_acima":0xE044,"ponto_abaixo":0xE045,"agudo":0xE046,
        "curva_direita":0xE04A,"curva_esquerda":0xE04C,"barra_acima":0xE050,"barra_abaixo":0xE051,
        "breve":0xE053,"grave":0xE054}
def mapa_alcarin():
    return [{"nome":n,"modo":m,"codigo":cp,"origem":ORIGEM} for n,cp in CODIGOS.items() for m in MODOS]
def verificar(fonte):
    info=inspecionar_fonte(fonte)
    if not any("alcarintengwar" in "".join(c for c in n.lower() if c.isalnum()) for n in info["nomes"]):
        raise ValueError("A família interna não corresponde a Alcarin Tengwar. Use o importador genérico com mapa próprio.")
    faltam=set(CODIGOS.values())-info["codigos"]
    if faltam: raise ValueError("Mapa Alcarin incompleto: "+", ".join(f"U+{cp:04X}" for cp in sorted(faltam)))
    return {"nomes":info["nomes"],"letras_presentes":len(CODIGOS),"marcas_presentes":sum(cp in info["codigos"] for cp in MARCAS.values())}
def importar_alcarin(base,fonte):
    info=verificar(fonte)
    return {**importar(base,fonte,mapa_alcarin()),"perfil":info}
