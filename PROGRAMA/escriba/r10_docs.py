"""Local document generation and deterministic document digestion, no LLM."""
from pathlib import Path
import hashlib,json,re,zipfile,textwrap,uuid,io,datetime,shutil,subprocess,posixpath
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape
from html.parser import HTMLParser
A4=(595.28,841.89)
TEMPLATES={
 'relatorio':{'version':1,'name':'Relatório técnico','fields':['Título','Responsável','Data','Objetivo','Método','Resultados','Conclusão']},
 'oficio':{'version':1,'name':'Ofício textual (sem certificação)','fields':['Título','Destinatário','Assunto','Mensagem','Assinatura']},
 'pesquisa':{'version':1,'name':'Nota de pesquisa','fields':['Título','Questão','Observações','Referências','Próximo passo']},
 'curriculo':{'version':1,'name':'Currículo textual (ATS não validado)','fields':['Título','Contato','Resumo','Experiência','Formação','Competências']}}
NS='http://schemas.openxmlformats.org/wordprocessingml/2006/main'
def h(data):return hashlib.sha256(data).hexdigest()
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def document(template,fields,settings=None):
    t=TEMPLATES[template];settings=settings or {'margin_x':48,'margin_y':48,'line':17}
    x,y,line=[float(settings[k]) for k in ('margin_x','margin_y','line')]
    if not 24<=x<=96 or not 24<=y<=96 or not 13<=line<=26:raise ValueError('Margem/espaçamento inválidos')
    v={k:str(fields.get(k,'')).strip() for k in t['fields']}
    if any(len(s)>20000 for s in v.values()):raise ValueError('Campo acima de 20 mil caracteres')
    if any(ord(c)<32 and c not in '\n\r\t' for s in v.values() for c in s):raise ValueError('Texto contém controle inválido')
    return {'template':template,'template_version':t['version'],'fields':v,'settings':{'margin_x':x,'margin_y':y,'line':line}}
def lines(doc):
    # Shared source for preview/PDF. No fabricated official standard.
    result=[]
    for i,(k,v) in enumerate(doc['fields'].items()):
        if not v:continue
        if i==0:result.append((v,20))
        else:result.append((k,12));result.extend((line,11) for line in v.splitlines() or ['']);result.append(('',11))
    if not result:result=[('Documento sem campos preenchidos',12)]
    out=[]
    for t,size in result:
        width=max(20,int((A4[0]-2*doc['settings']['margin_x'])/(size*.58)))
        for w in textwrap.wrap(t,width=width,break_long_words=True,replace_whitespace=False) or ['']:out.append((w,size))
    pages=[];page=[];y=doc['settings']['margin_y']
    for t,size in out:
        step=max(doc['settings']['line'],size+4)
        if page and y+step>A4[1]-doc['settings']['margin_y']:pages.append(page);page=[];y=doc['settings']['margin_y']
        page.append({'text':t,'size':size,'x':doc['settings']['margin_x'],'top':y});y+=step
    pages.append(page);return pages
def markdown(doc):
    txt=[]
    for i,(k,v) in enumerate(doc['fields'].items()):
        if not v:continue
        txt.append(('# '+v) if i==0 else ('## '+k+'\n\n'+v))
    return '\n\n'.join(txt)+'\n'
def latex(doc):
    def esc(s):
        tr={'\\':r'\textbackslash{}','{':r'\{','}':r'\}','%':r'\%','$':r'\$','&':r'\&','#':r'\#','_':r'\_','^':r'\textasciicircum{}','~':r'\textasciitilde{}'}
        return ''.join(tr.get(c,c) for c in s)
    out=[r'\documentclass[a4paper]{article}',r'\usepackage[utf8]{inputenc}',r'\usepackage[T1]{fontenc}',r'\begin{document}']
    for i,(k,v) in enumerate(doc['fields'].items()):
        if not v:continue
        out.extend([r'\section*{'+esc(v if i==0 else k)+'}',esc(v) if i else ''])
    out.append(r'\end{document}');return '\n'.join(out)+'\n'
def pdf_bytes(doc):
    pages=lines(doc);objects={}
    objects[1]=b'<< /Type /Catalog /Pages 2 0 R >>'
    objects[3]=b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>'
    ids=[]
    for i,page in enumerate(pages):
        pid=4+2*i;sid=pid+1;ids.append(pid);commands=[]
        for row in page:
            # WinAnsi supports PT-BR. Reject unsupported glyphs rather than silently losing content.
            text=row['text'].encode('cp1252',errors='strict').replace(b'\\',b'\\\\').replace(b'(',b'\\(').replace(b')',b'\\)')
            cmd=f'BT /F1 {row["size"]} Tf 1 0 0 1 {row["x"]:.2f} {A4[1]-row["top"]-row["size"]:.2f} Tm ('.encode()+text+b') Tj ET'
            commands.append(cmd)
        stream=b'\n'.join(commands)
        objects[pid]=f'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {A4[0]} {A4[1]}] /Resources << /Font << /F1 3 0 R >> >> /Contents {sid} 0 R >>'.encode()
        objects[sid]=f'<< /Length {len(stream)} >>\nstream\n'.encode()+stream+b'\nendstream'
    objects[2]=f'<< /Type /Pages /Count {len(ids)} /Kids [{" ".join(str(i)+" 0 R" for i in ids)}] >>'.encode()
    out=bytearray(b'%PDF-1.4\n%\xe2\xe3\xcf\xd3\n');offsets=[0]
    for i in range(1,len(objects)+1):
        offsets.append(len(out));out.extend(f'{i} 0 obj\n'.encode()+objects[i]+b'\nendobj\n')
    xref=len(out);out.extend(f'xref\n0 {len(offsets)}\n0000000000 65535 f \n'.encode())
    for o in offsets[1:]:out.extend(f'{o:010d} 00000 n \n'.encode())
    out.extend(f'trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode())
    return bytes(out)
def docx_bytes(doc):
    root=ET.Element('{'+NS+'}document');body=ET.SubElement(root,'{'+NS+'}body')
    def paragraph(text,sz):
        para=ET.SubElement(body,'{'+NS+'}p');pp=ET.SubElement(para,'{'+NS+'}pPr');spacing=ET.SubElement(pp,'{'+NS+'}spacing');spacing.set('{'+NS+'}line',str(round(doc['settings']['line']*20)));spacing.set('{'+NS+'}lineRule','exact')
        run=ET.SubElement(para,'{'+NS+'}r');pr=ET.SubElement(run,'{'+NS+'}rPr');size=ET.SubElement(pr,'{'+NS+'}sz');size.set('{'+NS+'}val',str(sz*2));t=ET.SubElement(run,'{'+NS+'}t');t.text=text
    for i,(key,value) in enumerate(doc['fields'].items()):
        if not value:continue
        if i:paragraph(key,12)
        for line in value.splitlines():paragraph(line,20 if i==0 else 11)
    sect=ET.SubElement(body,'{'+NS+'}sectPr');pg=ET.SubElement(sect,'{'+NS+'}pgSz');pg.set('{'+NS+'}w','11906');pg.set('{'+NS+'}h','16838')
    marg=ET.SubElement(sect,'{'+NS+'}pgMar')
    for k,v in [('left',doc['settings']['margin_x']),('right',doc['settings']['margin_x']),('top',doc['settings']['margin_y']),('bottom',doc['settings']['margin_y'])]:marg.set('{'+NS+'}'+k,str(round(v*20)))
    ET.register_namespace('w',NS)
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr('_rels/.rels','<?xml version="1.0"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/document.xml',ET.tostring(root,encoding='utf-8',xml_declaration=True))
    return buf.getvalue()
def atomic(path,data):
    path=Path(path);tmp=path.with_name(path.name+'.tmp-'+uuid.uuid4().hex);tmp.write_bytes(data);tmp.replace(path)
def export_doc(doc,path,kind):
    data={'pdf':pdf_bytes,'docx':docx_bytes,'md':lambda d:markdown(d).encode('utf8'),'tex':lambda d:latex(d).encode('utf8')}[kind](doc)
    atomic(path,data);return {'format':kind,'sha256':h(data),'bytes':len(data)}
def version_doc(base,doc):
    root=Path(base);root.mkdir(parents=True,exist_ok=True);stamp=uuid.uuid4().hex
    packet={'id':stamp,'created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'schema_version':1,'document':doc,'sha256':h(canonical(doc).encode())}
    atomic(root/(stamp+'.json'),canonical(packet).encode());return packet
def read_text(path):
    p=Path(path)
    if p.stat().st_size>20_000_000:raise ValueError('Arquivo acima do tamanho suportado neste importador')
    data=p.read_bytes()
    if len(data)>20_000_000:raise ValueError('Arquivo acima do tamanho suportado neste importador')
    ext=p.suffix.casefold()
    if ext in ('.txt','.md','.csv','.jsonl'):text=data.decode('utf-8-sig')
    elif ext=='.docx':
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            info=z.getinfo('word/document.xml')
            if info.file_size>20_000_000:raise ValueError('Documento XML muito grande')
            root=ET.fromstring(z.read(info))
            text='\n'.join(''.join(t.text or '' for t in p.iter('{'+NS+'}t')) for p in root.iter('{'+NS+'}p'))
    elif ext=='.pdf':
        exe=shutil.which('pdftotext')
        if not exe:raise ValueError('Leitor PDF textual indisponível: pdftotext não encontrado')
        result=subprocess.run([exe,'-enc','UTF-8','-layout',str(p.resolve()),'-'],capture_output=True,timeout=30,check=False,creationflags=(subprocess.CREATE_NO_WINDOW if hasattr(subprocess,'CREATE_NO_WINDOW') else 0))
        if result.returncode or len(result.stdout)>20_000_000:raise ValueError('Não foi possível extrair texto do PDF')
        text=result.stdout.decode('utf8')
        if not text.strip():raise ValueError('PDF sem camada de texto; OCR não executado automaticamente')
    elif ext=='.epub':text=read_epub(data)
    else:raise ValueError('Formato não suportado: TXT, Markdown, CSV, JSONL, DOCX textual, EPUB ou PDF textual com leitor local')
    return {'source_name':p.name,'source_sha256':h(data),'text':text,'text_sha256':h(text.encode('utf8')),'format':ext}
class EpubText(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.parts=[];self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ('script','style'):self.skip+=1
        elif not self.skip:
            if re.fullmatch('h[1-6]',tag):self.parts.append('\n'+'#'*int(tag[1])+' ')
            elif tag in ('p','div','li','br','section'):self.parts.append('\n')
    def handle_endtag(self,tag):
        if tag in ('script','style') and self.skip:self.skip-=1
        elif not self.skip and (re.fullmatch('h[1-6]',tag) or tag in ('p','div','li','section')):self.parts.append('\n')
    def handle_data(self,data):
        if not self.skip:self.parts.append(data)
def read_epub(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        def read(n):
            name=posixpath.normpath(n)
            if name.startswith('../') or name.startswith('/') or name=='..':raise ValueError('Caminho EPUB inválido')
            info=z.getinfo(name)
            if info.file_size>8_000_000:raise ValueError('Seção EPUB grande demais')
            return z.read(info)
        c=ET.fromstring(read('META-INF/container.xml'))
        opf=next((x.get('full-path') for x in c.iter() if x.tag.rsplit('}',1)[-1]=='rootfile'),None)
        if not opf:raise ValueError('EPUB sem pacote')
        tree=ET.fromstring(read(opf));items={x.get('id'):x.get('href') for x in tree.iter() if x.tag.rsplit('}',1)[-1]=='item'}
        spine=[x.get('idref') for x in tree.iter() if x.tag.rsplit('}',1)[-1]=='itemref']
        result=[];total=0
        for ident in spine:
            href=items.get(ident)
            if not href:continue
            raw=read(posixpath.join(posixpath.dirname(opf),href));total+=len(raw)
            if total>20_000_000:raise ValueError('Texto EPUB excede capacidade deste importador')
            parser=EpubText();parser.feed(raw.decode('utf8'));result.append(''.join(parser.parts))
        return '\n'.join(result)
def digest_text(source,max_chars=750):
    if not 150<=max_chars<=2000:raise ValueError('Tamanho de trecho inválido')
    text=source['text'];lines=text.splitlines(keepends=True);sections=[];chunks=[];current={'id':'intro','heading':'Introdução','level':0,'parent':'document','offset':0};sections.append(current);stack=[];offset=0
    def add(block,start,section):
        while block:
            n=min(max_chars,len(block))
            if n<len(block):
                pivot=block.rfind(' ',0,n)
                if pivot>n//2:n=pivot+1
            part=block[:n];block=block[n:]
            if part.strip():
                chunk={'id':h(canonical([source['source_sha256'],start,start+n]).encode())[:24],'source_sha256':source['source_sha256'],'section':section['heading'],'section_id':section['id'],'start':start,'end':start+n,'text':part}
                chunks.append(chunk)
            start+=n
    for line in lines:
        stripped=line.strip();head=re.match(r'^(#{1,6})\s+(.+)$',stripped)
        if head:
            level=len(head.group(1))
            while stack and stack[-1]['level']>=level:stack.pop()
            sec={'id':'sec'+h(canonical([source['source_sha256'],offset]).encode())[:16],'heading':head.group(2),'level':level,'parent':stack[-1]['id'] if stack else 'document','offset':offset}
            sections.append(sec);stack.append(sec);current=sec
        add(line,offset,current);offset+=len(line)
    fields=[];qa=[];question=None;offset=0
    for l in lines:
        m=re.match(r'^([A-Za-zÀ-ÿ][A-Za-zÀ-ÿ_ ]{0,30}):\s*(.{1,400})$',l.strip())
        if m:
            label,value=m.groups()
            if label.casefold() in ('q','pergunta'):question=(value,offset)
            elif label.casefold() in ('a','resposta') and question is not None:qa.append({'question':question[0],'answer':value,'question_offset':question[1],'answer_offset':offset,'origin':'explicit_pair'});question=None
            else:fields.append({'label':label,'value':value,'offset':offset,'origin':'explicit_label'})
        offset+=len(l)
    return {'source_name':source['source_name'],'source_sha256':source['source_sha256'],'text_sha256':source['text_sha256'],'sections':sections,'chunks':chunks,'explicit_fields':fields,'explicit_qa':qa,'format':source['format'],'method':'exact text slices; literal headings and labels; no embeddings/LLM'}
def graphml(result):
    ns='http://graphml.graphdrawing.org/xmlns';ET.register_namespace('',ns)
    root=ET.Element('{'+ns+'}graphml');key=ET.SubElement(root,'{'+ns+'}key',{'id':'label','for':'node','attr.name':'label','attr.type':'string'});g=ET.SubElement(root,'{'+ns+'}graph',{'id':'G','edgedefault':'directed'})
    def node(id,label):
        n=ET.SubElement(g,'{'+ns+'}node',{'id':id});ET.SubElement(n,'{'+ns+'}data',{'key':'label'}).text=label
    node('document',result['source_name'])
    for sec in result['sections']:node(sec['id'],sec['heading'])
    for sec in result['sections']:ET.SubElement(g,'{'+ns+'}edge',{'source':sec['parent'],'target':sec['id']})
    for c in result['chunks']:
        n='chunk'+c['id'];node(n,c['id']);ET.SubElement(g,'{'+ns+'}edge',{'source':c['section_id'],'target':n})
    return ET.tostring(root,encoding='utf-8',xml_declaration=True)
def jsonl(result):return ''.join(canonical(c)+'\n' for c in result['chunks']).encode('utf8')
def export_digest(result,path,kind):
    if kind=='jsonl':data=jsonl(result)
    elif kind=='graphml':data=graphml(result)
    elif kind=='json':data=canonical(result).encode('utf8')
    elif kind=='zip':
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('chunks.jsonl',jsonl(result));z.writestr('hierarquia.graphml',graphml(result));z.writestr('metadata.json',canonical(result))
        data=buf.getvalue()
    else:raise ValueError('Formato não disponível')
    atomic(path,data);return {'format':kind,'sha256':h(data),'bytes':len(data)}
