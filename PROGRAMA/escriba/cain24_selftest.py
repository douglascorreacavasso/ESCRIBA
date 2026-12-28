"""Smoke through unchanged native extraction button; synthetic isolated QA only."""
from pathlib import Path
import os,json,time
import tkinter as tk
from tkinter import ttk
import numpy as np
from PIL import Image
from .projeto_revisao import digest
from .cain24_review import Experience
from .r21_mining import faces_from_frame
def run(app,path):
    assert os.environ.get('ESCRIBA_TEST_CAIN')=='1'
    path=Path(path).resolve();root=path.parent
    for k in ('ESCRIBA_DADOS','ESCRIBA_ACERVO','LOCALAPPDATA'):
        assert Path(os.environ[k]).resolve().is_relative_to(root)
    app.withdraw();app.update();p=app.project_panel;errors=[];app.report_callback_exception=lambda *e:errors.append(str(e[1]))
    p.r21_open_context('@acervo','miningvideo');app.update();s=p.r21_media_store
    f=root/'synthetic-source.png'
    rng=np.random.default_rng(456);a=np.full((600,800),120,np.float32)+rng.normal(0,1.2,(600,800));a[60:550,195:595]+=20
    im=Image.fromarray(np.clip(a,0,255).astype(np.uint8)).convert('RGB');im.save(f);before=digest(f)
    assert faces_from_frame(im)[0]['box']==[0,0,800,600]
    sid=s.source(f)
    p.r21_action('miningvideo');app.update();s=p.r21_media_store
    def widgets(host):
        for w in host.winfo_children():yield w;yield from widgets(w)
    def button(host,name):return next(x for x in widgets(host) if isinstance(x,(ttk.Button,tk.Button)) and x.cget('text')==name)
    assert not any(isinstance(w,(ttk.Button,tk.Button)) and 'CAIN' in str(w.cget('text')) for w in widgets(p))
    button(p,'Extrair automaticamente').invoke();app.update()
    deadline=time.monotonic()+60
    while p.r21_media_view['thread'] and p.r21_media_view['thread'].is_alive() and time.monotonic()<deadline:app.update();time.sleep(.1)
    app.update()
    rows=[r for r in s.candidates() if r['source']==sid]
    expected='CAIN R24: receita reutilizada' if os.environ.get('ESCRIBA_TEST_CAIN_WARM')=='1' else 'CAIN R24: nova receita sintetizada'
    assert rows and rows[0]['method'].startswith(expected),str(rows and rows[0]['method'])
    assert rows[0]['box']==[195,60,595,550] and digest(f)==before and not errors and s.accounting()['confirmed_unique']==0
    exp=Experience(Path(os.environ['ESCRIBA_DADOS']).parent/'CAIN_ESCRIBA_R24_VISION',str(s.root.resolve()))
    with exp.connect() as c:
        recipes=c.execute('select count(*) from recipes').fetchone()[0]
        events=c.execute('select count(*) from vision_events').fetchone()[0]
        assert recipes>0 and events>0 and c.execute('pragma integrity_check').fetchone()[0]=='ok'
    path.write_text(json.dumps({'passed':True,'mode':'native extraction button','recipe':rows[0]['method'],'box':rows[0]['box'],'recipes':recipes,'events':events,'checks':['ordinary detector exhausted','no new button','real existing extraction button','verified CAIN crop','native candidate','source unchanged','no identity confirmation','separate persistent library','zero callback errors']},indent=2),encoding='utf8')
    app.destroy()
