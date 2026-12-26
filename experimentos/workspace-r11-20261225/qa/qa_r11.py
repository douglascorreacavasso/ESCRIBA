"""Synthetic glyph-like geometry and a made-up text reference. No real book or language inference."""
from pathlib import Path
import os,sys,json,math
from PIL import Image,ImageDraw
from collections import Counter
q=Path(sys.argv[1]);q.mkdir(exist_ok=False)
for k,n in [('ESCRIBA_ACERVO','acervo'),('ESCRIBA_DADOS','data'),('LOCALAPPDATA','profile'),('USERPROFILE','home'),('HOME','home')]:
 p=q/n;p.mkdir(exist_ok=True);os.environ[k]=str(p)
from main import App
from escriba.projeto_revisao import digest
from escriba.r11_linguistics import runs,sequence_summary
from escriba.lingua import Biblioteca
from unittest.mock import patch
from tkinter import filedialog
ac=q/'acervo';out=ac/'_ESCRIBA_RETROATIVO';out.mkdir()
groups=[];ls=[]
patterns=['ABACADABACAD','CADABACABADA','ABACADACABAD']
glyphs={'A':'QA-A','B':'QA-B','C':'QA-C','D':'QA-D'}
for i in range(14):
 im=Image.new('RGB',(580,760),'#f4ebd6');d=ImageDraw.Draw(im)
 d.text((30,25),f'QA GEOMETRIA {i+1:02}',fill='#25211b')
 y0=80;boxes_by=[];seqs=[]
 for li,pat in enumerate(patterns):
  yy=y0+li*180;boxes=[];tokens=[]
  for j,ch in enumerate(pat):
   x=32+j*44;y=yy;size=30
   if ch=='A':d.ellipse((x+3,y+8,x+27,y+30),outline='#28231c',width=3);d.line((x+15,y+5,x+15,y+37),fill='#28231c',width=3)
   elif ch=='B':d.rectangle((x+5,y+8,x+28,y+31),outline='#28231c',width=3)
   elif ch=='C':d.line((x+2,y+30,x+15,y+5,x+30,y+30),fill='#28231c',width=3)
   else:d.line((x+2,y+8,x+28,y+30),fill='#28231c',width=3);d.line((x+2,y+30,x+28,y+8),fill='#28231c',width=3)
   # Distinct explicit missing label at one actual marked location.
   tok=None if i==0 and li==0 and j==2 else glyphs[ch]
   tokens.append(tok);boxes.append([x/580,y/760,(x+35)/580,(y+42)/760])
  seqs.append((tokens,boxes))
 f=ac/f'qa{i:02}.png';im.save(f);ref={'arquivo':f.name,'sha256':digest(f)};g={'id':f'QA-FOLIO-{i+1:02}','referencia':ref,'vistas':[ref],'detalhes':[],'rotulos_candidatos':[str(i+1)]};groups.append(g)
 for li,(tok,boxes) in enumerate(seqs):
  ls.append({'id':f'QA-L{i:02}-{li}','face_candidata':g['id'],'captura':'1:'+ref['sha256']+':imagem','tokens':tok,'caixas':boxes,'faixa':[.04,boxes[0][1],.99,boxes[-1][3]]})
(out/'RECONCILIACAO_FACES.json').write_text(json.dumps({'grupos':groups,'detalhes_sem_referencia':[],'faces_fisicas_esperadas':14,'faces_confirmadas':0}),encoding='utf8')
(out/'CORPUS_PROVISORIO.json').write_text(json.dumps({'linhas':ls}),encoding='utf8')
ref=q/'qa-corpus.txt';ref.write_text(('abacadabacad cabadabacabada abacadacab ad\n'*50),encoding='utf8')
def capture(app,label):
    # Actual synthetic candidate HWND only, never desktop/user windows.
    import ctypes,struct
    from ctypes import wintypes
    u=ctypes.WinDLL('user32');gd=ctypes.WinDLL('gdi32')
    u.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];u.GetAncestor.restype=wintypes.HWND
    h=u.GetAncestor(app.winfo_id(),2)
    u.GetWindowRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)];r=wintypes.RECT();u.GetWindowRect(h,ctypes.byref(r));w,hh=r.right-r.left,r.bottom-r.top
    u.GetWindowDC.argtypes=[wintypes.HWND];u.GetWindowDC.restype=wintypes.HDC
    gd.CreateCompatibleDC.argtypes=[wintypes.HDC];gd.CreateCompatibleDC.restype=wintypes.HDC
    gd.CreateCompatibleBitmap.argtypes=[wintypes.HDC,ctypes.c_int,ctypes.c_int];gd.CreateCompatibleBitmap.restype=wintypes.HANDLE
    gd.SelectObject.argtypes=[wintypes.HDC,wintypes.HANDLE];gd.SelectObject.restype=wintypes.HANDLE
    u.PrintWindow.argtypes=[wintypes.HWND,wintypes.HDC,wintypes.UINT]
    gd.GetDIBits.argtypes=[wintypes.HDC,wintypes.HANDLE,wintypes.UINT,wintypes.UINT,ctypes.c_void_p,ctypes.c_void_p,wintypes.UINT]
    gd.DeleteObject.argtypes=[wintypes.HANDLE];gd.DeleteDC.argtypes=[wintypes.HDC];u.ReleaseDC.argtypes=[wintypes.HWND,wintypes.HDC]
    dc=u.GetWindowDC(h);mem=gd.CreateCompatibleDC(dc);bmp=gd.CreateCompatibleBitmap(dc,w,hh);old=gd.SelectObject(mem,bmp)
    ok=u.PrintWindow(h,mem,2);gd.SelectObject(mem,old)
    hdr=ctypes.create_string_buffer(struct.pack('<IiiHHIIiiII',40,w,-hh,1,32,0,w*hh*4,0,0,0,0));raw=ctypes.create_string_buffer(w*hh*4)
    lines=gd.GetDIBits(mem,bmp,0,hh,raw,hdr,0);gd.DeleteObject(bmp);gd.DeleteDC(mem);u.ReleaseDC(h,dc)
    assert ok and lines==hh
    Image.frombytes('RGB',(w,hh),raw.raw,'raw','BGRX').save(q/(label+'.png'))


checks=[]
def ck(n,v):assert v,n;checks.append(n)
srcs=list(ac.glob('*.png'))+[out/'RECONCILIACAO_FACES.json',out/'CORPUS_PROVISORIO.json',ref];original={x:digest(x) for x in srcs}
a=App();a.geometry('1672x941');a.update();p=a.project_panel;p.cards['@acervo'].invoke();a.update()
items=runs(p.proj);summary=sequence_summary(items,99)
ck('one-gap-splits-runs',len(items)==43 and len(items[0]['tokens'])==2 and items[1]['tokens'][0]=='QA-C')
ck('no-fabricated-pair-across-gap',summary['pairs']==sum(len(x['tokens'])-1 for x in items))
ck('entropy-native-finite',math.isfinite(summary['entropy_bits']) and summary['permutation']['permutacoes']==99)
p.route('08');a.update();p.comp_run();a.update()
ck('native-composition-result',p.comp_result['pronuncia'] is None and p.comp_result['significado'] is None and len(p.comp_photos)==5)
ck('adjacent-table-exact',len(p.comp_table.get_children())==len(summary['transitions']));capture(a,'01-composition')
p.route('09');a.update();ck('native-sequence-control',p.rep_result['permutation']==summary['permutation'])
ck('conditional-probs-normalize',all(abs(sum(x['conditional_frequency'] for x in p.rep_result['transitions'] if x['from']==g)-1)<1e-8 for g in {x['from'] for x in p.rep_result['transitions']}))
capture(a,'02-repetitions')
# Existing local corpus profiles remain readable and unchanged; import one new synthetic corpus.
legacy=Biblioteca(a.lab.base.parent/'linguas');legacy.importar(ref,'QA legado','latino QA','fixture','sintético')
files=list(legacy.pasta.glob('*.json'));legacy_sha={f:digest(f) for f in files}
p.route('10');a.update();ck('legacy-profile-visible',len(p.lang_rows)==1)
for k,v in {'idioma':'QA comparação','escrita':'latino QA','fonte':'fixture nova','licença':'sintético'}.items():p.lang_fields[k].insert(0,v)
with patch.object(filedialog,'askopenfilename',return_value=str(ref)):p.lang_import()
p.lang_compare();a.update()
ck('native-corpora-compare',len(p.lang_result)==2 and all(0<=r['distancia']<=1 for r in p.lang_result))
ck('legacy-profile-intact',all(digest(f)==v for f,v in legacy_sha.items()));capture(a,'03-languages')
p.route('11');a.update();p.phone_run();a.update()
ck('graphic-native-no-phoneme',p.phone_result['consenso']['pronuncia'] is None and p.phone_result['pronuncia'] is None and p.phone_result['significado'] is None)
p.phone_hyp.insert(0,'hipótese QA de som (não confirmada)');p.phone_save();a.update();ck('phonetic-hypothesis-ledger',p.phone_last['decision']=='Hipótese fonética')
p.route('08');a.update();p.route('11');a.update();p.phone_run();a.update();ck('phonetic-hypothesis-readback','hipótese QA de som' in p.phone_history.cget('text'));capture(a,'04-graphic-profile')
p.route('12');a.update()
with patch.object(filedialog,'askopenfilename',return_value=str(ref)):p.dec_import()
p.dec_steps.set('100');p.dec_run();a.update()
ck('native-decipher-result',p.dec_result is not None and p.dec_result['confirmado'] is False and len(p.dec_result['mapa'])==4 and p.dec_result['permutacoes']==199)
ck('model-run-linked',len(p.last_decipher['run_ids'])==len(items) and len(p.dec_result['transcricao_experimental'])==len(items));capture(a,'05-decipher')
p.route('13');a.update();ck('transcription-aligned',len(p.trans_table.get_children())==len(items) and p.trans_table.item('0')['values'][2]==p.last_decipher['result']['transcricao_experimental'][0])
p.trans_hyp.insert('1.0','Hipótese de leitura QA, sem tradução confirmada.')
a.tk.call(a.protocol('WM_DELETE_WINDOW'));a.update();ck('translation-draft-guard',a.winfo_exists() and p.dirty())
p.trans_save();a.update();ck('translation-hypothesis-separated',p.trans_last['decision']=='Hipótese textual' and p.trans_last['source_sha256']==items[0]['source_sha256'])
p.route('01');a.update();p.route('13');a.update();ck('translation-hypothesis-readback','Hipótese de leitura QA' in p.trans_history.cget('text'));capture(a,'06-translation')
p.route('12');a.update()
with patch.object(filedialog,'askopenfilename',return_value=str(ref)):p.dec_import()
p.dec_run();a.update();ck('decipher-retest-valid',p.dec_result is not None)
p.dec_first.delete(0,'end');p.dec_first.insert(0,'100');p.dec_run();a.update();ck('decipher-stale-reset',p.dec_result is None and p.last_decipher is None and not p.dec_table.get_children() and not p.dec_text.get('1.0','end').strip())
p.route('01');a.update();ck('r10-r9-gallery-return',len(p.nav_buttons)==16 and len(p.page_cards)==12)
p.route('15');a.update();ck('r10-factory-preserved',p.current_view=='factory')
p.route('16');a.update();ck('r10-digestor-preserved',p.current_view=='digestor')
ck('original-and-indices-unchanged',all(digest(x)==v for x,v in original.items()))
a.destroy();(q/'proof.json').write_text(json.dumps({'passed':len(checks),'checks':checks,'synthetic_only':True},indent=2),encoding='utf8');print(len(checks),'passed')
