"""CAIN R24 local planner service: immutable calibrated memory + isolated typed requests."""
from pathlib import Path
import hashlib,json,os,re,secrets,shutil,subprocess,threading,time
LOCK=threading.Lock()
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def hashes(root):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file() and p.name!='MANIFEST.json' and '__pycache__' not in p.parts}
def verified_assets(root):
    given=json.loads((root/'MANIFEST.json').read_text(encoding='utf8'))
    if hashes(root)!=given:raise ValueError('Componentes R24 não correspondem ao manifesto.')
def node():
    n=shutil.which('node.exe' if os.name=='nt' else 'node')
    if not n:raise ValueError('Node.js 22.15+ não disponível; contratos R19 permanecem utilizáveis.')
    return n
def guard():
    import psutil
    ram=psutil.virtual_memory().available/2**30;cpu=psutil.cpu_percent(.5)
    if ram<10.5 or cpu>=55:raise ValueError(f'Aguardando recursos: {ram:.1f} GiB livres / {cpu:.1f}% CPU.')
    return {'ram_gib':round(ram,2),'cpu_pct':round(cpu,1)}
def read_history(data):
    p=data/'r24-history.json'
    if not p.exists():return []
    if p.stat().st_size>2*1024*1024:raise ValueError('Histórico excede o limite; preserve o arquivo antes de reabrir.')
    x=json.loads(p.read_text(encoding='utf8'))
    if not isinstance(x,list):raise ValueError('Histórico inválido.')
    return x[-100:]
def save(data,h):
    data.mkdir(parents=True,exist_ok=True)
    p=data/'r24-history.json';t=data/('r24-history-'+secrets.token_hex(6)+'.tmp')
    t.write_text(canonical(h[-100:]),encoding='utf8');os.replace(t,p)
def source_root(root):return root/'planning'
def check_result(q,r):
    c=q['context'];target=c['target'];actions={a['id']:a for a in c['actions']}
    if not isinstance(r.get('used'),int) or not 0<=r['used']<=q['constraints']['budget']:raise ValueError('Trabalho fora do orçamento.')
    if r.get('status') not in ('proposed','abstain_budget','abstain_no_verified_plan'):raise ValueError('Estado desconhecido.')
    if not isinstance(r.get('alternatives'),list) or len(r['alternatives'])>q['constraints']['alternatives']:raise ValueError('Número de alternativas inválido.')
    if bool(r['alternatives'])!=(r['status']=='proposed'):raise ValueError('Resultado inconsistente.')
    def satisfy(v,rr):return all(lo<=v[i]<=hi for i,lo,hi in rr)
    proofs=[]
    for a in r['alternatives']:
        if not isinstance(a['path'],list) or len(a['path'])>c['horizon']:raise ValueError('Caminho inválido.')
        v=list(c['initial']);roles=[]
        for id in a['path']:
            op=actions[id]
            if not satisfy(v,op['requires']):raise ValueError('Pré-condição não satisfeita.')
            t=list(v)
            for i,d in op['delta']:t[i]+=d
            for i,d in op['assign']:t[i]=d
            if t==v or not all(0<=x<=c['limits'][i] for i,x in enumerate(t)):raise ValueError('Transição inválida.')
            roles.append(op['role']);v=t
        if not satisfy(v,target) or v!=a['state'] or roles!=a['roles'] or len(a['path'])!=a['cost']:raise ValueError('Recebedor independente recusou proposta.')
        proofs.append({'alternative':a['id'],'verified_state':v,'valid':True,'steps':len(a['path']),'path_sha':digest(a['path'])})
    return proofs
def request(root,data,body):
    if not isinstance(body,dict) or set(body)!={'request','mode'} or body['mode'] not in ('adaptive','base'):raise ValueError('Contrato de requisição inválido.')
    q=body['request'];raw=canonical(q).encode()
    if len(raw)>65536 or not isinstance(q,dict) or q.get('version')!=3 or q.get('goal')!='plan':raise ValueError('Somente contrato de planejamento v3, até 64 KiB.')
    rdir=source_root(root);verified_assets(rdir);res=guard();exe=node()
    version=subprocess.run([exe,'--version'],capture_output=True,text=True,timeout=8,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    m=re.match(r'v(\d+)\.(\d+)',version.stdout.strip())
    if not m or (int(m[1]),int(m[2]))<(22,15):raise ValueError('Node.js 22.15+ necessário.')
    memory=json.loads((rdir/'calibration.json').read_text(encoding='utf8')) if body['mode']=='adaptive' else {}
    command=[exe,'--permission','--allow-fs-read='+str(rdir),str(rdir/'bridge-r24.cjs')]
    out=subprocess.run(command,input=canonical({'action':'request','request':q,'memory':memory}),capture_output=True,text=True,encoding='utf8',errors='replace',timeout=30,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0))
    try:result=json.loads(out.stdout.strip().splitlines()[-1])
    except Exception:raise ValueError('Motor R24 não respondeu.')
    if out.returncode or not result.get('ok'):raise ValueError('Contrato recusado: '+str(result.get('error','inválido'))[:160])
    r=result['result'];proofs=check_result(q,r)
    rec={'schema':'cain-r24-receipt/1','mode':body['mode'],'request_sha':digest(q),'route':r.get('route'),'budget':q['constraints']['budget'],'used':r['used'],'status':r['status'],'verified':proofs,'time_utc':time.time(),'scope':'Planejamento tipado; prova de transições, sem execução de operações externas ou homologação.'}
    rec['receipt']=digest(rec)
    h=read_history(data);h.append(rec);save(data,h)
    return {'result':r,'receipt':rec,'resources':res,'memory_scope':'Calibração sintética imutável; feedback de preferência não altera estratégia, pesos ou contratos.'}
def feedback(data,body):
    if not isinstance(body,dict) or set(body)!={'receipt','rating'} or body['rating'] not in ('useful','not_useful') or not isinstance(body['receipt'],str):raise ValueError('Feedback inválido.')
    h=read_history(data);r=next((x for x in h if x.get('receipt')==body['receipt']),None)
    if not r or 'rating' in r:raise ValueError('Recibo inexistente ou avaliação já registrada.')
    if r['status']!='proposed':raise ValueError('Sem plano para avaliar.')
    # Audit exact receipt before updating local preference; no model/calibration mutations.
    if digest({k:v for k,v in r.items() if k!='receipt'})!=r['receipt']:raise ValueError('Recibo corrompido.')
    r['rating']=body['rating'];save(data,h)
    return {'ok':True,'rating':r['rating'],'scope':'Preferência local; sem alteração de política ou promoção.'}
def dispatch(root,data,route,body):
    if not LOCK.acquire(False):raise ValueError('Bancada ocupada; aguarde.')
    try:
        if route=='/plan24':return request(root,data,body)
        if route=='/plan24-feedback':return feedback(data,body)
        if route=='/plan24-history':
            if body!={}:raise ValueError('Consulta inválida.')
            return {'history':read_history(data)[-20:],'node_available':bool(shutil.which('node.exe' if os.name=='nt' else 'node'))}
        raise ValueError('Rota desconhecida.')
    finally:LOCK.release()
