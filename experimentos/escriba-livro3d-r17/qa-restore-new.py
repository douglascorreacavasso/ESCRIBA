from pathlib import Path
import os,sys,subprocess,hashlib,json,time,re,socket
import psutil
from playwright.sync_api import sync_playwright
r=Path(__file__).resolve().parent;source=r/'source';inp=r/'proof-text/synthetic-book.json';out=r/'proof-restore-new';out.mkdir(exist_ok=False)
sha=lambda b:hashlib.sha256(b).hexdigest()
before=sha(inp.read_bytes());e=json.loads(inp.read_text(encoding='utf8'));original=json.loads(e['data']);assert sha(e['data'].encode())==e['sha256']
assert original['title']=='ESCRIBA QA sintético' and len(original['leaves'])==1 and len(original['htr']['lines'])==2
assert psutil.virtual_memory().available/2**30>=10
proc=psutil.Process();proc.cpu_affinity(proc.cpu_affinity()[-1:]);proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
start=time.monotonic();minram=99
def floor():
 global minram
 minram=min(minram,psutil.virtual_memory().available/2**30)
 if minram<8 or time.monotonic()-start>70:raise RuntimeError('resource gate')
C={};D={};errs=[];blocked=[];failure=None;port=None;child=None;caps={}
def check(n,b,d=None):C[n]=bool(b);D[n]=d
env={k:v for k,v in os.environ.items()if k.lower() in {'systemroot','windir','path','localappdata','appdata','userprofile','programfiles','programfiles(x86)','programw6432','pathext','comspec','homedrive','homepath','programdata','systemdrive','username','computername','processor_architecture','number_of_processors','os'}}
env.update({'TEMP':str(out),'TMP':str(out),'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','OMP_THREAD_LIMIT':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'})
si=subprocess.STARTUPINFO();si.dwFlags|=subprocess.STARTF_USESHOWWINDOW;si.wShowWindow=0
with (out/'server.log').open('xb') as log:
 try:
  child=subprocess.Popen([sys.executable,'-B',str(source/'livro3d_local.py'),'--port','0'],cwd=source,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS,startupinfo=si)
  psutil.Process(child.pid).cpu_affinity(proc.cpu_affinity())
  while not port:
   floor();m=re.search(rb'http://127\.0\.0\.1:(\d+)',(out/'server.log').read_bytes())
   if child.poll() is not None:raise RuntimeError('server exit')
   if m:port=int(m.group(1))
   else:time.sleep(.1)
  url='http://127.0.0.1:'+str(port)
  with sync_playwright() as pw:
   ctx=pw.chromium.launch_persistent_context(str(out/'fresh-edge-profile'),executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True,chromium_sandbox=True,viewport={'width':1440,'height':1080},accept_downloads=True,args=['--disable-gpu','--disable-background-networking','--disable-sync','--no-first-run','--disable-default-apps','--disable-component-update','--no-default-browser-check'])
   try:
    ctx.route('**/*',lambda x:x.continue_() if x.request.url.startswith((url+'/','data:','blob:')) else (blocked.append(1),x.abort())[1])
    page=ctx.pages[0];page.set_default_timeout(12000);page.on('pageerror',lambda e:errs.append(type(e).__name__))
    page.goto(url);page.wait_for_selector('#newleaf')
    check('fresh_profile_empty',page.locator('#leaf option').count()==0 and page.locator('#htrcount').inner_text().startswith('0 linhas'))
    page.locator('#tab-backup').click();page.locator('#restore').set_input_files(inp)
    page.wait_for_function("document.querySelector('#status').textContent.includes('Backup restaurado')");floor()
    page.locator('#tab-leitura').click()
    def face(side):
     page.locator('#side').select_option(side);f=original['leaves'][0][side]
     return all(page.locator('#'+k).input_value()==f[k] for k in ['literal','corrected','translation']) and page.locator('#hash').inner_text().endswith(f['image']['hash']) and page.locator('#ocrresult').inner_text()==''
    check('restored_front_three_versions_hash',face('front'));check('restored_back_three_versions_hash',face('back'))
    capture=out/'restored-back.png';page.screenshot(path=str(capture),animations='disabled');caps['back']=sha(capture.read_bytes())
    page.locator('#side').select_option('front');page.locator('#tab-aprender').click();page.locator('#tab-palavras').click()
    check('restored_htr_and_absent_provisional_result',page.locator('#htrcount').inner_text()=='2 linhas · 4 palavras confirmadas.' and page.locator('#htrresult').inner_text()=='')
    page.locator('#tab-glifos').click()
    check('restored_review_unknown_source',page.locator('#review-count').inner_text().startswith('1 recibos') and '[?]' in page.locator('#review-list').inner_text() and original['reviews'][0]['sourceHash'][:12] in page.locator('#review-source').inner_text())
    page.locator('#tab-backup').click()
    with page.expect_download() as ev:page.locator('#export').click()
    f=out/'re-export-synthetic.json';ev.value.save_as(f);v=json.loads(f.read_text(encoding='utf8'));b=json.loads(v['data'])
    check('new_profile_export_exact_book_and_hash',b==original and v['sha256']==sha(v['data'].encode())==e['sha256'])
   finally:ctx.close()
 except Exception as ex:failure=type(ex).__name__;D['exception']=str(ex)[:240]
 finally:
  if child is not None and child.poll() is None:child.terminate();child.wait(timeout=10)
  if port:
   with socket.socket() as s:s.settimeout(.5);check('owned_port_closed',s.connect_ex(('127.0.0.1',port))!=0)
check('source_backup_unchanged',sha(inp.read_bytes())==before);check('no_js_errors',not errs,errs)
result={'schema':'escriba.r17.restore-new-profile/1','candidate_js_sha256':sha((source/'livro3d.js').read_bytes()),'synthetic_backup_sha256':before,'checks':C,'details':D,'captures':caps,'approved':sum(C.values()),'total':len(C),'failure':failure,'external_attempts_blocked':len(blocked),'minimum_ram_gib':minram,'elapsed_s':time.monotonic()-start,'scope':'explicit verified backup restore in completely new isolated browser profile/loopback server; not automatic IndexedDB reload; no real book data.'}
(out/'proof-sanitized.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(result,ensure_ascii=False))
