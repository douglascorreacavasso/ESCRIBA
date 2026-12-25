"""QA fixture only. No scanner, model, analysis engine or private book is called."""
import os,json,ctypes,hashlib,shutil
from pathlib import Path
from types import SimpleNamespace
from ctypes import wintypes
import tkinter as tk
from tkinter import ttk,messagebox,filedialog,simpledialog
from unittest.mock import patch
import numpy as np,cv2
from escriba.frame_probe import _qa_save
from escriba.navegacao import navegar
def run(app,proof):
    app.update()
    qa=Path(os.environ['ESCRIBA_ACERVO']);qa.mkdir(exist_ok=True)
    u=ctypes.WinDLL('user32');u.GetAncestor.argtypes=[wintypes.HWND,wintypes.UINT];u.GetAncestor.restype=wintypes.HWND
    u.GetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int];u.GetWindowLongW.restype=ctypes.c_long
    results=[];calls=[];controls=[]
    u.IsZoomed.argtypes=[wintypes.HWND];u.IsIconic.argtypes=[wintypes.HWND];u.ShowWindow.argtypes=[wintypes.HWND,ctypes.c_int]
    # Menu still contained in toolbar with 5 native original actions; Windows menu absent.
    assert not app.cget('menu')
    menus=[c for w in app.winfo_children() if isinstance(w,ttk.Frame) for c in w.winfo_children() if isinstance(c,ttk.Menubutton)]
    assert len(menus)==1
    assert app.nametowidget(menus[0]['menu']).index('end')==4
    def probe(w,label):
        app.update()
        h=u.GetAncestor(w.winfo_id(),2);style=u.GetWindowLongW(h,-16)
        assert not style&0x00C00000 and not style&0x00040000,(label,style)
        assert w._frame_grip.winfo_ismapped()
        assert len(w._frame_controls.winfo_children())==3
        assert all(x.winfo_ismapped() for x in w._frame_controls.winfo_children())
        _qa_save(h,{'label':label,'no_caption':True,'thickframe':False,'sizegrip':True,'controls':3})
        buttons=w._frame_controls.winfo_children()
        buttons[1].invoke();app.update();max_ok=bool(u.IsZoomed(h))
        buttons[1].invoke();app.update();restore_ok=not bool(u.IsZoomed(h))
        buttons[0].invoke();app.update();min_ok=bool(u.IsIconic(h))
        u.ShowWindow(h,9);app.update()
        grip=w._frame_grip;old=(w.winfo_width(),w.winfo_height());x=grip.winfo_rootx()+2;y=grip.winfo_rooty()+2
        grip.event_generate('<ButtonPress-1>',x=2,y=2,rootx=x,rooty=y)
        grip.event_generate('<B1-Motion>',x=24,y=20,rootx=x+22,rooty=y+18)
        grip.event_generate('<ButtonRelease-1>',x=24,y=20,rootx=x+22,rooty=y+18)
        app.update();new=(w.winfo_width(),w.winfo_height())
        resize_ok=new!=old and new[0]>=old[0] and new[1]>=old[1]
        controls.append({'label':label,'maximize':max_ok,'restore':restore_ok,'minimize':min_ok,'resize':resize_ok,'old_size':old,'new_size':new})
        proof.with_name('r6-controls.json').write_text(json.dumps(controls,ensure_ascii=True),encoding='utf8')
        assert max_ok and restore_ok and min_ok and resize_ok,(label,controls[-1])
        return w
    def tree(w):
        for c in w.winfo_children():
            yield c
            yield from tree(c)
    def click(w,text):
        b=next(x for x in tree(w) if isinstance(x,ttk.Button) and str(x.cget('text'))==text)
        b.invoke();app.update()
    def opened(parent,fn,label):
        before=set(parent.winfo_children());fn();app.update()
        child=[x for x in parent.winfo_children() if isinstance(x,tk.Toplevel) and x not in before]
        assert len(child)==1,(label,len(child))
        return probe(child[0],label)
    def close(w,parent,label):
        w._frame_controls.winfo_children()[2].invoke();app.update()
        assert not w.winfo_exists() and parent.winfo_exists() and parent.winfo_viewable(),label
        results.append(label)
        proof.write_text(json.dumps({'source_ui_only':True,'validated':results,'fixture_calls':calls},ensure_ascii=True),encoding='utf8')
    def fixture(label,value):
        def f(*a,**k):calls.append(label);return value
        return f
    def error(*a,**k):raise AssertionError(('Unexpected UI dialog',a))
    # Build independent own geometric pixels and storage-schema fixtures. Do not import through scanner.
    image=np.full((420,600,3),255,np.uint8)
    cv2.rectangle(image,(100,100),(126,124),(0,0,0),2)
    fixture_path=qa/'R6-synthetic-page.png';assert cv2.imwrite(str(fixture_path),image)
    app.b=app.lab.novo('R6 synthetic QA ONLY')
    digest=hashlib.sha256(fixture_path.read_bytes()).hexdigest();app.p='p_'+digest
    pg=app.lab.base/app.b/app.p;pg.mkdir()
    for n in ('original.bin','original.png','folha.png','sem_fundo.png','sem_linhas.png','caixas.png'):
        shutil.copy2(fixture_path,pg/n)
    cv2.imwrite(str(pg/'tinta.png'),cv2.cvtColor(image,cv2.COLOR_BGR2GRAY))
    (pg/'meta.json').write_text(json.dumps({'nome':fixture_path.name,'sha256':digest,'estado':'completa','escala_entrada':1,'qualidade':{},'M':[[1,0,0],[0,1,0],[0,0,1]]}))
    (pg/'simbolos.json').write_text(json.dumps({'candidatos_estruturais':[],'altura_texto':24,'tamanho':[600,420],'blocos':[],'tracos':[],'desenhos':[],'simbolos':[],'qualidade':{},'estrutura_preservada':True}))
    oldsafe=app.safe;app.safe=lambda fn:fn()
    with patch.object(messagebox,'showerror',error),patch.object(messagebox,'showwarning',error),patch.object(messagebox,'showinfo',lambda *a,**k:None):
        # Main occurrence: precomputed row, no auto book loaded. Close without invoking page-navigation scan.
        line={'id':'qa-line','tokens':['qa-group'],'caixas':[[.1,.1,.2,.2]]}
        app.inscricao=(line,0);app.pesquisado=SimpleNamespace(ocorrencias={'qa-group':[(0,line,0)]},nome=lambda i:'R6 synthetic face')
        w=opened(app,app.ocorrencias_auto,'main-ocorrencias')
        assert any(isinstance(x,tk.Listbox) and x.size()==1 for x in tree(w))
        close(w,app,'main-ocorrencias');app.inscricao=None;app.pesquisado=None
        # Fusion: fixture-provider response exactly matching registrar return contract.
        from escriba import fotografias
        with patch.object(filedialog,'askopenfilenames',fixture('fusion-dialog',(str(fixture_path),))),patch.object(fotografias,'registrar',fixture('fusion-result',(fixture_path,[{'aceito':True}]))):
            w=opened(app,app.fotos,'main-fusao');close(w,app,'main-fusao')
        # Drawing: precomputed verified UI mask, no raster/recognition or history read. Real editor paints in QA memory.
        from escriba import desenho_simbolos
        gray=np.full((32,32),255,np.uint8);gray[8:24,8]=0
        m=(gray<128).astype(np.uint8)
        fake=SimpleNamespace(base=qa,faces=[{'referencia':{'sha256':digest}}],dados_digitais=lambda i:{'simbolos':[{'id':'qa-row','grupo':None,'estado':'synthetic','caixa':[.1,.1,.2,.2]}]})
        with patch.object(desenho_simbolos,'recorte',fixture('drawing-mask',(gray,m,{'iou_metodos':1.0}))),patch.object(desenho_simbolos,'historico',fixture('drawing-history',[])):
            w=opened(app,lambda:desenho_simbolos.abrir(app,fake,0),'desenho')
            c=next(x for x in tree(w) if isinstance(x,tk.Canvas));c.event_generate('<Button-1>',x=15,y=15);app.update()
            prompts=[]
            def refuse(*a,**k):prompts.append(False);return False
            def accept(*a,**k):prompts.append(True);return True
            with patch.object(messagebox,'askyesno',refuse):w._frame_controls.winfo_children()[2].invoke();app.update();assert w.winfo_exists()
            with patch.object(messagebox,'askyesno',accept):close(w,app,'desenho')
            assert prompts==[False,True],prompts
        # Atlas: one predefined component and thumbnail, predefined reference response; no atlas motor or reference matching.
        from escriba import tela_atlas,referencia_fonetica
        fake_comp={'id':1,'tipo':'texto_candidato','bbox':[99,99,29,28],'id_atlas':'qa:1'}
        refdir=app.lab.base/app.b/'referencias_foneticas';refdir.mkdir(exist_ok=True);(refdir/'qa.json').write_text('{}')
        with patch.object(tela_atlas,'pagina_atlas',fixture('atlas-data',{'pagina':app.p,'componentes':[fake_comp]})),patch.object(tela_atlas,'miniatura',fixture('atlas-thumbnail',np.full((80,80),255,np.uint8))),patch.object(tela_atlas,'buscar',fixture('atlas-variants',[])),patch.object(referencia_fonetica,'buscar_referencias',fixture('phonetic-report',[{'nome':'qa','modo':'synthetic','valor':'?','distancia':0.0}])):
            atlas=navegar(app,lambda:tela_atlas.abrir(app));app.update()
            b=next(x for x in tree(atlas) if isinstance(x,ttk.Button) and str(x.cget('compound'))=='top')
            v=opened(atlas,b.invoke,'atlas-parent-variant')
            w=opened(v,lambda:click(v,'Comparar referência fonética'),'atlas-ref-fonetica');close(w,v,'atlas-ref-fonetica')
            v._frame_controls.winfo_children()[2].invoke();app.update();atlas._frame_controls.winfo_children()[2].invoke();app.update()
        # Translation report: original report rendering path, stub only the investigation provider;
        # local=True with explicit QA id prevents scanning.
        from escriba import tela_mesa_traducao,mesa_investigacao
        mesa=navegar(app,lambda:tela_mesa_traducao.abrir(app,qa/'mesa-R6',fixture_path));app.update()
        mesa.need=lambda:'qa-region'
        fake_report={'base_visual':'synthetic QA','alvos':[],'aviso':'UI fixture','comparacao_varredura':{'pares':[],'so_humano':[],'so_programa':[]},'contextos_separados':[],'limite_atingido':False}
        with patch.object(mesa_investigacao,'investigar',fixture('mesa-report',(fake_report,qa/'qa-report.json'))):
            w=opened(mesa,lambda:mesa.analisar(True),'mesa-analise');close(w,mesa,'mesa-analise')
        mesa._frame_controls.winfo_children()[2].invoke();app.update()
        # Narrative chooser: only populate one synthetic item through stub return of analysis provider.
        from escriba import tela_narrativas
        with patch.object(tela_narrativas,'investigar',fixture('narrative-result',{'serie':{'itens':[{'figura':[.1,.1,.2,.2],'legenda':[.16,.2,.27,.3],'id':'qa-item'}]}})),patch.object(tela_narrativas,'guardar',fixture('narrative-save',qa/'qa-narrative.json')):
            n=navegar(app,lambda:tela_narrativas.abrir(app));app.update()
            c=next(x for x in tree(n) if isinstance(x,tk.Canvas));c.event_generate('<Button-1>',x=15,y=15);c.event_generate('<ButtonRelease-1>',x=80,y=70);app.update()
            click(n,'Analisar e salvar hipótese')
            w=opened(n,lambda:click(n,'Zoom isolado / revisar ocorrências'),'narrativa-escolha');close(w,n,'narrativa-escolha')
            n._frame_controls.winfo_children()[2].invoke();app.update()
        # Zoom reports: fixed mock providers and synthetic path dialogs, actual report rendering.
        from escriba import tela_zoom,recaptura,consenso_fotos
        with patch.object(recaptura,'separar',fixture('zoom-view-masks',{'alternativa':np.zeros((100,100),np.uint8),'linhas_candidatas':np.zeros((100,100),np.uint8)})):
            z=navegar(app,lambda:tela_zoom.abrir(app,fixture_path,[.14,.2,.25,.34],titulo='QA R6'));app.update()
        with patch.object(filedialog,'askopenfilename',fixture('zoom-picture-dialog',str(fixture_path))),patch.object(recaptura,'comparar_foto',fixture('zoom-compare-report',{'estado':'mesma_regiao_candidata','caixa_nova':[.14,.2,.25,.34],'qa':True})):
            w=opened(z,lambda:click(z,'Comparar foto melhor da mesma região'),'zoom-nova-foto');close(w,z,'zoom-nova-foto')
        synthetic_masks={'estavel':np.zeros((32,32),dtype=bool),'conflito':np.zeros((32,32),dtype=bool)}
        with patch.object(filedialog,'askopenfilenames',fixture('zoom-consensus-dialog',(str(fixture_path),))),patch.object(consenso_fotos,'investigar',fixture('zoom-consensus-report',({'estado':'consenso_candidato','qa':True},synthetic_masks,gray))):
            w=opened(z,lambda:click(z,'Comparar várias fotos / consenso de traços'),'zoom-consenso');close(w,z,'zoom-consenso')
        z._frame_controls.winfo_children()[2].invoke();app.update()
    app.safe=oldsafe
    assert len(results)==8 and app.winfo_viewable()
    proof.write_text(json.dumps({'source_ui_only':True,'validated':results,'fixture_calls':calls,'dirty_close_refused_then_accepted':True,'no_scanner_or_analysis_provider_called':True},ensure_ascii=True),encoding='utf8')
    return True
