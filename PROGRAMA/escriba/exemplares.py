"""Biblioteca local de exemplares revisados. Similaridade não transfere semântica."""
import hashlib, json, math, sqlite3, time
from contextlib import contextmanager
from pathlib import Path
import cv2
import numpy as np
from .comparacao_atlas import perfil, comparar
from .consenso_fotos import tinta

def assinatura(m):
    a=np.asarray(m)
    if a.ndim!=2 or min(a.shape)<1 or a.size>500000:raise ValueError("Máscara inválida (até 0,5 MP)")
    b=(a>0).astype(np.uint8)
    p=perfil(b)
    if b.sum()<10 or p["mask"].sum()<4 or b.mean()>.65:raise ValueError("Tinta insuficiente ou excessiva")
    h=hashlib.sha256(str(b.shape).encode()+b.tobytes()).hexdigest()
    return p,h

def _pack(p):
    return json.dumps({k:p[k] for k in ("holes","parts","aspect")}),p["mask"].tobytes()

def _unpack(s,b):
    return dict(json.loads(s),mask=np.frombuffer(b,dtype=np.uint8).reshape(64,64))

class Biblioteca:
    def __init__(self,pasta):
        p=Path(pasta);p.mkdir(parents=True,exist_ok=True)
        self.path=p/"exemplares_graficos.sqlite"
        with self._db() as c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS exemplar(
            id TEXT PRIMARY KEY, origem TEXT NOT NULL, pagina TEXT NOT NULL,
            caixa TEXT NOT NULL, tipo TEXT NOT NULL, mascara_sha TEXT NOT NULL,
            perfil TEXT NOT NULL, matriz BLOB NOT NULL, fonte TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS revisao(
            seq INTEGER PRIMARY KEY, exemplar TEXT NOT NULL REFERENCES exemplar(id),
            familia TEXT NOT NULL, decisao TEXT NOT NULL, nota TEXT NOT NULL, tempo INTEGER NOT NULL);
            CREATE INDEX IF NOT EXISTS ix_rev ON revisao(exemplar,familia,seq);
            """)
    @contextmanager
    def _db(self):
        c=sqlite3.connect(self.path);c.execute("PRAGMA foreign_keys=ON")
        try:
            with c:yield c
        finally:c.close()
    def cadastrar(self,m,origem,pagina,caixa,tipo="foto",fonte=None):
        if not isinstance(origem,str) or len(origem)!=64 or any(x not in "0123456789abcdef" for x in origem):raise ValueError("SHA-256 inválido")
        pagina=str(pagina).strip()
        if not pagina or len(pagina)>128:raise ValueError("Identifique a página lógica")
        if tipo not in ("foto","consenso"):raise ValueError("Tipo inválido")
        caixa=[float(x) for x in caixa]
        if len(caixa)!=4 or not all(map(math.isfinite,caixa)) or not (0<=caixa[0]<caixa[2]<=1 and 0<=caixa[1]<caixa[3]<=1):raise ValueError("Caixa inválida")
        if min(np.asarray(m).shape)<40:raise ValueError("Região abaixo de 40 pixels nativos")
        fonte=fonte or {}
        if tipo=="consenso":
            obs=fonte.get("observacoes",0)
            if obs<2 or fonte.get("estado")!="consenso_candidato":raise ValueError("Consenso sem observações suficientes")
            if fonte.get("origem_sha256")!=origem or list(fonte.get("caixa",[]))!=caixa:raise ValueError("Procedência de consenso incompatível")
        p,h=assinatura(m)
        cb=json.dumps([round(x,7) for x in caixa],separators=(",",":"))
        ident=hashlib.sha256(json.dumps([origem,cb,tipo,h]).encode()).hexdigest()
        s,b=_pack(p)
        with self._db() as c:
            # Uma fotografia não pode se tornar duas páginas independentes.
            if c.execute("SELECT 1 FROM exemplar WHERE origem=? AND pagina<>?",(origem,pagina)).fetchone():raise ValueError("Foto já vinculada a outra página lógica")
            if not c.execute("SELECT 1 FROM exemplar WHERE id=?",(ident,)).fetchone() and c.execute("SELECT count(*) FROM exemplar").fetchone()[0]>=5000:raise ValueError("Limite local de 5.000 exemplares")
            c.execute("INSERT OR IGNORE INTO exemplar VALUES(?,?,?,?,?,?,?,?,?)",(ident,origem,pagina,cb,tipo,h,s,b,json.dumps(fonte,ensure_ascii=False)))
        return ident
    def revisar(self,ident,familia,decisao,nota=""):
        familia=str(familia).strip()
        if not familia or len(familia)>128 or decisao not in ("semelhante","diferente","incerto"):raise ValueError("Revisão inválida")
        with self._db() as c:
            if not c.execute("SELECT 1 FROM exemplar WHERE id=?",(ident,)).fetchone():raise ValueError("Exemplar inexistente")
            c.execute("INSERT INTO revisao(exemplar,familia,decisao,nota,tempo) VALUES(?,?,?,?,?)",(ident,familia,decisao,str(nota)[:2000],time.time_ns()))
    def buscar(self,m,pagina=None,origem=None,limiar=1.25,limite=12):
        if not 0<limiar<=2.5 or not 1<=limite<=50:raise ValueError("Limites inválidos")
        if min(np.asarray(m).shape)<40:raise ValueError("Consulta abaixo de 40 pixels nativos")
        p,h=assinatura(m)
        with self._db() as c:
            rows=c.execute("""SELECT e.id,e.origem,e.pagina,e.mascara_sha,e.perfil,e.matriz,r.familia,r.decisao
            FROM revisao r JOIN exemplar e ON e.id=r.exemplar
            WHERE r.seq=(SELECT max(seq) FROM revisao WHERE exemplar=r.exemplar AND familia=r.familia)
            AND r.decisao IN ('semelhante','diferente')""").fetchall()
        grupos={}
        for ident,sha,pag,msha,pr,b,fam,dec in rows:
            d=comparar(p,_unpack(pr,b))
            if d is None or d>limiar:continue
            g=grupos.setdefault(fam,{"positivos":[],"negativos":[]})
            g["positivos" if dec=="semelhante" else "negativos"].append(dict(id=ident,origem=sha,pagina=pag,mascara_sha=msha,distancia=round(d,6),duplicata_mascara=msha==h))
        out=[]
        for fam,g in grupos.items():
            pos=sorted(g["positivos"],key=lambda x:x["distancia"]);neg=sorted(g["negativos"],key=lambda x:x["distancia"])
            if not pos:continue
            vistos=set();pg=set();apoio=[]
            for x in pos:
                if x["pagina"]==pagina or x["origem"]==origem or x["duplicata_mascara"] or x["pagina"] in pg or x["mascara_sha"] in vistos:continue
                pg.add(x["pagina"]);vistos.add(x["mascara_sha"]);apoio.append(x)
            veto=bool(neg and neg[0]["distancia"]<=pos[0]["distancia"]+.15)
            out.append(dict(familia=fam,distancia=pos[0]["distancia"],paginas_adicionais=len(pg),apoio=apoio,positivos=pos,negativos=neg,
                estado="contradicao_grafica" if veto else "candidato_multiplas_paginas" if len(pg)>=2 else "candidato_evidencia_limitada",significado=None,pronuncia=None))
        out.sort(key=lambda r:(r["estado"]=="contradicao_grafica",r["distancia"],r["familia"]))
        if out and out[0]["estado"]!="contradicao_grafica":
            empatadas=[r for r in out if r["estado"]!="contradicao_grafica" and r["distancia"]-out[0]["distancia"]<=.15]
            if len(empatadas)>1:
                for r in empatadas:r["estado"]="familias_ambiguas"
        return {"resultados":out[:limite],"avaliados":len(rows),"significado":None,"pronuncia":None,"aviso":"Apenas famílias gráficas revisadas; distância heurística, sem transferência de leitura. Página lógica depende de identificação correta."}
