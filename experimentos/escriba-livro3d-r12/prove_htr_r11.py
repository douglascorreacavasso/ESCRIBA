"""R11 actual browser proof, authored synthetic cursive lines only. No personal book data."""
from pathlib import Path
import hashlib,json,sys,threading,subprocess,tempfile,os,base64,re
from PIL import Image, ImageFont, ImageDraw
from playwright.sync_api import sync_playwright,expect

def tab(page,n):
 if n in ("glifos","palavras"):
  outer=page.locator("#tab-aprender")
  if outer.get_attribute("aria-selected")!="true":outer.click()
 button=page.locator("#tab-"+n)
 if button.get_attribute("aria-selected")!="true":button.click()

ROOT=Path(__file__).resolve().parent
PIN=Path(os.environ["ESCRIBA_R9_PIN"])
EDGE=r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
FONTS=[r"C:\Windows\Fonts\segoesc.ttf",r"C:\Windows\Fonts\Freehand521 BT.ttf"]
PASS=[]
def check(name,b):
 assert b,name
 PASS.append(name)
def line(path,words,style,pt,paper,spacing,offset=0):
 f=ImageFont.truetype(FONTS[style],pt); widths=[int(f.getlength(x))+10 for x in words]
 im=Image.new("RGB",(sum(widths)+max(0,len(words)-1)*spacing+70,pt*3),paper);d=ImageDraw.Draw(im);x=28+offset
 for j,w in enumerate(words):
  d.text((x,pt*.6+(j%2)*offset),w,font=f,fill="#251a16");x+=widths[j]+spacing
 im.save(path)
 return path
def exact(page):
 return page.locator("#htrresult").inner_text().splitlines()[0].removeprefix("Sugestão experimental: ").split()
def load(page,path):
 tab(page,"palavras");page.locator("#htrfile").set_input_files(path)
 expect(page.locator("#htrresult")).to_contain_text("regiões detectadas")
def train(page,path,words):
 load(page,path);tab(page,"palavras");page.fill("#htrlabel"," ".join(words));tab(page,"palavras");page.click("#htrteach")
 expect(page.locator("#htrresult")).to_contain_text("Correção confirmada")
def filehash(p):return hashlib.sha256(p.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory(prefix="r11-htr-",dir=ROOT) as t:
 t=Path(t)
 train_lines=[["amanhã","café","pão"],["coração","açúcar","ação"],["lápis","vovó","mãe"],["órgão","avó","livro"],["médico","você","côco"],["fígado","história","régua"],["casa","fita","rio"]]
 train_paths=[(line(t/f"train-{s}-{i}.png",w,s,42,"#fff8e5",32),w) for s in range(2) for i,w in enumerate(train_lines)]
 # Reserve cases fixed before training, novel order/line pixels; fonts are NOT unseen writers.
 hold_cases=[(0,["pão","coração","amanhã"],47,"#fff4d8",36,2),(1,["açúcar","ação","café"],49,"white",34,1),
             (0,["café","nuvem","ação"],38,"white",27,1),(1,["janela","pão","dado"],37,"#fcf1db",29,0)]
 hold_paths=[(line(t/f"hold-{i}.png",w,s,pt,paper,space,offset),w) for i,(s,w,pt,paper,space,offset) in enumerate(hold_cases)]
 # Separate adversarial challenge; model thresholds frozen before seeing these.
 challenge=[(line(t/f"accent-{s}.png",["pao","cafe","acao"],s,44,"white",35,2),["pao","cafe","acao"]) for s in range(2)]
 challenge.extend([(line(t/f"accent2-{s}.png",["coracao","amanha","acucar"],s,46,"#fff8e5",35,1),["coracao","amanha","acucar"]) for s in range(2)])
 fresh=[(line(t/f"fresh-{s}.png",["lapis","vovo","mae","orgao","avo","lívro"],s,45,"#fff3d8",34,1),["lapis","vovo","mae","orgao","avo","lívro"]) for s in range(2)]
 fresh.extend([(line(t/f"fresh-known-{s}.png",["mãe","lápis","avó","órgão","vovó","livro"],s,37,"white",30,2),["mãe","lápis","avó","órgão","vovó","livro"]) for s in range(2)])
 fresh2=[(line(t/f"fresh2-unknown-{s}.png",["medico","voce","coco","figado","historia","regua"],s,43,"#fff4de",33,1),["medico","voce","coco","figado","historia","regua"]) for s in range(2)]
 fresh2.extend([(line(t/f"fresh2-extra-{s}.png",["cása","fíta","río"],s,46,"white",31,1),["cása","fíta","río"]) for s in range(2)])
 fresh2.extend([(line(t/f"fresh2-known-{s}.png",["fígado","médico","côco","você","régua","história","casa","fita","rio"],s,38,"#fcf5dc",30,2),["fígado","médico","côco","você","régua","história","casa","fita","rio"]) for s in range(2)])
 src=t/"page.png";im=Image.new("RGB",(640,840),"#f8e7c6");d=ImageDraw.Draw(im);d.text((35,110),"Página original: desenho e texto.",font=ImageFont.truetype(FONTS[0],29),fill="#29221c");d.ellipse((160,400,440,650),outline="#006d5b",width=8);im.save(src)
 orig=filehash(src);corpus=[p for p,_ in train_paths+hold_paths];check("Dezoito linhas sintéticas com hashes diferentes",len(set(map(filehash,corpus)))==18)
 env=dict(os.environ,OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",PYTHONUTF8="1")
 p=subprocess.Popen([sys.executable,"-B","revisao_r9.py",str(PIN),"--perfil",str(t/"profile.sqlite3")],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env)
 try:
  url=p.stdout.readline().strip();assert url.startswith("http://127.0.0.1:"),p.stderr.read()
  with sync_playwright() as pw:
   browser=pw.chromium.launch(executable_path=EDGE,headless=True,args=["--disable-gpu","--disable-background-networking","--renderer-process-limit=2"])
   page=browser.new_page(viewport={"width":1440,"height":1080},accept_downloads=True)
   issues=[];blocked=[];page.on("pageerror",lambda e:issues.append(str(e)))
   def route(r):
    if r.request.url.startswith((url+"/","data:","blob:")):r.continue_()
    else:blocked.append(r.request.url);r.abort()
   page.route("**/*",route);page.on("dialog",lambda e:e.accept())
   page.goto(url+"/");expect(page.locator("[data-livro3d]")).to_be_visible();page.locator("[data-livro3d]").click();expect(page.locator("body")).to_have_attribute("data-layout-ready","true")
   tab(page,"acervo");page.click("#newleaf");tab(page,"acervo");page.locator("#image").set_input_files(src);expect(page.locator("#hash")).to_contain_text("SHA-256");h0=page.locator("#hash").inner_text()
   tab(page,"leitura");page.fill("#literal","Eu escreve. [?]");tab(page,"leitura");page.fill("#corrected","Eu escrevo. [?]");tab(page,"leitura");page.fill("#translation","Translation draft.")
   tab(page,"abas");page.select_option("#hinge","top");tab(page,"abas");page.click("#addflap");tab(page,"abas");page.locator("#angle").evaluate("(el)=>{el.value=75;el.dispatchEvent(new Event('input'))}");flap=page.locator(".flap").get_attribute("style")
   tab(page,"abas");page.select_option("#element","page")
   baseline=[]
   for path,w in hold_paths:
    load(page,path);tab(page,"palavras");page.click("#htrpredict");expect(page.locator("#htrresult")).to_contain_text("Sugestão experimental:");baseline.extend(exact(page))
   check("Baseline sem treino abstém todas palavras",len(baseline)==12 and set(baseline)=={"[?]"})
   load(page,hold_paths[0][0]);tab(page,"palavras");page.click("#htrpredict");expect(page.locator("#htrresult")).to_contain_text("Sugestão experimental:")
   page.locator("#htrresult").scroll_into_view_if_needed();page.screenshot(path=str(ROOT/"prova-r11-antes.png"),full_page=True);page.locator("#htrresult").screenshot(path=str(ROOT/"prova-r11-sugestao-antes.png"))
   load(page,train_paths[0][0]);tab(page,"palavras");page.fill("#htrlabel","uma duas");tab(page,"palavras");page.click("#htrteach");expect(page.locator("#status")).to_contain_text("Nenhum exemplo foi gravado")
   check("Correção incompatível não modifica perfil",page.locator("#htrcount").inner_text().startswith("0 linhas"))
   for path,w in train_paths:train(page,path,w)
   expect(page.locator("#htrcount")).to_have_text("14 linhas · 42 palavras confirmadas.")
   tab(page,"palavras");page.click("#htrpredict");expect(page.locator("#status")).to_contain_text("linha inédita")
   tab(page,"palavras");page.click("#htrteach");expect(page.locator("#status")).to_contain_text("Linha já confirmada")
   check("Reenvio e teste de linha ensinada recusados",page.locator("#htrcount").inner_text().startswith("14 linhas"))
   results=[];known={x for line in train_lines for x in line}
   for path,words in hold_paths:
    load(page,path);tab(page,"palavras");page.click("#htrpredict");expect(page.locator("#htrresult")).to_contain_text("Sugestão experimental:");got=exact(page)
    assert len(got)==len(words),(words,got)
    results.append({"expected":words,"suggestions":got,"details":page.locator("#htrresult").inner_text().splitlines()[1:-1]})
   challenge_results=[]
   for path,words in challenge:
    load(page,path);tab(page,"palavras");page.click("#htrpredict");expect(page.locator("#htrresult")).to_contain_text("Sugestão experimental:");challenge_results.append({"expected":words,"suggestions":exact(page),"details":page.locator("#htrresult").inner_text().splitlines()[1:-1]})
   challenge_false=sum(g!="[?]" for c in challenge_results for g in c["suggestions"])
   fresh_results=[]
   for path,words in fresh:
    load(page,path);tab(page,"palavras");page.click("#htrpredict");expect(page.locator("#htrresult")).to_contain_text("Sugestão experimental:");fresh_results.append({"expected":words,"suggestions":exact(page),"details":page.locator("#htrresult").inner_text().splitlines()[1:-1]})
   fresh_false=sum(g not in (y,"[?]") for c in fresh_results for y,g in zip(c["expected"],c["suggestions"]))
   fresh_correct=sum(g==y for c in fresh_results for y,g in zip(c["expected"],c["suggestions"]))
   fresh2_results=[]
   for path,words in fresh2:
    load(page,path);tab(page,"palavras");page.click("#htrpredict");expect(page.locator("#htrresult")).to_contain_text("Sugestão experimental:");fresh2_results.append({"expected":words,"suggestions":exact(page)})
   fresh2_false=sum(g not in (y,"[?]") for c in fresh2_results for y,g in zip(c["expected"],c["suggestions"]))
   fresh2_correct=sum(g==y for c in fresh2_results for y,g in zip(c["expected"],c["suggestions"]))
   metrics={"tokens":sum(len(x["expected"]) for x in results),"known":0,"correct_known":0,"wrong_accepted":0,"known_abstained":0,"unknown":0,"unknown_abstained":0}
   for item in results:
    for y,g in zip(item["expected"],item["suggestions"]):
     if y in known:metrics["known"]+=1;metrics["correct_known"]+=g==y;metrics["known_abstained"]+=g=="[?]"
     else:metrics["unknown"]+=1;metrics["unknown_abstained"]+=g=="[?]"
     metrics["wrong_accepted"]+=g not in (y,"[?]")
   check("Nenhum campo textual ou original alterado",page.input_value("#literal")=="Eu escreve. [?]" and page.input_value("#corrected")=="Eu escrevo. [?]" and page.input_value("#translation")=="Translation draft." and page.locator("#hash").inner_text()==h0 and filehash(src)==orig and page.locator(".flap").get_attribute("style")==flap)
   tab(page,"backup");page.click("#save");expect(page.locator("#status")).to_contain_text("salvo localmente")
   with page.expect_download() as d:tab(page,"backup");page.click("#export")
   back=t/"backup.json";d.value.save_as(back);e=json.loads(back.read_text(encoding="utf8"));book=json.loads(e["data"])
   check("Backup íntegro inclui perfil sem guardar recortes de treinamento",hashlib.sha256(e["data"].encode()).hexdigest()==e["sha256"] and len(book["htr"]["lines"])==14 and all(set(l)=={"hash","words"} for l in book["htr"]["lines"]))
   check("Imagem e desenho originais byte por byte",base64.b64decode(book["leaves"][0]["front"]["image"]["data"].split(",",1)[1])==src.read_bytes())
   page.reload();expect(page.locator("#status")).to_contain_text("recuperado");expect(page.locator("#htrcount")).to_have_text("14 linhas · 42 palavras confirmadas.")
   check("Reabertura preserva perfil, texto e aba",page.input_value("#literal")=="Eu escreve. [?]" and page.locator(".flap").count()==1)
   corrupt=json.loads(e["data"]);corrupt["htr"]["lines"][0]["words"][0]["vec"]="01";payload=json.dumps(corrupt,ensure_ascii=False,separators=(",",":"));bad=t/"bad.json";bad.write_text(json.dumps({"schema":e["schema"],"data":payload,"sha256":hashlib.sha256(payload.encode()).hexdigest()}),encoding="utf8")
   tab(page,"backup");page.locator("#restore").set_input_files(bad);expect(page.locator("#status")).to_contain_text("Amostra HTR inválida")
   check("Restauração inválida recusada mesmo com hash correto",page.locator("#htrcount").inner_text().startswith("14 linhas"))
   tab(page,"backup");page.locator("#restore").set_input_files(back);expect(page.locator("#status")).to_contain_text("restaurado")
   load(page,hold_paths[0][0]);tab(page,"palavras");page.click("#htrpredict");expect(page.locator("#htrresult")).to_contain_text("Sugestão experimental:")
   check("Sugestão reproduzível após restauração",exact(page)==results[0]["suggestions"])
   page.locator("#htrresult").scroll_into_view_if_needed();page.screenshot(path=str(ROOT/"prova-r11-htr.png"),full_page=True);page.locator("#htrresult").screenshot(path=str(ROOT/"prova-r11-sugestao.png"))
   check("Sem erros JS e sem rede externa permitida",not issues and not any("kaspersky-labs.com/" not in x for x in blocked))
   browser.close()
 finally:
  p.terminate();p.wait(timeout=8)
result={"checks":PASS,"approved":len(PASS),"baseline_known_correct":0,"baseline_all_abstain":12,"holdout":results,"metrics":metrics,"accent_challenge":challenge_results,"accent_false_accepted":challenge_false,"fresh_reserve":fresh_results,"fresh_false_accepted":fresh_false,"fresh_correct":fresh_correct,"fresh2_reserve":fresh2_results,"fresh2_false_accepted":fresh2_false,"fresh2_correct":fresh2_correct,"promotion":metrics["wrong_accepted"]==0 and metrics["correct_known"]>=6 and challenge_false==0 and fresh_false==0 and fresh_correct>=8 and fresh2_false==0 and fresh2_correct>=12,"external_attempts_blocked":len(blocked),"limits":["Sintético com duas fontes instaladas, não autores independentes","Vocabulário fechado e segmentação por espaços; não HTR integral","Não aplica texto automaticamente; confiança operacional, não calibrada para livros reais"]}
(ROOT/"prova-r11-resultados.json").write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf8")
print(json.dumps(result,ensure_ascii=True))

