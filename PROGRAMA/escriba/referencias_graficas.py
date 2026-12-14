"""Biblioteca local de referências gráficas com proveniência e comparação conservadora."""
import hashlib,json,zipfile
from pathlib import Path,PureWindowsPath
from collections import Counter,defaultdict
import cv2,numpy as np
from .livro_digital import fonte,rastrear,digest,canon,ARQUIVO,CATALOGO
from .retroativo import gravar
from .estrutura_glifos import estruturar,descrever,distancia,elegivel
from .componentes_glifos import investigar as investigar_partes

VERSAO=5
PASTA='REFERENCIAS_GRAFICAS'
NOME='COMPARACAO_GRAFICA_EXTERNA.json'
CAMPOS=('sistema','modo','rotulo','fonte','licenca','colecao')
MAX_REF=512
MAX_ALVOS=512
EXT={'.png','.jpg','.jpeg','.webp','.bmp','.tif','.tiff'}

def metadados(m):
    out={}
    for k in CAMPOS:
        v=m.get(k)
        if not isinstance(v,str) or not v.strip() or len(v)>1000:raise ValueError('Campo obrigatório ou inválido: '+k)
        out[k]=v.strip()
    return out

def carregar(raw):
    if not 0<len(raw)<=10_000_000:raise ValueError('Imagem acima de 10 MB ou vazia')
    g=cv2.imdecode(np.frombuffer(raw,np.uint8),cv2.IMREAD_GRAYSCALE)
    if g is None or g.size>4_000_000:raise ValueError('Imagem de referência inválida ou acima de 4 MP')
    info,m=rastrear(g)
    if m is None:raise ValueError('Recorte não elegível: '+info['estado'])
    return m

def importar(base,arquivo,meta):
    """Um recorte de um símbolo por amostra, metadados declarados pelo operador."""
    base=Path(base).resolve();p=Path(arquivo)
    if not base.is_dir() or not p.is_file() or p.suffix.lower() not in EXT or p.stat().st_size>10_000_000:
        raise ValueError('Escolha uma pasta de acervo e uma imagem de até 10 MB')
    m=metadados(meta);raw=p.read_bytes();carregar(raw)
    h=hashlib.sha256(raw).hexdigest();root=base/PASTA;root.mkdir(exist_ok=True)
    if root.is_symlink() or not root.resolve().is_relative_to(base):raise ValueError('Pasta de referências inválida')
    dest=root/(h+'.json');row=dict(m,sha256=h,arquivo=h+p.suffix.lower())
    if dest.is_file():
        old=json.loads(dest.read_text(encoding='utf8'))
        if metadados(old)!=m:raise ValueError('A mesma imagem já tem metadados diferentes; revise o registro existente')
        row=old
    img=root/row['arquivo']
    if img.parent.resolve()!=root.resolve() or img.is_symlink():raise ValueError('Caminho inválido')
    if img.is_file() and hashlib.sha256(img.read_bytes()).hexdigest()!=h:raise ValueError('Referência existente alterada')
    if not img.is_file():
        tmp=img.with_suffix('.tmp');tmp.write_bytes(raw);tmp.replace(img)
    gravar(dest,row);return row

def forma(m):
    """Normaliza posição e escala isotropicamente; mantém proporção e orientação."""
    ys,xs=np.where(m>0)
    if len(xs)<10:raise ValueError('Máscara insuficiente')
    a=m[ys.min():ys.max()+1,xs.min():xs.max()+1].astype(np.uint8)
    h,w=a.shape;s=36/max(h,w)
    r=cv2.resize(a,(max(1,round(w*s)),max(1,round(h*s))),interpolation=cv2.INTER_NEAREST)
    z=np.zeros((44,44),np.uint8);y,x=(44-r.shape[0])//2,(44-r.shape[1])//2
    z[y:y+r.shape[0],x:x+r.shape[1]]=r
    if z.sum()<5:raise ValueError('Traço perdido na normalização')
    _,hier=cv2.findContours(z,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    holes=int(sum(v[3]>=0 for v in hier[0])) if hier is not None else 0
    return dict(mask=z,dist=cv2.distanceTransform(1-z,cv2.DIST_L2,5)/44.,
        componentes=int(cv2.connectedComponents(z)[0]-1),lacunas=holes,proporcao=round(w/h,5),estrutura=estruturar(z))

def biblioteca(base,cancelar):
    root=Path(base).resolve()/PASTA;rows=[];erros=[];vistos={};bloqueados=set()
    if root.is_symlink():raise ValueError('Pasta de referências simbólica não permitida')
    arquivos=sorted(root.glob('*.json'));total=len(arquivos)
    for p in arquivos[:MAX_REF]:
        if cancelar():return None
        try:
            if p.is_symlink() or p.stat().st_size>20000:raise ValueError('Metadados inválidos')
            r=json.loads(p.read_text(encoding='utf8'));m=metadados(r)
            rel=PureWindowsPath(r['arquivo'])
            if rel.is_absolute() or rel.drive or '..' in rel.parts or rel.suffix.lower() not in EXT:raise ValueError('Caminho inválido')
            f=root.joinpath(*rel.parts)
            if f.is_symlink() or not f.resolve().is_relative_to(root.resolve()) or not f.is_file() or f.stat().st_size>10_000_000:raise ValueError('Imagem de referência inválida')
            raw=f.read_bytes();h=hashlib.sha256(raw).hexdigest()
            if h!=r['sha256']:raise ValueError('SHA-256 divergente')
            if h in vistos:
                if vistos[h]!=m:bloqueados.add(h);raise ValueError('Metadados conflitantes para imagem duplicada')
                continue
            vistos[h]=m
            rows.append((dict(m,sha256=h,arquivo=r['arquivo']),forma(carregar(raw))))
        except (OSError,KeyError,TypeError,ValueError,cv2.error) as e:erros.append(dict(registro=p.name,motivo=str(e)))
    return [(m,f) for m,f in rows if m['sha256'] not in bloqueados],erros,total

def comparar(q,refs):
    """Dois critérios de forma; topologia registrada, não interpretada como fonética."""
    rows=[]
    a=q['mask'].astype(bool);na=int(a.sum())
    for meta,r in refs:
        b=r['mask'].astype(bool);nb=int(b.sum())
        dice=2*int((a&b).sum())/(na+nb)
        chamfer=(float(r['dist'][a].mean())+float(q['dist'][b].mean()))/2
        if dice<.72 or chamfer>.035:continue
        estrut=distancia(q['estrutura'],r['estrutura'])
        rows.append(dict(referencia=meta,dice=round(dice,6),distancia_contornos=round(chamfer,6),
            estrutura=estrut,concordancia_estrutural=elegivel(estrut),
            diferenca_componentes=abs(q['componentes']-r['componentes']),
            diferenca_lacunas=abs(q['lacunas']-r['lacunas']),confirmado=False,significado=None))
    rows.sort(key=lambda r:(-r['dice'],r['distancia_contornos'],r['referencia']['sha256']))
    labels={(r['referencia']['sistema'],r['referencia']['modo'],r['referencia']['rotulo']) for r in rows}
    return dict(estado='sem_correspondencia' if not rows else 'ambiguo' if len(labels)>1 else 'semelhanca_candidata',
        candidatos_total=len(rows),rotulos_distintos=len(labels),candidatos=rows[:5])

def selecionar(cat):
    # Um exemplar por família, e espaço reservado aos símbolos sem família.
    fam=[]
    for g in cat['grupos']:
        a=next((r for r in g['registros'] if r['id']==g['exemplar_candidato'] and r['estado']=='vetorizado_candidato'),None)
        if a is not None:fam.append(a)
    ind=[r for r in cat['independentes'] if r['estado']=='vetorizado_candidato']
    fam.sort(key=lambda r:digest(r['id']));ind.sort(key=lambda r:digest(r['id']))
    n=min(128,len(ind));sel=fam[:MAX_ALVOS-n]+ind[:n]
    if len(sel)<MAX_ALVOS:sel+=ind[n:n+MAX_ALVOS-len(sel)]
    return sel,len(fam)+len(ind)

def executar(base,out,rr,cancelar=lambda:False,progresso=lambda s:None,corpus=None):
    if cancelar():return dict(estado='pausado')
    base=Path(base).resolve();out=Path(out);dest=out/NOME
    b=biblioteca(base,cancelar)
    if b is None:return dict(estado='pausado')
    refs,erros,total=b
    with zipfile.ZipFile(out/ARQUIVO) as z:cat=json.loads(z.read(CATALOGO))
    sel,n=selecionar(cat);rows=[];entradas=[];recusas=[];grupos={g['id']:g for g in rr['grupos']}
    # Só reextrair a máscara original, nunca o fundo decorativo do livro.
    by=defaultdict(list)
    for r in sel:by[r['face_candidata']].append(r)
    if sel:
        for f,rs in sorted(by.items()):
            if cancelar():return dict(estado='pausado')
            try:
                ref=grupos[f]['referencia'];im=cv2.imdecode(np.frombuffer(fonte(base,ref),np.uint8),cv2.IMREAD_COLOR)
                if im is None or im.shape[0]*im.shape[1]>25_000_000:raise ValueError('Fonte inválida')
                im=cv2.cvtColor(im,cv2.COLOR_BGR2GRAY)
            except (KeyError,OSError,ValueError,cv2.error) as e:
                recusas.extend(dict(ocorrencia=r['id'],motivo=str(e)) for r in rs);continue
            for r in rs:
                if cancelar():return dict(estado='pausado')
                try:
                    if r['sha256_fonte']!=ref['sha256']:raise ValueError('Fonte divergente')
                    x,y,X,Y=r['pixels']
                    if not 0<=x<X<=im.shape[1] or not 0<=y<Y<=im.shape[0]:raise ValueError('Caixa fora da imagem')
                    info,m=rastrear(im[y:Y,x:X])
                    if m is None or info['sha256_mascara']!=r['sha256_mascara']:raise ValueError('Máscara original divergente')
                    entradas.append((r,forma(m)))
                except (KeyError,ValueError,cv2.error) as e:recusas.append(dict(ocorrencia=r['id'],motivo=str(e)))
    key=digest([VERSAO,sel,[m for m,_ in refs],total,erros,recusas,[r['id'] for r,_ in entradas],corpus])
    if dest.is_file():
        try:
            old=json.loads(dest.read_text(encoding='utf8'))
            if old.get('chave')==key:return resumo(old,True)
        except (OSError,ValueError):pass
    for i,(r,q) in enumerate(entradas):
        if cancelar():return dict(estado='pausado')
        v=comparar(q,refs) if refs else dict(estado='aguarda_referencias',candidatos_total=0,rotulos_distintos=0,candidatos=[])
        rows.append(dict(ocorrencia=r['id'],grupo=r['grupo'],face_candidata=r['face_candidata'],
            sha256_fonte=r['sha256_fonte'],caixa=r['caixa'],sha256_mascara=r['sha256_mascara'],
            topologia=dict(componentes=q['componentes'],lacunas=q['lacunas'],proporcao=q['proporcao']),estrutura=descrever(q['estrutura']),**v))
        if (i+1)%20==0:progresso(f'Referências gráficas: {i+1}/{len(entradas)} recortes comparados')
    # Comparação interna independente das referências: somente regiões de faces
    # candidatas distintas e ao menos um símbolo sem família. Não promove grupos.
    internos=[];medidos=0;aceitos=0;melhores=defaultdict(list)
    for i,(a,q) in enumerate(entradas):
        if cancelar():return dict(estado='pausado')
        for b,r in entradas[i+1:]:
            if a['face_candidata']==b['face_candidata'] or (a['grupo'] is not None and b['grupo'] is not None):continue
            medidos+=1
            if q['lacunas']!=r['lacunas'] or abs(q['componentes']-r['componentes'])>1:continue
            d=distancia(q['estrutura'],r['estrutura'])
            if not elegivel(d):continue
            aceitos+=1
            for x,y in ((a,b),(b,a)):
                if x['grupo'] is not None:continue
                row=dict(ocorrencia=y['id'],face_candidata=y['face_candidata'],sha256_fonte=y['sha256_fonte'],caixa=y['caixa'],grupo=y['grupo'],**d)
                buf=melhores[x['id']];buf.append(row);buf.sort(key=lambda z:(z['distancia_esqueleto'],z['distancia_orientacoes'],z['ocorrencia']));del buf[3:]
        if (i+1)%50==0:progresso(f'Estruturas internas: {i+1}/{len(entradas)} alvos')
    for a,q in entradas:
        if a['id'] in melhores:internos.append(dict(ocorrencia=a['id'],face_candidata=a['face_candidata'],sha256_fonte=a['sha256_fonte'],caixa=a['caixa'],candidatos=melhores[a['id']],confirmado=False,significado=None))
    partes=investigar_partes(entradas,cancelar,progresso,corpus=corpus)
    if partes is None or cancelar():return dict(estado='pausado')
    estados=Counter(r['estado'] for r in rows)
    d=dict(versao=VERSAO,chave=key,estado='aguarda_referencias' if not refs else 'executado_exploratorio' if rows else 'aguarda_recortes',
        referencias_validas=len(refs),registros_encontrados=total,referencias_fora_orcamento=max(0,total-MAX_REF),
        referencias=[m for m,_ in refs],erros_referencias=erros,recortes_recusados=recusas,
        alvos_elegiveis=n,alvos_selecionados=len(sel),comparados=len(rows) if refs else 0,estados=dict(estados),resultados=rows,
        estruturas_internas=dict(alvos=len(entradas),esqueletos=sum(q['estrutura'] is not None for _,q in entradas),pares_medidos=medidos,pares_candidatos=aceitos,hipoteses=internos),
        componentes_reutilizados=partes,
        traducoes_confirmadas=0,fonemas_confirmados=0,
        aviso='Amostras e licenças declaradas pelo operador, não verificadas externamente. Dois critérios de semelhança de máscaras estáticas preservados; concordância estrutural adicional por esqueleto, orientações e junções. Não detectam ordem dos traços nem pronúncia. Referências podem ter distribuições desiguais. Sem classificação de idioma ou transferência de significado.')
    if cancelar():return dict(estado='pausado')
    gravar(dest,d);return resumo(d,False)

def resumo(d,reuso):
    return dict(estado=d['estado'],retomada=reuso,referencias_validas=d['referencias_validas'],
        comparados=d['comparados'],estados=d['estados'],estruturas_internas={k:v for k,v in d['estruturas_internas'].items() if k!='hipoteses'},
        componentes_reutilizados=dict({k:v for k,v in d['componentes_reutilizados'].items() if k not in ('hipoteses','combinacoes')},
            combinacoes={k:v for k,v in d['componentes_reutilizados']['combinacoes'].items() if k not in ('familias_treino','padroes','controles','grupos_treino','grupos_reserva','contextos_componentes')},
            contextos_componentes={k:v for k,v in d['componentes_reutilizados']['combinacoes']['contextos_componentes'].items() if k not in ('padroes','controles')}),
        erros_referencias=len(d['erros_referencias']),
        recortes_recusados=len(d['recortes_recusados']),traducoes_confirmadas=0,fonemas_confirmados=0)

def abrir_importacao(parent,base):
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    if not Path(base).is_dir():raise ValueError('Selecione o acervo primeiro')
    w=tk.Toplevel(parent);w.title('ESCRIBA — Importar referência gráfica');w.transient(parent)
    box=ttk.Frame(w,padding=14);box.pack(fill='both',expand=True)
    ttk.Label(box,text='Uma imagem recortada por símbolo, tinta escura e fundo claro.').grid(row=0,column=0,columnspan=2,sticky='w',pady=5)
    arquivo=tk.StringVar(master=w)
    ttk.Entry(box,textvariable=arquivo,width=56).grid(row=1,column=0,sticky='ew')
    def escolher():
        s=filedialog.askopenfilename(parent=w,filetypes=[('Imagens','*.png *.jpg *.jpeg *.webp *.bmp *.tif *.tiff')])
        if s:arquivo.set(s)
    ttk.Button(box,text='Escolher imagem',command=escolher).grid(row=1,column=1)
    vs={}
    for i,(k,label) in enumerate(zip(CAMPOS,['Sistema de escrita','Modo/estilo','Rótulo do símbolo','Fonte/URL','Licença/permissão','Coleção/autor']),2):
        ttk.Label(box,text=label).grid(row=i,column=0,sticky='w',pady=(6,0))
        v=tk.StringVar(master=w);vs[k]=v
        ttk.Entry(box,textvariable=v,width=65).grid(row=i,column=1,sticky='ew',pady=(6,0))
    def salvar():
        try:importar(base,arquivo.get(),{k:v.get() for k,v in vs.items()})
        except Exception as e:messagebox.showerror('Referência',str(e),parent=w);return
        messagebox.showinfo('Referência','Amostra registrada localmente. Execute a pesquisa linguística para comparar.',parent=w);w.destroy()
    ttk.Button(box,text='Registrar referência',command=salvar).grid(row=8,column=1,sticky='e',pady=10)
    box.columnconfigure(1,weight=1);w.grab_set()
