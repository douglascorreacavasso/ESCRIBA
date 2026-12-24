import os,sys,time,json,hashlib,subprocess,socket,ctypes,collections,urllib.parse
from pathlib import Path
from PIL import Image,ImageDraw
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parent
TMP=ROOT/'test-tmp';TMP.mkdir(exist_ok=True)
os.environ.update(TEMP=str(TMP),TMP=str(TMP),PYTHONDONTWRITEBYTECODE='1')
k=ctypes.windll.kernel32;k.SetProcessAffinityMask(k.GetCurrentProcess(),1);k.SetPriorityClass(k.GetCurrentProcess(),0x4000)
EDGE=Path(r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')
def fixture(name,variant):
 im=Image.new('RGB',(180,120),'white');d=ImageDraw.Draw(im)
 if variant==0:
  d.line([(15,50),(20,16),(42,50),(33,37),(22,37)],fill='black',width=4)
  d.line([(95,15),(95,52),(130,52),(130,15),(95,15)],fill='black',width=4)
 elif variant==1:
  d.line([(18,53),(25,18),(48,52),(38,38),(28,38)],fill='black',width=4)
 else:
  d.arc((15,15,55,55),0,360,fill='black',width=5)
 f=TMP/name;im.save(f);return f
first=fixture('synthetic-page.png',0);second=fixture('synthetic-back.png',1);third=fixture('synthetic-flap.png',2)
def port():
 with socket.socket() as s:s.bind(('127.0.0.1',0));return s.getsockname()[1]
def start(directory):
 po=port();p=subprocess.Popen([sys.executable,'-B',str(directory/'livro3d_local.py'),'--port',str(po)],cwd=directory,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW,env=os.environ.copy());line=p.stdout.readline();assert b'127.0.0.1' in line,line;return p,po
def close(p):p.terminate();p.wait(timeout=7)
checks=[]
def wait(page,expr,seconds=8):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  try:
   if page.evaluate(expr):return
  except Exception:pass
  page.wait_for_timeout(70)
 raise AssertionError('UI wait failed: '+expr)
def ck(name,v):
 assert v,name;checks.append(name)
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path=str(EDGE),headless=True,args=['--disable-gpu','--disable-dev-shm-usage','--no-first-run','--disable-background-networking'])
 def setup(directory):
  server,po=start(directory);ctx=browser.new_context(viewport={'width':1366,'height':768},accept_downloads=True)
  blocked=[];ctx.route('**/*',lambda r:r.continue_() if r.request.url.startswith(f'http://127.0.0.1:{po}/') or r.request.url.startswith('data:') else (blocked.append(r.request.url),r.abort()))
  page=ctx.new_page();errs=[];page.on('pageerror',lambda e:errs.append(str(e)))
  try:page.goto(f'http://127.0.0.1:{po}/');page.click('#newleaf');page.locator('#image').set_input_files(first);wait(page,'book.leaves[0].front.image!==null');page.click('#tab-aprender');page.click('#tab-glifos');return server,ctx,page,errs,blocked
  except BaseException:ctx.close();close(server);raise
 s,c,page,err,blocked=setup(ROOT/'base')
 try:
  ck('R12 no durable review UI',page.locator('#review-list').count()==0);page.screenshot(path=str(ROOT/'before.png'));ck('R12 no JS errors',not err)
 finally:c.close();close(s)
 s,c,page,err,blocked=setup(ROOT/'out')
 try:
  ck('candidate review UI visible',page.locator('#review-prepare').is_visible())
  original=page.evaluate('book.leaves[0].front.image.hash')
  page.evaluate("book.leaves[0].front.literal='palavra fiel';book.leaves[0].front.corrected='revisão separada';book.leaves[0].front.translation='tradução separada'")
  for id,v in [('x',10),('y',10),('w',55),('h',55)]:page.fill('#review-'+id,str(v))
  page.fill('#review-w','100000');page.click('#review-prepare');wait(page,"document.getElementById('status').textContent.includes('limites')");ck('malicious crop bounds refused',page.evaluate('book.reviews.length')==0)
  page.fill('#review-w','55');page.click('#review-prepare');wait(page,"document.getElementById('review-result').textContent.includes('[?]')")
  page.click('#review-unknown');wait(page,"document.getElementById('status').textContent.includes('Marque')");ck('manual visual gate',page.evaluate('book.reviews.length')==0)
  page.check('#review-visual');page.click('#review-unknown');wait(page,"book.reviews.length===1")
  wait(page,"document.getElementById('status').textContent.includes('Recibo de revisão local salvo')")
  ck('unknown no label or training',page.evaluate("book.reviews[0].events[0].label===null&&book.samples.length===0"))
  page.check('#review-visual');page.click('#review-unknown');wait(page,"document.getElementById('review-result').textContent.includes('Já registrado')");ck('duplicate unknown ignored',page.evaluate('book.reviews[0].events.length')==1)
  page.fill('#review-label','á');page.check('#review-visual');page.click('#review-correct');wait(page,"book.samples.length===1");wait(page,"document.getElementById('status').textContent.includes('Recibo de revisão local salvo')")
  ck('explicit correction persists event and one sample',page.evaluate("book.reviews[0].events.length===2&&book.reviews[0].events[1].label==='á'&&book.reviews[0].events[1].trained"))
  ck('unchanged original and literal/revision/translation',page.evaluate("book.leaves[0].front.image.hash==="+json.dumps(original)+"&&book.leaves[0].front.literal==='palavra fiel'&&book.leaves[0].front.corrected==='revisão separada'&&book.leaves[0].front.translation==='tradução separada'"))
  ck('no copied pixels in journal',page.evaluate("!JSON.stringify(book.reviews).includes('data:image')"))
  page.locator('#image').set_input_files(second);wait(page,"document.getElementById('status').textContent.includes('Original vinculado')");ck('annotated page replacement blocked',page.evaluate('book.leaves[0].front.image.hash')==original)
  page.locator('#review-prepare').click();wait(page,"document.getElementById('review-result').textContent.includes('Sugestão')");page.locator('#review-list').scroll_into_view_if_needed();page.screenshot(path=str(ROOT/'after.png'))
  page.select_option('#side','back');page.locator('#image').set_input_files(second);wait(page,'book.leaves[0].back.image!==null')
  for id,v in [('x',10),('y',10),('w',55),('h',55)]:page.fill('#review-'+id,str(v))
  page.click('#review-prepare');wait(page,"document.getElementById('review-result').textContent.includes('Sugestão')||document.getElementById('review-result').textContent.includes('[?]')")
  page.check('#review-visual');page.click('#review-unknown');wait(page,'book.reviews.length===2');wait(page,"document.getElementById('status').textContent.includes('Recibo de revisão local salvo')")
  ck('new heldout back face stays independent',page.evaluate("book.reviews[0].target.side==='front'&&book.reviews[1].target.side==='back'&&book.reviews[1].events[0].label===null&&book.samples.length===1"))
  page.click('#tab-abas');page.click('#addflap');page.locator('#flapimage').set_input_files(third);wait(page,'selected().front!==null');page.click('#tab-aprender');page.click('#tab-glifos')
  for id,v in [('x',10),('y',10),('w',55),('h',55)]:page.fill('#review-'+id,str(v))
  page.click('#review-prepare');wait(page,"document.getElementById('review-result').textContent.includes('Sugestão')||document.getElementById('review-result').textContent.includes('[?]')");page.check('#review-visual');page.click('#review-unknown');wait(page,'book.reviews.length===3');wait(page,"document.getElementById('status').textContent.includes('Recibo de revisão local salvo')")
  ck('new flap face independently bound',page.evaluate("book.reviews[2].target.element===selected().id&&book.reviews[2].sourceHash===selected().front.hash"))
  page.reload();wait(page,'book.reviews?.length===3');ck('reopen preserves journal and training count',page.evaluate("book.samples.length===1&&book.reviews[0].events.length===2"));ck('reopen original hash preserved',page.evaluate('book.leaves[0].front.image.hash')==original)
  ck('legacy backup migration',page.evaluate("(()=>{let b=structuredClone(book);delete b.reviews;GlyphReview.validate(b);return b.reviews.length===0})()"))
  ck('tampered source hash rejected',page.evaluate("(()=>{let b=structuredClone(book);b.reviews[0].sourceHash='f'.repeat(64);try{GlyphReview.validate(b);return false}catch{return true}})()"))
  ck('no JS errors',not err); blocked_hosts=dict(collections.Counter(urllib.parse.urlsplit(u).hostname or urllib.parse.urlsplit(u).scheme for u in blocked));print('blocked request host counts',json.dumps(blocked_hosts),flush=True);ck('all nonlocal requests denied by QA route',all(not u.startswith(f'http://127.0.0.1:') for u in blocked));
 finally:c.close();close(s);browser.close()
report={'checks':checks,'passed':len(checks),'scope':'synthetic authored strokes, local isolated browser; no real handwriting recognition claim','cpu_affinity_one':True,'nonlocal_requests_blocked_by_QA_route':blocked_hosts,'no_nonlocal_requests_permitted_by_QA_route':True,'original_fixture_sha256':hashlib.sha256(first.read_bytes()).hexdigest(),'before_png_sha256':hashlib.sha256((ROOT/'before.png').read_bytes()).hexdigest(),'after_png_sha256':hashlib.sha256((ROOT/'after.png').read_bytes()).hexdigest()}
(ROOT/'proof-r13.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps(report,ensure_ascii=False))

