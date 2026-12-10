"""Investigação incremental por dependências, sem transformar resultados em traduções."""
import json, sqlite3, time
from collections import Counter
from contextlib import closing
from pathlib import Path
from .lexico_evidencial import digest, chave
from .executor_investigativo import preparar, executar_tarefa

VERSAO = 1

def dependencias(g,t,fs,contexto=None):
    if t['tipo']!='revisar_inscricao_inteira':
        # Um novo estado do grafo pode resolver uma lacuna humana, mas não dispara análise gráfica.
        return digest([VERSAO,t,contexto or digest([g['hipoteses'],g['arestas']])])
    dst='regiao:'+chave(t['sha256'],t['caixa'])
    ids={e['origem'] for e in g['arestas'] if e['tipo']=='semelhanca_parcial' and e['destino']==dst}
    ids.add(dst)
    es=[e for e in g['arestas'] if e['tipo']=='semelhanca_parcial' and e['destino']==dst or e['tipo']=='contem_regiao' and e['destino'] in ids]
    ids.update(e['origem'] for e in es)
    ns=sorted((n for n in g['nos'] if n['id'] in ids),key=lambda n:n['id'])
    fontes=sorted((n['sha256'],n['sha256'] in fs) for n in ns if n['tipo']=='fotografia')
    # Mudanças de prioridade ou contexto não refazem comparação dos mesmos pixels.
    dados={k:v for k,v in t.items() if k not in ('prioridade','motivo','pagina')}
    return digest([VERSAO,dados,ns,sorted(es,key=digest),fontes])

def proxima(t,r):
    if r['estado']!='preanalise_concluida':return None
    d=r.get('destino',{}); alertas=d.get('alertas',[])
    # Somente sugestões de aquisição/revisão, não evidências adicionais.
    tipo='revisar_recorte_ou_recapturar' if alertas else 'revisar_equivalencia_integral'
    return dict(id=digest([tipo,t['id']]),tipo=tipo,origem=t['id'],inscricao=t.get('inscricao'),sha256=t['sha256'],caixa=t['caixa'],pagina=t.get('pagina'),estado='aguarda_evidencia',alertas=alertas,significado=None,pronuncia=None)

class Ciclo:
    def __init__(self,pasta):self.pasta=Path(pasta)
    def db(self):
        db=sqlite3.connect(self.pasta/'ciclo_investigativo.sqlite3',timeout=10)
        db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA synchronous=FULL')
        db.execute('CREATE TABLE IF NOT EXISTS resultados(chave TEXT PRIMARY KEY, resultado TEXT NOT NULL)');return db
    def atualizar(self,g,extras=()):
        self.g=json.loads(json.dumps(g,allow_nan=False));self.ident,self.fs=preparar(self.pasta,self.g,extras)
        contexto=digest([self.g['hipoteses'],self.g['arestas']])
        self.fila=[(dependencias(self.g,t,self.fs,contexto),t) for t in self.g['fila']]
    def passo(self):
        with closing(self.db()) as db:
            db.execute('BEGIN IMMEDIATE')
            for k,t in self.fila:
                if db.execute('SELECT 1 FROM resultados WHERE chave=?',(k,)).fetchone():continue
                try:r=executar_tarefa(self.g,t,self.fs)
                except Exception as e:r=dict(estado='erro',motivo=str(e),significado=None,pronuncia=None,confirmacao_linguistica=False)
                r['proxima']=proxima(t,r)
                db.execute('INSERT INTO resultados VALUES (?,?)',(k,json.dumps(r,ensure_ascii=False,allow_nan=False)));db.commit()
                return dict(id=t['id'],**r)
            db.rollback();return None
    def rodar(self,limite=20,segundos=10,cancelar=lambda:False):
        if not 1<=limite<=100 or not 0<segundos<=300:raise ValueError('Orçamento inválido')
        fim=time.monotonic()+segundos;n=0
        while n<limite and not cancelar() and time.monotonic()<fim:
            if self.passo() is None:break
            n+=1
        return n
    def relatorio(self):
        rs=[]; novas=[]
        with closing(self.db()) as db:
            for k,t in self.fila:
                row=db.execute('SELECT resultado FROM resultados WHERE chave=?',(k,)).fetchone()
                r=json.loads(row[0]) if row else None
                rs.append(dict(tarefa=t,dependencia=k,estado=r['estado'] if r else 'pendente',resultado=r))
                if r and r.get('proxima'):novas.append(proxima(t,r))
        return dict(versao=VERSAO,grafo=self.ident,total=len(rs),estados=dict(Counter(x['estado'] for x in rs)),tarefas=rs,novas_tarefas=novas,significados_confirmados=0,pronuncias_confirmadas=0,aviso='Resultados em cache por dependências. Novas tarefas são solicitações de revisão, não novas evidências. Orçamento verificado entre tarefas, não interrompe uma operação em andamento.')
    def repetir_erros(self):
        n=0
        with closing(self.db()) as db,db:
            for k,_ in self.fila:
                row=db.execute('SELECT resultado FROM resultados WHERE chave=?',(k,)).fetchone()
                if row and json.loads(row[0])['estado']=='erro':n+=db.execute('DELETE FROM resultados WHERE chave=?',(k,)).rowcount
        return n
