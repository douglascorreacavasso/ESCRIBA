"""Locally generated synthetic geometry only, no user content."""
from pathlib import Path
import os,sys,json,hashlib,shutil
from PIL import Image,ImageDraw
from types import SimpleNamespace
q=Path(sys.argv[1]);q.mkdir(parents=True,exist_ok=False)
for k,n in [('ESCRIBA_ACERVO','acervo'),('ESCRIBA_DADOS','data'),('LOCALAPPDATA','profile'),('USERPROFILE','home'),('HOME','home')]:
    p=q/n;p.mkdir(exist_ok=True);os.environ[k]=str(p)
from main import App
from escriba.projeto_revisao import digest
ac=q/'acervo';out=ac/'_ESCRIBA_RETROATIVO';out.mkdir()
def write(p,x):p.write_text(json.dumps(x),encoding='utf8')
def im(p,x):
    a=Image.new('RGB',(320,420),'#f3e8cf');d=ImageDraw.Draw(a);d.rectangle((40,50,85,90),outline='black',width=3);d.ellipse((160,170,200,210),outline='black',width=3);d.line((60,200,100,240+x),fill='black',width=4);a.save(p)
g=[]
for i in range(2):
    p=ac/f'qa{i}.png';im(p,i);ref={'arquivo':p.name,'sha256':digest(p)};g.append({'id':f'qa-face-{i}','referencia':ref,'vistas':[ref],'detalhes':[],'rotulos_candidatos':[str(i+1)]})
write(out/'RECONCILIACAO_FACES.json',{'grupos':g,'detalhes_sem_referencia':[],'faces_fisicas_esperadas':2,'faces_confirmadas':0})
write(out/'CORPUS_PROVISORIO.json',{'linhas':[{'id':'L1','face_candidata':g[0]['id'],'captura':'1:'+g[0]['referencia']['sha256']+':imagem','tokens':['qa-group',None],'caixas':[[.125,.119,.265,.214],[.5,.405,.625,.5]],'faixa':[.1,.1,.7,.55]}]})
# Sentinel original files before any review.
original={p:str(digest(p)) for p in [ac/'qa0.png',ac/'qa1.png',out/'RECONCILIACAO_FACES.json',out/'CORPUS_PROVISORIO.json']}
a=App();a.update();p=a.project_panel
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
def ck(name,v):assert v,name;checks.append(name)
checks=[]
print('startup',p.winfo_ismapped(),a.pesquisado is None,a.modo_auto,a.state(),p.winfo_manager(),flush=True)
ck('startup-projects-not-auto',p.winfo_ismapped() and a.pesquisado is None and not a.modo_auto)
ck('blue-card', '@acervo' in p.cards);capture(a,'01-project-home')
ck('16-canonical-nav',len(p.nav_buttons)==16)
p.cards['@acervo'].invoke();a.update()
ck('gallery-index',len(p.page_cards)==2);capture(a,'02-acervo-grid')
p.change_filter('Pendentes');a.update();ck('pending-filter',list(p.page_cards)==['qa-face-1'])
p.change_filter('Todos');a.update()
p.query.set('qa-face-0');p.gallery_cards(reset=True);ck('search-folio',list(p.page_cards)==['qa-face-0']);p.query.set('');p.gallery_cards(reset=True)
p.page_cards['qa-face-0'].invoke();a.update()
ck('correct-archive-page',p.proj.ident=='@acervo' and p.row['id']=='qa-face-0')
ck('candidate-and-ungrouped',p.symbols.size()==2 and 'Sem grupo' in p.symbols.get(1))
old=p.photo.width();p.adjust_zoom(1.25);ck('zoom-active',p.photo.width()>old);p.fit()
p.toggle_boxes();ck('boxes-toggle',not p.show_boxes);p.toggle_boxes()
p.symbols.selection_set(1);p.select_symbol();a.update();ck('red-selectable',p.pick['label']=='Sem grupo');ck('native-crop',bool(p.crop_preview.cget('image')))
p.decision.set('Corrigir marcação');p.note.insert('1.0','QA only: outline differs');p.savebutton.invoke();a.update()
ck('review-page-label', '1 feedback' in p.pages.get(0))
ck('history-available',p.histlist.size()==1)
ck('feedback-saved',len(p.ledger.list(p.proj.namespace,p.row['id'],p.source['sha']))==1);capture(a,'02-symbol-review')
p.note.insert('1.0','QA draft sentinel');p.pages.selection_clear(0,'end');p.pages.selection_set(1);p.select_page();a.update()
ck('unsaved-draft-retained',p.row['id']=='qa-face-0' and 'QA draft' in p.note.get('1.0','end'))
a.tk.call(a.protocol('WM_DELETE_WINDOW'));a.update()
ck('native-close-keeps-draft',a.winfo_exists() and 'QA draft' in p.note.get('1.0','end'))
p.note.delete('1.0','end')
p.pages.selection_clear(0,'end');p.pages.selection_set(1);p.select_page();a.update()
ck('missing-processing-visible','Sem marcações' in p.pagelabel.cget('text') and p.symbols.size()==0);capture(a,'03-missing-marking')
ck('no-cross-page-selection',p.pick is None and '0 feedback' in p.history.cget('text'))
ox,oy=p.origin;p.down(SimpleNamespace(x=ox+10,y=oy+10));p.up(SimpleNamespace(x=ox+30,y=oy+40));a.update()
ck('manual-box',p.pick and p.pick['status']=='Nova indicação na origem')
p.note.insert('1.0','QA missing marking');p.savebutton.invoke();a.update()
ck('separate-page-feedback',len(p.ledger.list(p.proj.namespace,p.row['id'],p.source['sha']))==1)
# Create two local projects same basename, partial page list visible.
local=a.lab.novo('QA outro livro');lp=a.lab.base/local/'p_synthetic';lp.mkdir();shutil.copy2(ac/'qa0.png',lp/'original.bin');write(lp/'meta.json',{'nome':'QA sem processamento','sha256':digest(lp/'original.bin'),'estado':'pendente'})
p.home();a.update();p.cards[local].invoke();a.update();p.page_cards['p_synthetic'].invoke();a.update()
ck('local-unprocessed-visible',p.proj.ident==local and 'Falta processar' in p.pagelabel.cget('text'));capture(a,'04-local-unprocessed')
ck('local-no-review-leak','0 feedback' in p.history.cget('text'))
p.home();p.cards['@acervo'].invoke();a.update();p.page_cards['qa-face-0'].invoke();a.update()
ck('reopen-feedback',len(p.ledger.list(p.proj.namespace,p.row['id'],p.source['sha']))==1)
# native technical view accessible
p.technical();a.update()
ck('legacy-technical-view',not p.winfo_ismapped() and a.modo_auto and a.face_auto==0)
p.home();a.update()
ck('source-unchanged',all(digest(k)==v for k,v in original.items()))
p.cards['@acervo'].invoke();p.route('05');a.update()
ck('real-atlas-group',p.atlas_list.size()==1 and len(p.atlas_items)==1);capture(a,'05-atlas')
next(iter(p.atlas_items.values())).invoke();a.update()
ck('atlas-to-exact-symbol',p.pick['id']=='L1:0' and p.row['id']=='qa-face-0')
p.home();a.update()
a.destroy()
# restart, not same Tk instance
a=App();a.update();p=a.project_panel;p.cards['@acervo'].invoke();a.update();p.page_cards['qa-face-0'].invoke();a.update()
ck('restart-feedback',len(p.ledger.list(p.proj.namespace,p.row['id'],p.source['sha']))==1)
ck('source-on-restart',all(digest(k)==v for k,v in original.items()))
wrong=q/'wrong.png';im(wrong,999)
try:p.ledger.save(p.proj.namespace,p.row['id'],{'path':wrong,'sha':p.source['sha']},None,'Indeterminado','QA stale')
except ValueError:cks=True
else:cks=False
ck('stale-source-rejected',cks)
ck('ledger-writes-not-source',all(digest(k)==v for k,v in original.items()))
from unittest.mock import patch
from tkinter import messagebox,simpledialog,filedialog
with patch.object(simpledialog,'askstring',return_value='QA observed folio'):
    p.label_page()
ck('label-provenance-separated',p.events[-1]['decision']=='Rótulo de página' and p.events[-1]['symbol'] is None)
ck('label-not-source',all(digest(k)==v for k,v in original.items()))
p.symbols.selection_clear(0,'end');p.symbols.selection_set(0);p.select_symbol()
oldbox=list(p.pick['box']);p.adjust_mode()
ox,oy=p.origin;w,h=p.photo.width(),p.photo.height()
p.down(SimpleNamespace(x=ox+int(.11*w),y=oy+int(.10*h)));p.up(SimpleNamespace(x=ox+int(.28*w),y=oy+int(.25*h)));a.update()
ck('adjust-box-original-linked',p.pending_box and p.pick['original_box']==oldbox and p.pick['box']!=oldbox);capture(a,'06-adjusted-box')
ck('compare-raw-crops',bool(p.corrected_preview.cget('image')) and bool(p.crop_preview.cget('image')))
a.tk.call(a.protocol('WM_DELETE_WINDOW'));a.update()
ck('unsaved-box-close-guard',a.winfo_exists() and p.pending_box)
p.note.insert('1.0','QA adjusted box');p.savebutton.invoke();a.update()
ck('adjust-box-persisted',not p.pending_box and p.events[-1]['symbol']['original_box']==oldbox)
ck('adjust-original-preserved',all(digest(k)==v for k,v in original.items()))
p.home();p.cards['@acervo'].invoke();a.update()
for n in ('02','03','06','08','09','10','11','12','13','14','15','16'):
    p.route(n);a.update();ck('route_'+n,p.active==n and p.current_view=='route')
p.route('01');a.update();p.page_cards['qa-face-0'].invoke();a.update()
msgs=[]
a.b=None;a.p=None
with patch.object(messagebox,'showinfo',side_effect=lambda *args,**kw:msgs.append(args)):
    for fn in (a.identificar_pagina,a.plano_fotos,a.corpus,a.auditar_alfabeto,a.variantes,a.gramatica,a.nomes):fn()
ck('seven-context-actions',len(msgs)==7)
from escriba.desenho_avulso import preparar,escolher
from escriba.desenho_simbolos import recorte
doc=preparar(q/'manual_draw',ac/'qa0.png');ref=doc.faces[0]['referencia'];row=doc.dados_digitais(0)['simbolos'][0]
raw,mask,info=recorte(doc.base,ref,row)
ck('draw-source-hash',digest(doc.base/'original.bin')==digest(ac/'qa0.png') and row['grupo'] is None)
ck('draw-real-mask',raw.size>0 and mask.shape==raw.shape)
with patch.object(filedialog,'askopenfilename',return_value=str(ac/'qa1.png')):
    result=escolher(a,q/'manual_draw');a.update()
# Existing editor may return None but must have a live Toplevel title.
win=next((c for c in a.winfo_children() if isinstance(c,__import__('tkinter').Toplevel) and 'desenho' in c.title().casefold()),None)
ck('draw-file-selection-native',win is not None and win.winfo_exists())
win.destroy();a.update()
ck('draw-source-preserved',all(digest(k)==v for k,v in original.items()))
p.home();a.geometry('1672x941');a.update();p.cards['@acervo'].invoke();a.update();capture(a,'07-acervo-1672')
ck('nav-at-wide-size',all(b.winfo_ismapped() for b in p.nav_buttons.values()))
p.page_cards['qa-face-0'].invoke();a.update();capture(a,'08-review-1672')
a.geometry('1366x768');a.update();capture(a,'09-review-1366')
ck('review-controls-at-1366',p.savebutton.winfo_ismapped() and p.canvas.winfo_width()>320)
a.destroy();write(q/'proof.json',{'checks':checks,'passed':len(checks),'source_unchanged':True,'synthetic_only':True})
print(len(checks),'passed')
