"""Local CAIN graph bridge and separate SQLite storage."""
from pathlib import Path
import hashlib,json,sqlite3,subprocess
from . import cain24_service as engine

def assets():return Path(__file__).resolve().parents[1]/"cain24"

class Experience:
    def __init__(self,root,project):
        self.root=Path(root)/hashlib.sha256(project.encode()).hexdigest()
        self.root.mkdir(parents=True,exist_ok=True)
        self.db=self.root/'experiencias.sqlite';self.project=self.root.name
        with self.connect() as c:
            c.executescript('CREATE TABLE IF NOT EXISTS plans(id TEXT PRIMARY KEY, payload TEXT NOT NULL, digest TEXT NOT NULL);CREATE TABLE IF NOT EXISTS feedback(plan TEXT PRIMARY KEY, alternative TEXT NOT NULL, rating TEXT NOT NULL, at REAL NOT NULL, FOREIGN KEY(plan) REFERENCES plans(id));CREATE TABLE IF NOT EXISTS graph(id INTEGER PRIMARY KEY CHECK(id=1), state TEXT NOT NULL, digest TEXT NOT NULL);')
    def connect(self):
        c=sqlite3.connect(self.db,timeout=5);c.execute('PRAGMA foreign_keys=ON');return c
    def graph(self,c,event=None,alternatives=()):
        row=c.execute('SELECT state,digest FROM graph WHERE id=1').fetchone()
        state=json.loads(row[0]) if row else None
        if row and engine.digest(state)!=row[1]:raise ValueError('Grafo CAIN corrompido; preserve antes de reparar.')
        engine.verified_assets(assets()/'planning')
        cmd=[engine.node(),'--permission','--allow-fs-read='+str(assets()),str(assets()/'graph_bridge.cjs')]
        data=engine.canonical({'project':self.project,'state':state,'event':event,'alternatives':list(alternatives)})
        n=subprocess.run(cmd,input=data,capture_output=True,text=True,encoding='utf8',errors='replace',timeout=10,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        try:r=json.loads(n.stdout)
        except ValueError:raise ValueError('Grafo CAIN indisponível.')
        if n.returncode or not r.get('ok') or r['state']['projeto']!=self.project:raise ValueError('Grafo CAIN recusado.')
        return r
