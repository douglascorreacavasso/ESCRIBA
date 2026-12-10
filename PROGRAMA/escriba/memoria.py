"""M6: grafo local derivado, histórico imutável de revisões e evidências manuais."""
import sqlite3, json, hashlib, time, math
from contextlib import closing
from collections import Counter

def canon(x): return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(",",":"))
def digest(x): return hashlib.sha256(canon(x).encode()).hexdigest()

class Memoria:
    def __init__(self,lab,livro):
        lab.livro(livro)
        self.lab=lab; self.livro=livro; self.path=lab.base/livro/"memoria.sqlite"
        with closing(self.con()) as c, c:
            c.executescript("""
            CREATE TABLE IF NOT EXISTS nos(id TEXT PRIMARY KEY,tipo TEXT NOT NULL,dados TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS arestas(origem TEXT,destino TEXT,tipo TEXT,contagem INTEGER,PRIMARY KEY(origem,destino,tipo),FOREIGN KEY(origem) REFERENCES nos(id),FOREIGN KEY(destino) REFERENCES nos(id));
            CREATE TABLE IF NOT EXISTS revisoes(pagina TEXT,versao INTEGER,assinatura TEXT,dados TEXT,hora REAL,PRIMARY KEY(pagina,versao));
            CREATE TABLE IF NOT EXISTS evidencias(id INTEGER PRIMARY KEY,grupo TEXT,pista TEXT,peso REAL,polaridade INTEGER,fonte TEXT,hora REAL,revoga INTEGER REFERENCES evidencias(id));
            """)
    def con(self):
        c=sqlite3.connect(self.path,timeout=10);c.execute("PRAGMA foreign_keys=ON");return c
    def sincronizar(self):
        l=self.lab.livro(self.livro); gs=l["grupos"]
        lookup={m:k for k,g in gs.items() for m in g["membros"]}
        nodes={k:("grupo",{"leitura":g["leitura"],"estado":"pista_nao_confirmada"}) for k,g in gs.items()}
        edges=Counter(); alteradas=[]
        with closing(self.con()) as c,c:
            for pg in self.lab.paginas(self.livro):
                nodes[pg]=("pagina",{})
                seq=[]; prev=None; pos=None; texto=[]
                for s in self.lab.dados(self.livro,pg)["simbolos"]:
                    k=lookup.get(pg+"/"+s["id"]); at=(s["bloco"],s["linha"],s["palavra"])
                    if pos!=at:
                        prev=None
                        if pos is not None: texto.append("\n" if pos[:2]!=at[:2] else " ")
                    if k:
                        edges[(pg,k,"CONTEM")]+=1
                        if prev: edges[(prev,k,"PRECEDE")]+=1
                    seq.append(k);texto.append(gs[k]["leitura"] or "□" if k else "□")
                    prev=k;pos=at
                data={"grupos":seq,"transcricao":"".join(texto)}
                sig=digest(data)
                last=c.execute("SELECT versao,assinatura FROM revisoes WHERE pagina=? ORDER BY versao DESC LIMIT 1",(pg,)).fetchone()
                if not last or last[1]!=sig:
                    c.execute("INSERT INTO revisoes VALUES(?,?,?,?,?)",(pg,1 if not last else last[0]+1,sig,canon(data),time.time()));alteradas.append(pg)
            c.execute("DELETE FROM arestas");c.execute("DELETE FROM nos")
            c.executemany("INSERT INTO nos VALUES(?,?,?)",((k,t,canon(d)) for k,(t,d) in nodes.items()))
            c.executemany("INSERT INTO arestas VALUES(?,?,?,?)",((*key,n) for key,n in edges.items()))
        return {"paginas_revisadas":alteradas,"nos":len(nodes),"arestas":len(edges)}
    def pista(self,grupo,pista,peso,polaridade,fonte):
        if grupo not in self.lab.livro(self.livro)["grupos"]: raise ValueError("Grupo inexistente")
        if not pista.strip() or not fonte.strip() or not math.isfinite(peso) or not 0<=peso<=1 or polaridade not in (-1,1): raise ValueError("Evidência inválida")
        with closing(self.con()) as c,c:
            return c.execute("INSERT INTO evidencias(grupo,pista,peso,polaridade,fonte,hora) VALUES(?,?,?,?,?,?)",(grupo,pista.strip(),peso,polaridade,fonte.strip(),time.time())).lastrowid
    def revogar(self,i):
        with closing(self.con()) as c,c:
            e=c.execute("SELECT grupo,pista,peso,polaridade,fonte FROM evidencias WHERE id=? AND revoga IS NULL AND NOT EXISTS(SELECT 1 FROM evidencias x WHERE x.revoga=evidencias.id)",(i,)).fetchone()
            if not e: raise ValueError("Evidência inexistente ou revogada")
            c.execute("INSERT INTO evidencias(grupo,pista,peso,polaridade,fonte,hora,revoga) VALUES(?,?,?,?,?,?,?)",(*e,time.time(),i))
    def hipoteses(self):
        with closing(self.con()) as c:
            rows=c.execute("SELECT grupo,pista,SUM(CASE WHEN polaridade=1 THEN peso ELSE 0 END),SUM(CASE WHEN polaridade=-1 THEN peso ELSE 0 END) FROM evidencias e WHERE revoga IS NULL AND NOT EXISTS(SELECT 1 FROM evidencias x WHERE x.revoga=e.id) GROUP BY grupo,pista").fetchall()
        return [{"grupo":g,"pista":p,"favor":a,"contra":b,"estado":"contraditoria" if a and b else "experimental"} for g,p,a,b in rows]
    def historico(self,pagina):
        with closing(self.con()) as c:
            return [{"versao":v,"dados":json.loads(d)} for v,d in c.execute("SELECT versao,dados FROM revisoes WHERE pagina=? ORDER BY versao",(pagina,))]
