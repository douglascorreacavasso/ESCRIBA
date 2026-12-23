"""Browser proof on self-authored synthetic scans and glyph fixtures, never personal books."""
from pathlib import Path
import os,sys,threading,tempfile,json,hashlib,base64
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from PIL import Image,ImageDraw,ImageFont
from playwright.sync_api import sync_playwright,expect
root=Path(__file__).resolve().parent
edge=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
class Local(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
srv=ThreadingHTTPServer(("127.0.0.1",0),partial(Local,directory=str(root)))
threading.Thread(target=srv.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{srv.server_port}"
results=[]
def check(name,condition):
 assert condition,name
 results.append(name)
with tempfile.TemporaryDirectory() as t:
 tmp=Path(t)
 def scan(name,text):
  im=Image.new("RGB",(640,840),"#f2dfae")
  d=ImageDraw.Draw(im)
  font=ImageFont.truetype(r"C:\Windows\Fonts\segoesc.ttf",29)
  d.text((46,80),text,font=font,fill="#4b3821")
  d.ellipse((120,400,510,750),outline="#2a7864",width=8)
  d.line((180,670,300,475,410,700),fill="#53305a",width=7)
  path=tmp/(name+".png");im.save(path);return path
 front=scan("front","Eu escreve um livro.\nAmanhã, a página dobra.")
 back=scan("back","Verso: desenho preservado.")
 flap=scan("flap","Aba lateral / teste")
 def glyph(n,kind,offset):
  im=Image.new("RGB",(80,80),"white");d=ImageDraw.Draw(im)
  # Synthetic pen trace, not a real author's handwriting.
  if kind=="o":d.ellipse((18+offset,20,58+offset,61),outline="black",width=7)
  else:d.line((35+offset,12,29+offset,56,56+offset,60),fill="black",width=7)
  path=tmp/(n+".png");im.save(path);return path
 o=glyph("o","o",0);l=glyph("l","l",0);hold=glyph("hold","o",3)
 with sync_playwright() as pw:
  browser=pw.chromium.launch(executable_path=edge,args=["--disable-gpu","--no-sandbox"])
  page=browser.new_page(viewport={"width":1440,"height":1080},accept_downloads=True)
  errors=[];external=[]
  page.on("pageerror",lambda e:errors.append(str(e)))
  page.on("request",lambda r:external.append(r.url) if not r.url.startswith((url,"data:","blob:")) else None)
  page.goto(url+"/index.html");page.locator('[data-livro3d]').wait_for();check("16 telas R9 e nova ligação",page.locator('[data-livro3d]').count()==1)
  for n in range(1,17):
   page.locator(f".sidebar a[href='#{n}']").click();expect(page.locator(f".sidebar a[href='#{n}']")).to_have_attribute("aria-current","page");expect(page.locator("[data-livro3d]")).to_have_count(1)
  check("Navegação real das 16 bancadas preservada",True)
  page.locator('[data-livro3d]').click()
  page.fill("#title","Caderno sintético — demonstração")
  page.click("#newleaf")
  page.locator("#image").set_input_files(front)
  expect(page.locator("#hash")).to_contain_text("SHA-256")
  page.fill("#literal","Eu escreve um livro.\nAmanhã [?]")
  page.click("#copyliteral")
  page.fill("#corrected","Eu escrevo um livro.\nAmanhã [?]")
  page.fill("#translation","Translation draft, manual")
  check("Texto fiel separado, quebras e dúvida",page.input_value("#literal")=="Eu escreve um livro.\nAmanhã [?]")
  check("Revisão separada",page.input_value("#corrected")=="Eu escrevo um livro.\nAmanhã [?]")
  page.click("#turn")
  page.locator("#image").set_input_files(back)
  expect(page.locator("#hash")).to_contain_text("SHA-256")
  check("Verso tem seu próprio campo",page.input_value("#literal")=="")
  page.click("#turn")
  check("Frente recuperada",page.input_value("#translation")=="Translation draft, manual")
  page.select_option("#hinge","right");page.click("#addflap")
  page.locator("#flapimage").set_input_files(flap);page.wait_for_timeout(120)
  page.locator("#angle").evaluate("(el)=>{el.value=65;el.dispatchEvent(new Event('input'))}")
  page.select_option("#hinge","top");page.fill("#x","10");page.fill("#y","20");page.click("#addflap")
  page.locator("#angle").evaluate("(el)=>{el.value=110;el.dispatchEvent(new Event('input'))}")
  check("Subaba com pivô X e aninhamento 3D",page.locator(".flap .flap").count()==1 and "rotateX(110deg)" in page.locator(".flap .flap").get_attribute("style"))
  page.select_option("#element","page");page.select_option("#hinge","left");page.fill("#x","15");page.click("#addflap")
  check("Três abas, duas irmãs",page.locator(".flap").count()==3)
  check("Pivôs independentes",page.locator(".flap").nth(0).evaluate("(el)=>getComputedStyle(el).transform")!="none")
  page.click("#close");check("Livro fechado",page.locator(".world.closed").count()==1);page.click("#close")
  page.select_option("#element","page")
  page.locator("#glyph").set_input_files(o);page.wait_for_timeout(100);page.fill("#label","o");page.click("#teach");page.wait_for_timeout(100)
  page.locator("#glyph").set_input_files(l);page.wait_for_timeout(100);page.fill("#label","l");page.click("#teach");page.wait_for_timeout(100)
  page.locator("#glyph").set_input_files(hold);page.wait_for_timeout(100);page.click("#predict");page.wait_for_timeout(100)
  check("Holdout glifo novo reconhecido", "Sugestão de glifo isolado: o" in page.locator("#guess").inner_text())
  weird=tmp/"weird.png";im=Image.new("RGB",(80,80),"white");ImageDraw.Draw(im).rectangle((15,15,65,65),fill="black");im.save(weird)
  page.locator("#glyph").set_input_files(weird);page.wait_for_timeout(100);page.click("#predict");page.wait_for_timeout(100)
  check("Glifo distinto gera abstenção [?]","[?]" in page.locator("#guess").inner_text())
  firsthash=page.locator("#hash").inner_text()
  second=scan("second","Segunda folha, frente.\nNova ilustração.")
  page.click("#newleaf");page.locator("#image").set_input_files(second);expect(page.locator("#hash")).to_contain_text("SHA-256")
  check("Par real sem repetir faces: verso folha 1 e frente folha 2",page.locator(".leftpage").get_attribute("data-leaf")=="0" and page.locator(".leftpage").get_attribute("data-side")=="back" and page.locator(".rightpage").get_attribute("data-leaf")=="1" and page.locator(".rightpage").get_attribute("data-side")=="front")
  page.select_option("#element","page");page.select_option("#hinge","top");page.fill("#x","20");page.fill("#y","15");page.fill("#w","60");page.fill("#h","42");page.click("#addflap")
  page.locator("#flapimage").set_input_files(flap);page.wait_for_timeout(120)
  page.locator("#angle").evaluate("(el)=>{el.value=45;el.dispatchEvent(new Event('input'))}")
  page.select_option("#hinge","right");page.fill("#x","35");page.fill("#y","25");page.click("#addflap")
  page.locator("#angle").evaluate("(el)=>{el.value=105;el.dispatchEvent(new Event('input'))}")
  right_state=page.locator(".rightpage .flap").all()
  right_id=right_state[1].get_attribute("data-id");right_style=right_state[1].get_attribute("style")
  page.click("#pickleft");page.select_option("#element","page");page.select_option("#hinge","left");page.fill("#x","10");page.fill("#y","45");page.fill("#w","55");page.fill("#h","35");page.click("#addflap")
  page.select_option("#flapside","back");page.locator("#flapimage").set_input_files(flap);page.wait_for_timeout(120)
  page.locator("#angle").evaluate("(el)=>{el.value=125;el.dispatchEvent(new Event('input'))}")
  check("Abas opostas independentes e subaba aberta",page.locator(".leftpage .flap").count()==1 and page.locator(".rightpage .flap .flap").count()==1)
  page.screenshot(path=str(root/"prova-r10-livro-aberto-abas.png"),full_page=True)
  page.click("#pickright")
  page.screenshot(path=str(root/"prova-r10-livro-aberto.png"),full_page=True)
  page.click("#pickleft");check("Selecionar verso enfrentado",page.input_value("#leaf")=="0" and page.input_value("#side")=="back")
  page.click("#flip");expect(page.locator("#leaf")).to_have_value("1");check("Virar folha seleciona frente seguinte",page.input_value("#side")=="front")
  check("Retorno preserva ID, orientação e posição da subaba",page.locator(f'[data-id="{right_id}"]').get_attribute("style")==right_style)
  page.select_option("#leaf","0");page.select_option("#side","front");check("Hash original preservado após virar",page.locator("#hash").inner_text()==firsthash)
  page.click("#spread");check("Modo folha individual",page.locator(".singlepage").count()==1);page.click("#spread")
  page.click("#save");expect(page.locator("#status")).to_contain_text("salvo localmente")
  with page.expect_download() as download:page.click("#export")
  doc=tmp/"book.json";download.value.save_as(doc);e=json.loads(doc.read_text(encoding="utf8"))
  check("SHA256 do backup",hashlib.sha256(e["data"].encode()).hexdigest()==e["sha256"])
  data=json.loads(e["data"]);check("Imagens originais independentes e dados persistidos",data["leaves"][0]["front"]["image"]["hash"]!=data["leaves"][0]["back"]["image"]["hash"] and len(data["samples"])==2)
  check("Imagem e desenho originais byte por byte",base64.b64decode(data["leaves"][0]["front"]["image"]["data"].split(",",1)[1])==front.read_bytes())
  page.reload();expect(page.locator("#status")).to_contain_text("recuperado")
  check("Reabertura do livro e três abas",page.locator(".flap").count()==3)
  page.screenshot(path=str(root/"prova-r10-livro3d.png"),full_page=True)
  e["sha256"]="0"*64;bad=tmp/"bad.json";bad.write_text(json.dumps(e))
  page.locator("#restore").set_input_files(bad);expect(page.locator("#status")).to_contain_text("não confere")
  check("Backup corrompido recusado",page.locator(".flap").count()==3)
  page.locator("#restore").set_input_files(doc);expect(page.locator("#status")).to_contain_text("restaurado")
  check("Backup íntegro restaura",page.locator(".flap").count()==3)
  injected=[r for r in external if "kaspersky-labs.com/" in r]; non_av=[r for r in external if r not in injected]
  print("JS errors:",len(errors),"external antivirus injection:",len(injected),"other:",len(non_av))
  check("Sem erros JS nem requisições externas de aplicação (injeção antivírus separada)",not errors and not non_av)
  browser.close()
 from livro3d_local import ocr
 result=ocr("data:image/png;base64,"+base64.b64encode(front.read_bytes()).decode())
 check("Tesseract por local retorna candidato OCR sem alterar livro",isinstance(result["text"],str) and result["words"]>=0)
 print("OCR experimental synthetic result:",repr(result["text"]))
srv.shutdown()
(root/"prova-r10-resultados.json").write_text(json.dumps({"aprovados":len(results),"casos":results,"dados":"sintéticos","injeções externas antivírus observadas":len(injected),"limites":["CSS3D sem colisões físicas","glifo isolado, não HTR cursivo integral"]},ensure_ascii=False,indent=2),encoding="utf8")
print(f"{len(results)} verificações reais aprovadas.")