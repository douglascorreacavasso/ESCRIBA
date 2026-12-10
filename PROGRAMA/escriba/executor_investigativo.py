"""Executor local, limitado e retomável. Resultados gráficos nunca são traduções."""
import hashlib, json, sqlite3, time
from pathlib import Path
from contextlib import closing
from .lexico_evidencial import digest, chave

VERSAO=1

def fontes(pasta, extras=()):
    p=Path(pasta); out={}
    for f in [*p.glob('p_*/original.bin'),*p.glob('p_*/fotografias/*.bin'),*map(Path,extras)]:
        try:
            if f.is_file() and f.stat().st_size<=40_000_000:
                out[hashlib.sha256(f.read_bytes()).hexdigest()]=f
        except OSError:continue
    return out

def ler_verificado(f,sha):
    import cv2,numpy as np
    if Path(f).stat().st_size>40_000_000:raise ValueError('Imagem excede 40 MB')
    raw=Path(f).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError('Fotografia alterada; atualize as fontes.')
    im=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_COLOR)
    if im is None or im.shape[0]*im.shape[1]>25_000_000:raise ValueError('Imagem inválida ou acima de 25 MP')
    return im

def preparar(pasta,g,extras=()):
    fs=fontes(pasta,extras)
    ns={n['id']:n for n in g['nos']}; es=g['arestas']; tarefas=g['fila']
    if len(ns)!=len(g['nos']) or len({t['id'] for t in tarefas})!=len(tarefas) or len(tarefas)>10000:raise ValueError('Grafo ou fila inválida')
    if any(e['origem'] not in ns or e['destino'] not in ns for e in es):raise ValueError('Aresta sem nó')
    usadas=sorted(n['sha256'] for n in ns.values() if n['tipo']=='fotografia' and n['sha256'] in fs)
    # A identidade muda com o grafo ou a disponibilidade de fotos, não com a pasta física.
    ident=digest([VERSAO,g,usadas]);return ident,fs

def executar_tarefa(g,t,fs):
    tipo=t['tipo']; base={'tipo':tipo,'significado':None,'pronuncia':None,'confirmacao_linguistica':False}
    if tipo!='revisar_inscricao_inteira':
        return dict(base,estado='aguarda_evidencia',motivo=t.get('motivo','Tarefa requer revisão ou fonte adicional.'))
    ns={n['id']:n for n in g['nos']}; es=g['arestas']; sha=t['sha256']; dst='regiao:'+chave(sha,t['caixa'])
    candidatos=[ns[e['origem']] for e in es if e['tipo']=='semelhanca_parcial' and e['destino']==dst and ns[e['origem']].get('rotulo')==t['inscricao']]
    if len(candidatos)!=1:raise ValueError('Origem da inscrição ausente ou ambígua')
    src=candidatos[0]; pais=[ns[e['origem']] for e in es if e['tipo']=='contem_regiao' and e['destino']==src['id'] and ns[e['origem']]['tipo']=='fotografia']
    if len(pais)!=1 or not any(e['tipo']=='contem_regiao' and e['origem']=='foto:'+sha and e['destino']==dst for e in es):raise ValueError('Proveniência gráfica inválida')
    orig=pais[0]['sha256']
    if orig==sha:raise ValueError('Comparação com a mesma fotografia')
    if src['id']!='inscricao:'+chave(orig,src['caixa']):raise ValueError('Chave da região de origem inválida')
    faltam=[x for x in (orig,sha) if x not in fs]
    if faltam:return dict(base,estado='aguarda_evidencia',motivo='Fotografias não disponíveis no livro.',faltam_sha256=faltam)
    from .zoom_simbolos import recorte,qualidade
    from .revisao_estrutural import perfis,reclassificar
    im=ler_verificado(fs[orig],orig); crop,_=recorte(im,src['caixa'],margem=0); del im
    ref=perfis(crop);q=qualidade(crop);del crop
    im=ler_verificado(fs[sha],sha);r=reclassificar(ref,im,dict(sha256=sha,caixa=t['caixa'],alertas=[]));del im
    return dict(base,estado='preanalise_concluida',origem_sha256=orig,caixa_origem=src['caixa'],qualidade_origem=q,destino=r,necessita_revisao_humana=True,motivo='Reavaliação da janela inteira, não prova de que contém uma inscrição completa.')

class Executor:
    def __init__(self,pasta,g,extras=()):
        self.pasta=Path(pasta);self.g=json.loads(json.dumps(g,allow_nan=False));self.id,self.fs=preparar(pasta,self.g,extras)
        with closing(self.db()) as db,db:
            db.executescript('CREATE TABLE IF NOT EXISTS execucoes(id TEXT PRIMARY KEY, grafo TEXT NOT NULL); CREATE TABLE IF NOT EXISTS tarefas(execucao TEXT NOT NULL,id TEXT NOT NULL,dados TEXT NOT NULL, prioridade INTEGER NOT NULL,estado TEXT NOT NULL,resultado TEXT, PRIMARY KEY(execucao,id));')
            db.execute('INSERT OR IGNORE INTO execucoes VALUES(?,?)',(self.id,json.dumps(self.g,ensure_ascii=False)))
            for t in self.g['fila']:
                db.execute('INSERT OR IGNORE INTO tarefas VALUES(?,?,?,?,?,NULL)',(self.id,t['id'],json.dumps(t,ensure_ascii=False),t['prioridade'],'pendente'))
    def db(self):
        db=sqlite3.connect(self.pasta/'executor_investigativo.sqlite3',timeout=10)
        db.execute('PRAGMA journal_mode=WAL');db.execute('PRAGMA synchronous=FULL');return db
    def passo(self):
        # Uma transação por tarefa. Se o processo morrer antes do commit, ela permanece pendente.
        # BEGIN IMMEDIATE também impede que duas janelas executem a mesma tarefa simultaneamente.
        with closing(self.db()) as db:
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT id,dados FROM tarefas WHERE execucao=? AND estado=? ORDER BY prioridade DESC,id LIMIT 1',(self.id,'pendente')).fetchone()
            if row is None:db.rollback();return None
            tid,t=row; t=json.loads(t)
            try:r=executar_tarefa(self.g,t,self.fs)
            except Exception as e:r={'estado':'erro','motivo':str(e),'significado':None,'pronuncia':None,'confirmacao_linguistica':False}
            db.execute('UPDATE tarefas SET estado=?,resultado=? WHERE execucao=? AND id=?',(r['estado'],json.dumps(r,ensure_ascii=False,allow_nan=False),self.id,tid));db.commit()
            return dict(id=tid,**r)
    def executar(self,limite=20,cancelar=lambda:False,progresso=lambda r:None):
        if not 1<=limite<=100:raise ValueError('Limite por rodada: 1 a 100 tarefas.')
        n=0
        for _ in range(limite):
            if cancelar():break
            r=self.passo()
            if r is None:break
            n+=1;progresso(r)
        return n
    def relatorio(self):
        from collections import Counter
        with closing(self.db()) as db:
            rs=[dict(tarefa=json.loads(t),estado=e,resultado=json.loads(r) if r else None) for t,e,r in db.execute('SELECT dados,estado,resultado FROM tarefas WHERE execucao=? ORDER BY prioridade DESC,id',(self.id,))]
        return dict(versao=VERSAO,execucao=self.id,total=len(rs),estados=dict(Counter(x['estado'] for x in rs)),tarefas=rs,significados_confirmados=0,pronuncias_confirmadas=0,aviso='Pré-análises não são confirmações. Checkpoint após cada tarefa; mudanças no grafo ou fotos disponíveis criam nova execução.')
    def repetir_erros(self):
        with closing(self.db()) as db,db:
            return db.execute("UPDATE tarefas SET estado='pendente',resultado=NULL WHERE execucao=? AND estado='erro'",(self.id,)).rowcount
