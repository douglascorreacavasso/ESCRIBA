"""New R15 route and unchanged CSP; not a repeat of R14 OCR/browser suite."""
import threading,urllib.request,urllib.error,hashlib,json
from pathlib import Path
from http.server import HTTPServer
from livro3d_local import Handler
root=Path(__file__).resolve().parent
server=HTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
origin=f'http://127.0.0.1:{server.server_port}'
def sha(b):return hashlib.sha256(b).hexdigest()
def get(path,host=None):
 req=urllib.request.Request(origin+path,headers={} if host is None else {'Host':host})
 try:
  with urllib.request.urlopen(req,timeout=3)as r:return r.status,r.read(),dict(r.headers)
 except urllib.error.HTTPError as e:return e.code,e.read(),dict(e.headers)
try:
 a,b,h=get('/flap-thickness.js')
 checks={'new_native_route_exact':a==200 and sha(b)==sha((root/'flap-thickness.js').read_bytes()),'mime':h.get('Content-Type','').startswith('text/javascript'),'csp_unchanged':h.get('Content-Security-Policy')=="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'",'wrong_host_denied':get('/flap-thickness.js','example.invalid')[0]==403,'original_source_not_served':get('/original/flap-geometry.js')[0]==404}
 code,body,_=get('/');checks['native_html_opt_in_asset']=code==200 and b'src="flap-thickness.js"'in body and b'id="thick-enable" type="checkbox">'in body
 checks['only_allowlist_new']= (root/'livro3d_local.py').read_bytes().replace(b'"flap-thickness.js":"text/javascript",',b'')==(root/'original/livro3d_local.py').read_bytes()
finally:server.shutdown();server.server_close();thread.join(3)
checks['server_closed']=not thread.is_alive()
proof={'schema':'escriba.flap-thickness-r15.route/1','checks':checks,'passed':sum(checks.values()),'total':len(checks),'asset_sha256':sha(b),'scope':'loopback actual native Handler GET only; no OCR or browser'}
with (root/'proof-r15-route.json').open('x',encoding='utf8')as f:json.dump(proof,f,indent=2);f.write('\n')
print(json.dumps(proof))
