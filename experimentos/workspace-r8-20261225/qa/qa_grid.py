"""Visual density/responsive QA: synthetic geometric folios only."""
from pathlib import Path
import os,sys,json
from PIL import Image,ImageDraw,ImageFont
q=Path(sys.argv[1]);q.mkdir(exist_ok=False)
for k,n in [('ESCRIBA_ACERVO','acervo'),('ESCRIBA_DADOS','data'),('LOCALAPPDATA','profile'),('USERPROFILE','home'),('HOME','home')]:
 p=q/n;p.mkdir(exist_ok=True);os.environ[k]=str(p)
from main import App
from escriba.projeto_revisao import digest
ac=q/'acervo';out=ac/'_ESCRIBA_RETROATIVO';out.mkdir()
groups=[];lines=[]
for i in range(14):
 im=Image.new('RGB',(560,760),'#f3e8cf');d=ImageDraw.Draw(im)
 d.rounded_rectangle((14,12,546,748),radius=9,outline='#c3b79d',width=5)
 d.text((42,35),f'QA SINTÉTICA {i+1:02}',fill='#332b26')
 for y in range(90,680,55):
  for x in range(45,510,58):
   if (x+y+i)%3==0:d.ellipse((x,y,x+25,y+21),outline='#3b3227',width=3)
   else:d.line((x,y,x+24,y+24,x+32,y+2),fill='#3b3227',width=3)
 d.rectangle((220,310,340,470),fill='#f3e8cf');d.ellipse((238,330,320,420),outline='#3b3227',width=6);d.line((279,330,279,446),fill='#3b3227',width=5)
 f=ac/f'qa{i:02}.png';im.save(f);ref={'arquivo':f.name,'sha256':digest(f)};g={'id':f'QA-FOLIO-{i+1:02}','referencia':ref,'vistas':[ref],'detalhes':[],'rotulos_candidatos':[str(i+1)]};groups.append(g)
 if i%4!=1:
  lines.append({'id':f'QA-L{i:02}','face_candidata':g['id'],'captura':'1:'+ref['sha256']+':imagem','tokens':['QA-GRUPO-A','QA-GRUPO-B',None],'caixas':[[.41,.42,.58,.59],[.08,.12,.15,.16],[.2,.12,.3,.17]],'faixa':[.05,.1,.6,.65]})
(out/'RECONCILIACAO_FACES.json').write_text(json.dumps({'grupos':groups,'detalhes_sem_referencia':[],'faces_fisicas_esperadas':14,'faces_confirmadas':0}),encoding='utf8')
(out/'CORPUS_PROVISORIO.json').write_text(json.dumps({'linhas':lines}),encoding='utf8')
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

a=App();a.geometry('1672x941');a.update();p=a.project_panel;p.cards['@acervo'].invoke();a.update()
# source fixture clearly marked synthetic, direct candidate screenshot.
assert len(p.page_cards)==12
capture(a,'01-acervo-grid-12-synthetic')
p.change_offset(12);a.update();assert len(p.page_cards)==2
p.change_filter('Pendentes');a.update();assert len(p.page_cards)==4
capture(a,'02-pendentes-4-synthetic')
p.change_filter('Todos');a.update();p.page_cards['QA-FOLIO-01'].invoke();a.update();p.symbols.selection_set(0);p.select_symbol();a.update();capture(a,'03-review-synthetic')
p.route('05');a.update();assert len(p.atlas_items)==10;capture(a,'04-atlas-synthetic')
a.destroy()
(q/'proof.json').write_text(json.dumps({'checks':['12-card pagination','next 2','4 pending','atlas 10 occurrence links'],'synthetic_only':True}),encoding='utf8')
print('grid 4/4')
