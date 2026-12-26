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



import time
checks=[]
def ck(n,v):assert v,n;checks.append(n)
srcs=list(ac.glob('*.png'))+[out/'RECONCILIACAO_FACES.json',out/'CORPUS_PROVISORIO.json',ref];original={x:digest(x) for x in srcs}
a=App();errs=[];a.report_callback_exception=lambda *e:errs.append(str(e[1]));a.geometry('1366x768');a.update();p=a.project_panel
ck('home-project-only',p.current_view=='home' and p.proj is None and not p.nav_buttons and a.pesquisado is None and not a.modo_auto)
ck('home-project-card', '@acervo' in p.cards);capture(a,'01-home')
p.home_query.set('inexistente');a.update();ck('home-search',not p.cards);p.home_query.set('');a.update();ck('home-search-return','@acervo' in p.cards)
p.home_tab.set('Historico');a.update();p.home_tab.set('Projetos');a.update()
p.cards['@acervo'].invoke();a.update();ck('open-book-on-click',p.current_view=='book' and p.proj.ident=='@acervo' and len(p.nav_buttons)==16 and p.book_index==0 and not errs)
capture(a,'02-book')
p.book_turn(1);a.update();ck('animation-starts',p.book_animating and p.book_frame_count>=1)
end=time.monotonic()+1.3
while p.book_animating and time.monotonic()<end:a.update();time.sleep(.015)
ck('animation-real-frames',p.book_index==1 and p.book_frame_count==13 and not p.book_animating)
p.book_motion.set(False);p.book_turn(1);a.update();ck('reduced-motion',p.book_index==2 and not p.book_animating)
p.book_toggle();a.update();ck('play-start',p.book_play and p.book_index==3);p.book_toggle();a.update();ck('play-pause',not p.book_play and p.book_timer is None)
p.mode_mining();a.update();ck('three-mining-stages',len(p.mining_tabs)==3 and p.current_view=='mining');capture(a,'03-mining')
p.mode_review();a.update();ck('same-page-review',p.row['id']=='QA-FOLIO-04' and p.current_view=='review');capture(a,'04-review')
p.mode_translation();a.update();ck('separate-translation',p.current_view=='translation');capture(a,'05-translation')
p.mode_writing();a.update();ck('writing-project-source',p.current_view=='writing' and p.writing_row['id']=='QA-FOLIO-04' and p.writing_source['sha']==original[ac/'qa03.png'])
p.writing_text.insert('1.0','O livro tem palvra.');a.update();ck('writing-draft',p.dirty());p.mode_book();a.update();ck('writing-draft-blocked',p.current_view=='writing')
p.writing_suggest();a.update();ck('no-dictionary-honest','Nenhum dicion' in p.writing_status.cget('text'))
df=q/'dict.txt';df.write_text('o\nlivro\ntem\npalavra\n',encoding='utf8')
with patch.object(filedialog,'askopenfilename',return_value=str(df)):p.writing_dictionary()
p.writing_suggest();a.update();ck('local-dictionary-actual',len(p.writing_options)==1 and p.writing_options[0][1]=='palavra')
p.writing_suggestions.selection_set(0);p.writing_apply();a.update();ck('suggestion-explicit-applied','palavra' in p.writing_text.get('1.0','end'))
old=list(p.writing_order);p.writing_list.selection_set(0);p.writing_move(1);ck('symbol-order-edit',p.writing_order[1]==old[0])
p.writing_assoc.insert(0,'leitura QA');p.writing_associate();ck('human-confirmed-assoc',len(p.writing_associations)==1 and p.writing_associations[0]['human_confirmed'])
p.writing_save();a.update();ck('writing-separate-receipt',p.writing_last['source_sha256']==original[ac/'qa03.png'] and not p.writing_last['htr_trained'] and not p.dirty());p.writing_lookup();a.update();ck('exact-approved-reuse',p.writing_matches==['leitura QA']);ck('isolated-project-association',p.project_state.approved_exact('foreign-project',p.writing_last['associations'][0]['crop_sha256'])==[]);capture(a,'06-writing')
p.home();a.update();ck('home-no-open-book',p.proj is None and not p.nav_buttons)
p.home_tab.set('Histórico');a.update();ck('history-project-only',len(p.home_grid.winfo_children())==1);capture(a,'07-history')
a.destroy()
b=App();b.geometry('1366x768');b.update();p=b.project_panel
ck('restart-no-autoload',p.proj is None)
p.cards['@acervo'].invoke();b.update();ck('restart-page-state',p.book_index==3);p.mode_writing();b.update();ck('restart-writing-version',p.writing_events[-1]['associations'][0]['text']=='leitura QA' and 'palavra' in p.writing_text.get('1.0','end') and p.writing_order[1]==old[0])
p.mode_book();b.update();p.book_turn(-1);b.update();p.mode_mining();b.update();ck('cancel-animation-on-navigation',not p.book_animating and p.book_anim_timer is None)
ck('all-sources-intact',all(digest(x)==v for x,v in original.items()));ck('no-callback-errors',not errs)
b.destroy();(q/'proof.json').write_text(json.dumps({'passed':len(checks),'checks':checks,'synthetic_only':True},indent=2),encoding='utf8');print(len(checks),'passed')
