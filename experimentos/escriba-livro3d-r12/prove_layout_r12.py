"""R12 independent layout A/B proof through the actual pinned local ESCRIBA server.
Only synthetic pages, generated cursive lines; no real books."""
from pathlib import Path
from contextlib import contextmanager
from PIL import Image,ImageFont,ImageDraw
from playwright.sync_api import sync_playwright,expect
import subprocess,sys,tempfile,os,json,hashlib
ROOT=Path(__file__).resolve().parent
R11=Path(os.environ["ESCRIBA_R11"])
PIN=Path(os.environ["ESCRIBA_R9_PIN"])
EDGE=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
FONTS=[r"C:\Windows\Fonts\segoesc.ttf",r"C:\Windows\Fonts\Freehand521 BT.ttf"]
RESULT=[]
def check(label,condition):
 assert condition,label
 RESULT.append(label)
@contextmanager
def host(root,profile):
 env=dict(os.environ,OMP_NUM_THREADS="1",OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",PYTHONUTF8="1")
 p=subprocess.Popen([sys.executable,"-B","revisao_r9.py",str(PIN),"--perfil",str(profile)],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env)
 try:
  u=p.stdout.readline().strip();assert u.startswith("http://127.0.0.1:"),p.stderr.read();yield u
 finally:
  p.terminate();p.wait(timeout=8)
def line(path,words,style,pt,space=30):
 f=ImageFont.truetype(FONTS[style],pt);widths=[int(f.getlength(w))+12 for w in words];im=Image.new("RGB",(sum(widths)+max(0,len(words)-1)*space+55,pt*3),"#fff8e5");d=ImageDraw.Draw(im);x=26
 for i,w in enumerate(words):d.text((x,pt*.6+i%2),w,font=f,fill="#39251c");x+=widths[i]+space
 im.save(path)
 return path
def page_image(path,n):
 im=Image.new("RGB",(640,840),"#fff1d1");d=ImageDraw.Draw(im);font=ImageFont.truetype(FONTS[0],31)
 d.text((25,55),n+"\nO livro conserva texto e desenho.",font=font,fill="#34251d",spacing=12)
 d.ellipse((145,385,490,730),outline="#177c69",width=7);d.line((190,650,310,430,440,650),fill="#30427d",width=7);im.save(path);return path
def tab(p,n,version):
 if version==11:return
 if n in ("palavras","glifos"):
  if p.locator("#tab-aprender").get_attribute("aria-selected")!="true":p.click("#tab-aprender")
 if p.locator("#tab-"+n).get_attribute("aria-selected")!="true":p.click("#tab-"+n)
def setup(p,version,files):
 front,back,second,flap,train0,train1,test=files
 expect(p.locator("#hash")).to_contain_text("Nenhuma imagem declarada")
 if version==12:expect(p.locator("body")).to_have_attribute("data-layout-ready","true")
 tab(p,"acervo",version);p.fill("#title","Caderno sintético R12 — revisão")
 p.click("#newleaf");p.locator("#image").set_input_files(front);expect(p.locator("#hash")).to_contain_text("SHA-256")
 p.click("#turn");p.locator("#image").set_input_files(back);expect(p.locator("#hash")).to_contain_text("SHA-256")
 tab(p,"abas",version);p.select_option("#hinge","left");p.click("#addflap");p.locator("#flapimage").set_input_files(flap);expect(p.locator("#hash")).to_contain_text("SHA-256")
 p.locator("#angle").evaluate("(e)=>{e.value=75;e.dispatchEvent(new Event('input'))}")
 tab(p,"acervo",version);p.click("#newleaf");p.locator("#image").set_input_files(second);expect(p.locator("#hash")).to_contain_text("SHA-256")
 tab(p,"abas",version);p.select_option("#hinge","top");p.fill("#x","18");p.fill("#y","18");p.click("#addflap");p.locator("#flapimage").set_input_files(flap);expect(p.locator("#hash")).to_contain_text("SHA-256")
 p.locator("#angle").evaluate("(e)=>{e.value=65;e.dispatchEvent(new Event('input'))}")
 p.select_option("#hinge","right");p.fill("#x","30");p.fill("#y","12");p.click("#addflap");p.locator("#angle").evaluate("(e)=>{e.value=95;e.dispatchEvent(new Event('input'))}");p.select_option("#element","page")
 tab(p,"leitura",version);p.fill("#literal","Eu escreve um livro.\nAmanhã [?]");p.fill("#corrected","Eu escrevo um livro.\nAmanhã [?]");p.fill("#translation","Translation draft.\nManual.")
 # Confirm two author-labelled synthetic templates. Capture actual learning tab.
 for f in [train0,train1]:
  tab(p,"palavras",version);p.locator("#htrfile").set_input_files(f);expect(p.locator("#htrresult")).to_contain_text("regiões detectadas")
  p.fill("#htrlabel","pão coração amanhã");p.click("#htrteach");expect(p.locator("#htrresult")).to_contain_text("Correção confirmada")
 tab(p,"palavras",version);p.locator("#htrfile").set_input_files(test);expect(p.locator("#htrresult")).to_contain_text("regiões detectadas")
 p.click("#htrpredict");expect(p.locator("#htrresult")).to_contain_text("Sugestão experimental: coração amanhã pão")
 # Return to reading and top of document before capture.
 tab(p,"acervo",version);tab(p,"leitura",version);p.evaluate("window.scrollTo(0,0)")
def metrics(p):
 return p.evaluate("""() => {const rect=id=>{let r=document.getElementById(id).getBoundingClientRect();return {x:Math.round(r.left),y:Math.round(r.top),width:Math.round(r.width),height:Math.round(r.height),bottom:Math.round(r.bottom),visibleHeight:Math.max(0,Math.round(Math.min(innerHeight,r.bottom)-Math.max(0,r.top)))}};return {viewport:[innerWidth,innerHeight],scrollHeight:document.documentElement.scrollHeight,scrollY:Math.round(scrollY),stage:rect("stage"),world:rect("world"),photo:rect("photo"),rightPanel:document.querySelector("main>aside:last-child").getBoundingClientRect().bottom,fields:["literal","corrected","translation"].map(rect)}}""")
record=[]
with tempfile.TemporaryDirectory(dir=ROOT,prefix="r12-proof-") as td:
 t=Path(td)
 files=(page_image(t/"front.png","Frente"),page_image(t/"back.png","Verso"),page_image(t/"second.png","Segunda folha"),page_image(t/"flap.png","Aba"),line(t/"train0.png",["pão","coração","amanhã"],0,42),line(t/"train1.png",["pão","coração","amanhã"],1,44),line(t/"test.png",["coração","amanhã","pão"],0,47,35))
 third=t/"third.png"
 # Fresh third font, not present in any training samples. Segoe Print is not identical cursive.
 im=Image.new("RGB",(760,140),"#fff8e5");d=ImageDraw.Draw(im);font=ImageFont.truetype(r"C:\Windows\Fonts\segoepr.ttf",43);d.text((24,30),"coração     amanhã     pão",font=font,fill="#39251c");im.save(third)
 orig=[hashlib.sha256(p.read_bytes()).hexdigest() for p in files]
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path=EDGE,headless=True,args=["--disable-gpu","--disable-background-networking","--renderer-process-limit=2"])
  for version,root in ((11,R11),(12,ROOT)):
   with host(root,t/f"r{version}.sqlite3") as url:
    for w,h in ((1366,768),(1920,1080)):
     ctx=b.new_context(viewport={"width":w,"height":h},accept_downloads=True);p=ctx.new_page();errors=[];blocked=[]
     p.on("pageerror",lambda e:errors.append(str(e)));p.on("dialog",lambda e:e.accept())
     def route(r):
      if r.request.url.startswith((url+"/","data:","blob:")):r.continue_()
      else:blocked.append(r.request.url);r.abort()
     p.route("**/*",route);p.goto(url+"/");p.locator("[data-livro3d]").click()
     setup(p,version,files)
     p.locator("#stage").wait_for();before=metrics(p);p.screenshot(path=str(ROOT/f"r{version}-{w}-leitura.png"))
     if version==12:
      check(f"{w} leitura: documento não rola e palco todo visível",before["scrollHeight"]<=h+1 and before["stage"]["visibleHeight"]==before["stage"]["height"] and before["photo"]["visibleHeight"]>=65 and before["world"]["y"]>=before["stage"]["y"]-2 and before["world"]["bottom"]<=before["stage"]["bottom"]+2)
      check(f"{w} leitura: três campos visíveis e conteúdo preservado",all(f["visibleHeight"]==f["height"] and f["height"]>=50 for f in before["fields"]) and p.input_value("#literal")=="Eu escreve um livro.\nAmanhã [?]" and p.input_value("#translation")=="Translation draft.\nManual.")
      check(f"{w} duas faces e três abas",p.locator(".page").count()==2 and p.locator(".flap").count()==3 and p.locator(".flap .flap").count()==1)
      # Read tab keyboard activation and roving focus.
      p.locator("#tab-leitura").focus();p.keyboard.press("ArrowRight")
      check(f"{w} navegação por teclado",p.locator("#tab-aprender").get_attribute("aria-selected")=="true" and p.locator("#tab-aprender").evaluate("e=>document.activeElement===e") and p.locator("#panel-leitura").is_hidden())
     tab(p,"palavras",version);p.locator("#htrresult").scroll_into_view_if_needed()
     after=metrics(p);p.screenshot(path=str(ROOT/f"r{version}-{w}-aprender.png"))
     if version==12:
      check(f"{w} aprendizagem não desloca palco",before["stage"]==after["stage"] and after["scrollY"]==0 and after["stage"]["visibleHeight"]==after["stage"]["height"])
      scroll=p.locator("main>aside:last-child>.tabpages").evaluate("e=>({top:e.scrollTop,height:e.clientHeight,all:e.scrollHeight})")
      check(f"{w} painel independente tem altura limitada",scroll["height"]<=h and scroll["all"]>=scroll["height"])
      # Switch inner learning and return: all previous result controls preserved.
      p.locator("#tab-palavras").focus();p.keyboard.press("ArrowRight");expect(p.locator("#panel-glifos")).to_be_visible();p.keyboard.press("ArrowLeft");expect(p.locator("#htrresult")).to_contain_text("coração amanhã pão")
      check(f"{w} alternância HTR/glifos não perde sugestão",p.locator("#tab-palavras").get_attribute("aria-selected")=="true")
      tab(p,"abas",version);p.locator("#angle").scroll_into_view_if_needed()
      p.screenshot(path=str(ROOT/f"r12-{w}-abas.png"));check(f"{w} aba e HTR simultâneos com palco visível",metrics(p)["stage"]==before["stage"])
      tab(p,"acervo",version);tab(p,"leitura",version)
      p.click("#expandphoto");expect(p.locator("#photodialog")).to_be_visible()
      check(f"{w} ampliação fiel usa a mesma imagem",p.locator("#photodetail").get_attribute("src")==p.locator("#photo img").get_attribute("src"))
      p.locator("#photozoom").evaluate("(e)=>{e.value=175;e.dispatchEvent(new Event('input'))}")
      check(f"{w} zoom do original independente",p.locator("#photodetail").evaluate("e=>e.style.width")=="175%")
      p.keyboard.press("Escape");expect(p.locator("#photodialog")).to_be_hidden();check(f"{w} foco retorna ao fechar original",p.locator("#expandphoto").evaluate("e=>document.activeElement===e"))
      tab(p,"backup",version);p.click("#save");expect(p.locator("#status")).to_contain_text("salvo localmente")
      p.reload();expect(p.locator("#status")).to_contain_text("recuperado")
      check(f"{w} preferência visual e livro recuperados",p.locator("#tab-backup").get_attribute("aria-selected")=="true" and p.input_value("#literal")=="Eu escreve um livro.\nAmanhã [?]" and p.locator(".flap").count()==3)
      tab(p,"palavras",version);p.locator("#htrfile").set_input_files(files[-1]);expect(p.locator("#htrresult")).to_contain_text("regiões detectadas");p.click("#htrpredict");expect(p.locator("#htrresult")).to_contain_text("coração amanhã pão");check(f"{w} novo recorte sem rótulo anterior",p.input_value("#htrlabel")=="")
      if w==1366:
       p.locator("#htrfile").set_input_files(third)
       # Third style is unsupported unless it survives the existing gate; no tuning on this holdout.
       try:
        expect(p.locator("#htrresult")).to_contain_text("regiões detectadas",timeout=4000);p.click("#htrpredict");expect(p.locator("#htrresult")).to_contain_text("Sugestão experimental:");third_result=p.locator("#htrresult").inner_text().splitlines()[0]
       except AssertionError:
        third_result="Abstenção por segmentação/qualidade: "+p.locator("#status").inner_text()
       record.append({"fresh_style":"Segoe Print; not seen in training","words":["coração","amanhã","pão"],"result":third_result,"not_generalized":True})
     check(f"R{version} {w} sem erros JS, externo bloqueado",not errors and all("kaspersky-labs.com/" in x for x in blocked))
     record.append({"version":version,"size":[w,h],"reading":before,"learning":after,"external_attempts_blocked":len(blocked)})
     ctx.close()
  b.close()
 check("Original sintético todas imagens byte a byte",orig==[hashlib.sha256(p.read_bytes()).hexdigest() for p in files])
out={"checks":RESULT,"approved":len(RESULT),"measurements":record,"limits":["R12 layout only, HTR algorithm unchanged","No real author or book validation","Third style one synthetic line only"]}
(ROOT/"prova-r12-layout.json").write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding="utf8");print(json.dumps(out,ensure_ascii=True))

