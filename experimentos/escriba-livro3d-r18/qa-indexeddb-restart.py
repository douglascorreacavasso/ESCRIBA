from pathlib import Path
import os,sys,subprocess,hashlib,json,time,re,socket,base64
from PIL import Image,ImageDraw,ImageFont
import psutil
from playwright.sync_api import sync_playwright
r=Path(__file__).resolve().parent;src=r/'source';out=r/'proof-indexeddb-restart';out.mkdir(exist_ok=False)
sha=lambda b:hashlib.sha256(b).hexdigest()
hashfile=lambda p:sha(p.read_bytes())
before={p.name:hashfile(p) for p in src.glob('*') if p.is_file()}
assert before['livro3d.js']=='87d9a35508f781df9ad68b684a8f87364e74df1b91bb207d7aabc27b4a223e89'
assert psutil.virtual_memory().available/2**30>=10
proc=psutil.Process();proc.cpu_affinity(proc.cpu_affinity()[-1:]);proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
start=time.monotonic();minram=99
def floor():
 global minram
 minram=min(minram,psutil.virtual_memory().available/2**30)
 if minram<8 or time.monotonic()-start>90:raise RuntimeError('resource guard')
def scan(name,text,color):
 p=out/name;im=Image.new('RGB',(420,300),'#f8e7c6');d=ImageDraw.Draw(im);d.text((20,50),text,font=ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf',34),fill='#333333');d.rectangle((60,130,180,230),outline=color,width=4);im.save(p);return p
sides={'front':scan('front-restart.png','Frente QA', '#006d5b'),'back':scan('back-restart.png','Verso QA','#6655aa')}
inputs={k:hashfile(v) for k,v in sides.items()}
texts={'front':{'literal':'Frente fiél [?]','corrected':'Frente fiel [?]','translation':'Front draft [?]'},'back':{'literal':'Vresô fiel [?]','corrected':'Verso fiel [?]','translation':'Back draft [?]'}}
C={};D={};errs=[];blocked=[];caps={};failure=None;port=None;child=None;first_sha=None;second_sha=None
def check(n,v,d=None):C[n]=bool(v);D[n]=d
env={k:v for k,v in os.environ.items()if k.lower() in {'systemroot','windir','path','localappdata','appdata','userprofile','programfiles','programfiles(x86)','programw6432','pathext','comspec','homedrive','homepath','programdata','systemdrive','username','computername','processor_architecture','number_of_processors','os'}}
env.update({'TEMP':str(out),'TMP':str(out),'OPENBLAS_NUM_THREADS':'1','OMP_NUM_THREADS':'1','OMP_THREAD_LIMIT':'1','MKL_NUM_THREADS':'1','PYTHONDONTWRITEBYTECODE':'1'})
profile=out/'own-edge-restart'
si=subprocess.STARTUPINFO();si.dwFlags|=subprocess.STARTF_USESHOWWINDOW;si.wShowWindow=0
def own_browser_alive():
 target=str(profile).lower()
 return [p.pid for p in psutil.process_iter(['name','cmdline']) if p.info['name'] and p.info['name'].lower()=='msedge.exe' and any(target in s.lower() for s in p.info['cmdline'] or [])]
def launch(pw,url):
 ctx=pw.chromium.launch_persistent_context(str(profile),executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True,chromium_sandbox=True,viewport={'width':1440,'height':1080},accept_downloads=True,args=['--disable-gpu','--disable-background-networking','--disable-sync','--no-first-run','--disable-default-apps','--disable-component-update','--no-default-browser-check'])
 ctx.route('**/*',lambda x:x.continue_() if x.request.url.startswith((url+'/','data:','blob:')) else (blocked.append(1),x.abort())[1])
 page=ctx.pages[0];page.set_default_timeout(12000);page.on('pageerror',lambda e:errs.append(type(e).__name__))
 return ctx,page
def msg(page,s):page.wait_for_function('(s)=>document.querySelector("#status").textContent.includes(s)',arg=s);floor()
def export(page,name):
 page.locator('#tab-backup').click()
 with page.expect_download() as ev:page.locator('#export').click()
 p=out/name;ev.value.save_as(p);e=json.loads(p.read_text(encoding='utf8'));assert sha(e['data'].encode())==e['sha256'];return p,e,json.loads(e['data'])
def raw_db(page):
 return page.evaluate("""()=>new Promise((resolve,reject)=>{const o=indexedDB.open('escriba-livro3d-r10',1);o.onerror=()=>reject(o.error);o.onsuccess=()=>{const d=o.result;const t=d.transaction('books','readonly'),g=t.objectStore('books').get('active');g.onerror=()=>reject(g.error);g.onsuccess=()=>resolve(g.result);t.oncomplete=()=>d.close()}})""")
def wait_closed():
 t=time.monotonic()+8
 while own_browser_alive() and time.monotonic()<t:time.sleep(.15)
 return not own_browser_alive()
with (out/'server.log').open('xb') as log:
 try:
  child=subprocess.Popen([sys.executable,'-B',str(src/'livro3d_local.py'),'--port','0'],cwd=src,env=env,stdout=log,stderr=subprocess.STDOUT,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS,startupinfo=si)
  psutil.Process(child.pid).cpu_affinity(proc.cpu_affinity())
  while not port:
   floor();m=re.search(rb'http://127\.0\.0\.1:(\d+)',(out/'server.log').read_bytes())
   if child.poll() is not None:raise RuntimeError('server exit')
   if m:port=int(m.group(1))
   else:time.sleep(.1)
  url='http://127.0.0.1:'+str(port)
  with sync_playwright() as pw:
   ctx,page=launch(pw,url)
   try:
    page.goto(url,wait_until='domcontentloaded');page.wait_for_selector('#newleaf')
    check('fresh_profile_no_prior_book',page.locator('#leaf option').count()==0)
    page.locator('#newleaf').click();page.locator('#title').fill('IndexedDB QA sintético restart')
    for side,fp in sides.items():
     page.locator('#side').select_option(side);page.locator('#image').set_input_files(fp);msg(page,'Imagem original preservada')
     for k,v in texts[side].items():page.locator('#'+k).fill(v)
    page.locator('#tab-backup').click();page.locator('#save').click();msg(page,'salvo localmente')
    p1,e1,book1=export(page,'before-close.json');first_sha=hashfile(p1)
    db1=raw_db(page);check('real_indexeddb_active_equals_export',db1==e1,{'payload_sha':e1['sha256']})
    check('synthetic_book_exact_layers_before',all(all(book1['leaves'][0][side][k]==v for k,v in texts[side].items()) and base64.b64decode(book1['leaves'][0][side]['image']['data'].split(',')[1])==sides[side].read_bytes() for side in sides))
   finally:ctx.close()
   check('first_owned_browser_fully_closed',wait_closed());assert not own_browser_alive()
   check('same_server_process_alive_before_restart',child.poll() is None)
   # Fully new browser process, SAME own user-data-dir and SAME loopback port. No restore interaction.
   ctx,page=launch(pw,url)
   try:
    page.goto(url,wait_until='domcontentloaded');msg(page,'recuperado')
    check('automatic_indexeddb_reopen_status',True,page.locator('#status').inner_text())
    db2=raw_db(page);check('raw_indexeddb_read_after_restart_exact',db2==e1)
    page.locator('#tab-leitura').click()
    def face(side):
     page.locator('#side').select_option(side);o=book1['leaves'][0][side]
     return all(page.locator('#'+k).input_value()==v for k,v in texts[side].items()) and page.locator('#hash').inner_text().endswith(o['image']['hash']) and page.locator('#ocrresult').inner_text()==''
    check('auto_reopen_front_text_and_origin',face('front'));check('auto_reopen_back_text_and_origin',face('back'))
    cp=out/'restarted-back.png';page.screenshot(path=str(cp),animations='disabled');caps['restarted-back']=hashfile(cp)
    p2,e2,book2=export(page,'after-restart.json');second_sha=hashfile(p2)
    check('reexport_exact_book_envelope_bytes',book2==book1 and e2==e1 and p2.read_bytes()==p1.read_bytes(),{'file_sha_before':first_sha,'file_sha_after':second_sha})
    check('no_manual_restore_used',True,'first population via actual New leaf+Import image+Save; second browser no restore action')
   finally:ctx.close()
   check('second_owned_browser_fully_closed',wait_closed())
 except Exception as ex:failure=type(ex).__name__;D['exception']=str(ex)[:300]
 finally:
  if child is not None and child.poll() is None:child.terminate();child.wait(timeout=10)
  if port:
   with socket.socket() as s:s.settimeout(.5);check('owned_port_closed',s.connect_ex(('127.0.0.1',port))!=0)
check('source_pins_unchanged',{p.name:hashfile(p) for p in src.glob('*') if p.is_file()}==before)
check('synthetic_inputs_unchanged',all(hashfile(v)==inputs[k] for k,v in sides.items()))
check('no_js_errors',not errs,errs)
result={'schema':'escriba.r17.indexeddb-browser-restart/1','candidate_js_sha256':before['livro3d.js'],'checks':C,'details':D,'captures':caps,'approved':sum(C.values()),'total':len(C),'failure':failure,'minimum_ram_gib':minram,'elapsed_s':time.monotonic()-start,'external_attempts_blocked':len(blocked),'source_hashes':before,'scope':'Real ESCRIBA R17 local entrypoint, synthetic book created by UI, IndexedDB save and read-only raw receipt, fully close and restart own browser profile, same loopback port, automatic recovery and byte-exact re-export; no manual restore, no private profile, no page.reload.'}
(out/'proof-sanitized.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8');print(json.dumps(result,ensure_ascii=False))
