from pathlib import Path
import os,sys,subprocess,hashlib,json,time,re,socket,base64
from PIL import Image,ImageFont,ImageDraw
import psutil
from playwright.sync_api import sync_playwright
r=Path(__file__).resolve().parent;source=r/'source';out=r/'proof-text';out.mkdir(exist_ok=False)
sha=lambda b:hashlib.sha256(b).hexdigest()
hashfile=lambda p:sha(p.read_bytes())
pins=json.loads((r/'source-pins.json').read_text())
before={p.name:hashfile(p) for p in source.glob('*') if p.is_file()}
assert all(before[n]==v['sha256'] for n,v in pins.items() if n!='livro3d.js' or not os.environ.get('ESCRIBA_CANDIDATE_JS'))
if os.environ.get('ESCRIBA_CANDIDATE_JS'):assert before['livro3d.js']==os.environ['ESCRIBA_CANDIDATE_JS']
assert psutil.virtual_memory().available/2**30>=10
proc=psutil.Process();proc.cpu_affinity(proc.cpu_affinity()[-1:]);proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
start=time.monotonic();minram=99
def floor():
 global minram
 minram=min(minram,psutil.virtual_memory().available/2**30)
 if minram<8 or time.monotonic()-start>120:raise RuntimeError('resource guard')
# Reuse R11 authorized synthetic font recipe, novel small line arrangement and page faces.
FONTS=[r'C:\Windows\Fonts\segoesc.ttf',r'C:\Windows\Fonts\Freehand521 BT.ttf']
def line(name,words,style,pt,paper,spacing,offset=0):
 f=ImageFont.truetype(FONTS[style],pt);widths=[int(f.getlength(x))+10 for x in words]
 im=Image.new('RGB',(sum(widths)+max(0,len(words)-1)*spacing+70,pt*3),paper);d=ImageDraw.Draw(im);x=28+offset
 for j,w in enumerate(words):d.text((x,pt*.6+(j%2)*offset),w,font=f,fill='#251a16');x+=widths[j]+spacing
 p=out/name;im.save(p);return p
trains=[(line('train-new-style0.png',['pão','ação'],0,42,'#fff8e5',32),['pão','ação']),(line('train-new-style1.png',['pão','ação'],1,42,'#fff8e5',32),['pão','ação'])]
hold=line('hold-new-mixed.png',['ação','pão','janela'],0,47,'#fff4d8',36,2)
def scan(name,text):
 im=Image.new('RGB',(640,360),'#f8e7c6');d=ImageDraw.Draw(im);d.text((25,70),text,font=ImageFont.truetype(r'C:\Windows\Fonts\arial.ttf',47),fill='#29221c');d.ellipse((165,215,335,300),outline='#006d5b',width=6)
 p=out/name;im.save(p);return p
front=scan('front.png','Livro claro teste');back=scan('back.png','Verso distinto azul')
inputs={p.name:hashfile(p) for p in [front,back,hold,*[p for p,_ in trains]]};assert len(set(inputs.values()))==5
# Faithful intentionally preserves the declared synthetically wrong spelling and [?]; revision/translation are independent authored fixtures.
texts={'front':{'literal':'Livro clrao.\n[?]','corrected':'Livro claro.\n[?]','translation':'Clear book. [Uncertain]'},'back':{'literal':'Vresô azul. [?]','corrected':'Verso azul. [?]','translation':'Blue reverse. [Unknown]'}}
C={};D={};captures={};errs=[];blocked=[];dialogs=[];failure=None;port=None;child=None;http=[]
def check(n,b,detail=None):C[n]=bool(b);D[n]=detail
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
   ctx=pw.chromium.launch_persistent_context(str(out/'edge-own-profile'),executable_path=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe',headless=True,chromium_sandbox=True,viewport={'width':1440,'height':1080},accept_downloads=True,args=['--disable-gpu','--disable-background-networking','--disable-sync','--no-first-run','--disable-default-apps','--disable-component-update','--no-default-browser-check'])
   try:
    ctx.route('**/*',lambda x:x.continue_() if x.request.url.startswith((url+'/','data:','blob:')) else (blocked.append(1),x.abort())[1])
    page=ctx.pages[0];page.set_default_timeout(12000);page.on('pageerror',lambda e:errs.append(type(e).__name__));request_ocr=[];page.on('request',lambda e:request_ocr.append(1) if e.url.endswith('/api/ocr-livro3d') else None)
    # Only explicitly scripted synthetic training confirmations. No generic accept for others.
    decision={'allow':False}
    def dialog(e):
     dialogs.append({'type':e.type,'accepted':decision['allow'] and 'aprendizagem local' in e.message})
     if decision['allow'] and 'aprendizagem local' in e.message:e.accept()
     else:e.dismiss()
    page.on('dialog',dialog)
    page.goto(url);page.wait_for_selector('#newleaf')
    def msg(sel,s):page.wait_for_function('([sel,s])=>document.querySelector(sel).textContent.includes(s)',arg=[sel,s]);floor()
    def tab(id):page.locator('#tab-'+id).click()
    def vals():return {k:page.locator('#'+k).input_value() for k in texts['front']}
    def photo(path):
     page.locator('#image').set_input_files(path);msg('#status','Imagem original preservada')
     return page.locator('#hash').inner_text().split(': ')[-1]
    def capture(name,selector=None):
     p=out/(name+'.png')
     if selector:page.locator(selector).screenshot(path=str(p),animations='disabled')
     else:page.screenshot(path=str(p),animations='disabled')
     captures[name]=hashfile(p)
    def ocr():
     with page.expect_response(lambda e:e.url.endswith('/api/ocr-livro3d')) as ev:page.locator('#ocr').click()
     resp=ev.value;http.append(resp.status);j=resp.json();msg('#ocrresult','Sugestão OCR');return j
    page.locator('#newleaf').click()
    fh=photo(front);page.locator('#title').fill('ESCRIBA QA sintético')
    for k,v in texts['front'].items():page.locator('#'+k).fill(v)
    page.locator('#copyliteral').click() # dismissal, do not overwrite revision
    check('copy_review_cancel_preserves_three_versions',vals()==texts['front'])
    j=ocr();check('front_ocr_native_no_apply',http[-1]==200 and j['words']>=2 and 'Livro' in j['text'] and vals()==texts['front'],j)
    capture('front-ocr')
    # A front OCR suggestion must not be displayed as the back-face reading.
    page.locator('#side').select_option('back')
    check('page_switch_no_stale_ocr','Livro' not in page.locator('#ocrresult').inner_text(),page.locator('#ocrresult').inner_text())
    bh=photo(back)
    for k,v in texts['back'].items():page.locator('#'+k).fill(v)
    j2=ocr();check('back_ocr_native_no_apply',http[-1]==200 and 'Verso' in j2['text'] and vals()==texts['back'],j2)
    check('ocr_label_bound_to_back_hash',bh[:12] in page.locator('#ocrresult').inner_text() and 'verso' in page.locator('#ocrresult').inner_text())
    # Trigger actual onclick then a real selection change before awaited /api/estado returns.
    n=len(request_ocr)
    page.evaluate("()=>{document.getElementById('ocr').click();const s=document.getElementById('side');s.value='front';s.dispatchEvent(new Event('change'))}")
    page.wait_for_timeout(650);floor()
    check('face_change_blocks_pending_ocr',len(request_ocr)==n and page.locator('#ocrresult').inner_text()=='' and vals()==texts['front'],{'new_process_requests':len(request_ocr)-n})
    page.locator('#side').select_option('back')
    # HTR operates on explicit detached synthetic line and must not change either page.
    tab('aprender');tab('palavras')
    def load(p):
     page.locator('#htrfile').set_input_files(p);msg('#htrresult','regiões detectadas')
    load(hold);page.locator('#htrpredict').click();msg('#htrresult','Sugestão experimental:')
    baseline=page.locator('#htrresult').inner_text().splitlines()[0].split(': ',1)[1].split()
    check('empty_htr_abstains',baseline==['[?]']*3,baseline)
    for f,w in trains:
     load(f);page.locator('#htrlabel').fill(' '.join(w));decision['allow']=True;page.locator('#htrteach').click();decision['allow']=False;msg('#htrresult','Correção confirmada')
    check('explicit_synthetic_vocab_two_lines',page.locator('#htrcount').inner_text()=='2 linhas · 4 palavras confirmadas.')
    load(hold);page.locator('#htrpredict').click();msg('#htrresult','Sugestão experimental:')
    htr_result=page.locator('#htrresult').inner_text();got=htr_result.splitlines()[0].split(': ',1)[1].split()
    check('closed_vocab_exact_or_abstention',len(got)==3 and all(g in (y,'[?]') for g,y in zip(got,['ação','pão','janela'])) and got[-1]=='[?]',{'expected':['ação','pão','janela'],'actual':got,'known_correct':sum([got[0]=='ação',got[1]=='pão'])})
    capture('htr-suggestion','#panel-palavras')
    tab('leitura');check('htr_did_not_change_back',vals()==texts['back'])
    page.locator('#side').select_option('front');check('htr_did_not_change_front',vals()==texts['front'])
    # Human review preserves unknown glyph and links exact front source hash/target.
    tab('aprender');tab('glifos')
    for id,v in [('review-x',25),('review-y',70),('review-w',52),('review-h',68)]:page.locator('#'+id).fill(str(v))
    page.locator('#review-prepare').click();msg('#review-result','[?]')
    page.locator('#review-unknown').click();msg('#status','Marque')
    check('unknown_requires_explicit_visual_confirmation',page.locator('#review-count').inner_text().startswith('0 recibos'))
    page.locator('#review-visual').check();page.locator('#review-unknown').click();msg('#status','Recibo de revisão local salvo')
    check('unknown_provenance_no_training',page.locator('#review-count').inner_text().startswith('1 recibos') and '[?]' in page.locator('#review-list').inner_text())
    capture('unknown-review','#panel-glifos')
    # Attempt replace reviewed source; UI must refuse and source hash remains.
    page.locator('#image').set_input_files(back);msg('#status','Original vinculado')
    check('reviewed_source_cannot_be_replaced',page.locator('#hash').inner_text().endswith(fh))
    tab('backup');page.locator('#save').click();msg('#status','salvo localmente')
    with page.expect_download() as ev:page.locator('#export').click()
    f=out/'synthetic-book.json';ev.value.save_as(f);e=json.loads(f.read_text(encoding='utf8'));book=json.loads(e['data']);rr=book['reviews'][0]
    check('export_hash_and_separate_text_layers',sha(e['data'].encode())==e['sha256'] and all(all(book['leaves'][0][side][k]==v for k,v in obj.items()) for side,obj in texts.items()))
    check('original_bytes_hash_and_htr_line_provenance',all(base64.b64decode(book['leaves'][0][side]['image']['data'].split(',')[1])==path.read_bytes() for side,path in [('front',front),('back',back)]) and all(set(x)=={'hash','words'} for x in book['htr']['lines']) and {x['hash'] for x in book['htr']['lines']}=={sha(('data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode()).encode()) for path,_ in trains} and len(book['samples'])==0 and rr['sourceHash']==fh and rr['target']=={'leaf':0,'side':'front','element':'page','face':'page'} and rr['events'][0]['decision']=='unknown' and rr['events'][0]['trained']==False,{'source_hash':fh,'back_hash':bh,'target':rr['target'],'crop_hash':rr['cropHash'],'training_line_hashes':[x['hash'] for x in book['htr']['lines']]})
    # New page of the same isolated profile; reload persisted book texts and front/back.
    page.reload(wait_until='domcontentloaded',timeout=20000);msg('#status','recuperado');tab('leitura')
    check('reopen_front_exact',vals()==texts['front'])
    page.locator('#side').select_option('back');check('reopen_back_exact',vals()==texts['back'])
    capture('reopen-back')
   finally:ctx.close()
 except Exception as ex:failure=type(ex).__name__;D['exception']=str(ex)[:240]
 finally:
  if child is not None and child.poll() is None:child.terminate();child.wait(timeout=10)
  if port:
   with socket.socket() as s:s.settimeout(.5);check('owned_port_closed',s.connect_ex(('127.0.0.1',port))!=0)
check('source_pins_unchanged',{p.name:hashfile(p) for p in source.glob('*') if p.is_file()}==before)
check('input_files_unchanged',all(hashfile(out/n)==h for n,h in inputs.items()))
check('no_js_errors',not errs,errs)
result={'schema':'escriba.r16-r17.text-provenance/1','source_hashes':before,'inputs':inputs,'checks':C,'details':D,'captures':captures,'approved':sum(C.values()),'total':len(C),'failure':failure,'http_ocr_status':http,'dialog_types':dialogs,'external_attempts_blocked':len(blocked),'minimum_ram_gib':minram,'elapsed_s':time.monotonic()-start,'scope':'R16 exact dedicated loopback source; synthetic font-based closed vocabulary R11 method, two explicitly confirmed examples only, not neural HTR or handwritten author test; real Tesseract por OCR separate; front/back independent author-entered faithful/review/translation fields; no automatic translation or correction.'}
(out/'proof-sanitized.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(result,ensure_ascii=False))
