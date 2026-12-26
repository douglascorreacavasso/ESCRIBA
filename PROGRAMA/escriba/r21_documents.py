"""ESCRIBA R21 • local document proposals, conversion and audit history.
No remote LLM, no fictional facts, no fabricated ATS results.
"""
import copy,datetime,io,json,os,re,threading,unicodedata,uuid,zipfile
from pathlib import Path
from xml.etree import ElementTree as ET
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from . import r10_docs as native
TEMPLATES=native.TEMPLATES;A4=native.A4
BLUE='#1259e7';TEXT='#19293f';MUTED='#65758a';PAPER='#ffffff';BG='#edf2f7';GREEN='#e0f4e9'
STYLES={
 'ats':('ATS Limpo','curriculo','#233042',48,17),
 'executivo':('Executivo Moderno','curriculo','#17458b',50,17),
 'tecnico':('Técnico','relatorio','#1f6078',48,17),
 'oficio':('Ofício Padrão','oficio','#141c2a',58,20),
 'pesquisa':('Nota de pesquisa','pesquisa','#405776',48,17)}
DEFAULT_STYLE={'curriculo':'ats','relatorio':'tecnico','oficio':'oficio','pesquisa':'pesquisa'}
UNMAPPED_FIELD={'curriculo':'Resumo','relatorio':'Resultados','oficio':'Mensagem','pesquisa':'Observações'}
def fold(s):return ' '.join(''.join(c for c in unicodedata.normalize('NFKD',str(s)) if not unicodedata.combining(c)).casefold().split())
ALIASES={'Título':('nome','titulo','nome completo'),'Contato':('contato','dados de contato','informacoes de contato'),'Resumo':('resumo','resumo profissional','perfil','perfil profissional'),'Experiência':('experiencia','experiencia profissional','historico profissional','experiencias'),'Formação':('formacao','formacao academica','educacao','escolaridade'),'Competências':('competencias','habilidades','conhecimentos','skills'),'Responsável':('responsavel','autor'),'Método':('metodo','metodologia'),'Mensagem':('mensagem','corpo','texto'),'Destinatário':('destinatario','para'),'Observações':('observacoes','notas'),'Questão':('questao','pergunta')}
def field_key(template,label):
    target=fold(re.sub(r'^\s*(?:se[cç][aã]o|campo)\s+','',str(label),flags=re.I).strip(' "\'«»'))
    matches=[k for k in TEMPLATES[template]['fields'] if target==fold(k) or target in ALIASES.get(k,())]
    if len(matches)!=1:raise ValueError('Campo não identificado: '+str(label))
    return matches[0]
def template_style(key,style=None):
    return style if style in STYLES and STYLES[style][1]==key else DEFAULT_STYLE[key]
def import_fields(template,text):
    """Explicit headings only; unrecognized lines always preserved."""
    fields={k:'' for k in TEMPLATES[template]['fields']};fallback=UNMAPPED_FIELD[template];current=None;unmapped=[];recognized=[]
    for line in str(text).splitlines():
        label=re.match(r'^\s*(?:#{1,6}\s*)?([^:\n]{1,50})\s*:\s*(.*)$',line)
        raw=(label.group(1) if label else line).strip().lstrip('#').strip()
        try:key=field_key(template,raw) if len(raw)<=50 else None
        except ValueError:key=None
        if key:
            current=key;recognized.append({'heading':raw,'field':key})
            if label and label.group(2):fields[key]+=('\n' if fields[key] else '')+label.group(2)
        elif current is None:unmapped.append(line)
        else:fields[current]+=('\n' if fields[current] else '')+line
    if any(x.strip() for x in unmapped):fields[fallback]+=('\n\n' if fields[fallback] else '')+'\n'.join(unmapped)
    return {'document':native.document(template,fields),'headings':recognized,'unmapped_lines':len([l for l in unmapped if l.strip()]),'method':'Literal; conteúdo sem título preservado para revisão.'}
def conversion(doc,target,mapping=None,style=None):
    chosen=template_style(target,style);settings=dict(doc['settings'])
    if style:settings.update(margin_x=STYLES[chosen][3],margin_y=STYLES[chosen][3],line=STYLES[chosen][4])
    dst={k:'' for k in TEMPLATES[target]['fields']};fallback=UNMAPPED_FIELD[target];ledger=[];mapping=mapping or {}
    for name,value in doc['fields'].items():
        if not value:continue
        dest=mapping.get(name)
        if not dest:
            try:dest=field_key(target,name);method='Correspondência exata'
            except ValueError:dest=fallback;method='Preservado com rótulo; revisar'
        else:
            if dest not in dst:raise ValueError('Destino inválido para '+name)
            method='Mapeamento escolhido'
        payload=('' if name==dest and not dst[dest] else name+':\n')+value
        dst[dest]+=('\n\n' if dst[dest] else '')+payload
        ledger.append({'source':name,'destination':dest,'method':method,'characters':len(value),'literal_preserved':value in dst[dest]})
    if not all(e['literal_preserved'] for e in ledger):raise ValueError('Conversão perderia conteúdo')
    return {'kind':'conversion','document':native.document(target,dst,settings),'style':chosen,'mapping':ledger,'base_sha':native.h(native.canonical(doc).encode())}
def command_proposal(doc,cmd,selected_field=None):
    cmd=cmd.strip()
    if not cmd or len(cmd)>10000:raise ValueError('Informe um comando de até 10 mil caracteres.')
    target=doc['template'];out=copy.deepcopy(doc)
    rep=re.fullmatch(r'(?:substituir|trocar)\s+["“](.+?)["”]\s+por\s+["“](.*?)["”](?:\s+(?:na|no)\s+(?:se[cç][aã]o|campo)\s+(.+?))?[.!]?',cmd,re.I|re.S)
    if rep:
        before,after,hint=rep.groups();field=field_key(target,hint) if hint else selected_field
        if field not in out['fields']:raise ValueError('Indique o campo de destino.')
        old=out['fields'][field]
        if old.count(before)!=1:raise ValueError('A expressão deve ocorrer exatamente uma vez no campo.')
        out['fields'][field]=old.replace(before,after,1);summary='Substituição literal em '+field
    else:
        add=re.fullmatch(r'(?:acrescentar|adicionar|inserir|anexar)\s+(.+?)(?:\s+(?:na|no|à|ao)\s+(?:se[cç][aã]o|campo)\s+(.+?))?[.!]?',cmd,re.I|re.S)
        if not add:raise ValueError('Comando não reconhecido. Use Acrescentar [texto] na seção [campo] ou Substituir "texto" por "texto" na seção [campo].')
        payload,hint=add.groups();field=field_key(target,hint) if hint else selected_field
        if not field and fold(payload).startswith('experiencia em ') and target=='curriculo':field='Experiência'
        if field not in out['fields']:raise ValueError('Especifique o campo de destino.')
        old=out['fields'][field];out['fields'][field]=old+('\n' if old else '')+payload.strip();summary='Acréscimo literal em '+field
    n=native.document(target,out['fields'],out['settings'])
    return {'kind':'command','document':n,'command':cmd,'field':field,'summary':summary,'before':doc['fields'][field],'after':n['fields'][field],'base_sha':native.h(native.canonical(doc).encode()),'method':'Interpretador local de comandos explícitos; nenhum fato gerado.'}
def structure_checks(doc):
    out=[{'label':k,'state':'preenchido' if v.strip() else 'revisar','detail':'Texto disponível' if v.strip() else 'Campo vazio; confirme se necessário'} for k,v in doc['fields'].items()]
    out.extend([{'label':'Texto selecionável','state':'preparado','detail':'Exportação textual; não certifica ATS.'},{'label':'Modelo','state':'informativo','detail':'Uma coluna; validadores externos não executados.'}])
    contact=doc['fields'].get('Contato','')
    if contact and not re.search(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|\d[\d ()+-]{7,}\d',contact):out.append({'label':'Contato','state':'revisar','detail':'Regra simples não identificou e-mail/telefone.'})
    return out
def layout_rows(doc,style):
    accent=STYLES[template_style(doc['template'],style)][2];result=[]
    for page in native.lines(doc):
        p=[]
        for row in page:
            r=dict(row);role='title' if r['size']==20 else 'heading' if r['size']==12 and r['text'] in doc['fields'] else 'body'
            r.update(role=role,color=accent if role!='body' else '#202b3d',bold=role!='body');p.append(r)
        result.append(p)
    return result
def _rgb(c):return ' '.join(f'{int(c[i:i+2],16)/255:.4f}' for i in (1,3,5))
def document_pdf(doc,style):
    pages=layout_rows(doc,style);objects={1:b'<< /Type /Catalog /Pages 2 0 R >>',3:b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>',4:b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>'};ids=[]
    for i,page in enumerate(pages):
        pid=5+2*i;sid=pid+1;ids.append(pid);commands=[]
        for r in page:
            v=r['text'].encode('cp1252','strict').replace(b'\\',b'\\\\').replace(b'(',b'\\(').replace(b')',b'\\)')
            c=_rgb(r['color']);font='F2' if r['bold'] else 'F1'
            commands.append(f'{c} rg BT /{font} {r["size"]} Tf 1 0 0 1 {r["x"]:.2f} {A4[1]-r["top"]-r["size"]:.2f} Tm ('.encode()+v+b') Tj ET')
            if r['role']=='heading' and style in ('executivo','tecnico'):
                y=A4[1]-r['top']-r['size']-2
                commands.append(f'{c} RG .5 w {r["x"]:.2f} {y:.2f} m {A4[0]-r["x"]:.2f} {y:.2f} l S'.encode())
        stream=b'\n'.join(commands)
        objects[pid]=f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {A4[0]} {A4[1]}] /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {sid} 0 R >>'.encode()
        objects[sid]=f'<< /Length {len(stream)} >>\nstream\n'.encode()+stream+b'\nendstream'
    objects[2]=f'<< /Type /Pages /Count {len(ids)} /Kids [{" ".join(str(x)+" 0 R" for x in ids)}] >>'.encode()
    out=bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n');offsets=[0]
    for i in range(1,len(objects)+1):offsets.append(len(out));out.extend(f'{i} 0 obj\n'.encode()+objects[i]+b'\nendobj\n')
    xref=len(out);out.extend(f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode())
    for off in offsets[1:]:out.extend(f'{off:010d} 00000 n \n'.encode())
    out.extend(f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode());return bytes(out)
def document_docx(doc,style):
    src=native.docx_bytes(doc);buf=io.BytesIO();ns='{'+native.NS+'}';accent=STYLES[template_style(doc['template'],style)][2][1:].upper()
    with zipfile.ZipFile(io.BytesIO(src)) as zin,zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as zout:
        for name in zin.namelist():
            raw=zin.read(name)
            if name=='word/document.xml':
                root=ET.fromstring(raw)
                for p in root.iter(ns+'p'):
                    content=''.join(t.text or '' for t in p.iter(ns+'t'))
                    for r in p.iter(ns+'r'):
                        rp=r.find(ns+'rPr')
                        if rp is None:rp=ET.SubElement(r,ns+'rPr')
                        sz=rp.find(ns+'sz')
                        if (sz is not None and sz.get(ns+'val')=='40') or content in doc['fields']:
                            rp.insert(0,ET.Element(ns+'b'));rp.insert(1,ET.Element(ns+'color',{ns+'val':accent}))
                for t in root.iter(ns+'t'):t.set('{http://www.w3.org/XML/1998/namespace}space','preserve')
                raw=ET.tostring(root,encoding='utf-8',xml_declaration=True)
            zout.writestr(name,raw)
    return buf.getvalue()
def export_styled(doc,path,kind,style,source_path=None):
    path=Path(path)
    if source_path and path.resolve()==Path(source_path).resolve():raise ValueError('Escolha outro nome para preservar o original.')
    if path.exists():raise ValueError('Arquivo já existe; escolha outro nome para preservar versões.')
    data={'pdf':lambda:document_pdf(doc,style),'docx':lambda:document_docx(doc,style),'md':lambda:native.markdown(doc).encode('utf8'),'tex':lambda:native.latex(doc).encode('utf8')}[kind]()
    native.atomic(path,data);return {'format':kind,'style':style,'sha256':native.h(data),'bytes':len(data)}
def snapshot_source(path,root,source):
    raw=Path(path).read_bytes();sha=native.h(raw)
    if sha!=source['source_sha256']:raise ValueError('Original mudou durante leitura.')
    base=Path(root)/'FABRICA_DOCUMENTOS_R21_SOURCES';base.mkdir(parents=True,exist_ok=True);dest=base/(sha+str(source['format']))
    if not dest.exists():native.atomic(dest,raw)
    if native.h(dest.read_bytes())!=sha:raise ValueError('Snapshot inválido.')
    return {'source_name':source['source_name'],'source_sha256':sha,'text_sha256':source['text_sha256'],'format':source['format'],'snapshot':dest.name}
def save_version(root,doc,style,events,source=None,parent=None):
    stamp=uuid.uuid4().hex;meta={'style':style,'events':copy.deepcopy(events),'source':copy.deepcopy(source),'parent':parent}
    p={'id':stamp,'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'schema_version':1,'document':doc,'sha256':native.h(native.canonical(doc).encode()),'r21':meta,'r21_sha256':native.h(native.canonical(meta).encode())}
    folder=Path(root)/'FABRICA_DOCUMENTOS';folder.mkdir(parents=True,exist_ok=True);native.atomic(folder/(stamp+'.json'),native.canonical(p).encode());return p
def read_version(path):
    p=json.loads(Path(path).read_text(encoding='utf8'));doc=p['document']
    if p['sha256']!=native.h(native.canonical(doc).encode()):raise ValueError('Versão adulterada')
    if doc!=native.document(doc['template'],doc['fields'],doc['settings']):raise ValueError('Documento incompatível')
    if 'r21' in p and p.get('r21_sha256')!=native.h(native.canonical(p['r21']).encode()):raise ValueError('Metadados adulterados')
    return p


class R21Documents:
    """Mixin installed before R21Design/R10Views; R10 factory API retained."""
    def r21_documents(self):return self.factory()
    def factory(self,mode='editor'):
        if not self.safe_leave():return
        self.r21_doc_mode=mode;manual=mode in ('manual','novo')
        title={'editor':'Documentos — edição inteligente','novo':'Criar documento — editor','converter':'Conversão de documentos — origem e destino'}.get(mode,'Documentos — editor')
        if mode=='manual':title='Editor de documentos'
        c=self.shell(title,'convert' if mode=='converter' else '15');self.current_view='factory'
        ui=ttk.Style(self.app);ui.configure('R21DocAction.TButton',padding=(7,5),font=('Segoe UI Semibold',10),background='#e8f0ff',foreground='#17458b');ui.configure('R21DocCommit.TButton',padding=(7,7),font=('Segoe UI Semibold',10),background=BLUE,foreground='#ffffff');ui.map('R21DocCommit.TButton',background=[('active','#0b46c7'),('disabled','#d1dae7')],foreground=[('disabled','#60738b')])
        ui.configure('R21DocCard.TLabel',font=('Segoe UI Semibold',10),foreground='#152b44',background=PAPER);ui.configure('R21DocNote.TLabel',font=('Segoe UI',9),foreground='#486079',background=PAPER)
        self.factory_dirty=False;self.factory_loading=False;self.r21_pending=None;self.r21_events=[];self.r21_source=None;self.r21_source_path=None;self.r21_undo=[];self.r21_parent=None;self.r21_style='tecnico'
        if manual:
            ribbon=ttk.Frame(c,style='WInner.TFrame',padding=3);ribbon.pack(fill='x',pady=(1,3))
            self.r21_manual_ribbon={}
            for label,action in [('Texto',lambda:self.r21_show_tools('Campos')),('Inserir conteudo',self.factory_import),('Layout',lambda:self.r21_show_tools('Layout')),('Revisao',lambda:self.r21_show_tools('Revisão')),('Modelo',lambda:self.r21_show_tools('Modelos')),('Desfazer',self.r21_undo_change)]:
                b=ttk.Button(ribbon,text=label,style='R21DocAction.TButton',command=action);b.pack(side='left',padx=2);self.r21_manual_ribbon[label]=b
        body=ttk.Panedwindow(c,orient='horizontal');body.pack(fill='both',expand=True,pady=4)
        self.r21_doc_body=body
        left=ttk.Frame(body,style='WCard.TFrame',padding=10);mid=ttk.Frame(body,style='WCard.TFrame',padding=10);right=ttk.Frame(body,style='WCard.TFrame',padding=10)
        body.add(left,weight=1);body.add(mid,weight=3);body.add(right,weight=1)
        # Pin about one quarter to each side and devote the rest to A4.
        def sashes():
            try:
                w=body.winfo_width()
                if w>900:body.sashpos(0,round(w*(.15 if manual else .29)));body.sashpos(1,round(w*(.74 if manual else .71)))
            except tk.TclError:pass
        last_width=[0]
        def sash_resize(e):
            if e.width!=last_width[0] and e.width>900:
                last_width[0]=e.width;body.after_idle(sashes)
        body.bind('<Configure>',sash_resize)
        body.after_idle(sashes)
        # Visible scroll keeps all model controls reachable at reduced height.
        lc=tk.Canvas(left,bg=PAPER,highlightthickness=0,width=125 if manual else 220,height=240);lc.pack(side='left',fill='both',expand=True)
        lscroll=ttk.Scrollbar(left,orient='vertical',command=lc.yview);lscroll.pack(side='right',fill='y');lc.configure(yscrollcommand=lscroll.set)
        left=ttk.Frame(lc,style='WInner.TFrame',padding=2);lw=lc.create_window((0,0),window=left,anchor='nw')
        left.bind('<Configure>',lambda e:lc.configure(scrollregion=lc.bbox('all')));lc.bind('<Configure>',lambda e:lc.itemconfigure(lw,width=e.width));self.r21_doc_left_scroll=lc
        self.r21_page_nav=None
        if manual:
            ttk.Label(left,text='PAGINAS',style='WHead.TLabel').pack(anchor='w')
            self.r21_page_nav=tk.Listbox(left,height=5,exportselection=False);self.r21_page_nav.pack(fill='x',pady=5)
            self.r21_page_nav.bind('<<ListboxSelect>>',lambda e:self.r21_page_nav_select())
        ttk.Label(left,text='ORIGEM E MODELO DE DESTINO' if mode=='converter' else 'COMANDO DE EDIÇÃO INTELIGENTE',style='WHead.TLabel').pack(anchor='w')
        self.r21_src_label=ttk.Label(left,text='Nenhum arquivo importado',style='WMuted.TLabel',wraplength=230);self.r21_src_label.pack(fill='x',pady=5)
        line=ttk.Frame(left,style='WInner.TFrame');line.pack(fill='x')
        ttk.Button(line,text='Importar',style='WButton.TButton',command=self.factory_import).pack(side='left',expand=True,fill='x',padx=1)
        ttk.Button(line,text='Abrir versão',style='WButton.TButton',command=self.factory_open_version).pack(side='left',expand=True,fill='x',padx=1)
        ttk.Button(left,text='Editar campos de texto',style='R21DocAction.TButton',command=lambda:self.r21_show_tools('Campos')).pack(fill='x',pady=2)
        if mode=='converter':ttk.Button(left,text='Revisar mapeamento',style='R21DocAction.TButton',command=self.r21_mapping_dialog).pack(fill='x',pady=2)
        self.r21_command=tk.Text(left,height=4,width=27,wrap='word',bg='#f4f7fb',fg=TEXT,highlightthickness=1,highlightbackground='#d5e0eb')
        if manual:
            ttk.Button(left,text='Editar texto',command=lambda:self.r21_show_tools('Campos')).pack(fill='x',pady=3)
        elif mode=='converter':
            ttk.Label(left,text='Importe a origem e selecione o modelo de destino. O mapeamento mantém todos os campos para revisão.',style='WMuted.TLabel',wraplength=230).pack(fill='x',pady=7)
        else:
            ttk.Label(left,text='Comando de edição (local)',style='WHead.TLabel').pack(anchor='w',pady=(9,3))
            self.r21_command.pack(fill='x')
            ttk.Label(left,text='Ex.: Acrescentar [texto] na seção [campo].',style='WMuted.TLabel',wraplength=230).pack(anchor='w',pady=3)
            ttk.Button(left,text='Gerar proposta de edição',style='WPrimary.TButton',command=self.r21_generate_command).pack(fill='x',pady=3)
        ttk.Label(left,text='MODELOS E CONVERSÃO',style='WHead.TLabel').pack(anchor='w',pady=(8,2))
        self.r21_style_buttons={};cards=ttk.Frame(left,style='WInner.TFrame');cards.pack(fill='x')
        for i,key in enumerate(('ats','executivo','tecnico','oficio')):
            label,_,accent,_,_=STYLES[key];cell=ttk.Frame(cards,style='WCard.TFrame',padding=3);cell.grid(row=i//2,column=i%2,sticky='nsew',padx=2,pady=1);cards.columnconfigure(i%2,weight=1)
            mini=tk.Canvas(cell,width=65,height=42,bg=PAPER,highlightthickness=1,highlightbackground='#d7e0e8');mini.pack(fill='x')
            mini.create_rectangle(11,4,61,9,fill=accent,outline='');mini.create_rectangle(11,12,43,15,fill='#8ea1b1',outline='')
            for j in range(4):mini.create_line(11,22+j*5,59-(j%2)*8,22+j*5,fill='#b8c3ce')
            b=ttk.Button(cell,text=label.replace('Executivo Moderno','Executivo\nModerno'),style='WButton.TButton',command=lambda k=key:self.r21_change_style(k));b.pack(fill='x');self.r21_style_buttons[key]=b;mini.bind('<Button-1>',lambda e,k=key:self.r21_change_style(k))
        self.factory_keys=list(TEMPLATES);self.factory_list=tk.Listbox(left,height=4,width=29,exportselection=False,bg='#f5f8fc',fg=TEXT,selectbackground=BLUE)
        for k in self.factory_keys:self.factory_list.insert('end',TEMPLATES[k]['name'])
        if mode=='converter':
            ttk.Button(left,text='Nota de pesquisa',style='R21DocAction.TButton',command=lambda:self.r21_change_style('pesquisa')).pack(fill='x',pady=2)
        else:self.factory_list.pack(fill='x',pady=3)
        self.factory_list.bind('<<ListboxSelect>>',lambda e:self.factory_choose())
        if mode!='converter':ttk.Button(left,text='Revisar mapeamento',style='R21DocAction.TButton',command=self.r21_mapping_dialog).pack(fill='x',pady=2)
        ttk.Button(left,text='Novo rascunho vazio',style='WButton.TButton',command=self.factory_clear).pack(fill='x')
        self.r21_conversion_map=None
        if mode=='converter':
            ttk.Label(left,text='MAPEAMENTO ENTRE CAMPOS',style='WHead.TLabel').pack(anchor='w',pady=(7,2))
            self.r21_conversion_map=ttk.Treeview(left,columns=('dest','status'),show='tree headings',height=5)
            self.r21_conversion_map.heading('#0',text='Origem');self.r21_conversion_map.heading('dest',text='Destino');self.r21_conversion_map.heading('status',text='Estado')
            self.r21_conversion_map.column('#0',width=72,minwidth=45,stretch=True);self.r21_conversion_map.column('dest',width=72,minwidth=45,stretch=True);self.r21_conversion_map.column('status',width=62,minwidth=45,stretch=True)
            self.r21_conversion_map.pack(fill='x',pady=4)
        ttk.Label(mid,text='PRÉ-VISUALIZAÇÃO A4 AO VIVO',style='WHead.TLabel').pack(anchor='w')
        controls=ttk.Frame(mid,style='WInner.TFrame');controls.pack(fill='x',pady=5);self.r21_preview_mode=tk.StringVar(value='Comparar' if mode=='converter' else 'Depois');self.r21_fit=tk.StringVar(value='width')
        for label in ('Antes','Depois','Comparar'):ttk.Radiobutton(controls,text=label,variable=self.r21_preview_mode,value=label,command=self.factory_preview).pack(side='left',padx=2)
        self.r21_zoom=tk.DoubleVar(value=1);self.r21_fit.set('reading')
        for label,delta in [('-',-.15),('+',.15)]:ttk.Button(controls,text=label,width=3,command=lambda d=delta:(self.r21_zoom.set(max(.4,min(2.5,self.r21_zoom.get()+d))),self.factory_preview())).pack(side='right',padx=2)
        ttk.Button(controls,text='Página',command=lambda:(self.r21_fit.set('page'),self.r21_zoom.set(1),self.factory_preview())).pack(side='right',padx=2)
        ttk.Button(controls,text='Largura',command=lambda:(self.r21_fit.set('width'),self.r21_zoom.set(1),self.factory_preview())).pack(side='right',padx=2)
        holder=ttk.Frame(mid,style='WInner.TFrame');holder.pack(fill='both',expand=True)
        self.factory_canvas=tk.Canvas(holder,bg='#e6ebf2',highlightthickness=0,width=400,height=280);self.factory_canvas.grid(row=0,column=0,sticky='nsew')
        holder.rowconfigure(0,weight=1);holder.columnconfigure(0,weight=1)
        scroll=ttk.Scrollbar(holder,orient='vertical',command=self.factory_canvas.yview);scroll.grid(row=0,column=1,sticky='ns')
        xs=ttk.Scrollbar(holder,orient='horizontal',command=self.factory_canvas.xview);xs.grid(row=1,column=0,sticky='ew');self.factory_canvas.configure(yscrollcommand=scroll.set,xscrollcommand=xs.set)
        self.factory_canvas.bind('<Configure>',lambda e:self.factory_preview());self.factory_canvas.bind('<MouseWheel>',lambda e:self.factory_canvas.yview_scroll(-int(e.delta/120),'units'))
        foot=ttk.Frame(mid,style='WInner.TFrame');foot.pack(fill='x',pady=3)
        ttk.Button(foot,text='<',command=lambda:self.factory_turn(-1)).pack(side='left');self.factory_pages=ttk.Label(foot,text='Página 1/1',style='WMuted.TLabel');self.factory_pages.pack(side='left',padx=5);ttk.Button(foot,text='>',command=lambda:self.factory_turn(1)).pack(side='left')
        ttk.Button(foot,text='Desfazer',style='WButton.TButton',command=self.r21_undo_change).pack(side='right')
        ttk.Label(right,text='VALIDAÇÃO E EXPORTAÇÃO',style='WHead.TLabel').pack(anchor='w')
        export=ttk.Frame(right,style='WInner.TFrame');export.pack(side='bottom',fill='x')
        self.factory_status=ttk.Label(export,text='Documento vazio.',style='R21DocNote.TLabel',wraplength=260);self.factory_status.pack(fill='x',pady=3)
        self.r21_accept_button=ttk.Button(export,text='Aceitar proposta de edição',style='R21DocCommit.TButton',command=self.r21_accept,state='disabled');self.r21_accept_button.pack(fill='x',pady=2)
        ttk.Button(export,text='Salvar nova versão',style='R21DocCommit.TButton',command=self.factory_save_version).pack(fill='x',pady=2)
        ex=ttk.Frame(export,style='WInner.TFrame');ex.pack(fill='x',pady=3);self.factory_export_buttons={}
        for i,(txt,key) in enumerate([('PDF','pdf'),('DOCX','docx'),('Markdown','md'),('LaTeX','tex')]):
            b=ttk.Button(ex,text=txt,style='R21DocAction.TButton',command=lambda k=key:self.factory_export(k));b.grid(row=i//2,column=i%2,sticky='ew',padx=2,pady=1);ex.columnconfigure(i%2,weight=1);self.factory_export_buttons[key]=b
        # The validation and history cards remain visible; detailed editing lives in
        # a separate, closeable inspector so the A4 workspace is undisturbed.
        rc=tk.Canvas(right,bg=PAPER,width=230,height=220,highlightthickness=0);rc.pack(side='left',fill='both',expand=True,pady=4)
        rscroll=ttk.Scrollbar(right,command=rc.yview);rscroll.pack(side='right',fill='y',pady=4);rc.configure(yscrollcommand=rscroll.set)
        rightflow=ttk.Frame(rc,style='WInner.TFrame',padding=2);rw=rc.create_window(0,0,window=rightflow,anchor='nw')
        rightflow.bind('<Configure>',lambda e:rc.configure(scrollregion=rc.bbox('all')))
        self.r21_right_scroll=rc;self.r21_doc_cards={};self.r21_doc_card_titles=[]
        def card(name,title,body,parent=rightflow):
            frame=ttk.Frame(parent,style='WCard.TFrame',padding=6);frame.pack(fill='x',pady=2)
            heading=ttk.Label(frame,text=title,style='R21DocCard.TLabel',wraplength=235);heading.pack(anchor='w')
            label=ttk.Label(frame,text=body,style='R21DocNote.TLabel',wraplength=235,justify='left');label.pack(fill='x',anchor='w',pady=(2,0))
            self.r21_doc_cards[name]=label;self.r21_doc_card_titles.append(heading)
            return frame
        def card_width(e):
            rc.itemconfigure(rw,width=e.width)
            for widget in [*self.r21_doc_cards.values(),*self.r21_doc_card_titles]:widget.configure(wraplength=max(135,e.width-24))
        rc.bind('<Configure>',card_width)
        card('structure','✓ Estrutura e legibilidade','Aguardando conferência dos campos.')
        card('portuguese','Português e sentido','Revisão VERO local ainda não executada.')
        card('format','Formato de exportação','PDF/DOCX textuais. ATS externo não certificado.')
        card('proposal','Proposta de edição','Nenhuma proposta pendente.')
        card('warnings','Campos sem correspondência / avisos','Nenhum conteúdo importado.')
        # History remains visible without scrolling; it is immediately above the CTAs.
        historycard=ttk.Frame(export,style='WInner.TFrame');historycard.pack(fill='x',before=self.factory_status)
        card('history','Histórico de edições','Nenhuma alteração aceita nesta sessão.',parent=historycard)
        editbar=ttk.Frame(rightflow,style='WInner.TFrame');editbar.pack(fill='x',pady=3)
        ttk.Button(editbar,text='Editar campos',style='WPrimary.TButton',command=lambda:self.r21_show_tools('Campos')).pack(side='left',fill='x',expand=True,padx=1)
        ttk.Button(editbar,text='Detalhes',style='WButton.TButton',command=lambda:self.r21_show_tools('Revisão')).pack(side='left',fill='x',expand=True,padx=1)
        ttk.Button(rightflow,text='Revisar português',style='WButton.TButton',command=self.r21_pt_review).pack(fill='x',pady=2)
        ttk.Button(rightflow,text='Histórico / versões',style='WButton.TButton',command=lambda:self.r21_show_tools('Histórico')).pack(fill='x',pady=2)
        ttk.Button(rightflow,text='Layout da página',style='WButton.TButton',command=lambda:self.r21_show_tools('Layout')).pack(fill='x',pady=2)
        inspector=tk.Toplevel(c);inspector.title('Campos e revisão de documentos');inspector.transient(self.app);inspector.geometry('530x680');inspector.withdraw();inspector.protocol('WM_DELETE_WINDOW',inspector.withdraw)
        self.r21_doc_tools=inspector;notebook=ttk.Notebook(inspector);notebook.pack(fill='both',expand=True,padx=10,pady=10)
        fields=ttk.Frame(notebook);notebook.add(fields,text='Campos')
        field_canvas=tk.Canvas(fields,bg=PAPER,highlightthickness=0,width=210,height=120);field_canvas.pack(side='left',fill='both',expand=True)
        fs=ttk.Scrollbar(fields,orient='vertical',command=field_canvas.yview);fs.pack(side='right',fill='y');field_canvas.configure(yscrollcommand=fs.set)
        field_root=ttk.Frame(field_canvas,style='WInner.TFrame');fw=field_canvas.create_window((0,0),window=field_root,anchor='nw')
        field_root.bind('<Configure>',lambda e:field_canvas.configure(scrollregion=field_canvas.bbox('all')));field_canvas.bind('<Configure>',lambda e:field_canvas.itemconfigure(fw,width=e.width));self.factory_fields_root=field_root
        check=ttk.Frame(notebook,padding=5);notebook.add(check,text='Revisão')
        reviewbuttons=ttk.Frame(check,style='WInner.TFrame');reviewbuttons.pack(side='bottom',fill='x')
        ttk.Button(reviewbuttons,text='Estrutura',style='WButton.TButton',command=self.r21_validate).pack(side='left',fill='x',expand=True,padx=1)
        ttk.Button(reviewbuttons,text='Português',style='WButton.TButton',command=self.r21_pt_review).pack(side='left',fill='x',expand=True,padx=1)
        ttk.Button(check,text='Propor correção selecionada',style='WButton.TButton',command=self.r21_propose_spelling).pack(side='bottom',fill='x',pady=2)
        self.r21_suggestions=tk.Listbox(check,height=2,width=20,exportselection=False);self.r21_suggestions.pack(side='bottom',fill='x')
        revhost=ttk.Frame(check,style='WInner.TFrame');revhost.pack(fill='both',expand=True)
        self.r21_review=tk.Text(revhost,height=3,width=24,bg='#f2f6fa',wrap='word',fg=TEXT);self.r21_review.pack(side='left',fill='both',expand=True)
        rs=ttk.Scrollbar(revhost,orient='vertical',command=self.r21_review.yview);rs.pack(side='right',fill='y');self.r21_review.configure(yscrollcommand=rs.set)
        history=ttk.Frame(notebook,padding=5);notebook.add(history,text='Histórico')
        self.r21_history_ui=tk.Listbox(history,height=4,width=24,exportselection=False);self.r21_history_ui.pack(fill='both',expand=True)
        ttk.Button(history,text='Descartar proposta',style='WButton.TButton',command=self.r21_reject).pack(fill='x',pady=2)
        ttk.Button(history,text='Abrir versão salva',style='WButton.TButton',command=self.factory_open_version).pack(fill='x',pady=2)
        config=ttk.Frame(notebook,padding=5);notebook.add(config,text='Layout')
        self.factory_settings={k:tk.DoubleVar(value=v) for k,v in [('margin_x',48),('margin_y',48),('line',17)]}
        for title,k,lo,hi in [('Margens laterais','margin_x',24,96),('Margens verticais','margin_y',24,96),('Espaçamento','line',13,26)]:
            ttk.Label(config,text=title,style='WMuted.TLabel').pack(anchor='w',pady=(7,1));ttk.Scale(config,from_=lo,to=hi,variable=self.factory_settings[k],command=lambda e:self.factory_changed()).pack(fill='x')
        if manual:
            models=ttk.Frame(notebook,padding=5);notebook.add(models,text='Modelos')
            for key in STYLES:ttk.Button(models,text=STYLES[key][0],command=lambda k=key:self.r21_change_style(k)).pack(fill='x',pady=2)
        if manual:
            for k,title,lo,hi in [('margin_x','Margem lateral',24,96),('margin_y','Margem vertical',24,96),('line','Espacamento',13,26)]:
                field=ttk.Frame(rightflow,style='WInner.TFrame');field.pack(fill='x',before=rightflow.winfo_children()[0],pady=2)
                ttk.Label(field,text=title,style='WMuted.TLabel').pack(anchor='w')
                ttk.Scale(field,from_=lo,to=hi,variable=self.factory_settings[k],command=lambda e:self.factory_changed()).pack(fill='x')
        self.r21_doc_notebook=notebook;self.r21_doc_review_tab=check;self.r21_tool_tabs={'Campos':fields,'Revisão':check,'Histórico':history,'Layout':config};self.factory_vars={};self.factory_key=None;self.factory_index=0;self.r21_pt_busy=False
        if manual:self.r21_tool_tabs['Modelos']=models
        ttk.Button(inspector,text='Concluir / voltar à prévia',style='WPrimary.TButton',command=inspector.withdraw).pack(fill='x',padx=10,pady=(0,10))
        self.factory_list.selection_set(0);self.factory_set(self.factory_keys[0],{});self.r21_base=copy.deepcopy(self.factory_doc())
    def factory_set(self,key,values,settings=None,style=None):
        self.factory_loading=True
        for w in self.factory_fields_root.winfo_children():w.destroy()
        self.factory_key=key;self.factory_vars={};self.factory_index=0;self.r21_style=template_style(key,style or getattr(self,'r21_style',None))
        if settings:
            for k,v in settings.items():self.factory_settings[k].set(v)
        for f in TEMPLATES[key]['fields']:
            ttk.Label(self.factory_fields_root,text=f,style='WCard.TLabel').pack(anchor='w',pady=(5,2))
            w=tk.Text(self.factory_fields_root,height=1 if f in ('Título','Responsável','Data','Assunto','Destinatário') else 3,width=24,wrap='word',bg='#f4f7fb',fg=TEXT,highlightthickness=1,highlightbackground='#d7e1eb')
            w.pack(fill='x');w.insert('1.0',values.get(f,''));w.edit_modified(False);w.bind('<<Modified>>',lambda e:self.factory_text_changed(e.widget));self.factory_vars[f]=w
        self.factory_loading=False;self.factory_dirty=False;self.factory_list.selection_clear(0,'end');self.factory_list.selection_set(self.factory_keys.index(key))
        for k,b in self.r21_style_buttons.items():b.configure(style='R21DocCommit.TButton' if k==self.r21_style else 'R21DocAction.TButton')
        self.factory_preview();self.r21_validate()
    def factory_choose(self):
        ix=self.factory_list.curselection()
        if not ix:return
        key=self.factory_keys[ix[0]]
        if key==self.factory_key:return
        self.factory_list.selection_clear(0,'end');self.factory_list.selection_set(self.factory_keys.index(self.factory_key));self.r21_change_style(DEFAULT_STYLE[key])
    def factory_doc(self):
        if not self.factory_key:raise ValueError('Selecione o modelo.')
        return native.document(self.factory_key,{k:w.get('1.0','end').rstrip('\n') for k,w in self.factory_vars.items()},{k:x.get() for k,x in self.factory_settings.items()})
    def factory_text_changed(self,w):
        if w.edit_modified():w.edit_modified(False);self.factory_changed()
    def factory_changed(self):
        if getattr(self,'factory_loading',True) or not getattr(self,'factory_vars',{}):return
        self.factory_dirty=True
        try:
            if self.r21_pending and self.r21_pending.get('base_sha')!=native.h(native.canonical(self.factory_doc()).encode()):
                self.r21_reject()
        except ValueError:pass
        self.factory_status.configure(text='Rascunho em memória — salve uma versão.');self.factory_preview()
    def r21_show_tools(self,tab):
        try:self.r21_doc_notebook.select(self.r21_tool_tabs[tab]);self.r21_doc_tools.deiconify();self.r21_doc_tools.lift()
        except (KeyError,tk.TclError):pass
    def factory_preview(self):
        if not getattr(self,'factory_key',None):return
        try:
            active=self.factory_doc();p=self.r21_pending;after=p['document'] if p else active;before=active if p else getattr(self,'r21_base',active);mode=self.r21_preview_mode.get()
            style=p.get('style',self.r21_style) if p else self.r21_style
            entries=[(before,self.r21_style,'Origem'),(after,style,'Destino')] if mode=='Comparar' else [(before,self.r21_style,'Antes')] if mode=='Antes' else [(after,style,'Depois')]
            sets=[(layout_rows(d,style),d,style,label) for d,style,label in entries]
        except (ValueError,TypeError,tk.TclError):return
        count=max(len(x[0]) for x in sets);self.factory_index=max(0,min(self.factory_index,count-1));cv=self.factory_canvas
        w=max(120,cv.winfo_width());h=max(120,cv.winfo_height());col=w/len(sets)
        ratio=max(.1,(col-30)/A4[0])
        if self.r21_fit.get()=='page':ratio=min(ratio,max(.1,(h-36)/A4[1]))
        elif self.r21_fit.get()=='reading':ratio=min(ratio,max(.1,(h-36)*1.65/A4[1]))
        ratio*=self.r21_zoom.get();W,H=A4[0]*ratio,A4[1]*ratio
        cv.delete('all');width_total=max(w, (W+30)*len(sets));height_total=max(h,H+34);cv.configure(scrollregion=(0,0,width_total,height_total))
        for i,(pages,d,sty,label) in enumerate(sets):
            colwidth=width_total/len(sets);ox=i*colwidth+max(12,(colwidth-W)/2);oy=22
            if mode=='Comparar':cv.create_text(ox,5,text=label,anchor='nw',fill=TEXT,font=('Segoe UI Semibold',10))
            cv.create_rectangle(ox+4,oy+4,ox+W+4,oy+H+4,fill='#c6d0df',outline='');cv.create_rectangle(ox,oy,ox+W,oy+H,fill=PAPER,outline='#ced8e2')
            if self.factory_index>=len(pages):continue
            field=p.get('field') if p and label!='Antes' and label!='Origem' else None;changed=False
            for r in pages[self.factory_index]:
                if r['role']=='heading':changed=r['text']==field
                x=ox+r['x']*ratio;y=oy+r['top']*ratio
                if changed:cv.create_rectangle(x-3,y-1,ox+W-r['x']*ratio+3,y+(r['size']+5)*ratio,fill=GREEN,outline='')
                elif p and p['kind']=='conversion' and label not in ('Antes','Origem') and r['role']=='heading':cv.create_rectangle(x-3,y-1,ox+W-r['x']*ratio+3,y+(r['size']+5)*ratio,fill='#e4efff',outline='')
                cv.create_text(x,y,text=r['text'],anchor='nw',fill=r['color'],font=('Arial',-max(6,round(r['size']*ratio)), 'bold' if r['bold'] else 'normal'))
                if r['role']=='heading' and sty in ('executivo','tecnico'):cv.create_line(x,y+(r['size']+2)*ratio,ox+W-r['x']*ratio,y+(r['size']+2)*ratio,fill=r['color'])
        if self.r21_page_nav is not None:
            nav=self.r21_page_nav
            if nav.size()!=count:
                nav.delete(0,'end')
                for ix in range(count):nav.insert('end',f'Pagina {ix+1}')
            nav.selection_clear(0,'end');nav.selection_set(self.factory_index)
        self.factory_pages.configure(text=f'Página {self.factory_index+1}/{count} · {mode} · {round(self.r21_zoom.get()*100)}%')
    def factory_turn(self,d):self.factory_index+=d;self.factory_preview()
    def r21_page_nav_select(self):
        ix=self.r21_page_nav.curselection()
        if ix and ix[0]!=self.factory_index:self.factory_index=ix[0];self.factory_preview()


    def r21_propose(self,p):
        self.r21_pending=p;self.r21_preview_mode.set('Comparar' if self.r21_doc_mode=='converter' and p['kind']=='conversion' else 'Depois');self.r21_accept_button.configure(state='normal');self.factory_preview()
        if p['kind']=='conversion':
            report='MAPEAMENTO PROPOSTO\n'+'\n'.join(f"{e['source']} → {e['destination']} | {e['method']}" for e in p['mapping'])+'\nConteúdo preservado. Revise antes de aceitar.'
        else:report=p.get('summary','Proposta')+'\n\nANTES\n'+p.get('before','')+'\n\nDEPOIS\n'+p.get('after','')+'\n\nNenhum conteúdo externo gerado.'
        self.r21_display_review(report);self.factory_status.configure(text='Proposta não aplicada. Confira antes/depois e aceite.')
        self.r21_doc_cards['proposal'].configure(text=p.get('summary','Conversão de modelo')+'\nAguardando sua confirmação.')
        if p['kind']=='conversion':
            unknown=[e['source']+' → '+e['destination'] for e in p['mapping'] if 'revisar' in e['method']]
            self.r21_doc_cards['warnings'].configure(text='\n'.join(unknown) if unknown else 'Todos os campos mapeados. Revise antes de aceitar.')
            self.r21_doc_cards['format'].configure(text='Origem: '+STYLES[self.r21_style][0]+'\nDestino: '+STYLES[p['style']][0]+' · ATS não certificado.')
            table=self.r21_conversion_map
            if table is not None:
                table.delete(*table.get_children())
                for e in p['mapping']:table.insert('','end',text=e['source'],values=(e['destination'],'Revisar' if 'revisar' in e['method'] else 'Mapeado'))
    def r21_generate_command(self):
        try:self.r21_propose(command_proposal(self.factory_doc(),self.r21_command.get('1.0','end').rstrip()))
        except (ValueError,TypeError) as e:self.factory_status.configure(text=str(e))
    def r21_change_style(self,key):
        try:
            d=self.factory_doc();target=STYLES[key][1];p=conversion(d,target,style=key)
            if not any(d['fields'].values()):
                self.factory_set(target,p['document']['fields'],p['document']['settings'],key);self.r21_base=self.factory_doc();return
            self.r21_propose(p)
        except (ValueError,KeyError) as e:self.factory_status.configure(text=str(e))
    def r21_edit_document(self):
        self.factory('manual')
        if self.current_view=='factory':self.factory_status.configure(text='Importe documento ou abra uma versão. Edite os campos ou gere uma proposta.')
    def r21_create_document(self):
        host=self._r21_hub('Criar documento - escolha de modelo','document_templates')
        if host is None:return
        self.proj=None;self.r21_module='Documentos'
        for name,button in getattr(self,'r21_global_buttons',{}).items():button.configure(style='R21GlobalActive.TButton' if name=='Documentos' else 'R21Global.TButton')
        ttk.Label(host,text='Escolha um modelo e um nome opcional. Apenas dados fornecidos entram no documento.',style='WMuted.TLabel',wraplength=850).pack(anchor='w',pady=4)
        toolbar=ttk.Frame(host,style='WInner.TFrame',padding=6);toolbar.pack(fill='x')
        ttk.Label(toolbar,text='Buscar modelos:',style='WMuted.TLabel').pack(side='left')
        query=tk.StringVar();ttk.Entry(toolbar,textvariable=query,width=23).pack(side='left',padx=6)
        category=tk.StringVar(value='Todos')
        categories=('Todos','Currículos','Documentos','Portfólios')
        for name in categories:ttk.Radiobutton(toolbar,text=name,value=name,variable=category).pack(side='left',padx=4)
        def import_source():
            self.factory('manual')
            if self.current_view=='factory':self.factory_import()
        ttk.Button(toolbar,text='+ Importar documento',style='WButton.TButton',command=import_source).pack(side='right')
        body=ttk.Frame(host,style='WInner.TFrame');body.pack(fill='both',expand=True,pady=6)
        body.columnconfigure(0,weight=55,uniform='templates');body.columnconfigure(1,weight=45,uniform='templates');body.rowconfigure(0,weight=1)
        grid=ttk.Frame(body,style='WInner.TFrame');grid.grid(row=0,column=0,sticky='nsew',padx=(0,6))
        inspector=ttk.Frame(body,style='WCard.TFrame',padding=10);inspector.grid(row=0,column=1,sticky='nsew')
        mode=tk.StringVar(value='tecnico');summary=tk.StringVar(value=STYLES['tecnico'][0]);self.r21_template_choice=mode
        self.r21_template_query=query;self.r21_template_category=category;self.r21_template_name=tk.StringVar()
        self.r21_template_buttons={};buttons=self.r21_template_buttons;cards={}
        self.r21_template_format=tk.StringVar(value='A4 (210 x 297 mm)');self.r21_template_orientation=tk.StringVar(value='Retrato')
        ttk.Label(inspector,textvariable=summary,style='WHead.TLabel',font=('Segoe UI Semibold',18)).pack(anchor='w',pady=(0,5))
        preview=tk.Canvas(inspector,bg='#edf1f6',height=140,highlightthickness=0);preview.pack(side='left',fill='both',expand=True,padx=(0,10))
        props=ttk.Frame(inspector,style='WInner.TFrame',padding=5);props.pack(side='right',fill='y')
        ttk.Label(props,text='Formato da página',style='WHead.TLabel').pack(anchor='w',pady=(4,2))
        ttk.Combobox(props,textvariable=self.r21_template_format,values=('A4 (210 x 297 mm)',),state='readonly',width=21).pack(fill='x',pady=2)
        ttk.Label(props,text='Orientacão',style='WHead.TLabel').pack(anchor='w',pady=(8,2))
        ttk.Combobox(props,textvariable=self.r21_template_orientation,values=('Retrato',),state='readonly',width=21).pack(fill='x')
        ttk.Label(props,text='Outros formatos e paisagem\nindisponíveis neste motor.',style='WMuted.TLabel',wraplength=180).pack(anchor='w',pady=5)
        ttk.Label(props,text='Nome / título do documento',style='WHead.TLabel').pack(anchor='w',pady=(8,2))
        ttk.Entry(props,textvariable=self.r21_template_name,width=23).pack(fill='x',pady=3)
        ttk.Label(props,text='O nome preenchido será salvo no campo Título. Os demais campos ficam vazios.',style='WMuted.TLabel',wraplength=180).pack(anchor='w',pady=3)
        def draw(canvas,key):
            if not canvas.winfo_exists():return
            label,template,color,_,_=STYLES[key]
            canvas.delete('all');w=max(30,canvas.winfo_width());h=max(30,canvas.winfo_height())
            pw=max(8,min(w-14,h*.67));ph=pw/0.7071;x=(w-pw)/2;y=max(2,(h-ph)/2)
            canvas.create_rectangle(x+3,y+3,x+pw+3,y+ph+3,fill='#becbd9',outline='')
            canvas.create_rectangle(x,y,x+pw,y+ph,fill=PAPER,outline='#c9d3df')
            canvas.create_rectangle(x+pw*.12,y+ph*.10,x+pw*.88,y+ph*.15,fill=color,outline='')
            for j,f in enumerate(TEMPLATES[template]['fields'][1:]):
                a=y+ph*(.23+j*.11)
                canvas.create_line(x+pw*.12,a,x+pw*.74,a,fill=color,width=1)
                for q in (1,2):canvas.create_line(x+pw*.12,a+ph*.022*q,x+pw*.83,a+ph*.022*q,fill='#91a3b7')
        def choose(k):
            mode.set(k);summary.set(STYLES[k][0])
            for key,button in buttons.items():button.configure(style='WPrimary.TButton' if key==k else 'WButton.TButton')
            draw(preview,k);create_button.configure(state='normal')
        def create():
            k=mode.get();name=self.r21_template_name.get().strip()
            if not k or len(name)>20000:return
            self.factory('novo')
            if self.current_view!='factory':return
            template=STYLES[k][1]
            values={TEMPLATES[template]['fields'][0]:name} if name else {}
            self.factory_set(template,values,style=k);self.r21_base=copy.deepcopy(self.factory_doc());self.factory_dirty=bool(name);self.r21_show_tools('Campos')
        create_button=ttk.Button(props,text='Criar documento',style='WPrimary.TButton',command=create);create_button.pack(side='bottom',fill='x',pady=8)
        self.r21_template_create=create_button
        preview.bind('<Configure>',lambda e:draw(preview,mode.get()) if mode.get() else None)
        order=('ats','executivo','tecnico','oficio','pesquisa')
        for i in range(3):grid.columnconfigure(i,weight=1,uniform='templatecards')
        for i in range(2):grid.rowconfigure(i,weight=1,uniform='templaterows')
        for k in order:
            label,template,accent,_,_=STYLES[k]
            frame=ttk.Frame(grid,style='WCard.TFrame',padding=6);cards[k]=frame
            mini=tk.Canvas(frame,bg='#edf1f6',height=70,width=70,highlightthickness=0);mini.pack(fill='both',expand=True,pady=3)
            mini.bind('<Configure>',lambda e,cv=mini,key=k:draw(cv,key))
            button=ttk.Button(frame,text=label,style='WButton.TButton',command=lambda k=k:choose(k));button.pack(fill='x');buttons[k]=button
            mini.bind('<Button-1>',lambda e,key=k:choose(key))
        empty=ttk.Label(grid,text='Nenhum modelo disponível nesta categoria ou busca.',style='WMuted.TLabel',wraplength=400)
        def refresh(*_):
            term=fold(query.get());group=category.get()
            visible=[k for k in order if (group=='Todos' or group=='Currículos' and STYLES[k][1]=='curriculo' or group=='Documentos' and STYLES[k][1]!='curriculo') and term in fold(STYLES[k][0]+' '+TEMPLATES[STYLES[k][1]]['name'])]
            self.r21_template_visible=visible
            for frame in cards.values():frame.grid_remove()
            empty.grid_remove()
            for i,k in enumerate(visible):cards[k].grid(row=i//3,column=i%3,sticky='nsew',padx=5,pady=5)
            if visible:choose(mode.get() if mode.get() in visible else visible[0])
            else:
                mode.set('');summary.set('Nenhum modelo selecionado');preview.delete('all');create_button.configure(state='disabled');empty.grid(row=0,column=0,columnspan=3,sticky='nsew')
        query.trace_add('write',refresh);category.trace_add('write',refresh);refresh()
    def r21_convert(self):
        self.factory('converter')
        if self.current_view=='factory':self.factory_status.configure(text='Importe o arquivo de origem, escolha modelo de destino, confira lado a lado e revise mapeamento.')
    def r21_convert_model(self):self.r21_mapping_dialog()
    def r21_mapping_dialog(self):
        if not self.r21_pending or self.r21_pending['kind']!='conversion':
            self.factory_status.configure(text='Escolha outro modelo para revisar o mapeamento.');return
        p=self.r21_pending;old=self.factory_doc();target=p['document']['template'];win=tk.Toplevel(self.app);win.title('Mapeamento de campos');win.transient(self.app);variables={}
        for e in p['mapping']:
            row=ttk.Frame(win,padding=6);row.pack(fill='x')
            ttk.Label(row,text=e['source']).pack(side='left')
            v=tk.StringVar(value=e['destination']);variables[e['source']]=v
            ttk.Combobox(row,state='readonly',textvariable=v,values=TEMPLATES[target]['fields']).pack(side='right',padx=8)
        def apply():
            try:self.r21_propose(conversion(old,target,{k:v.get() for k,v in variables.items()},p['style']));win.destroy()
            except ValueError as e:self.factory_status.configure(text=str(e))
        ttk.Button(win,text='Gerar prévia mapeada',command=apply).pack(pady=6)
    def r21_accept(self):
        p=self.r21_pending
        if not p:return
        current=self.factory_doc()
        if p['base_sha']!=native.h(native.canonical(current).encode()):self.r21_reject();self.factory_status.configure(text='A base mudou. Gere a proposta novamente.');return
        self.r21_undo.append((current,self.r21_style));self.r21_events.append({'kind':p['kind'],'summary':p.get('summary','Conversão de modelo'),'before_sha':p['base_sha'],'after_sha':native.h(native.canonical(p['document']).encode()),'mapping':p.get('mapping',[]),'accepted_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()})
        self.r21_history_ui.insert(0,'Aceito: '+p.get('summary','Conversão de modelo'))
        self.r21_base=current;self.r21_pending=None;self.r21_accept_button.configure(state='disabled')
        doc=p['document'];self.factory_set(doc['template'],doc['fields'],doc['settings'],p.get('style',self.r21_style));self.factory_dirty=True;self.factory_status.configure(text='Alteração aceita. Salve nova versão; original preservado.')
    def r21_reject(self):
        self.r21_pending=None;self.r21_accept_button.configure(state='disabled');self.r21_preview_mode.set('Comparar' if self.r21_doc_mode=='converter' else 'Depois');self.r21_doc_cards['proposal'].configure(text='Nenhuma proposta pendente.')
        if self.r21_conversion_map is not None:self.r21_conversion_map.delete(*self.r21_conversion_map.get_children())
        self.factory_preview();self.r21_validate()
    def r21_undo_change(self):
        if self.r21_pending:self.r21_reject();return
        if not self.r21_undo:return
        d,style=self.r21_undo.pop();self.factory_set(d['template'],d['fields'],d['settings'],style);self.factory_dirty=True;self.r21_events.append({'kind':'undo','document_sha':native.h(native.canonical(d).encode())});self.factory_status.configure(text='Alteração desfeita na cópia de trabalho.')
    def r21_display_review(self,text):
        self.r21_review.configure(state='normal');self.r21_review.delete('1.0','end');self.r21_review.insert('1.0',text);self.r21_review.configure(state='disabled');self.r21_doc_notebook.select(self.r21_doc_review_tab)
    def r21_validate(self):
        try:
            d=self.factory_doc();msg='\n\n'.join(f"{r['label']} — {r['state']}\n{r['detail']}" for r in structure_checks(d))
            self.r21_review.configure(state='normal');self.r21_review.delete('1.0','end');self.r21_review.insert('1.0',msg);self.r21_review.configure(state='disabled')
            filled=[k for k,v in d['fields'].items() if v.strip()];empty=[k for k in d['fields'] if k not in filled]
            self.r21_doc_cards['structure'].configure(text=f'{len(filled)}/{len(d["fields"])} campos preenchidos · conferência local.')
            self.r21_doc_cards['warnings'].configure(text='Revisar campos vazios:\n'+', '.join(empty) if empty else 'Todos os campos preenchidos; revisão humana ainda necessária.')
            self.r21_doc_cards['format'].configure(text=STYLES[self.r21_style][0]+' · PDF/DOCX textuais. ATS não certificado.')
            hist=[x.get('summary',x.get('kind','alteração')) for x in self.r21_events[-3:]]
            self.r21_doc_cards['history'].configure(text='\n'.join(reversed(hist)) if hist else 'Nenhuma alteração aceita nesta sessão.')
            if not self.r21_pending:self.r21_doc_cards['proposal'].configure(text='Nenhuma proposta pendente.')
        except (ValueError,tk.TclError):pass
    def r21_pt_review(self):
        if getattr(self,'r21_pt_busy',False):return
        try:
            from . import r14_ptbr
            if not r14_ptbr.available():self.factory_status.configure(text='Motor PT-BR não disponível neste ambiente.');return
            d=self.factory_doc();token=uuid.uuid4().hex;self.r21_pt_token=token;self.r21_pt_busy=True;self.factory_status.configure(text='Revisão local em andamento…');result=[]
            def run():
                try:
                    rows=[]
                    for field,text in d['fields'].items():
                        for x in r14_ptbr.review(text,cancel=lambda:getattr(self,'r21_pt_token',None)!=token) or []:rows.append(dict(x,field=field))
                    result.append(rows)
                except Exception as e:result.append(e)
            threading.Thread(target=run,daemon=True).start()
            def poll():
                if getattr(self,'r21_pt_token',None)!=token:return
                if not self.r21_suggestions.winfo_exists():self.r21_pt_busy=False;self.r21_pt_token=None;return
                if not result:self.app.after(120,poll);return
                self.r21_pt_busy=False
                if isinstance(result[0],Exception):self.factory_status.configure(text='Erro PT-BR: '+str(result[0]));return
                self.r21_pt_result=result[0];self.r21_suggestions.delete(0,'end')
                for x in self.r21_pt_result:self.r21_suggestions.insert('end',f"{x['field']}: {x['original']} → {x['alternatives'][0]}")
                self.factory_status.configure(text=f'{len(self.r21_pt_result)} sugestões locais; confira nomes próprios e contexto.');self.r21_doc_cards['portuguese'].configure(text=f'{len(self.r21_pt_result)} sugestões do motor VERO. Confirme nomes e contexto.');self.r21_show_tools('Revisão')
            self.app.after(120,poll)
        except (ValueError,ImportError) as e:self.factory_status.configure(text=str(e))
    def r21_propose_spelling(self):
        ix=self.r21_suggestions.curselection()
        if not ix:return
        x=self.r21_pt_result[ix[0]];d=self.factory_doc();field=x['field'];start,end=x['span'];old=d['fields'][field]
        if old[start:end]!=x['original']:self.factory_status.configure(text='Texto mudou após revisão. Revise novamente.');return
        n=copy.deepcopy(d);n['fields'][field]=old[:start]+x['alternatives'][0]+old[end:];n=native.document(d['template'],n['fields'],n['settings'])
        self.r21_propose({'kind':'correction','base_sha':native.h(native.canonical(d).encode()),'document':n,'field':field,'before':old,'after':n['fields'][field],'summary':x['explanation']})
    def factory_clear(self):
        self.r21_reject();self.r21_source=None;self.r21_source_path=None;self.r21_events=[];self.r21_undo=[];self.r21_parent=None;self.r21_src_label.configure(text='Nenhum arquivo importado');self.factory_set(self.factory_key,{});self.r21_base=self.factory_doc();self.factory_status.configure(text='Rascunho limpo; versões salvas preservadas.')
    def factory_import(self,path=None):
        if path is None:path=filedialog.askopenfilename(parent=self.app,title='Importar documento',filetypes=[('Documentos textuais','*.txt *.md *.docx *.pdf *.epub *.csv *.jsonl')])
        if not path:return
        if self.factory_dirty:self.factory_status.configure(text='Salve ou limpe antes de importar outro documento.');return
        try:
            src=native.read_text(path);result=import_fields(self.factory_key,src['text']);receipt=snapshot_source(path,self.app.lab.base.parent,src)
            self.r21_reject();self.r21_source=receipt;self.r21_source_path=str(Path(path).resolve());self.r21_events=[];self.r21_undo=[];self.r21_parent=None
            d=result['document'];self.factory_set(d['template'],d['fields'],d['settings']);self.r21_base=copy.deepcopy(d);self.factory_dirty=True
            self.r21_src_label.configure(text=receipt['source_name']+' · SHA '+receipt['source_sha256'][:10]);self.factory_status.configure(text=f"{len(result['headings'])} títulos reconhecidos; {result['unmapped_lines']} linhas sem título preservadas. Revise os campos.")
        except (OSError,ValueError,KeyError,TypeError,UnicodeError) as e:self.r9_error(e)
    def factory_save_version(self):
        if self.r21_pending:self.factory_status.configure(text='Aceite ou descarte a proposta antes de salvar.');return
        try:
            p=save_version(self.app.lab.base.parent,self.factory_doc(),self.r21_style,self.r21_events,self.r21_source,self.r21_parent);self.factory_last=p;self.r21_parent=p['id'];self.factory_dirty=False;self.r21_history_ui.insert(0,'Versão: '+p['id'][:10]);self.r21_doc_cards['history'].configure(text='Versão preservada · '+p['id'][:10]+'\n'+self.r21_doc_cards['history'].cget('text'));self.factory_status.configure(text='Versão preservada · '+p['id'][:10])
        except (OSError,ValueError) as e:self.r9_error(e)
    def factory_open_version(self,path=None):
        if self.factory_dirty:self.factory_status.configure(text='Salve ou limpe antes de abrir outra versão.');return
        if path is None:path=filedialog.askopenfilename(parent=self.app,title='Abrir versão de documento',filetypes=[('Versões JSON','*.json')])
        if not path:return
        try:
            p=read_version(path);d=p['document'];meta=p.get('r21',{});self.r21_reject();self.r21_source=meta.get('source');self.r21_source_path=None;self.r21_events=meta.get('events',[]);self.r21_parent=p['id'];self.r21_undo=[]
            self.factory_set(d['template'],d['fields'],d['settings'],meta.get('style'));self.r21_base=copy.deepcopy(d);self.r21_src_label.configure(text=(self.r21_source or {}).get('source_name','Versão salva'));self.factory_status.configure(text='Versão verificada e recuperada.')
        except (OSError,ValueError,KeyError,TypeError) as e:self.r9_error(e)
    def factory_export(self,kind):
        if self.r21_pending:self.factory_status.configure(text='Aceite ou descarte a proposta antes de exportar.');return
        path=filedialog.asksaveasfilename(parent=self.app,title='Exportar documento '+kind.upper(),defaultextension='.'+kind,filetypes=[(kind.upper(),'*.'+kind)])
        if not path:return
        try:self.factory_last_export=export_styled(self.factory_doc(),path,kind,self.r21_style,self.r21_source_path);self.factory_status.configure(text=kind.upper()+' exportado · SHA '+self.factory_last_export['sha256'][:12])
        except (OSError,ValueError,UnicodeError) as e:self.r9_error(e)


    def digestor(self):
        if not self.safe_leave():return
        c=self.shell('Digestor IA — documentos e hierarquia','16');self.current_view='digestor'
        pipe=ttk.Frame(c,style='WInner.TFrame');pipe.pack(fill='x');self.digest_steps=[]
        for label in ('Importar','Hierarquia','Trechos / campos','Exportar'):
            w=ttk.Label(pipe,text=label,style='WCard.TLabel',padding=6);w.pack(side='left',fill='x',expand=True,padx=3);self.digest_steps.append(w)
        panes=ttk.Panedwindow(c,orient='horizontal');panes.pack(fill='both',expand=True,pady=5)
        l=ttk.Frame(panes,style='WCard.TFrame',padding=10);m=ttk.Frame(panes,style='WCard.TFrame',padding=10);r=ttk.Frame(panes,style='WCard.TFrame',padding=10)
        panes.add(l,weight=1);panes.add(m,weight=2);panes.add(r,weight=1)
        ttk.Label(l,text='DOCUMENTO E SEÇÕES',style='WHead.TLabel').pack(anchor='w')
        ttk.Button(l,text='Importar documento',style='WPrimary.TButton',command=self.digest_import).pack(fill='x',pady=4)
        self.digest_name=ttk.Label(l,text='Nenhum documento selecionado',style='WMuted.TLabel',wraplength=230);self.digest_name.pack(fill='x',pady=4)
        ttk.Label(l,text='Tamanho do trecho (caracteres)',style='WCard.TLabel').pack(anchor='w')
        self.digest_size=ttk.Combobox(l,state='readonly',values=('250','500','750','1000','1500','2000'));self.digest_size.current(2);self.digest_size.pack(fill='x',pady=4)
        ttk.Button(l,text='Processar extração',style='WPrimary.TButton',command=self.digest_run).pack(fill='x',pady=2)
        self.r21_digest_tree=ttk.Treeview(l,show='tree',height=8);self.r21_digest_tree.pack(fill='both',expand=True,pady=6);self.r21_digest_tree.bind('<<TreeviewSelect>>',self.r21_digest_filter)
        ttk.Label(m,text='TRECHOS DO DOCUMENTO',style='WHead.TLabel').pack(anchor='w')
        self.digest_query=tk.StringVar();search=ttk.Entry(m,textvariable=self.digest_query);search.pack(fill='x',pady=5);search.bind('<KeyRelease>',lambda e:self.digest_show(reset=True))
        pager=ttk.Frame(m,style='WInner.TFrame');pager.pack(side='bottom',fill='x')
        ttk.Button(pager,text='< Anterior',command=lambda:self.digest_shift(-5)).pack(side='left');self.digest_page_label=ttk.Label(pager,text='Sem trechos',style='WMuted.TLabel');self.digest_page_label.pack(side='left',padx=8);ttk.Button(pager,text='Próxima >',command=lambda:self.digest_shift(5)).pack(side='right')
        scrollhost=ttk.Frame(m,style='WInner.TFrame');scrollhost.pack(fill='both',expand=True)
        cv=tk.Canvas(scrollhost,bg=PAPER,highlightthickness=0,width=400);cv.pack(side='left',fill='both',expand=True);ys=ttk.Scrollbar(scrollhost,command=cv.yview);ys.pack(side='right',fill='y');cv.configure(yscrollcommand=ys.set)
        self.digest_cards=ttk.Frame(cv,style='WInner.TFrame');cw=cv.create_window(0,0,window=self.digest_cards,anchor='nw');self.digest_cards.bind('<Configure>',lambda e:cv.configure(scrollregion=cv.bbox('all')));cv.bind('<Configure>',lambda e:cv.itemconfigure(cw,width=e.width))
        ttk.Label(r,text='METADADOS E EXPORTAÇÃO',style='WHead.TLabel').pack(anchor='w')
        self.digest_summary=ttk.Label(r,text='Importe um arquivo textual.',style='WMuted.TLabel',wraplength=250);self.digest_summary.pack(fill='x',pady=4)
        export=ttk.Frame(r,style='WInner.TFrame');export.pack(side='bottom',fill='x');self.digest_export_buttons={}
        for i,(label,k) in enumerate([('JSONL','jsonl'),('GraphML','graphml'),('Metadados JSON','json'),('Pacote ZIP','zip')]):
            button=ttk.Button(export,text=label,state='disabled',command=lambda k=k:self.digest_export(k));button.grid(row=i//2,column=i%2,sticky='ew',padx=1,pady=1);export.columnconfigure(i%2,weight=1);self.digest_export_buttons[k]=button
        self.digest_status=ttk.Label(export,text='Aguardando arquivo',style='WMuted.TLabel',wraplength=260);self.digest_status.grid(row=2,column=0,columnspan=2,sticky='ew',pady=4)
        ttk.Label(r,text='Campos/Q&A literais. Vetores, embeddings e Parquet não conectados.',style='WMuted.TLabel',wraplength=250).pack(side='bottom',fill='x',pady=4)
        self.r21_digest_details_dialog=tk.Toplevel(c);self.r21_digest_details_dialog.title('Dados literais e JSON do trecho');self.r21_digest_details_dialog.geometry('580x620');self.r21_digest_details_dialog.transient(self.app);self.r21_digest_details_dialog.withdraw();self.r21_digest_details_dialog.protocol('WM_DELETE_WINDOW',self.r21_digest_details_dialog.withdraw)
        self.digest_detail=tk.Text(self.r21_digest_details_dialog,bg='#f3f6fa',width=35,height=12,wrap='word',fg=TEXT);self.digest_detail.pack(fill='both',expand=True,padx=10,pady=10)
        ttk.Button(self.r21_digest_details_dialog,text='Voltar',command=self.r21_digest_details_dialog.withdraw).pack(pady=6)
        meta_canvas=tk.Canvas(r,bg=PAPER,highlightthickness=0,width=200);meta_canvas.pack(side='left',fill='both',expand=True)
        meta_scroll=ttk.Scrollbar(r,command=meta_canvas.yview);meta_scroll.pack(side='right',fill='y');meta_canvas.configure(yscrollcommand=meta_scroll.set)
        metas=ttk.Frame(meta_canvas,style='WInner.TFrame',padding=2);mw=meta_canvas.create_window(0,0,window=metas,anchor='nw')
        metas.bind('<Configure>',lambda e:meta_canvas.configure(scrollregion=meta_canvas.bbox('all')))
        self.r21_digest_meta={}
        for key,title,msg in [('metadata','Metadados','Aguardando arquivo.'),('origin','Origem do trecho','Selecione um trecho.'),('hierarchy','Hierarquia e posição','Ainda não processado.'),('fields','Campos extraídos','Somente rótulos explícitos.'),('qa','Perguntas e respostas literais','Sem inferência generativa.')]:
            f=ttk.Frame(metas,style='WCard.TFrame',padding=6);f.pack(fill='x',pady=3);ttk.Label(f,text=title,style='WHead.TLabel',wraplength=215).pack(anchor='w')
            label=ttk.Label(f,text=msg,style='WMuted.TLabel',wraplength=215,justify='left');label.pack(fill='x',pady=2);self.r21_digest_meta[key]=label
        meta_canvas.bind('<Configure>',lambda e:(meta_canvas.itemconfigure(mw,width=e.width),[l.configure(wraplength=max(130,e.width-22)) for l in self.r21_digest_meta.values()]))
        ttk.Button(metas,text='Ver JSON literal completo',style='WButton.TButton',command=lambda:(self.r21_digest_details_dialog.deiconify(),self.r21_digest_details_dialog.lift())).pack(fill='x',pady=4)
        self.digest_source=None;self.digest_result=None;self.digest_offset=0;self.r21_digest_section=None
    def digest_load(self,f):
        self.r21_digest_section=None;self.r21_digest_tree.delete(*self.r21_digest_tree.get_children());super().digest_load(f)
        for k,l in self.r21_digest_meta.items():l.configure(text='Aguardando processamento.')
        if self.digest_source:
            src=self.digest_source;self.r21_digest_meta['metadata'].configure(text=f"{src['source_name']} · {len(src['text'])} caracteres\nSHA {src['source_sha256'][:12]}")
    def digest_run(self):
        self.r21_digest_section=None;super().digest_run()
        if not self.digest_result:return
        t=self.r21_digest_tree;t.delete(*t.get_children());t.insert('','end',iid='document',text=self.digest_result['source_name'],open=True)
        for s in self.digest_result['sections']:t.insert(s['parent'],'end',iid=s['id'],text=s['heading'],open=True)
        d=self.digest_result
        self.r21_digest_meta['hierarchy'].configure(text=f"{len(d['sections'])} seções · {len(d['chunks'])} trechos.")
        fields=[f"{x['label']}: {x['value']}" for x in d['explicit_fields'][:4]]
        self.r21_digest_meta['fields'].configure(text='\n'.join(fields) if fields else 'Nenhum campo explícito.')
        qa=[f"P: {x['question']}\nR: {x['answer']}" for x in d['explicit_qa'][:2]]
        self.r21_digest_meta['qa'].configure(text='\n'.join(qa) if qa else 'Nenhum par explícito.')
    def digest_inspect(self,x):
        super().digest_inspect(x)
        self.r21_digest_meta['origin'].configure(text=f"{x['section']} · posição {x['start']}–{x['end']}\n{len(x['text'])} caracteres · SHA {x['source_sha256'][:10]}")
        self.r21_digest_meta['hierarchy'].configure(text=f"Seção: {x['section']}\nIdentificador: {x['section_id']}")
    def r21_digest_filter(self,e=None):
        sel=self.r21_digest_tree.selection();self.r21_digest_section=None if not sel or sel[0]=='document' else sel[0];self.digest_show(reset=True)
    def digest_show(self,reset=False):
        if not self.digest_result:return
        if reset:self.digest_offset=0
        for w in self.digest_cards.winfo_children():w.destroy()
        query=self.digest_query.get().casefold();section=self.r21_digest_section
        chunks=[x for x in self.digest_result['chunks'] if (not section or x['section_id']==section) and query in (x['section']+' '+x['text']).casefold()]
        if self.digest_offset>=len(chunks):self.digest_offset=max(0,((len(chunks)-1)//5)*5)
        self.digest_card_buttons=[]
        for x in chunks[self.digest_offset:self.digest_offset+5]:
            card=ttk.Frame(self.digest_cards,padding=7,style='WCard.TFrame');card.pack(fill='x',pady=3)
            ttk.Label(card,text=x['section']+' · '+x['id'][:8],style='WHead.TLabel').pack(anchor='w')
            ttk.Label(card,text=x['text'].strip()[:180],style='WCard.TLabel',wraplength=340).pack(anchor='w',pady=2)
            b=ttk.Button(card,text=f"Inspecionar  |  {len(x['text'])} caracteres",style='WButton.TButton',command=lambda x=x:self.digest_inspect(x));b.pack(anchor='e');self.digest_card_buttons.append(b)
        self.digest_page_label.configure(text=f'{min(self.digest_offset+1,len(chunks))}-{min(self.digest_offset+5,len(chunks))} de {len(chunks)}')
    def digest_export(self,kind):
        if not self.digest_result:return
        path=filedialog.asksaveasfilename(parent=self.app,title='Exportar digestão '+kind.upper(),defaultextension='.'+kind,filetypes=[(kind.upper(),'*.'+kind)])
        if not path:return
        if Path(path).exists():self.digest_status.configure(text='Escolha novo nome; não sobrescrevemos o original.');return
        try:self.digest_last_export=native.export_digest(self.digest_result,path,kind);self.digest_steps[3].configure(foreground=BLUE);self.digest_status.configure(text=kind.upper()+' exportado · SHA '+self.digest_last_export['sha256'][:12])
        except (OSError,ValueError) as e:self.r9_error(e)


    def r21_book_create(self,manifest=None):
        if not self.safe_leave():return
        from PIL import Image,ImageTk
        c=self.shell('Criação livre de livro — páginas, abas e PDF','createbook');self.current_view='r21_book_create'
        self.r21_book_root=Path(self.app.lab.base.parent)/'LIVROS_LIVRES_R21';self.r21_book_root.mkdir(parents=True,exist_ok=True)
        self.r21_book_data=read_free_book(manifest) if manifest else {'id':uuid.uuid4().hex,'title':'Novo livro','pages':[book_page('Capa'),book_page('Página 1')],'format':'A4','binding':'Livro encadernado'}
        self.r21_book_dirty=False;self.r21_book_current=None;self.r21_book_loading=False;self.r21_book_path=None
        tabs=ttk.Frame(c,style='WInner.TFrame',padding=3);tabs.pack(fill='x')
        for label,cmd in [('Paginas',lambda:self.r21_book_list.focus_set()),('Texto e imagens',lambda:self.r21_book_text.focus_set()),('Abas e dobras',self.r21_book_tabs),('Capa e encadernacao',lambda:self.r21_book_binding_box.focus_set()),('Previa 3D das abas',self.r21_book_tabs)]:
            ttk.Button(tabs,text=label,style='WButton.TButton',command=cmd).pack(side='left',padx=2)
        toolbar=ttk.Frame(c,style='WInner.TFrame',padding=3);toolbar.pack(fill='x')
        for label,cmd in [('+ Pagina',self.r21_book_add),('Importar imagem',self.r21_book_import),('Duplicar',self.r21_book_duplicate),('Excluir',self.r21_book_delete),('Mover acima',lambda:self.r21_book_move(-1)),('Mover abaixo',lambda:self.r21_book_move(1))]:
            ttk.Button(toolbar,text=label,style='WButton.TButton',command=cmd).pack(side='left',padx=2)
        body=ttk.Panedwindow(c,orient='horizontal');body.pack(fill='both',expand=True,pady=5)
        l=ttk.Frame(body,style='WCard.TFrame',padding=10);m=ttk.Frame(body,style='WCard.TFrame',padding=10);r=ttk.Frame(body,style='WCard.TFrame',padding=10)
        body.add(l,weight=1);body.add(m,weight=4);body.add(r,weight=1)
        def book_sashes():
            try:
                w=body.winfo_width();body.sashpos(0,round(w*.15));body.sashpos(1,round(w*.76))
            except tk.TclError:pass
        book_width=[0]
        def book_resize(e):
            if e.width!=book_width[0] and e.width>900:
                book_width[0]=e.width;body.after_idle(book_sashes)
        body.bind('<Configure>',book_resize)
        body.after_idle(book_sashes)
        ttk.Label(l,text='ESTRUTURA DO LIVRO',style='WHead.TLabel').pack(anchor='w')
        self.r21_book_title=tk.StringVar(value=self.r21_book_data['title']);ttk.Entry(l,textvariable=self.r21_book_title).pack(fill='x',pady=4);self.r21_book_title.trace_add('write',lambda *_:self.r21_book_meta())
        self.r21_book_list=tk.Listbox(l,height=8,width=25,exportselection=False);self.r21_book_list.pack(fill='both',expand=True,pady=4);self.r21_book_list.bind('<<ListboxSelect>>',lambda e:self.r21_book_select())
        for title,cmd in [('Adicionar página',self.r21_book_add),('Duplicar página',self.r21_book_duplicate),('Mover para cima',lambda:self.r21_book_move(-1)),('Mover para baixo',lambda:self.r21_book_move(1)),('Remover página',self.r21_book_delete),('Abrir livro salvo',self.r21_book_open_file)]:
            ttk.Button(l,text=title,style='WButton.TButton',command=cmd).pack(fill='x',pady=1)
        ttk.Label(m,text='PRÉVIA DA PÁGINA',style='WHead.TLabel').pack(anchor='w')
        self.r21_book_canvas=tk.Canvas(m,bg=BG,width=300,height=300,highlightthickness=0);self.r21_book_canvas.pack(fill='both',expand=True,pady=4);self.r21_book_canvas.bind('<Configure>',lambda e:self.r21_book_draw());self.r21_book_canvas.bind('<Button-1>',self.r21_book_pick_spread)
        nav=ttk.Frame(m,style='WInner.TFrame');nav.pack(side='bottom',fill='x')
        ttk.Button(nav,text='< Anterior',command=lambda:self.r21_book_refresh(self.r21_book_current-1)).pack(side='left')
        self.r21_book_spread_label=ttk.Label(nav,text='',style='WMuted.TLabel');self.r21_book_spread_label.pack(side='left',padx=7)
        ttk.Button(nav,text='Proxima >',command=lambda:self.r21_book_refresh(self.r21_book_current+1)).pack(side='right')
        inspector=tk.Canvas(r,bg=PAPER,highlightthickness=0,width=220,height=150)
        inspector.pack(side='left',fill='both',expand=True)
        scroll=ttk.Scrollbar(r,orient='vertical',command=inspector.yview);scroll.pack(side='right',fill='y');inspector.configure(yscrollcommand=scroll.set)
        r=ttk.Frame(inspector,style='WInner.TFrame',padding=3);iw=inspector.create_window((0,0),window=r,anchor='nw')
        r.bind('<Configure>',lambda e:inspector.configure(scrollregion=inspector.bbox('all')))
        inspector.bind('<Configure>',lambda e:inspector.itemconfigure(iw,width=e.width))
        inspector.bind('<MouseWheel>',lambda e:inspector.yview_scroll(-int(e.delta/120),'units'))
        self.r21_book_inspector_scroll=inspector
        ttk.Label(r,text='CONTEÚDO / ACABAMENTO',style='WHead.TLabel').pack(anchor='w')
        line=ttk.Frame(r,style='WInner.TFrame');line.pack(fill='x',pady=3)
        self.r21_book_format=tk.StringVar(value=self.r21_book_data['format']);self.r21_book_binding=tk.StringVar(value=self.r21_book_data['binding'])
        for label,var,values in [('Papel',self.r21_book_format,('A4','A5','Carta')),('Acabamento',self.r21_book_binding,('Livro encadernado','Espiral','Livro com abas','Fólios soltos'))]:
            ttk.Label(r,text=label,style='WCard.TLabel').pack(anchor='w');box=ttk.Combobox(r,textvariable=var,values=values,state='readonly');box.pack(fill='x',pady=2);box.bind('<<ComboboxSelected>>',lambda e:self.r21_book_meta())
            if var is self.r21_book_binding:self.r21_book_binding_box=box
        ttk.Label(r,text='Título da página',style='WCard.TLabel').pack(anchor='w');self.r21_book_page_title=tk.StringVar();ttk.Entry(r,textvariable=self.r21_book_page_title).pack(fill='x',pady=2);self.r21_book_page_title.trace_add('write',lambda *_:self.r21_book_read())
        ttk.Label(r,text='Texto próprio / edição',style='WCard.TLabel').pack(anchor='w');self.r21_book_text=tk.Text(r,height=5,width=26,wrap='word',bg='#f4f7fb');self.r21_book_text.pack(fill='both',expand=True,pady=2);self.r21_book_text.bind('<<Modified>>',self.r21_book_text_changed)
        self.r21_book_image_label=ttk.Label(r,text='Sem imagem',style='WMuted.TLabel',wraplength=235);self.r21_book_image_label.pack(fill='x',pady=3)
        ttk.Button(r,text='Importar imagem para a página',command=self.r21_book_import).pack(fill='x',pady=1)
        self.r21_book_remove_button=ttk.Button(r,text='Remover imagem da página',command=self.r21_book_remove_image);self.r21_book_remove_button.pack(fill='x',pady=1)
        self.r21_book_color_button=ttk.Button(r,text='Cor do papel',command=self.r21_book_color);self.r21_book_color_button.pack(fill='x',pady=1)
        self.r21_book_tabs_button=ttk.Button(r,text='Abrir editor de abas 3D da página',style='WButton.TButton',command=self.r21_book_tabs);self.r21_book_tabs_button.pack(fill='x',pady=2)
        foot=ttk.Frame(c,style='WInner.TFrame',padding=6);foot.pack(side='bottom',fill='x',before=body)
        self.r21_book_status=ttk.Label(foot,text='Livro livre; PDF plano, abas em exportação separada.',style='WMuted.TLabel',wraplength=520);self.r21_book_status.pack(side='left',fill='x',expand=True)
        self.r21_book_save_button=ttk.Button(foot,text='Salvar nova versão',style='WPrimary.TButton',command=self.r21_book_save);self.r21_book_save_button.pack(side='right',padx=4)
        self.r21_book_export_button=ttk.Button(foot,text='Exportar PDF plano',style='WButton.TButton',command=self.r21_book_pdf);self.r21_book_export_button.pack(side='right',padx=4)
        self.r21_book_refresh(0)
    def r21_book_meta(self):
        if getattr(self,'r21_book_loading',True):return
        self.r21_book_data['title']=self.r21_book_title.get()
        if hasattr(self,'r21_book_format'):self.r21_book_data['format']=self.r21_book_format.get();self.r21_book_data['binding']=self.r21_book_binding.get()
        self.r21_book_dirty=True;self.r21_book_draw()
    def r21_book_refresh(self,index):
        self.r21_book_loading=True;self.r21_book_list.delete(0,'end')
        for i,page in enumerate(self.r21_book_data['pages']):self.r21_book_list.insert('end',f'{i+1}. {page["title"] or "Sem título"}')
        index=max(0,min(index,len(self.r21_book_data['pages'])-1));self.r21_book_list.selection_set(index);self.r21_book_loading=False;self.r21_book_select()
    def r21_book_select(self):
        if self.r21_book_loading:return
        ix=self.r21_book_list.curselection()
        if not ix:return
        self.r21_book_current=ix[0];p=self.r21_book_data['pages'][ix[0]]
        self.r21_book_loading=True
        self.r21_book_page_title.set(p['title']);self.r21_book_text.delete('1.0','end');self.r21_book_text.insert('1.0',p['text']);self.r21_book_text.edit_modified(False)
        self.r21_book_image_label.configure(text=p.get('image_name') or 'Sem imagem');self.r21_book_loading=False;self.r21_book_draw()
    def r21_book_read(self):
        if self.r21_book_loading or self.r21_book_current is None:return
        p=self.r21_book_data['pages'][self.r21_book_current];p['title']=self.r21_book_page_title.get();p['text']=self.r21_book_text.get('1.0','end').rstrip('\n');self.r21_book_dirty=True
        i=self.r21_book_current;self.r21_book_loading=True;self.r21_book_list.delete(i);self.r21_book_list.insert(i,f'{i+1}. {p["title"]}');self.r21_book_list.selection_set(i);self.r21_book_loading=False;self.r21_book_draw()
    def r21_book_text_changed(self,e):
        if e.widget.edit_modified():e.widget.edit_modified(False);self.r21_book_read()
    def r21_book_draw(self):
        if self.r21_book_current is None or not self.r21_book_canvas.winfo_exists():return
        from PIL import ImageTk
        try:
            rows=self.r21_book_data['pages'];index=self.r21_book_current
            indices=[0] if index==0 else list(range(1+2*((index-1)//2),min(3+2*((index-1)//2),len(rows))))
            cv=self.r21_book_canvas;cw=max(100,cv.winfo_width());ch=max(100,cv.winfo_height());cv.delete('all')
            images=[render_book_page(rows[i],self.r21_book_root,self.r21_book_data['format'],dpi=96) for i in indices]
            slot=(cw-34)//len(images);photos=[];total=0
            for image in images:
                image.thumbnail((max(65,slot-3),max(65,ch-52)));total+=image.width
            x=(cw-total)/2;self.r21_book_pick_boxes=[]
            for i,image in zip(indices,images):
                y=(ch-image.height)/2
                cv.create_rectangle(x-5,y-5,x+image.width+5,y+image.height+5,fill='#19477f',outline='#102752',width=2)
                photo=ImageTk.PhotoImage(image,master=cv);photos.append(photo)
                cv.create_image(x,y,image=photo,anchor='nw')
                if i==index:cv.create_rectangle(x-1,y-1,x+image.width+1,y+image.height+1,outline='#347bee',width=3)
                cv.create_text(x+image.width/2,y+image.height+12,text=rows[i]['title'] or f'Pagina {i}',fill='#1a3657',font=('Segoe UI Semibold',10))
                self.r21_book_pick_boxes.append((i,x,y,x+image.width,y+image.height));x+=image.width
            self.r21_book_photo=photos
            self.r21_book_spread_label.configure(text=' / '.join(rows[i]['title'] or f'Pagina {i}' for i in indices))
        except (ValueError,OSError) as e:self.r21_book_status.configure(text=str(e))
    def r21_book_pick_spread(self,event):
        for i,x0,y0,x1,y1 in getattr(self,'r21_book_pick_boxes',[]):
            if x0<=event.x<=x1 and y0<=event.y<=y1:
                self.r21_book_refresh(i);return
    def r21_book_add(self):
        self.r21_book_data['pages'].append(book_page('Nova página'));self.r21_book_dirty=True;self.r21_book_refresh(len(self.r21_book_data['pages'])-1)
    def r21_book_duplicate(self):
        i=self.r21_book_current
        if i is None:return
        p=copy.deepcopy(self.r21_book_data['pages'][i]);p['id']=uuid.uuid4().hex;self.r21_book_data['pages'].insert(i+1,p);self.r21_book_dirty=True;self.r21_book_refresh(i+1)
    def r21_book_move(self,d):
        i=self.r21_book_current
        if i is None:return
        j=i+d;rows=self.r21_book_data['pages']
        if 0<=j<len(rows):rows[i],rows[j]=rows[j],rows[i];self.r21_book_dirty=True;self.r21_book_refresh(j)
    def r21_book_delete(self):
        rows=self.r21_book_data['pages'];i=self.r21_book_current
        if i is None or len(rows)==1:self.r21_book_status.configure(text='Mantenha pelo menos uma página.');return
        if not messagebox.askyesno('Remover da cópia','Remover esta página do rascunho? Versões salvas permanecem.',parent=self.app):return
        rows.pop(i);self.r21_book_dirty=True;self.r21_book_refresh(i)
    def r21_book_import(self,path=None):
        if path is None:path=filedialog.askopenfilename(parent=self.app,title='Importar imagem',filetypes=[('Imagens','*.png *.jpg *.jpeg *.webp')])
        if not path or self.r21_book_current is None:return
        try:
            add_book_image(self.r21_book_data['pages'][self.r21_book_current],path,self.r21_book_root);self.r21_book_dirty=True;self.r21_book_select()
        except (ValueError,OSError) as e:self.r21_book_status.configure(text=str(e))
    def r21_book_remove_image(self):
        p=self.r21_book_data['pages'][self.r21_book_current]
        for k in ('image','image_name','image_sha256'):p.pop(k,None)
        self.r21_book_dirty=True;self.r21_book_select()
    def r21_book_color(self):
        from tkinter import colorchooser
        p=self.r21_book_data['pages'][self.r21_book_current];color=colorchooser.askcolor(p.get('paper','#ffffff'),parent=self.app)[1]
        if color:p['paper']=color;self.r21_book_dirty=True;self.r21_book_draw()
    def r21_book_tabs(self):
        try:
            from PIL import Image
            from .r21_tabs import TabStore,open_tabs_popup
            p=self.r21_book_data['pages'][self.r21_book_current];right=render_book_page(p,self.r21_book_root,self.r21_book_data['format'],dpi=144)
            left=render_book_page(self.r21_book_data['pages'][self.r21_book_current-1],self.r21_book_root,self.r21_book_data['format'],dpi=144) if self.r21_book_current>0 else Image.new('RGB',right.size,'white')
            sha=native.h(right.tobytes());store=TabStore(self.r21_book_root,self.r21_book_data['id'],p['id'],sha)
            return open_tabs_popup(self.app,store,left,right,title='Abas da página — '+p['title'])
        except (ImportError,ValueError,OSError,TypeError) as e:self.r21_book_status.configure(text='Editor de abas indisponível: '+str(e))
    def r21_book_save(self):
        try:self.r21_book_path=save_free_book(self.r21_book_root,self.r21_book_data);self.r21_book_dirty=False;self.r21_book_status.configure(text='Versão salva: '+self.r21_book_path.stem[:12])
        except (ValueError,OSError) as e:self.r21_book_status.configure(text=str(e))
    def r21_book_open_file(self):
        if self.r21_book_dirty:self.r21_book_status.configure(text='Salve a versão atual antes de abrir outra.');return
        path=filedialog.askopenfilename(parent=self.app,title='Abrir livro livre',filetypes=[('Livro livre JSON','*.json')],initialdir=str(self.r21_book_root/'versions'))
        if path:self.r21_book_create(path)
    def r21_book_pdf(self,path=None):
        if path is None:path=filedialog.asksaveasfilename(parent=self.app,title='Exportar livro PDF plano',defaultextension='.pdf',filetypes=[('PDF','*.pdf')])
        if not path:return
        try:self.r21_book_last_export=export_free_book(self.r21_book_root,self.r21_book_data,path);self.r21_book_status.configure(text=f"{self.r21_book_last_export['pages']} páginas exportadas em PDF plano; abas 3D em exportação separada.")
        except (ValueError,OSError) as e:self.r21_book_status.configure(text=str(e))

BOOK_SIZES={'A4':(210,297),'A5':(148,210),'Carta':(216,279)}
def book_page(title):
    return {'id':uuid.uuid4().hex,'title':title,'text':'','paper':'#ffffff'}
def add_book_image(page,path,root):
    from PIL import Image
    p=Path(path);raw=p.read_bytes()
    if not raw or len(raw)>35_000_000:raise ValueError('Imagem fora do limite de importação.')
    with Image.open(io.BytesIO(raw)) as im:
        if im.width*im.height>30_000_000:raise ValueError('Resolução excede 30 megapixels.')
        im.verify()
    sha=native.h(raw);assets=Path(root)/'images';assets.mkdir(parents=True,exist_ok=True)
    ext=p.suffix.lower();dest=assets/(sha+ext)
    if not dest.exists():native.atomic(dest,raw)
    if native.h(dest.read_bytes())!=sha:raise ValueError('Imagem preservada adulterada.')
    page.update(image=dest.name,image_name=p.name,image_sha256=sha);return page
def render_book_page(page,root,fmt='A4',dpi=144):
    from PIL import Image,ImageDraw,ImageFont,ImageOps
    if fmt not in BOOK_SIZES:raise ValueError('Formato de papel inválido.')
    mmw,mmh=BOOK_SIZES[fmt];w,h=round(mmw/25.4*dpi),round(mmh/25.4*dpi);margin=round(14/25.4*dpi);im=Image.new('RGB',(w,h),page.get('paper','#ffffff'));draw=ImageDraw.Draw(im)
    def font(size):
        for fontname in ('arial.ttf','DejaVuSans.ttf'):
            try:return ImageFont.truetype(fontname,size)
            except OSError:pass
        return ImageFont.load_default(size)
    body=font(round(12*dpi/72));title=font(round(21*dpi/72));y=margin
    def write(text,f,color,spacing):
        nonlocal y
        for paragraph in str(text).split('\n'):
            if not paragraph:y+=spacing;continue
            line=''
            for ch in paragraph:
                if draw.textlength(line+ch,font=f)>w-2*margin:
                    if y+spacing>h-margin:raise ValueError('Texto não cabe na página. Divida em outra página.')
                    draw.text((margin,y),line,font=f,fill=color);y+=spacing;line=ch
                else:line+=ch
            if y+spacing>h-margin:raise ValueError('Texto não cabe na página. Divida em outra página.')
            draw.text((margin,y),line,font=f,fill=color);y+=spacing
    if page.get('title'):write(page['title'],title,'#19293f',round(28*dpi/72));y+=round(6*dpi/72)
    if page.get('image'):
        name=page['image']
        if Path(name).name!=name:raise ValueError('Caminho de imagem inválido.')
        path=Path(root)/'images'/name
        if native.h(path.read_bytes())!=page['image_sha256']:raise ValueError('Imagem da página alterada.')
        with Image.open(path) as pic:
            art=ImageOps.exif_transpose(pic).convert('RGB');art.thumbnail((w-2*margin,max(1,round((h-y-margin)*(.48 if page.get('text') else 1)))))
        im.paste(art,((w-art.width)//2,y));y+=art.height+round(12*dpi/72)
    if page.get('text'):write(page['text'],body,'#202b3d',round(17*dpi/72))
    return im
def save_free_book(root,data):
    if not data.get('pages'):raise ValueError('Livro sem páginas.')
    for p in data['pages']:render_book_page(p,root,data['format'],dpi=96)
    packet={'schema_version':1,'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'book':copy.deepcopy(data),'sha256':native.h(native.canonical(data).encode())}
    folder=Path(root)/'versions';folder.mkdir(parents=True,exist_ok=True);path=folder/(data['id']+'-'+uuid.uuid4().hex+'.json');native.atomic(path,native.canonical(packet).encode());return path
def read_free_book(path):
    packet=json.loads(Path(path).read_text(encoding='utf8'));data=packet['book']
    if packet['sha256']!=native.h(native.canonical(data).encode()) or not data.get('pages'):raise ValueError('Versão de livro inválida.')
    return copy.deepcopy(data)
def list_free_books(root):
    latest={}
    for path in sorted((Path(root)/'versions').glob('*.json'),key=lambda p:p.stat().st_mtime,reverse=True):
        try:
            data=read_free_book(path);latest.setdefault(data['id'],{'id':data['id'],'name':data['title'],'path':str(path),'pages':len(data['pages'])})
        except (OSError,ValueError,KeyError):continue
    return list(latest.values())
def export_free_book(root,data,path):
    # Streaming 240 dpi PDF. At most one rendered sheet lives in memory.
    # Native page boxes are geometric, images stay in a PDF image stream.
    import hashlib
    path=Path(path)
    if path.exists():raise ValueError('Escolha novo arquivo para preservar versões.')
    pages=data['pages']
    if not pages:raise ValueError('Livro sem páginas.')
    if data['format'] not in BOOK_SIZES:raise ValueError('Formato de papel inválido.')
    mmw,mmh=BOOK_SIZES[data['format']];pw,ph=mmw*72/25.4,mmh*72/25.4
    temp=path.with_name(path.name+'.tmp-'+uuid.uuid4().hex)
    offsets=[0];n=2+3*len(pages)
    try:
        with temp.open('xb') as f:
            f.write(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n')
            def obj(i,raw):
                if i!=len(offsets):raise ValueError('Ordem de objetos PDF inválida.')
                offsets.append(f.tell());f.write(f'{i} 0 obj\n'.encode());f.write(raw);f.write(b'\nendobj\n')
            obj(1,b'<< /Type /Catalog /Pages 2 0 R >>')
            kids=' '.join(f'{3+3*i} 0 R' for i in range(len(pages)))
            obj(2,f'<< /Type /Pages /Count {len(pages)} /Kids [{kids}] >>'.encode())
            for i,page in enumerate(pages):
                image=render_book_page(page,root,data['format'],dpi=240);buf=io.BytesIO();image.save(buf,format='JPEG',quality=95,subsampling=0);b=buf.getvalue();px,py=image.size;image.close()
                pid=3+3*i;iid=pid+1;sid=pid+2
                obj(pid,f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {pw:.4f} {ph:.4f}] /Resources << /XObject << /Im0 {iid} 0 R >> >> /Contents {sid} 0 R >>'.encode())
                obj(iid,f'<< /Type /XObject /Subtype /Image /Width {px} /Height {py} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(b)} >>\nstream\n'.encode()+b+b'\nendstream')
                stream=f'q {pw:.4f} 0 0 {ph:.4f} 0 0 cm /Im0 Do Q'.encode()
                obj(sid,f'<< /Length {len(stream)} >>\nstream\n'.encode()+stream+b'\nendstream')
            xref=f.tell();f.write(f'xref\n0 {n+1}\n0000000000 65535 f \n'.encode())
            for off in offsets[1:]:f.write(f'{off:010d} 00000 n \n'.encode())
            f.write(f'trailer\n<< /Size {n+1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
        # Exclusive destination creation; no existing file can be overwritten.
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY)
        try:
            with os.fdopen(fd,'wb') as target,temp.open('rb') as source:
                import shutil
                shutil.copyfileobj(source,target,1024*1024)
        except Exception:
            path.unlink(missing_ok=True)
            raise
        sha=hashlib.sha256()
        with path.open('rb') as inp:
            for block in iter(lambda:inp.read(1024*1024),b''):sha.update(block)
        return {'pages':len(pages),'bytes':path.stat().st_size,'sha256':sha.hexdigest(),'mode':'PDF plano rasterizado 240 dpi, páginas em fluxo; abas GLB/exportação individual não incorporadas'}
    finally:temp.unlink(missing_ok=True)
