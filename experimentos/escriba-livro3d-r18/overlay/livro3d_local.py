"""Dedicated local-only book server. Uses preinstalled Tesseract Portuguese, not HTR."""
import argparse,base64,csv,io,json,re,shutil,subprocess,tempfile
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from threading import Lock
OCR_LOCK=Lock()
ROOT=Path(__file__).resolve().parent
FILES={"flap-thickness.js":"text/javascript","flap-geometry.js":"text/javascript","review-core.js":"text/javascript","review-ui.js":"text/javascript","livro3d-layout.js":"text/javascript","htr-core.js":"text/javascript","htr-ui.js":"text/javascript","livro3d.html":"text/html","livro3d.js":"text/javascript","livro3d.css":"text/css"}
def ocr(data):
 m=re.fullmatch(r"data:image/(png|jpeg|webp);base64,([A-Za-z0-9+/=]+)",data)
 if not m:raise ValueError("Formato inválido")
 raw=base64.b64decode(m[2],validate=True)
 if len(raw)>12*1024*1024:raise ValueError("Imagem acima de 12 MB")
 exe=shutil.which("tesseract")
 if not exe:raise ValueError("Tesseract não instalado")
 with tempfile.TemporaryDirectory(prefix="escriba-ocr-local-") as td:
  file=Path(td)/("scan."+m[1]);file.write_bytes(raw)
  p=subprocess.run([exe,str(file),"stdout","-l","por","--psm","6","tsv"],capture_output=True,timeout=25,check=True)
 rows=list(csv.DictReader(io.StringIO(p.stdout.decode("utf8","replace")),delimiter="\t"))
 out=[];last=None;words=0
 for r in rows:
  if r["level"]!="5" or not r["text"].strip():continue
  key=(r["block_num"],r["par_num"],r["line_num"])
  if key!=last:out.append([]);last=key
  out[-1].append(r["text"] if float(r["conf"])>=80 else "[?]");words+=1
 return {"text":"\n".join(" ".join(a) for a in out) or "[?]","words":words}
class Handler(BaseHTTPRequestHandler):
 # An idle speculative browser connection cannot monopolize the listener.
 timeout=5
 def log_message(self,*a):pass
 def local(self):return self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}"
 def reply(self,data,status,mime):
  self.send_response(status);self.send_header("Content-Type",mime+"; charset=utf-8");self.send_header("Content-Length",str(len(data)));self.send_header("Cache-Control","no-store");self.send_header("X-Content-Type-Options","nosniff");self.send_header("Content-Security-Policy","default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; object-src 'none'");self.end_headers();self.wfile.write(data)
 def do_GET(self):
  if not self.local():return self.reply(b"local only",403,"text/plain")
  f="livro3d.html" if self.path=="/" else self.path.removeprefix("/")
  if f not in FILES:return self.reply(b"not found",404,"text/plain")
  return self.reply((ROOT/f).read_bytes(),200,FILES[f])
 def do_POST(self):
  from urllib.parse import urlparse
  origin=f"http://127.0.0.1:{self.server.server_port}"
  if not self.local() or self.path!="/api/ocr-livro3d" or self.headers.get("Origin")!=origin or self.headers.get("Content-Type")!="application/json":return self.reply(b"denied",403,"text/plain")
  try:
   n=int(self.headers.get("Content-Length","0"))
   if n<=0 or n>17*1024*1024:raise ValueError("payload inválido")
   image=json.loads(self.rfile.read(n))["image"]
   # Serialise OCR even though static and browser connections are concurrent.
   if not OCR_LOCK.acquire(blocking=False):return self.reply(b"OCR already running",409,"text/plain")
   try:result=ocr(image)
   finally:OCR_LOCK.release()
   self.reply(json.dumps(result,ensure_ascii=False).encode(),200,"application/json")
  except (ValueError,KeyError,TypeError,subprocess.SubprocessError):
   self.reply(b"OCR failed",400,"text/plain")
if __name__=="__main__":
 parser=argparse.ArgumentParser();parser.add_argument("--port",type=int,default=8766);args=parser.parse_args()
 server=ThreadingHTTPServer(("127.0.0.1",args.port),Handler)
 print(f"http://127.0.0.1:{server.server_port}/",flush=True);server.serve_forever()
