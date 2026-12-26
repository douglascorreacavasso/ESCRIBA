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



from types import SimpleNamespace
from tkinter import messagebox,ttk
checks=[]
def ck(n,v):assert v,n;checks.append(n)
srcs=list(ac.glob('*.png'))+[out/'RECONCILIACAO_FACES.json',out/'CORPUS_PROVISORIO.json',ref];original={x:digest(x) for x in srcs}
a=App();errors=[];a.report_callback_exception=lambda *e:errors.append(str(e[1]));a.geometry('1366x768');a.update();p=a.project_panel
ck('startup-no-automatic-project',p.proj is None and a.pesquisado is None and not a.modo_auto)
capture(a,'home-1366')
p.cards['@acervo'].invoke();a.update()
views=['gallery','improve','structure','teaching','atlas','cross','atlas','composition','repetitions','library_languages','sung_language','decipher','translation','graph','factory','digestor']
actual={}
for n in range(1,17):
 route=f'{n:02}';p.nav_buttons[route].invoke();a.update()
 ck('navigation-'+route,p.active==route and len(p.nav_buttons)==16)
 ck('callback-clean-'+route,not errors);actual[route]=p.current_view
 if route=='01':ck('gallery-pager-visible',p.gallery_status.winfo_ismapped() and p.gallery_status.winfo_rooty()+p.gallery_status.winfo_height()<=a.winfo_rooty()+a.winfo_height());p.gallery_canvas.yview_moveto(1);a.update();ck('gallery-scroll-last-row',p.gallery_canvas.yview()[1]>.99);p.gallery_canvas.yview_moveto(0);a.update()
 if getattr(p,'inspector_canvas',None) and p.inspector_canvas.winfo_exists():
  c=p.inspector_canvas;ck('inspector-geometry-'+route,c.winfo_width()>120 and c.winfo_height()>200 and c.bbox('all') is not None)
  c.yview_moveto(1);a.update();ck('inspector-bottom-'+route,c.yview()[1]>.99);c.yview_moveto(0);a.update()
 capture(a,route+'-1366')
 a.geometry('1672x941');a.update();capture(a,route+'-1672');a.geometry('1366x768');a.update()
# Independent per-page crop and feedback, restart source provenance.
p.route('01');a.update();p.page_cards['QA-FOLIO-01'].invoke();a.update()
p.symbols.selection_set(0);p.select_symbol();a.update()
ck('actual-crop',p.pick is not None and bool(p.crop_preview.cget('image')))
oldbox=list(p.pick['box']);p.adjust_mode()
ox,oy=p.origin;w,h=p.photo.width(),p.photo.height()
p.down(SimpleNamespace(x=ox+int(.04*w),y=oy+int(.09*h)));p.up(SimpleNamespace(x=ox+int(.12*w),y=oy+int(.19*h)));a.update()
ck('adjust-crop-source-link',p.pending_box and p.pick['original_box']==oldbox)
p.note.insert('1.0','QA source-bound feedback');p.savebutton.invoke();a.update();ck('feedback-persisted',not p.pending_box and p.events[-1]['symbol']['original_box']==oldbox)
capture(a,'review-1366')
# Seven former inert controls, explicit missing context.
a.b=None;a.p=None;msgs=[]
with patch.object(messagebox,'showinfo',side_effect=lambda *args,**kw:msgs.append(args)):
 for fn in (a.identificar_pagina,a.plano_fotos,a.corpus,a.auditar_alfabeto,a.variantes,a.gramatica,a.nomes):fn()
ck('seven-context-actions',len(msgs)==7)
# All original handles exist. No automatic invocation of costly operations.
methods=['identificar_pagina','plano_fotos','corpus','auditar_alfabeto','variantes','gramatica','nomes','estrutura','fotos','quadros','mesa_traducao','mesa_avulsa','morfologia','decifracao','semantica','ocr_local','memoria','notacao','dicionario','segmentacao','atlas_visual','emblemas_cruzados','narrativas','zoom_isolado','contextos_cruzados','conceitos_contextuais','grafo_investigativo','grafos_cruzados','recorrencias']
ck('29-legacy-callables',all(callable(getattr(a,n,None)) for n in methods))
p.technical_from_menu();a.update();ck('technical-access-project-correct',a._project_technical and a.modo_auto)
a.destroy()
b=App();b.geometry('1366x768');b.update();p=b.project_panel;ck('restart-home',p.proj is None);p.cards['@acervo'].invoke();b.update();p.page_cards['QA-FOLIO-01'].invoke();b.update();ck('restart-feedback-exact',any(x['note']=='QA source-bound feedback' for x in p.events))
ck('no-callback-errors',not errors);ck('all-source-files-unchanged',all(digest(k)==v for k,v in original.items()))
b.destroy();(q/'proof.json').write_text(json.dumps({'passed':len(checks),'checks':checks,'views':actual,'legacy_methods':methods,'synthetic_only':True},indent=2),encoding='utf8');print(len(checks),'passed')
