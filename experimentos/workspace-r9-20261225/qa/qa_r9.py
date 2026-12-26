"""Visual density/responsive QA: synthetic geometric folios only."""
from pathlib import Path
import os,sys,json
from PIL import Image,ImageDraw,ImageFont,ImageOps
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


from types import SimpleNamespace
from escriba.r9_engines import enhance,window_mean,crossing,indexed_graph
import numpy as np
checks=[]
def ck(name,cond):assert cond,name;checks.append(name)
srcs=list(ac.glob('*.png'))+[out/'RECONCILIACAO_FACES.json',out/'CORPUS_PROVISORIO.json'];original={x:digest(x) for x in srcs}
# Independent numerical controls: manual 3x3 average center, all-binary output, source immutable.
x=np.arange(25,dtype=float).reshape(5,5);m=window_mean(x,3);ck('window-mean-oracle',m.shape==x.shape and abs(m[2,2]-np.mean(x[1:4,1:4]))<1e-10)
with Image.open(srcs[0]) as im:
 z=enhance(im,{'binary':True,'k':.2,'denoise':1});ck('sauvola-binary',set(np.unique(np.asarray(z)))<={0,255})
 inv=enhance(im,{'binary':True,'k':.2,'denoise':1,'invert':True});ck('invert-exact',np.array_equal(np.asarray(inv),255-np.asarray(z)))
a=App();a.geometry('1672x941');a.update();p=a.project_panel;p.cards['@acervo'].invoke();a.update()
ck('r8-home-gallery-preserved',len(p.page_cards)==12 and len(p.nav_buttons)==16)
p.route('02');a.update();ck('improve-actual-preview',p.improve_result is not None and p.improve_source is not None)
p.var_binary.set(True);p.var_shadow.set(True);p.var_denoise=1;p.improve_update();a.update()
ck('improve-difference',set(np.unique(np.asarray(p.improve_result)))<={0,255})
p.improve_save();a.update();dst,receipt=p.last_preview
ck('preview-separate-receipt',digest(dst/'tratado.png')==receipt['preview_sha256'] and digest(p.improve_source['path'])==receipt['source_sha256'])
capture(a,'01-improve')
p.route('03');a.update()
ck('structure-real-band',len(p.struct_regions)==1 and p.struct_regions[0]['label']=='Faixa candidata')
ox,oy,w,h=p.struct_origin
p.struct_mode_set('poly')
for x,y in [(.36,.35),(.64,.35),(.64,.66),(.36,.66)]:
 e=SimpleNamespace(x=ox+x*w,y=oy+y*h);p.struct_down(e);p.struct_up(e)
p.struct_finish();a.update();ck('structure-manual-polygon',len(p.struct_pick['polygon'])==4 and p.struct_pick['manual'])
p.struct_type.set('Diagrama');p.struct_note.insert('1.0','QA polygon')
a.tk.call(a.protocol('WM_DELETE_WINDOW'));a.update();ck('structure-draft-guard',a.winfo_exists() and p.dirty())
capture(a,'02-structure')
p.struct_save();a.update();ck('structure-persists-separate',p.last_region['decision']=='Região estrutural' and p.last_region['symbol']['type']=='Diagrama' and not p.dirty());ck('structure-reload-visible',len(p.struct_regions)==2 and any(s.get('type')=='Diagrama' for s in p.struct_regions))
p.route('04');a.update();p.teach_find();a.update();ck('teaching-nine-other-indexed',len(p.teach_results)==9 and p.teach_seed['label']=='QA-GRUPO-A')
capture(a,'03-teaching')
p.teach_record(True);a.update();ck('teaching-confirmed-receipt',p.last_teach['decision']=='Confirmar correspondência' and p.last_teach['symbol']['exemplo']['source_sha256']==p.teach_source['sha']);ck('teach-confirm-state-shown','Confirmado' in p.teach_list.get(0))
p.teach_list.selection_clear(0,'end');p.teach_list.selection_set(1);p.teach_select();p.teach_record(False);a.update();ck('teaching-reject-receipt',p.last_teach['decision']=='Rejeitar correspondência');ck('teach-reject-state-shown','Rejeitado' in p.teach_list.get(1))
p.teach_find();ck('teach-status-readback','Confirmado' in p.teach_list.get(0) and 'Rejeitado' in p.teach_list.get(1))
p.route('06');a.update();p.cross_compute();a.update()
ck('cross-real-matrix',len(p.cross_cells)==64 and len(p.cross_photos)==8 and any(v is not None for v in p.cross_cells.values()))
ck('cross-self-zero',abs(p.cross_cells['0°','0°'])<1e-8)
capture(a,'04-cross')
p.cross_inverse.set(True);p.cross_compute();a.update()
ck('cross-inversion-real',np.array_equal(np.asarray(p.cross_data[2]['0°']),255-np.asarray(ImageOps.grayscale(p.r9_occ_crop(p.cross_occ[0])[1]))))
p.cross_inverse.set(False);p.cross_compute();a.update()
p.route('14');a.update()
ck('graph-real-node-edge-count',len(p.graph_data['nodes'])==12 and len(p.graph_data['edges'])==20)
p.graph_select(p.graph_data['nodes'][0]);a.update();ck('graph-select-node',p.graph_selected==p.graph_data['nodes'][0])
p.graph_json_flag.set(True);p.graph_toggle();a.update();ck('graph-json-parity',json.loads(p.graph_text.get('1.0','end'))==p.graph_data)
from unittest.mock import patch
from tkinter import filedialog
with patch.object(filedialog,'asksaveasfilename',return_value=str(q/'graph-export.json')):p.graph_export()
ck('graph-export-parity',json.loads((q/'graph-export.json').read_text(encoding='utf8'))==p.graph_data)
p.graph_json_flag.set(False);p.graph_toggle();a.update();capture(a,'05-graph')
p.graph_group.current(1);p.graph_load();a.update();ck('graph-filter',len(p.graph_data['edges'])==10)
with patch.object(filedialog,'asksaveasfilename',return_value=str(q/'graph-complete.json')):p.graph_export(complete=True)
complete=json.loads((q/'graph-complete.json').read_text(encoding='utf8'));ck('complete-graph-export',len(complete['edges'])==20 and complete['shown_groups']==2)
one=indexed_graph(p.proj,limit_pages=1,offset_pages=1)
ck('page-window-only-view',one['shown_pages']==1 and one['related_pages']==10 and one['page_offset']==1)
# R8 correctness on returning to project review, no automatic data promotion.
p.route('01');a.update();p.page_cards['QA-FOLIO-01'].invoke();a.update();ck('r8-review-return',p.row['id']=='QA-FOLIO-01' and p.source['sha']==original[ac/'qa00.png'])
ck('all-origin-and-indices-unchanged',all(digest(k)==v for k,v in original.items()))
a.destroy();(q/'proof.json').write_text(json.dumps({'checks':checks,'passed':len(checks),'synthetic_only':True,'native_geometry':True},indent=2),encoding='utf8');print(len(checks),'passed')
