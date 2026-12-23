"""Real R9 pinned source server + integrated OCR UI test, synthetic image only."""
import subprocess,sys,tempfile,os,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from playwright.sync_api import sync_playwright,expect

def tab(page,n):
 if n in ("glifos","palavras"):
  outer=page.locator("#tab-aprender")
  if outer.get_attribute("aria-selected")!="true":outer.click()
 button=page.locator("#tab-"+n)
 if button.get_attribute("aria-selected")!="true":button.click()

root=Path(__file__).resolve().parent
pin=Path(os.environ["ESCRIBA_R9_PIN"])
edge=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
with tempfile.TemporaryDirectory(prefix="escriba-R10-native-") as td:
 path=Path(td)
 i=Image.new("RGB",(750,260),"white");d=ImageDraw.Draw(i);d.text((20,50),"Página sintética.\nAmanhã, livro.",font=ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf",40),fill="black");scan=path/"test.png";i.save(scan)
 p=subprocess.Popen([sys.executable,"-B","revisao_r9.py",str(pin),"--perfil",str(path/"profile.sqlite3")],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=dict(os.environ,OPENBLAS_NUM_THREADS="1",PYTHONUTF8="1"))
 try:
  url=p.stdout.readline().strip()
  if not url.startswith("http://127.0.0.1:"):raise RuntimeError(p.stderr.read())
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=edge,headless=True,args=["--disable-gpu","--renderer-process-limit=2"]);page=browser.new_page(viewport={"width":1440,"height":1080})
   errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
   page.goto(url+"/");expect(page.locator("[data-livro3d]")).to_be_visible()
   page.locator("[data-livro3d]").click();expect(page.locator("body")).to_have_attribute("data-layout-ready","true");tab(page,"acervo");page.click("#newleaf");tab(page,"acervo");page.locator("#image").set_input_files(scan);expect(page.locator("#hash")).to_contain_text("SHA-256");tab(page,"leitura");page.click("#ocr");expect(page.locator("#ocrresult")).to_contain_text("Sugestão OCR");assert page.input_value("#literal")=="";assert not errors
   result=page.locator("#ocrresult").inner_text();print(result)
   page.screenshot(path=str(root/"prova-r10-ocr-native.png"),full_page=True);browser.close()
 finally:
  p.terminate();p.wait(timeout=8)
(root/"prova-r10-native.json").write_text(json.dumps({"servidor":"R9 real pin e R10 módulo","OCR":result,"transcricao_fiel_inalterada":True,"erros_js":0},ensure_ascii=False,indent=2),encoding="utf8")
print("Native R9 + R10 OCR UI approved.")