"""Targeted R13 actual export/restore gate, distinct authored fixture."""
import os,sys,time,json,hashlib,subprocess,socket,ctypes
from pathlib import Path
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parent;TMP=ROOT/'test-tmp';TMP.mkdir(exist_ok=True);os.environ.update(TEMP=str(TMP),TMP=str(TMP),PYTHONDONTWRITEBYTECODE='1')
k=ctypes.windll.kernel32;k.SetProcessAffinityMask(k.GetCurrentProcess(),1);k.SetPriorityClass(k.GetCurrentProcess(),0x4000)
im=Image.new('RGB',(100,80),'white');d=ImageDraw.Draw(im);d.line([(15,55),(15,15),(42,15),(49,25),(39,36),(15,36)],fill='black',width=4);f=TMP/'backup-distinct-synthetic.png';im.save(f)
with socket.socket() as s:s.bind(('127.0.0.1',0));po=s.getsockname()[1]
p=subprocess.Popen([sys.executable,'-B',str(ROOT/'out'/'livro3d_local.py'),'--port',str(po)],cwd=ROOT/'out',stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW,env=os.environ.copy())
assert b'127.0.0.1' in p.stdout.readline()
origin=f'http://127.0.0.1:{po}/'
def wait(page,expr):
 end=time.monotonic()+8
 while time.monotonic()<end:
  try:
   if page.evaluate(expr):return
  except Exception:pass
  page.wait_for_timeout(70)
 raise AssertionError(expr)
checks=[]
def ck(n,v):assert v,n;checks.append(n)
try:
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True,args=['--disable-gpu','--no-first-run','--disable-background-networking'])
  def ctx():
   c=browser.new_context(accept_downloads=True);c.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin) or r.request.url.startswith('data:') or r.request.url.startswith('blob:') else r.abort());pg=c.new_page();pg.goto(origin);return c,pg
  c,pg=ctx();pg.click('#newleaf');pg.locator('#image').set_input_files(f);wait(pg,'book.leaves[0].front.image!==null');original=pg.evaluate('book.leaves[0].front.image.hash')
  pg.click('#tab-aprender');pg.click('#tab-glifos')
  for key,val in [('x','10'),('y','10'),('w','50'),('h','55')]:pg.fill('#review-'+key,val)
  pg.click('#review-prepare');wait(pg,"document.getElementById('review-result').textContent.includes('[?]')")
  pg.fill('#review-label','p');pg.check('#review-visual');pg.click('#review-correct');wait(pg,'book.reviews.length===1');wait(pg,"document.getElementById('status').textContent.includes('Recibo de revisão local salvo')")
  pg.click('#tab-backup')
  with pg.expect_download() as dl:pg.click('#export')
  dest=TMP/'backup-synthetic-r13.json';dl.value.save_as(dest)
  envelope=json.loads(dest.read_text(encoding='utf-8'));ck('export SHA validated',hashlib.sha256(envelope['data'].encode()).hexdigest()==envelope['sha256']);ck('journal no pixel copy','data:image' not in json.dumps(json.loads(envelope['data'])['reviews']))
  c.close();c,pg=ctx();wait(pg,'book.leaves.length===0');pg.click('#tab-backup');pg.locator('#restore').set_input_files(dest);wait(pg,'book.reviews?.length===1');wait(pg,"document.getElementById('status').textContent.includes('Backup restaurado')")
  ck('actual backup restored into fresh context',pg.evaluate("book.samples.length===1&&book.reviews[0].events[0].label==='p'"));ck('backup original SHA identical',pg.evaluate('book.leaves[0].front.image.hash')==original)
  c.close();browser.close()
finally:p.terminate();p.wait(timeout=8)
report={'checks':checks,'passed':len(checks),'scope':'distinct synthetic authored scan, fresh contexts, actual UI export and restore, no original books or published pixels'}
(ROOT/'proof-r13-backup.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False))

