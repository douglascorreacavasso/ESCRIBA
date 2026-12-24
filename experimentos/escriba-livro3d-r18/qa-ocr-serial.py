from pathlib import Path
import os,sys,subprocess,time,re,socket,json,hashlib,urllib.request,urllib.error,base64,threading
from concurrent.futures import ThreadPoolExecutor
import psutil
r=Path(__file__).resolve().parent;src=r/'source';out=r/'proof-ocr-serial';out.mkdir(exist_ok=False)
f=r/'proof-indexeddb-restart/front-restart.png';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();before=sha(f)
data=json.dumps({'image':'data:image/png;base64,'+base64.b64encode(f.read_bytes()).decode()}).encode()
assert psutil.virtual_memory().available/2**30>=10
proc=psutil.Process();proc.cpu_affinity(proc.cpu_affinity()[-1:]);proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
env={k:v for k,v in os.environ.items() if k.lower() in {'systemroot','windir','path','localappdata','appdata','userprofile','programfiles','programfiles(x86)','programw6432','pathext','comspec','homedrive','homepath','programdata','systemdrive','username','computername','processor_architecture','number_of_processors','os'}}
env.update({'TEMP':str(out),'TMP':str(out),'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','OMP_THREAD_LIMIT':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'})
si=subprocess.STARTUPINFO();si.dwFlags|=subprocess.STARTF_USESHOWWINDOW;si.wShowWindow=0
C={};D={};child=None;port=None
with (out/'server.log').open('xb') as log:
 try:
  child=subprocess.Popen([sys.executable,'-B',str(src/'livro3d_local.py'),'--port','0'],cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS,startupinfo=si)
  psutil.Process(child.pid).cpu_affinity(proc.cpu_affinity())
  t=time.monotonic()
  while not port:
   if child.poll() is not None or time.monotonic()-t>7:raise RuntimeError('startup')
   m=re.search(rb'http://127\.0\.0\.1:(\d+)',(out/'server.log').read_bytes())
   if m:port=int(m.group(1))
   else:time.sleep(.05)
  url=f'http://127.0.0.1:{port}'
  def post(origin):
   o=urllib.request.build_opener(urllib.request.ProxyHandler({}));q=urllib.request.Request(url+'/api/ocr-livro3d',data=data,headers={'Origin':origin,'Content-Type':'application/json'},method='POST')
   try:
    with o.open(q,timeout=30) as res:return [res.status,res.read().decode('utf8')]
   except urllib.error.HTTPError as e:return [e.code,e.read().decode('utf8')]
  a=post(url);C['native_ocr_por_success']=a[0]==200 and 'Frente' in json.loads(a[1])['text'];D['native_ocr']=a
  z=post('http://127.0.0.1:1');C['wrong_origin_403']=z[0]==403
  barrier=threading.Barrier(2)
  def worker():barrier.wait(timeout=3);return post(url)
  with ThreadPoolExecutor(max_workers=2) as pool:
   fs=[pool.submit(worker) for _ in range(2)];rows=[x.result() for x in fs]
  C['concurrent_ocr_one_processed_one_busy']=sorted(x[0] for x in rows)==[200,409];D['http_parallel_statuses']=[x[0] for x in rows]
  y=post(url);C['ocr_unlock_after_request']=y[0]==200 and 'Frente' in json.loads(y[1])['text']
 finally:
  if child and child.poll() is None:child.terminate();child.wait(timeout=5)
  if port:
   with socket.socket() as s:s.settimeout(.5);C['owned_port_closed']=s.connect_ex(('127.0.0.1',port))!=0
C['synthetic_input_unchanged']=sha(f)==before
result={'schema':'escriba.r18.ocr-serial-regression/1','server_sha256':sha(src/'livro3d_local.py'),'checks':C,'details':D,'approved':sum(C.values()),'total':len(C),'scope':'Real dedicated HTTP OCR por using previously generated synthetic input, same-origin guard, two concurrent requests and single worker admission; no external connections'}
(out/'proof-sanitized.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(result,ensure_ascii=False))
