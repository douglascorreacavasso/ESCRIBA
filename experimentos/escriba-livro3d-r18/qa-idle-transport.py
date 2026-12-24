from pathlib import Path
import sys,subprocess,os,socket,time,re,json,urllib.request,hashlib
r=Path(__file__).resolve().parent;src=r/'source';out=r/'proof-idle-transport';out.mkdir(exist_ok=False)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
before=sha(src/'livro3d_local.py');p=None;port=None;idle=None;C={};D={}
si=subprocess.STARTUPINFO();si.dwFlags|=subprocess.STARTF_USESHOWWINDOW;si.wShowWindow=0
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
with (out/'server.log').open('xb') as log:
 try:
  p=subprocess.Popen([sys.executable,'-B',str(src/'livro3d_local.py'),'--port','0'],cwd=src,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS,startupinfo=si)
  t=time.monotonic()
  while port is None:
   if p.poll() is not None or time.monotonic()-t>7:raise RuntimeError('startup')
   m=re.search(rb'http://127\.0\.0\.1:(\d+)',(out/'server.log').read_bytes())
   if m:port=int(m.group(1))
   else:time.sleep(.05)
  def get(timeout):
   with opener.open(f'http://127.0.0.1:{port}/',timeout=timeout) as res:return res.status,len(res.read())
  a=get(2);C['initial_native_get']=a[0]==200 and a[1]>1000
  idle=socket.create_connection(('127.0.0.1',port),timeout=1);time.sleep(.2)
  try:
   b=get(1.4);C['second_get_served_while_idle']=b[0]==200;D['second_status']=b
  except Exception as ex:C['second_get_served_while_idle']=False;D['second_error']=type(ex).__name__
  finally:idle.close();idle=None
  time.sleep(.15);c=get(2);C['get_recovers_after_idle_closed']=c[0]==200
 finally:
  if idle:idle.close()
  if p and p.poll() is None:p.terminate();p.wait(timeout=5)
  if port:
   with socket.socket() as s:s.settimeout(.5);C['owned_port_closed']=s.connect_ex(('127.0.0.1',port))!=0
C['source_unchanged']=sha(src/'livro3d_local.py')==before
result={'schema':'escriba.local-http.idle-transport/1','server_sha256':before,'checks':C,'details':D,'scope':'Actual local dedicated server GET with independent idle TCP socket, no external or personal data'}
(out/'proof-sanitized.json').write_text(json.dumps(result,indent=2));print(json.dumps(result))
