"""ESCRIBA R461 OCR candidate; third-party LSTM inference on synthetic printed Portuguese.
Never reads manuscripts, scanner data, installed graph, or NERAEL. No model training/promotion."""
import hashlib,json,sqlite3,time,sys,importlib.util,shutil,os,re,heapq
from pathlib import Path
import numpy as np
from PIL import Image
from escriba import ocr_local
ROOT=Path(__file__).resolve().parent
def canon(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(canon(x).encode()).hexdigest()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(name,p,aliases=None):
 old={k:sys.modules.get(k) for k in (aliases or {})}
 try:
  sys.modules.update(aliases or {});spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
 finally:
  for k,v in old.items():
   if v is None:sys.modules.pop(k,None)
   else:sys.modules[k]=v
# Candidate-specific operation/evidence graph. No claim that this graph is the private manuscript graph.
NODES=['source:synthetic','pulse:source_pin','pulse:language','pulse:ocr_line','pulse:ocr_block','pulse:explicit_lstm','pulse:layout','pulse:confidence','rule:valid_receipt','rule:review_required','recipe:line','recipe:block','recipe:legacy_review']
EDGES=[('source:synthetic','pulse:source_pin',1),('pulse:source_pin','pulse:language',1),('pulse:language','pulse:ocr_line',2),('pulse:language','pulse:ocr_block',3),('pulse:ocr_line','pulse:explicit_lstm',2),('pulse:ocr_block','pulse:explicit_lstm',2),('pulse:explicit_lstm','pulse:layout',2),('pulse:layout','pulse:confidence',2),('pulse:confidence','rule:valid_receipt',1),('rule:valid_receipt','rule:review_required',1),('rule:review_required','recipe:line',1),('rule:review_required','recipe:block',1),('pulse:layout','recipe:legacy_review',9)]
def graph_for(psm):
 # Mode gates alternative before exact path search; no cross-mode shortcut.
 allowed=set(NODES)-({'pulse:ocr_block','recipe:block'} if psm==7 else {'pulse:ocr_line','recipe:line'})
 return {'nodes':sorted(allowed),'edges':[list(x) for x in EDGES if x[0] in allowed and x[1] in allowed],'mode':psm,'schema':'escriba.ocr-route/1'}
class Candidate:
 def __init__(self):
  self.src=json.loads((ROOT/'SOURCE-PINS.json').read_text('utf8'))
  for p,h in self.src['native'].items():
   if sha(ROOT/p)!=h:raise ValueError('native pin mismatch')
  self.exe=Path(shutil.which('tesseract') or '')
  self.data=self.exe.parent/'tessdata'; self.model=self.data/'por.traineddata'
  self.check_model();os.environ['TESSDATA_PREFIX']=str(self.data)
  self.pins=json.loads((ROOT/'FACTORY-PINS.json').read_bytes());f=ROOT/'factories'
  for p in self.pins:
   b=(f/p['dest']).read_bytes()
   if sha(f/p['dest'])!=p['sha256'] or hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()!=p['blob']:raise ValueError('factory pin')
  m=load('e461_mrc',f/'receita/mrc.py');fab=load('e461_fab',f/'receita/fabrica.py',{'mrc':m})
  self.v31=load('e461_31',f/'receita/receitas_v31.py',{'fabrica':fab});self.v32=load('e461_32',f/'receita/receitas_v32.py',{'fabrica':fab,'receitas_v31':self.v31})
  self.forms=load('e461_formula',f/'formula/engine.py');self.rules=load('e461_rules',f/'regras/mre.py');self.meta=load('e461_meta',f/'meta/evolucao.py')
  self.sourceDigest=digest(self.src);self.revision=digest([self.sourceDigest,self.pins,NODES,EDGES,'escriba-r461-ocr-v1'])
  self.db=sqlite3.connect(ROOT/'candidate.sqlite');self.meta.setup(self.db)
  self.db.executescript("""CREATE TABLE IF NOT EXISTS preflight(key TEXT PRIMARY KEY,body TEXT,body_sha TEXT);
  CREATE TABLE IF NOT EXISTS links(id TEXT PRIMARY KEY,key TEXT,revision TEXT,request_sha TEXT);
  CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY,native TEXT,final TEXT);
  CREATE TABLE IF NOT EXISTS graph_evidence(id TEXT PRIMARY KEY,split TEXT,kind TEXT,route TEXT);
  CREATE TABLE IF NOT EXISTS route_cache(key TEXT PRIMARY KEY,data TEXT);
  CREATE TABLE IF NOT EXISTS train_proofs(id TEXT PRIMARY KEY,route TEXT,oracle_sha TEXT);
  CREATE TABLE IF NOT EXISTS coordinates(node TEXT PRIMARY KEY,x REAL,y REAL,z REAL,revision TEXT);
  CREATE TABLE IF NOT EXISTS validation(id TEXT PRIMARY KEY,split TEXT,exact INTEGER,oracle_sha TEXT);
  """)
  self.area=self.forms.compile_expr('width*height',['width','height'])
  self.coords={n:(x,y,z) for n,x,y,z in self.db.execute('select node,x,y,z from coordinates')}
  self.hits=0;self.misses=0;self.route_hits=0;self.route_misses=0
 def check_model(self):
  if not self.exe.is_file() or sha(self.exe)!=self.src['Tesseract']['exe_sha256'] or not self.model.is_file() or sha(self.model)!=self.src['Tesseract']['por_sha256']:raise ValueError('Tesseract or Portuguese model changed')
 def stage(self,f,op,result):return {'factory':f,'operation':op,'result':result,'revision':self.revision}
 def policy(self,facts,action):
  R=self.rules;rule=R.Regra('escriba-ocr-'+action,(tuple((k,True) for k in sorted(facts)),),f'permitir:{action}',1,'validado')
  mot=R.MotorRegras();mot.autorizar(rule)
  obs=[R.Observacao(k,v,'typed-escriba-ocr') for k,vals in facts.items() for v in vals]
  decision=mot.decidir([rule],obs,action);values={k:R.valor_fato(obs,k).value for k in facts}
  return {'approved':decision=='permitido' and all(v=='verdadeiro' for v in values.values()),'decision':decision,'facts':values,'ruleSha':rule.assinatura()}
 def fixture(self,id):
  if not isinstance(id,str) or not re.fullmatch(r'[a-z0-9_-]{1,64}',id):return None
  p=ROOT/'fixtures'/(id+'.png')
  if not p.is_file() or not p.resolve().is_relative_to((ROOT/'fixtures').resolve()):return None
  return p
 def plan(self,q):
  key=digest([self.revision,q]);row=self.db.execute('select body,body_sha from preflight where key=?',(key,)).fetchone()
  if row:
   z=json.loads(row[0])
   if digest(z)!=row[1] or z['revision']!=self.revision or z['key']!=key or digest([self.revision,z['request']])!=key:raise ValueError('preflight integrity')
   self.hits+=1;return z
  self.misses+=1
  selected=self.meta.choose_recipe(limited=True)['escolhida'];mv=self.meta.validate(selected['passos'])
  if not mv[0]:raise ValueError('meta plan')
  stages=[self.stage('metacognition','choose_recipe+validate',{'selected':selected,'valid':list(mv)})]
  shape=isinstance(q,dict) and set(q)=={'sourceDigest','operation','goal','fixture','fixtureSha','width','height','pixels','language','psm','split','authorized','synthetic'}
  source=self.fixture(q['fixture']) if shape else None
  dimensions=None;actualsha=None
  if source:
   actualsha=sha(source)
   with Image.open(source) as im:dimensions=list(im.size)
  facts={'shape':[shape],'authorized':[q['authorized']] if shape and type(q['authorized']) is bool else [],'synthetic':[q['synthetic']] if shape and type(q['synthetic']) is bool else [],'sourceCurrent':[shape and q['sourceDigest']==self.sourceDigest],'operation':[shape and q['operation']=='ocr_printed'],'goal':[shape and q['goal']=='portuguese_text_candidate'],'fixturePinned':[shape and source is not None and actualsha==q['fixtureSha']],'dims':[shape and dimensions==[q['width'],q['height']] and all(type(q[k]) is int and 0<q[k]<=10000000 for k in ['width','height','pixels'])],'language':[shape and q['language']=='por'],'mode':[shape and type(q['psm']) is int and q['psm'] in (6,7)],'split':[shape and q['split'] in ('train','dev','holdout')]}
  rule=self.policy(facts,'preflight');stages.append(self.stage('rules','MotorRegras.autorizar+decidir+valor_fato',rule))
  steps=[];order=[];approved=False;form={}
  if rule['approved']:
   a=self.area([[q['width'],q['height']]]);m=self.forms.metrics(a,np.array([q['pixels']],dtype=float),atol=0,rtol=0)
   form={'expr':'width*height','observed':float(a[0]),'expected':q['pixels'],'metrics':m,'approved':m['acerto']==1 and m['invalidos']==0}
   stages.append(self.stage('formulas','compile_expr+metrics',form))
   steps=[{'id':'source','deps':[]},{'id':'native-ocr','deps':['source']},{'id':'explicit-lstm','deps':['native-ocr']},{'id':'layout','deps':['explicit-lstm']},{'id':'route','deps':['layout']}]
   graph=self.v32.grafo_receita({'nos':[x['id'] for x in steps],'arestas':[[d,x['id']] for x in steps for d in x['deps']]})
   order=graph['ordem'];stages.append(self.stage('recipes','grafo_receita',graph));approved=bool(form['approved'])
  z={'key':key,'revision':self.revision,'request':q,'approved':approved,'stages':stages,'perStep':{'source':form,'native-ocr':{'skip':'native engine invocation, no scalar formula'},'explicit-lstm':{'skip':'external neural invocation'},'layout':{'skip':'native words and lines, check after result'},'route':{'skip':'exact graph path certificate'}},'order':order,'steps':steps}
  with self.db:self.db.execute('insert into preflight values(?,?,?)',(key,canon(z),digest(z)))
  return z
 def route_validate(self,r,g,origin,target):
  if not r or r.get('graphRevision')!=digest(g) or not r.get('path') or r['path'][0]!=origin or r['path'][-1]!=target:return False
  path=r['path'];ds=r.get('distanceCertificate');edges={(a,b):w for a,b,w in g['edges']}
  if not isinstance(ds,dict) or ds.get(origin)!=0 or ds.get(target)!=r['cost'] or any(n not in g['nodes'] or type(d)!=int or d<0 for n,d in ds.items()):return False
  if not (len(set(path))==len(path) and all((a,b) in edges for a,b in zip(path,path[1:])) and sum(edges[a,b] for a,b in zip(path,path[1:]))==r['cost']):return False
  if any(a in ds and (b not in ds or ds[b]>ds[a]+w) for (a,b),w in edges.items()):return False
  best={origin:(origin,)}
  for n in sorted(ds,key=lambda x:(ds[x],x)):
   if n==origin:continue
   choices=[best[a]+(n,) for (a,b),w in edges.items() if b==n and a in best and ds.get(a,-1)+w==ds[n]]
   if not choices:return False
   best[n]=min(choices)
  return tuple(path)==best.get(target)
 def route(self,psm,cache=True):
  g=graph_for(psm);origin='source:synthetic';target='recipe:line' if psm==7 else 'recipe:block'
  key=digest([self.revision,g,origin,target]);row=self.db.execute('select data from route_cache where key=?',(key,)).fetchone() if cache else None
  if row:
   r=json.loads(row[0])
   if not self.route_validate(r,g,origin,target):raise ValueError('invalid cached route certificate')
   self.route_hits+=1;return r
  self.route_misses+=1
  best={origin:(0,(origin,))};h=[(0,(origin,),origin)]
  def rank(v):
   a=self.coords.get(v,(0,0,0));b=self.coords.get(target,(0,0,0));return sum((x-y)**2 for x,y in zip(a,b)),v
  while h:
   c,p,u=heapq.heappop(h)
   if best[u]!=(c,p):continue
   for a,b,w in sorted(g['edges'],key=lambda e:rank(e[1])):
    if a!=u:continue
    z=(c+w,p+(b,))
    if b not in best or z<best[b]:best[b]=z;heapq.heappush(h,(z[0],z[1],b))
  if target not in best:raise ValueError('no exact path')
  c,p=best[target];r={'cost':c,'path':list(p),'graphRevision':digest(g),'distanceCertificate':{n:z[0] for n,z in best.items()}}
  if not self.route_validate(r,g,origin,target):raise ValueError('invalid route proof')
  if cache:
   with self.db:self.db.execute('insert or replace into route_cache values(?,?)',(key,canon(r)))
  return r
 def execute(self,q,id):
  if not re.fullmatch('[a-zA-Z0-9_-]{1,64}',id):raise ValueError('proof id')
  old=self.db.execute('select native,final from receipts where id=?',(id,)).fetchone()
  if old:
   n,f=map(json.loads,old)
   if f['requestSha']!=digest(q):raise ValueError('proof id conflict')
   return {'replayed':True,'native':n,'final':f}
  p=self.plan(q)
  if not p['approved']:
   f={'revision':self.revision,'requestSha':digest(q),'preflightKey':p['key'],'approved':False,'reason':'preflight rejected','resultDigest':digest(None),'stages':p['stages']}
   with self.db:
    self.db.execute('insert into receipts values(?,?,?)',(id,'null',canon(f)));self.meta.reflect(self.db,'receita','escriba-ocr',{'id':id,'reason':'preflight rejected'})
   return {'replayed':False,'native':None,'final':f}
  with self.db:self.db.execute('insert into links values(?,?,?,?)',(id,p['key'],self.revision,digest(q)))
  n={};trace=[]
  try:
   self.check_model();path=self.fixture(q['fixture'])
   if not path or sha(path)!=q['fixtureSha']:raise ValueError('source changed before native operation')
   trace.append('source');start=time.perf_counter()
   original=ocr_local.reconhecer(path,'por',q['psm']);trace.append('native-ocr')
   explicit=ocr_local.executar([str(path),'stdout','--tessdata-dir',str(self.data),'-l','por','--oem','1','--psm',str(q['psm'])]);trace.append('explicit-lstm')
   n={'native_receipt':original,'explicit_lstm_text':explicit.strip(),'engine':'Tesseract OCR 5.5, pretrained por LSTM explicitly verified','sourceSha':q['fixtureSha'],'proof_id':id,'elapsed_native_ms':(time.perf_counter()-start)*1000}
   boxes=all(len(w['caixa'])==4 and w['caixa'][0]>=0 and w['caixa'][1]>=0 and w['caixa'][2]>0 and w['caixa'][3]>0 and w['caixa'][0]+w['caixa'][2]<=q['width'] and w['caixa'][1]+w['caixa'][3]<=q['height'] and len(w['linha'])==4 for w in original['palavras'])
   norm=lambda t:' '.join(t.split())
   lines={}
   for w in original['palavras']:lines.setdefault(tuple(w['linha']),[]).append(w['texto'])
   composition='\n'.join(' '.join(ws) for ws in lines.values())
   n['checks']={'nonempty':bool(original['texto'].strip() and original['palavras']),'native_candidate_only':original['estado']=='ocr_nao_revisado','source_preserved':sha(path)==q['fixtureSha'],'lstm_agrees':norm(explicit)==norm(original['texto']),'native_lines_compose':composition==original['texto'],'boxes_in_bounds':boxes}
   trace.append('layout');r=self.route(q['psm']);n['route']=r;trace.append('route')
   ok=all(n['checks'].values())
  except Exception as e:
   n['error']=type(e).__name__+': '+str(e);ok=False
  n['trace']=trace
  conf=self.v31.conformidade({'variantes':[p['order']],'observado':trace})
  gate=self.policy({'nativeVerified':[ok],'conformity':[conf['conforme']],'sourceCurrent':[True]},'evidence')
  mv=self.meta.validate(p['stages'][0]['result']['selected']['passos'])
  f={'revision':self.revision,'requestSha':digest(q),'preflightKey':p['key'],'approved':bool(ok and conf['conforme'] and gate['approved'] and mv[0]),'resultDigest':digest(n),'stages':[self.stage('recipes','conformidade',conf),self.stage('rules','MotorRegras.decidir+valor_fato',gate),self.stage('metacognition','validate/assertion_or_reflect',list(mv))]}
  with self.db:
   self.db.execute('insert into receipts values(?,?,?)',(id,canon(n),canon(f)))
   if f['approved']:
    self.meta.assertion(self.db,id,'ocr_process_verified_not_transcription_approved',True,time.time(),None,f['resultDigest'])
    self.db.execute('insert into graph_evidence values(?,?,?,?)',(id,q['split'],'native_ocr_candidate',canon(n['route'])))
   else:self.meta.reflect(self.db,'receita','escriba-ocr',{'id':id,'reason':n.get('error','native evidence rejected')})
  return {'replayed':False,'native':n,'final':f}
 def oracle_result(self,id,split,exact,proofsha):
  if type(exact)!=bool or split not in ('train','dev','holdout') or not re.fullmatch('[a-f0-9]{64}',proofsha):raise ValueError('oracle receipt shape')
  row=self.db.execute('select split,route from graph_evidence where id=?',(id,)).fetchone()
  if row and row[0]!=split:raise ValueError('split mismatch')
  # train only explicit exact oracle + approved native evidence, never dev/holdout.
  with self.db:
   self.db.execute('insert into validation values(?,?,?,?)',(id,split,int(exact),proofsha))
   if split=='train' and exact and row:self.db.execute('insert into train_proofs values(?,?,?)',(id,row[1],proofsha))
 def coordinates(self):
  ns=sorted(NODES);idx={v:i for i,v in enumerate(ns)};x=np.zeros((len(ns),len(ns)))
  for a,b,w in EDGES:x[idx[a],idx[b]]=1/(1+w)
  rows=self.db.execute('select route from train_proofs').fetchall()
  for (row,) in rows:
   path=json.loads(row)['path']
   for a,b in zip(path,path[1:]):x[idx[a],idx[b]]+=1
  u,s,v=np.linalg.svd(x+x.T);c=u[:,:3]*np.sqrt(s[:3]);rev=digest([self.revision,len(rows),hashlib.sha256(x.tobytes()).hexdigest()])
  with self.db:
   self.db.execute('delete from coordinates');self.db.executemany('insert into coordinates values(?,?,?,?,?)',[(n,*map(float,c[i]),rev) for i,n in enumerate(ns)])
  self.coords={n:tuple(map(float,c[i])) for i,n in enumerate(ns)}
  return {'coords':len(ns),'trainProofs':len(rows),'revision':rev,'scope':'rank-only; OCR external weights unchanged'}
 def stats(self):
  return {'revision':self.revision,'sourceDigest':self.sourceDigest,'tables':{t:self.db.execute('select count(*) from '+t).fetchone()[0] for t in ['preflight','links','receipts','graph_evidence','route_cache','train_proofs','coordinates','validation','mmc30_afirmacoes','mmc30_falhas']},'preflight_hits':self.hits,'preflight_misses':self.misses,'route_hits':self.route_hits,'route_misses':self.route_misses}

