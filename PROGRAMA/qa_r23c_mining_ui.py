from pathlib import Path
import os,sys,json,subprocess
from PIL import Image,ImageDraw
q=Path(sys.argv[1]);q.mkdir(exist_ok=False)
for k,n in [('ESCRIBA_ACERVO','acervo'),('ESCRIBA_DADOS','data'),('LOCALAPPDATA','profile'),('USERPROFILE','home'),('HOME','home'),('TEMP','temp'),('TMP','temp')]:
 p=q/n;p.mkdir(exist_ok=True);os.environ[k]=str(p)
from main import App
from escriba.projeto_revisao import digest
from escriba.r21_design import GROUPS
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch
ac=q/'acervo';out=ac/'_ESCRIBA_RETROATIVO';out.mkdir();groups=[];lines=[]
for i in range(4):
 im=Image.new('RGB',(160,220),(170+i*15,200,210));d=ImageDraw.Draw(im);d.text((12,12),str(i+1),fill='black')
 for y in range(30,190,15):d.line((15,y,140,y+2),fill='black',width=2)
 f=ac/f'qa{i:02}.png';im.save(f);ref={'arquivo':f.name,'sha256':digest(f)};g={'id':f'QA-{i+1:02}','referencia':ref,'vistas':[ref],'detalhes':[],'rotulos_candidatos':[str(i+1)]};groups.append(g)
 lines.append({'id':f'QA-L{i:02}','face_candidata':g['id'],'captura':'1:'+ref['sha256']+':imagem','tokens':['QA-GRUPO-A'],'caixas':[[.41,.42,.58,.59]],'faixa':[.05,.1,.6,.65]})
(out/'RECONCILIACAO_FACES.json').write_text(json.dumps({'grupos':groups,'detalhes_sem_referencia':[],'faces_fisicas_esperadas':4,'faces_confirmadas':0}),encoding='utf8')
(out/'CORPUS_PROVISORIO.json').write_text(json.dumps({'linhas':lines}),encoding='utf8')
videos=[]
for i,name in enumerate(['1 a 13.mp4','14 a 26.mp4']):
 f=q/name;subprocess.run(['ffmpeg','-v','error','-threads','1','-loop','1','-i',str(ac/f'qa{i:02}.png'),'-t','1','-c:v','libx264','-threads','1','-pix_fmt','yuv420p',str(f)],check=True,capture_output=True,timeout=30);videos.append(f)
original={x:digest(x) for x in videos}
a=App();a.withdraw();a.geometry('1500x850');errs=[];a.report_callback_exception=lambda *e:errs.append(str(e[1]));a.update();p=a.project_panel
checks=[]
def ck(n,v):assert v,n;checks.append(n)
def allw(w):
 for child in w.winfo_children():
  yield child;yield from allw(child)
def button(label,root=p):
 matches=[w for w in allw(root) if isinstance(w,(ttk.Button,tk.Button)) and label in str(w.cget('text'))];return next((w for w in matches if label==str(w.cget('text'))),matches[0])
def setentry(w,value):w.delete(0,'end');w.insert(0,str(value))
try:
 p.r21_open_context('@acervo','01');a.update()
 # global tab activates workspace, not just menu.
 names=list(GROUPS);p.r21_global_buttons[names[0]].invoke();a.update();ck('global-mining-opens-view',p.current_view=='r21_mining')
 p.r21_global_buttons[names[1]].invoke();a.update();ck('global-decipher-opens-view',p.current_view=='structure')
 p.r21_global_buttons[names[0]].invoke();a.update();ck('global-mining-return',p.current_view=='r21_mining')
 with patch('tkinter.filedialog.askopenfilenames',return_value=tuple(str(f) for f in videos)):button('Escolher fonte').invoke()
 a.update();s=p.r21_media_store;ck('two-source-import',len(s.state['sources'])==2)
 s.configure_book('Livro de atas sem margem',100,200,298,'folios')
 # Populate distinct real candidate images from fixture sources, not fabricated confirmation.
 for i,(sid,row) in enumerate(s.state['sources'].items()):
  for k in range(2):
   with Image.open(ac/f'qa{i*2+k:02}.png') as im:s.add(sid,k,im,[0,0,160,220],'QA')
 p.r21_action('miningvideo');a.update();s=p.r21_media_store
 ck('source-one-only',len(p.r21_media_view['visible_ids'])==2)
 source_list=next(w for w in allw(p) if isinstance(w,tk.Listbox) and w.size()==2)
 source_list.selection_clear(0,'end');source_list.selection_set(1);p.r21_media_actions['select_source']();a.update()
 ids=p.r21_media_view['visible_ids'];ck('source-two-only',len(ids)==2 and all(s.state['sources'][s.state['candidates'][k]['source']]['name']=='14 a 26.mp4' for k in ids))
 ck('extraction-full-stage',p.r21_media_view['work_mode']=='extraction')
 # Verify actual vertical row controls and source-bound page preview.
 car=p.r21_media_actions['carousel'];ck('vertical-carousel-two-cards',len(car.cards)==2)
 a0=ids[0];p.r21_media_actions['choose_carousel'](a0);a.update();ck('selected-page-preview',p.r21_media_view['preview_kind']=='candidate' and p.r21_media_view['candidate']==a0)
 n=len(s.state['candidates']);p.r21_media_actions['capture_frame']();ck('no-capture-from-page-preview',len(s.state['candidates'])==n)
 p.r21_media_actions['card_quality'](a0,True);ck('card-quality-independent',s.state['candidates'][a0]['capture_quality']=='nitida' and s.accounting()['confirmed_unique']==0)
 p.r21_media_actions['card_identify'](a0,'15','verso');ck('card-identity',s.accounting()['confirmed_numbers']==[30])
 p.r21_media_actions['show_mode']('validation');p.r21_media_actions['select_candidate'](a0);a.update()
 # Hidden candidate geometry: exercise exact canvas callbacks using synthetic bounding viewport, not real-screen input.
 view=p.r21_media_view;from types import SimpleNamespace
 def mark(kind,coords):
  p.r21_media_actions['set_annotation_tool'](kind);view['review_viewport']=(0,0,1000,1000)
  p.r21_media_actions['digit_down'](SimpleNamespace(x=coords[0][0],y=coords[0][1]))
  for x,y in coords[1:-1]:p.r21_media_actions['digit_motion'](SimpleNamespace(x=x,y=y))
  p.r21_media_actions['digit_up'](SimpleNamespace(x=coords[-1][0],y=coords[-1][1]));a.update()
 mark('pagina',[(100,100),(900,100),(900,900),(100,900)])
 mark('simbolo',[(200,450),(450,455),(700,450)])
 ck('two-mark-types-independent',len(s.state['candidates'][a0]['annotations'])==2 and s.accounting()['confirmed_numbers']==[30])
 # Numeral location is a persisted example before identity confirmation.
 b0=ids[1];p.r21_media_actions['select_candidate'](b0);mark('numeral',[(650,40),(900,180)]);ck('numeral-box-saved',s.state['candidates'][b0].get('manual_digit_box') is not None)
 p.r21_media_actions['select_candidate'](a0);p.r21_media_actions['select_candidate'](b0);ck('numeral-box-restored',p.r21_media_view['digit_box']==s.state['candidates'][b0]['manual_digit_box'])
 p.r21_media_actions['card_identify'](b0,'16','frente');ck('number-label-and-feedback',s.accounting()['confirmed_numbers']==[30,31])
 # Expanded native canvas: same annotation persistence and valid coordinate mapping.
 p.r21_media_actions['select_candidate'](b0);a.update()
 button('Ampliar página').invoke();a.update();w=next(w for w in a.winfo_children() if isinstance(w,tk.Toplevel) and 'Revisão ampliada' in w.title());e=p.r21_media_actions['expanded_marks']
 def expanded_mark(kind,points):
  e['set_tool'](kind);a.update();x,y,ww,hh=e['viewport']();pts=[SimpleNamespace(x=x+u*ww,y=y+v*hh) for u,v in points]
  e['down'](pts[0])
  for pt in pts[1:-1]:e['motion'](pt)
  e['up'](pts[-1]);a.update()
 before=len(s.state['candidates'][b0]['annotations'])
 expanded_mark('pagina',[(.1,.1),(.8,.1),(.8,.9),(.1,.9)])
 expanded_mark('simbolo',[(.2,.5),(.5,.52),(.7,.55)])
 expanded_mark('numeral',[(.65,.05),(.9,.2)])
 ck('expanded-three-annotations',len(s.state['candidates'][b0]['annotations'])==before+3 and [v['kind'] for v in s.state['candidates'][b0]['annotations'][-3:]]==['pagina','simbolo','numeral'])
 ck('expanded-number-not-reidentified',s.accounting()['confirmed_numbers']==[30,31])
 button('Vídeo',w).invoke();a.update();n=len(s.state['candidates'][b0]['annotations']);e['down'](SimpleNamespace(x=20,y=20));e['up'](SimpleNamespace(x=30,y=40))
 ck('expanded-video-no-annotation',len(s.state['candidates'][b0]['annotations'])==n)
 button('Voltar',w).invoke();a.update();ck('expanded-close-returns',not w.winfo_exists() and p.current_view=='r21_mining')
 # Book extras are separate; do not count as numbered.
 s.configure_book('Livro de atas sem margem',100,200,298,'folios',title='Caderno de teste');s.set_special_surfaces();s.save_surface_note('folha-inicial-verso','Esboço, azul, não verificado no vídeo')
 p.r21_media_actions['special_dialog']();a.update();w=next(w for w in a.winfo_children() if isinstance(w,tk.Toplevel) and 'Superfícies sem numeração' in w.title());ck('extras-dialog',w.winfo_exists())
 button('+ Página',w).invoke();a.update();extra=s.book_config()['special_surfaces'][-1];ck('one-unnumbered-page-added',extra['id']=='extra-0001' and s.state['expected_faces']==200)
 # Fixture photo is explicitly synthetic, not a real book extra.
 photo=q/'extra-fixture.png';Image.new('RGB',(160,220),(160,195,215)).save(photo);photo_hash=digest(photo)
 with patch('tkinter.filedialog.askopenfilename',return_value=str(photo)):button('Anexar foto',w).invoke()
 a.update();linked=[r for r in s.candidates() if r.get('special_surface_id')==extra['id']]
 ck('extra-photo-linked',len(linked)==1 and linked[0]['status']=='special' and digest(photo)==photo_hash)
 ck('extra-does-not-count-numbered',s.accounting()['confirmed_numbers']==[30,31] and s.state['expected_faces']==200)
 w.destroy()
 button('Configurar livro').invoke();a.update();w=next(w for w in a.winfo_children() if isinstance(w,tk.Toplevel) and w.title()=='Configurar livro');button('+ Página',w).invoke();a.update()
 w=next(w for w in a.winfo_children() if isinstance(w,tk.Toplevel) and 'Superfícies sem numeração' in w.title())
 ck('config-add-page-selects-new',s.book_config()['special_surfaces'][-1]['id']=='extra-0002' and next(x for x in allw(w) if isinstance(x,tk.Listbox)).curselection()==(10,))
 w.destroy()
 ck('close-x-restored',a._frame_controls.winfo_children()[-1].cget('text')=='×')
 ck('preview-controls-above-canvas',button('Ampliar tela').master.master==p.r21_media_widgets['player'].master.master)
 # Decode failure must clear preview and forbid captures.
 p.r21_media_actions['show_mode']('extraction');bad=q/'bad.mp4';bad.write_bytes(b'not a video')
 with patch('tkinter.filedialog.askopenfilenames',return_value=(str(bad),)):button('Escolher fonte').invoke()
 a.update();w=next((w for w in a.winfo_children() if isinstance(w,tk.Toplevel) and 'Intervalo' in w.title()),None)
 if w:w.destroy()
 view=p.r21_media_view;n=len(s.state['candidates']);ck('bad-source-preview-cleared',view['image'] is None and view['frame_identity'] is None)
 p.r21_media_actions['capture_frame']();ck('bad-source-no-insert',len(s.state['candidates'])==n)
 # Source change clears inherited crop, confirms source and actual timestamp.
 source_list=next(w for w in allw(p) if isinstance(w,tk.Listbox) and w.size()==3)
 source_list.selection_clear(0,'end');source_list.selection_set(0);p.r21_media_actions['select_source']();a.update()
 view=p.r21_media_view;view['crop_box']=[0,0,30,30]
 source_list.selection_clear(0,'end');source_list.selection_set(1);p.r21_media_actions['select_source']();a.update()
 ck('crop-cleared-on-switch',view.get('crop_box') is None);ck('good-frame-bound-to-source',view['frame_identity'][0]==view['source_id'])
 # Leave slider at another time without seek: capture must use the decoded timestamp.
 p.r21_media_actions['position'].set(.6);n=len(s.state['candidates']);p.r21_media_actions['capture_frame']();a.update()
 from escriba.r21_mining import _hash_image
 matches=[x for x in s.state['candidates'].values() if x['source']==view['source_id'] and x['seconds']==view['frame_identity'][1] and x['pixel_sha256']==_hash_image(view['image'].crop(x['box']))]
 ck('capture-matches-decoded-source-frame',bool(matches))
 ck('no-callback-exceptions',not errs);ck('original-media-preserved',all(digest(k)==v for k,v in original.items()))
finally:
 print('checks',checks,'errors',errs,flush=True);(q/'proof.json').write_text(json.dumps({'checks':checks,'errors':errs,'synthetic_only':True,'passed':len(checks)},ensure_ascii=False,indent=2),encoding='utf8');a.destroy()
