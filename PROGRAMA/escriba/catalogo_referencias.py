"""Catálogo público pesquisável. Nenhum resultado constitui tradução do manuscrito."""
from pathlib import Path
import json
import unicodedata as ud
import sqlite3
import tempfile
import os

ARQUIVO = Path(__file__).with_name("catalogo_escritas.json")

def carregar():
    return json.loads(ARQUIVO.read_text(encoding="utf-8"))

def normalizar(texto):
    return "".join(c for c in ud.normalize("NFKD", str(texto).casefold())
                   if not ud.combining(c))

def buscar(termo="", prioridade=None):
    """Busca metadados, não similaridade de imagem."""
    d = carregar()
    palavras = normalizar(termo).split()
    registros = []
    for s in d["sistemas"]:
        if prioridade is None or s["prioridade"] == prioridade:
            registros.append(dict(s, grupo="sistema"))
    if prioridade is None:
        registros.extend(dict(e, grupo="elemento", nome=e["nome_pt"],
                              fonte=d["quimica"]["fonte"]) for e in d["quimica"]["elementos"])
        registros.extend(dict(a, grupo="símbolo histórico", nome=a["conceito"])
                         for a in d["quimica"]["simbolos_historicos"])
        registros.extend(dict(v, grupo="valor fonético", nome=v["ipa"]) for v in d.get("valores_foneticos",[]))
    return [r for r in registros if all(p in normalizar(
        json.dumps(r, ensure_ascii=False)) for p in palavras)]

def glifos(sistema):
    """Caracteres atribuídos na versão Unicode do Python instalado.
    Não renderiza fontes, nem atribui som; controles de formatação ficam de fora."""
    d = carregar()
    s = next((s for s in d["sistemas"] if s["id"] == sistema), None)
    if s is None:
        raise ValueError("Sistema não cadastrado")
    vistos = set()
    for faixa in s["intervalos"]:
        a,b = (int(v,16) for v in faixa.split("-"))
        for cp in range(a,b+1):
            if cp in vistos:
                continue
            vistos.add(cp)
            c = chr(cp)
            categoria = ud.category(c)
            nome = ud.name(c, "")
            if categoria.startswith("C") or not nome:
                continue
            yield {"sistema":sistema,"codigo":f"U+{cp:04X}","caractere":c,
                   "nome_unicode":nome,"categoria":categoria,
                   "direcao":ud.bidirectional(c),"marca":categoria.startswith("M"),
                   "numero":ud.numeric(c,None),"leitura":None,
                   "unicode":ud.unidata_version}

def exportar_sqlite(destino, incluir_glifos=True):
    """Exporta catálogo local sem sobrescrever o banco de dados de aprendizado."""
    destino=Path(destino)
    if destino.exists():
        raise FileExistsError("Escolha um arquivo novo")
    destino.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".escriba-ref-",suffix=".sqlite",dir=destino.parent)
    os.close(fd)
    d=carregar()
    try:
        con=sqlite3.connect(tmp)
        try:
            with con:
                con.executescript("""
                    CREATE TABLE meta (chave TEXT PRIMARY KEY, valor TEXT);
                    CREATE TABLE sistemas (id TEXT PRIMARY KEY,nome TEXT,tipo TEXT,prioridade INTEGER,dados TEXT);
                    CREATE TABLE glifos (sistema TEXT,codigo TEXT,caractere TEXT,nome_unicode TEXT,categoria TEXT,dados TEXT,PRIMARY KEY(sistema,codigo));
                    CREATE TABLE elementos (z INTEGER PRIMARY KEY,sigla TEXT UNIQUE,nome TEXT);
                    CREATE TABLE historicos (codigo TEXT,conceito TEXT,dados TEXT,PRIMARY KEY(codigo,conceito));
                    CREATE TABLE fonetica (sistema TEXT,modo TEXT,codigo TEXT,ipa TEXT,dados TEXT,PRIMARY KEY(sistema,modo,codigo));
                    CREATE INDEX idx_glifos_codigo ON glifos(codigo);
                    CREATE INDEX idx_elementos_nome ON elementos(nome);
                """)
                dump=lambda v:json.dumps(v,ensure_ascii=False)
                con.executemany("INSERT INTO meta VALUES (?,?)",[("catalogo",d["versao"]),("unicode_python",ud.unidata_version),("fontes",dump(d["fontes_metodo"])),("regras",dump(d["regras"])),("quimica_fonte",d["quimica"]["fonte"])])
                for s in d["sistemas"]:
                    con.execute("INSERT INTO sistemas VALUES (?,?,?,?,?)",(s["id"],s["nome"],s["tipo"],s["prioridade"],dump(s)))
                    if incluir_glifos:
                        con.executemany("INSERT INTO glifos VALUES (?,?,?,?,?,?)",((g["sistema"],g["codigo"],g["caractere"],g["nome_unicode"],g["categoria"],dump(g)) for g in glifos(s["id"])))
                con.executemany("INSERT INTO elementos VALUES (?,?,?)",((e["z"],e["sigla"],e["nome_pt"]) for e in d["quimica"]["elementos"]))
                con.executemany("INSERT INTO historicos VALUES (?,?,?)",((a["codigo"],a["conceito"],dump(a)) for a in d["quimica"]["simbolos_historicos"]))
                con.executemany("INSERT INTO fonetica VALUES (?,?,?,?,?)",((v["sistema"],v["modo"],v["codigo"],v["ipa"],dump(v)) for v in d.get("valores_foneticos",[])))
                totais={t:con.execute("SELECT count(*) FROM "+t).fetchone()[0] for t in ("sistemas","glifos","elementos","historicos","fonetica")}
        finally:
            con.close()
        # Reserve an exclusive destination: never replace a pre-existing file.
        with destino.open("xb"):
            pass
        try:
            os.replace(tmp,destino)
        except Exception:
            destino.unlink(missing_ok=True)
            raise
        return totais
    finally:
        Path(tmp).unlink(missing_ok=True)

def interpretar_sequencia(sistema, modo, caracteres):
    """Somente caracteres de referência já transcritos; nunca reconhece uma foto.
    Cada unidade mantém as alternativas, a fonte e a ausência de leitura."""
    d=carregar()
    if not isinstance(caracteres,str) or len(caracteres)>10000:
        raise ValueError("Sequência inválida ou muito longa")
    registros=[v for v in d.get("valores_foneticos",[])
               if v["sistema"]==sistema and v["modo"]==modo]
    if not registros:
        raise ValueError("Modo sem valores catalogados")
    indice={v["caractere"]:v for v in registros}
    unidades=[]
    for ch in caracteres:
        if ch.isspace():
            unidades.append({"caractere":ch,"estado":"separador","valor":None})
            continue
        v=indice.get(ch)
        unidades.append({"caractere":ch,"codigo":f"U+{ord(ch):04X}",
                         "estado":"referencia" if v else "desconhecido",
                         "valor":v["ipa"] if v else None,
                         "tipo_valor":v.get("tipo_valor","fonetico_aproximado") if v else None,
                         "fonte":v["fonte"] if v else None})
    return {"sistema":sistema,"modo":modo,"unidades":unidades,
            "desconhecidos":sum(u["estado"]=="desconhecido" for u in unidades),
            "traducao":None,
            "nota":"Transcrição de caracteres de referência, não interpretação de escrita desconhecida."}
