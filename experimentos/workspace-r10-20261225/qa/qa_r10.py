"""Factory and digestor QA with synthetic neutral document, independent of the book."""
from pathlib import Path
import os,sys,json,zipfile,hashlib
from PIL import Image
q=Path(sys.argv[1]);q.mkdir(exist_ok=False)
for k,n in [('ESCRIBA_ACERVO','acervo'),('ESCRIBA_DADOS','data'),('LOCALAPPDATA','profile'),('USERPROFILE','home'),('HOME','home')]:
 p=q/n;p.mkdir(exist_ok=True);os.environ[k]=str(p)
from main import App
from escriba.r10_docs import document,lines,read_text,digest_text,export_doc,graphml,h,docx_bytes,pdf_bytes
from unittest.mock import patch
from tkinter import filedialog
from xml.etree import ElementTree as ET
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


checks=[]
def ck(name,v):assert v,name;checks.append(name)
a=App();a.geometry('1672x941');a.update();p=a.project_panel
ck('project-independent-home',p.proj is None)
p.route('15');a.update();ck('factory-native-route',p.current_view=='factory' and p.factory_key=='relatorio');ck('four-export-buttons-visible',len(p.factory_export_buttons)==4 and all(b.winfo_ismapped() and b.winfo_width()>20 for b in p.factory_export_buttons.values()))
values={'Título':'Relatório sintético de QA','Responsável':'Pessoa de teste','Data':'25/12/2026','Objetivo':'Conferir integração local.','Método':'Usar dados geométricos de teste, sem informações reais.','Resultados':'Exportação em português: ação, coração e precisão.','Conclusão':'Validação de exemplo, não certificação oficial.'}
for k,v in values.items():p.factory_vars[k].insert('1.0',v)
a.update();p.factory_changed();ck('real-fields',p.factory_doc()['fields']==values)
ck('factory-draft-protection',p.dirty());a.tk.call(a.protocol('WM_DELETE_WINDOW'));a.update();ck('native-close-keeps-fields',a.winfo_exists() and p.factory_doc()['fields']==values)
p.factory_settings['margin_x'].set(60);p.factory_changed();a.update();ck('layout-real',lines(p.factory_doc())[0][0]['x']==60)
p.factory_save_version();a.update();ver=p.factory_last;root=a.lab.base.parent/'FABRICA_DOCUMENTOS';version_path=root/(ver['id']+'.json')
ck('version-readback',json.loads(version_path.read_text(encoding='utf8'))==ver and not p.dirty())
capture(a,'01-factory')
for kind in ('pdf','docx','md','tex'):
 f=q/('document.'+kind)
 with patch.object(filedialog,'asksaveasfilename',return_value=str(f)):p.factory_export_buttons[kind].invoke();a.update()
 ck('export_'+kind,f.exists() and h(f.read_bytes())==p.factory_last_export['sha256'])
ck('pdf-poppler-readable','Relatório sintético de QA' in read_text(q/'document.pdf')['text'] and 'coração' in read_text(q/'document.pdf')['text'])
ck('docx-xml-readable','Relatório sintético de QA' in read_text(q/'document.docx')['text'] and 'precisão' in read_text(q/'document.docx')['text'])
ck('markdown-preserved','## Resultados' in (q/'document.md').read_text(encoding='utf8'))
ck('latex-real','\\documentclass' in (q/'document.tex').read_text(encoding='utf8'))
p.factory_clear();a.update()
with patch.object(filedialog,'askopenfilename',return_value=str(version_path)):p.factory_open_version()
ck('version-reopened',p.factory_doc()==ver['document'])
try:pdf_bytes(document('relatorio',{'Título':'QA 你好'}))
except UnicodeEncodeError:ok=True
else:ok=False
ck('pdf-no-silent-unicode-loss',ok)
# Source fixture with two repeated headings, nested depth, literal labels, explicit Q&A and long paragraph.
source=q/'synthetic.md';source.write_text('# Pesquisa QA\nProjeto: Geometria sintética\n## Método\nEste texto é de teste. '+('palavra '*140)+'\nQ: Qual foi o teste?\nA: Geometria.\n## Método\nOutro método.\n# Resultado\nStatus: QA concluída.\n',encoding='utf8')
before=h(source.read_bytes())
p.route('16');a.update();ck('digest-native-route',p.current_view=='digestor' and p.digest_source is None)
with patch.object(filedialog,'askopenfilename',return_value=str(source)):p.digest_import()
ck('digest-import-exact',p.digest_source['source_sha256']==before)
p.digest_size.set('250');p.digest_run();a.update();d=p.digest_result
ck('exact-chunk-slices',all(c['text']==p.digest_source['text'][c['start']:c['end']] and len(c['text'])<=250 for c in d['chunks']))
ck('distinct-repeated-headings',len({s['id'] for s in d['sections'] if s['heading']=='Método'})==2)
ck('nested-heading-parent',all(s['parent']!='document' for s in d['sections'] if s['heading']=='Método'))
ck('literal-fields-qa',len(d['explicit_fields'])==2 and d['explicit_qa'][0]['answer']=='Geometria.')
ck('digest-cards-rendered',len(p.digest_card_buttons)==5)
p.digest_card_buttons[0].invoke();ck('inspect-real-chunk',p.digest_selected==d['chunks'][0])
capture(a,'02-digestor')
for k in ('jsonl','graphml','json','zip'):
 f=q/('digest.'+k)
 with patch.object(filedialog,'asksaveasfilename',return_value=str(f)):p.digest_export(k)
 ck('digest_export_'+k,f.exists() and h(f.read_bytes())==p.digest_last_export['sha256'])
ck('jsonl-exact', [json.loads(x) for x in (q/'digest.jsonl').read_text(encoding='utf8').splitlines()]==d['chunks'])
g=ET.parse(q/'digest.graphml').getroot();ns={'g':'http://graphml.graphdrawing.org/xmlns'};ids={n.get('id') for n in g.findall('.//g:node',ns)};edges=g.findall('.//g:edge',ns)
ck('graphml-all-edges-resolve',len(ids)==1+len(d['sections'])+len(d['chunks']) and all(e.get('source') in ids and e.get('target') in ids for e in edges))
with zipfile.ZipFile(q/'digest.zip') as z:ck('zip-byte-parity',z.read('chunks.jsonl')==(q/'digest.jsonl').read_bytes() and json.loads(z.read('metadata.json'))==d)
# Minimal synthetic EPUB with spine; no script execution.
ep=q/'synthetic.epub'
with zipfile.ZipFile(ep,'w') as z:
 z.writestr('META-INF/container.xml','<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/book.opf"/></rootfiles></container>')
 z.writestr('OEBPS/book.opf','<package xmlns="http://www.idpf.org/2007/opf"><manifest><item id="a" href="a.xhtml"/></manifest><spine><itemref idref="a"/></spine></package>')
 z.writestr('OEBPS/a.xhtml','<html><body><h1>Capítulo QA</h1><p>Texto de teste.</p><script>doNotRead</script></body></html>')
et=read_text(ep);ck('epub-spine-text', '# Capítulo QA' in et['text'] and 'Texto de teste.' in et['text'] and 'doNotRead' not in et['text'])
ck('raw-source-unchanged',h(source.read_bytes())==before)
bad=q/'unsupported.png';bad.write_bytes(b'QA unsupported')
errors=[]
from tkinter import messagebox
with patch.object(messagebox,'showerror',side_effect=lambda *args,**kw:errors.append(args)):p.digest_load(bad)
ck('reject-invalid-source-no-old-export',len(errors)==1 and p.digest_result is None and all(str(b.cget('state'))=='disabled' for b in p.digest_export_buttons.values()))
p.home();a.update();ck('back-to-project-library',p.current_view=='home' and len(p.nav_buttons)==16)
a.destroy();(q/'proof.json').write_text(json.dumps({'checks':checks,'passed':len(checks),'synthetic_only':True},indent=2),encoding='utf8');print(len(checks),'passed')
