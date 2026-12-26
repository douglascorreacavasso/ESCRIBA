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
 # Open range dialog and verify filename suggestion appears.
 button('Definir intervalo').invoke();a.update();w=next(w for w in a.winfo_children() if isinstance(w,tk.Toplevel) and 'Intervalo' in w.title());entries=[x for x in allw(w) if isinstance(x,ttk.Entry)]
 ck('filename-range-suggested','14' in [x.get() for x in entries] and '26' in [x.get() for x in entries]);w.destroy()
 p.r21_media_actions['show_mode']('validation');a.update();ck('validation-full-stage',p.r21_media_view['work_mode']=='validation');e=next(w for w in allw(p) if isinstance(w,ttk.Entry) and int(w.cget('width'))==5);setentry(e,15)
 combo=next(w for w in allw(p) if isinstance(w,ttk.Combobox) and 'Frente' in tuple(w.cget('values')));combo.set('Verso')
 button('Confirmar').invoke();a.update();ck('leaf15verso-ui',s.accounting()['confirmed_numbers']==[30]);button('+').invoke();a.update();ck('zoom-real',p.r21_media_view['review_zoom']>1);button('Ajustar à tela').invoke();a.update();ck('zoom-reset',p.r21_media_view['review_zoom']==1)
 button('Ampliar página').invoke();a.update();w=p.r21_media_view.get('expanded');ck('expanded-view-created',w is not None and w.winfo_exists())
 button('Nítida',root=w).invoke();a.update();ck('quality-ui-independent',s.state['candidates'][p.r21_media_view['candidate']]['capture_quality']=='nitida' and s.accounting()['confirmed_numbers']==[30])
 button('Voltar',root=w).invoke();a.update();ck('close-expanded',p.r21_media_view['expanded'] is None)
 other=next(x for x in p.r21_media_view['visible_ids'] if x!=p.r21_media_view['candidate']);p.r21_media_actions['select_candidate'](other);button('Ilegível').invoke();a.update();ck('discard-removed-from-active',other not in p.r21_media_view['visible_ids'] and s.state['candidates'][other]['status']=='discard');ck('discard-does-not-remove-other-confirmation',s.accounting()['confirmed_numbers']==[30])
 with patch('tkinter.messagebox.askyesno',return_value=False):a.tk.call(a.protocol('WM_DELETE_WINDOW'))
 ck('exit-cancel-keeps-program',a.winfo_exists())
 p.r21_open_context('@acervo','01');a.update();p.r21_global_buttons[list(GROUPS)[2]].invoke();a.update();ck('global-3d-opens-cursive',p.current_view=='writing');p.r21_open_context('@acervo','01');a.update();p.r21_global_buttons[list(GROUPS)[3]].invoke();a.update();ck('global-documents-editor',p.current_view=='factory');p.r21_open_context('@acervo','01');a.update();p.r21_global_buttons[list(GROUPS)[4]].invoke();a.update();ck('global-digestor',p.current_view=='digestor');p.r21_open_context('@acervo','01');a.update();p.r21_global_buttons[list(GROUPS)[5]].invoke();a.update();ck('global-graph-ml',p.current_view=='teaching')
 p.r21_open_context('@acervo','miningvideo');a.update()
 with patch('tkinter.filedialog.askopenfilenames',return_value=(str(videos[0]),)):button('Escolher fonte').invoke()
 a.update();w=next(w for w in a.winfo_children() if isinstance(w,tk.Toplevel) and 'Intervalo' in w.title());ck('single-video-import-range-dialog',w.winfo_exists())
 fields=[x for x in allw(w) if isinstance(x,ttk.Entry)];ck('range-prefill-from-filename','1' in [x.get() for x in fields] and '13' in [x.get() for x in fields]);w.destroy()
 from escriba.r21_guide import GUIDES
 ck('guide-extraction-controls',all(any(label in str(x.cget('text')) for x in allw(p) if isinstance(x,(ttk.Button,tk.Button))) for label,_ in GUIDES['miningvideo']))
 p.r21_media_actions['show_mode']('validation');a.update();ck('guide-validation-controls',all(any(label in str(x.cget('text')) for x in allw(p) if isinstance(x,(ttk.Button,tk.Button))) for label,_ in GUIDES['miningvideo_validation']))
 p.r21_help();a.update();g=p.r21_guide_window;ck('guide-window-opens',g.winfo_exists());g.destroy()
 ck('no-callback-exceptions',not errs);ck('original-media-preserved',all(digest(k)==v for k,v in original.items()))
finally:
 print('checks',checks,'errors',errs,flush=True);(q/'proof.json').write_text(json.dumps({'checks':checks,'errors':errs,'synthetic_only':True,'passed':len(checks)},ensure_ascii=False,indent=2),encoding='utf8');a.destroy()
