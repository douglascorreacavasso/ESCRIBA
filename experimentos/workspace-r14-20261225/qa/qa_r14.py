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




import time,numpy as np
from escriba.r14_ptbr import engine,review,grammar,available
from escriba.r14_glyph_experiment import experiment,predict,dataset
checks=[]
def ck(n,v):assert v,n;checks.append(n)
orig={f:digest(f) for f in list(ac.glob('*.png'))+[out/'RECONCILIACAO_FACES.json',out/'CORPUS_PROVISORIO.json']}
ck('pinned-dictionary-resource',available())
d=engine()
ck('native-inflection',all(d.lookup(t) for t in ['casa','casas','escrita','coração','análise']))
ck('invalid-word-detected',not d.lookup('palvra'))
ck('valid-verb-distinction',d.lookup('analise') and d.lookup('análise'))
ck('grammar-positive',len(grammar('Eu vai. As menina. Eles vai. Os livro.'))==4)
ck('grammar-negative',not grammar('Eu vou. As meninas. Eles vão. Os livros.'))
ck('grammar-guard-gender',not grammar('os menina. as livro.'))
r,W,bias,cent=experiment();ck('independent-synthetic-splits',r['source_hash_disjoint'] and r['train']==240 and r['dev']==64 and r['holdout']==96)
ck('synthetic-supervised-vs-baseline',r['passes_synthetic_gate'] and r['gain_pp']>=3)
np.savez_compressed(q/'synthetic_model.npz',W=W,bias=bias,centroid=cent)
with np.load(q/'synthetic_model.npz',allow_pickle=False) as m:
 X,y,_=dataset(14003,24,(-.20,1.10));ck('model-readback-prediction',np.array_equal(predict(X,W,bias),predict(X,m['W'],m['bias'])))
(q/'synthetic-training.json').write_text(json.dumps(r,indent=2),encoding='utf8')
a=App();errs=[];a.report_callback_exception=lambda *e:errs.append(str(e[1]));a.geometry('1366x768');a.update();p=a.project_panel
ck('r13-home-only',not p.nav_buttons and p.proj is None);capture(a,'01-home')
p.cards['@acervo'].invoke();a.update();ck('r13-book',p.current_view=='book');p.mode_mining();a.update();ck('r13-mining',len(p.mining_tabs)==3)
p.mode_writing();a.update();ck('r13-writing',p.current_view=='writing')
p.writing_text.insert('1.0','Eu vai. A palvra.');a.update()
p.writing_suggest();a.update();ck('nonblocking-review-started',p.writing_request is not None)
def wait_review():
 end=time.monotonic()+35
 while p.writing_request is not None and time.monotonic()<end:a.update();time.sleep(.03)
 ck('review-completed-'+str(len(checks)),p.writing_request is None and not errs)
wait_review()
ck('real-mixed-suggestions',any(r['kind']=='gramática' and a=='vou' for r,a in p.writing_options) and any(r['kind']=='ortografia' and a=='palavra' for r,a in p.writing_options))
i=next(i for i,(r,a) in enumerate(p.writing_options) if a=='vou');p.writing_suggestions.selection_set(i);p.writing_explain();a.update();ck('explanation', 'PT-CONC-IR' in p.writing_status.cget('text'));capture(a,'02-review')
p.writing_reject();a.update();ck('reject-keeps-text',p.writing_text.get('1.0','end-1c')=='Eu vai. A palvra.' and p.writing_decisions[-1]['decision']=='rejeitar')
i=next(i for i,(r,a) in enumerate(p.writing_options) if a=='palavra');p.writing_suggestions.selection_clear(0,'end');p.writing_suggestions.selection_set(i);p.writing_apply();a.update();ck('accept-only-selected-span',p.writing_text.get('1.0','end-1c')=='Eu vai. A palavra.' and p.writing_decisions[-1]['decision']=='aceitar')
p.writing_save();a.update();ck('review-decisions-persisted',len(p.writing_last['language_review'])==2 and not p.writing_last['htr_trained'] and not p.dirty());capture(a,'03-accepted')
p.mode_book();a.update();p.mode_writing();a.update();ck('review-decisions-recover',len(p.writing_decisions)==2 and 'A palavra' in p.writing_text.get('1.0','end'))
p.writing_suggest();a.update();p.writing_text.insert('end',' Novo.');a.update();wait_review()
ck('stale-response-rejected','alterado' in p.writing_status.cget('text') and not p.writing_options)
ck('source-preserved',all(digest(f)==v for f,v in orig.items()))
ck('callbacks-clean',not errs)
a.destroy();(q/'proof.json').write_text(json.dumps({'passed':len(checks),'checks':checks,'synthetic_only':True,'training':r},indent=2),encoding='utf8');print(len(checks),'passed')
