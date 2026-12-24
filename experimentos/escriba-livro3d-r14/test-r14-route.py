"""Serve only the new authorized route from real R13 local Handler; no OCR/browser."""
import threading,urllib.request,urllib.error,hashlib,json
from pathlib import Path
from http.server import HTTPServer
from livro3d_local import Handler
root=Path(__file__).resolve().parent
server=HTTPServer(('127.0.0.1',0),Handler)
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
origin=f'http://127.0.0.1:{server.server_port}'
def sha(b):return hashlib.sha256(b).hexdigest()
def get(path,host=None):
 r=urllib.request.Request(origin+path,headers={} if host is None else {'Host':host})
 try:
  with urllib.request.urlopen(r,timeout=3) as response:return response.status,response.read(),dict(response.headers)
 except urllib.error.HTTPError as e:return e.code,e.read(),dict(e.headers)
try:
 a,b,h=get('/flap-geometry.js')
 checks={'new_route_native_200_sha':a==200 and sha(b)==sha((root/'flap-geometry.js').read_bytes()),'new_route_js_mime':h.get('Content-Type','').startswith('text/javascript'),'original_CSP_unchanged':h.get('Content-Security-Policy')=="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'",'wrong_host_denied':get('/flap-geometry.js','example.invalid')[0]==403,'unlisted_source_denied':get('/original-livro3d.js')[0]==404}
 code,body,_=get('/');checks['actual_html_loads_new_script']=code==200 and b'src="flap-geometry.js"' in body
finally:
 server.shutdown();server.server_close();thread.join(3)
checks['server_closed']=not thread.is_alive()
assert all(checks.values())
proof={'schema':'escriba.flap.route.r14.qa/1','checks':checks,'new_asset_sha256':sha(b),'scope':'actual loopback Handler GET only; no OCR, GUI, browser, external network, manuscript'}
(root/'proof-r14-route.json').write_text(json.dumps(proof,indent=2)+'\n',encoding='utf8')
print(json.dumps(proof))
