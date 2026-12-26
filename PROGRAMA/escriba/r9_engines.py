"""Non-destructive preview, conservative shape comparison, and exact indexed graph."""
import hashlib,json,math,uuid
from io import BytesIO
from pathlib import Path
import numpy as np
from PIL import Image,ImageOps,ImageFilter,ImageEnhance
from .projeto_revisao import digest,validbox

def window_mean(a,window):
    a=np.asarray(a,dtype=np.float64)
    if window<3 or window%2==0:raise ValueError('Janela ímpar >=3')
    p=window//2
    x=np.pad(a,((p,p),(p,p)),mode='reflect')
    s=np.pad(x,((1,0),(1,0)),mode='constant').cumsum(0).cumsum(1)
    return (s[window:,window:]-s[:-window,window:]-s[window:,:-window]+s[:-window,:-window])/(window*window)

def enhance(image,params):
    """Only pixels returned as preview; source never altered.
    Sauvola uses numpy integral sums, works without cv2.
    """
    im=ImageOps.grayscale(image)
    if params.get('shadow'):
        a=np.asarray(im,dtype=np.float32)
        bg=np.asarray(im.filter(ImageFilter.GaussianBlur(max(3,min(im.size)/28))),dtype=np.float32)
        im=Image.fromarray(np.clip(a*235/np.maximum(bg,8),0,255).astype('uint8'))
    contrast=float(params.get('contrast',1));sharp=float(params.get('sharpness',1))
    if not .5<=contrast<=3 or not .5<=sharp<=3:raise ValueError('Parâmetro fora da faixa de prévia')
    im=ImageEnhance.Contrast(im).enhance(contrast)
    denoise=int(params.get('denoise',1))
    if denoise not in (1,3,5):raise ValueError('Filtro de ruído inválido')
    if denoise>1:im=im.filter(ImageFilter.MedianFilter(denoise))
    im=ImageEnhance.Sharpness(im).enhance(sharp)
    if params.get('binary'):
        a=np.asarray(im,dtype=np.float64)
        win=min(31,min(a.shape) if min(a.shape)%2 else min(a.shape)-1)
        if win<3:raise ValueError('Imagem pequena demais para Sauvola')
        k=float(params.get('k',.2))
        if not .05<=k<=.6:raise ValueError('Limiar Sauvola inválido')
        m=window_mean(a,win);v=np.sqrt(np.maximum(0,window_mean(a*a,win)-m*m))
        im=Image.fromarray(np.where(a>m*(1+k*(v/128-1)),255,0).astype('uint8'))
    if params.get('invert'):im=ImageOps.invert(im)
    return im

def save_preview(root,project,page,source,original,params):
    if digest(source['path'])!=source['sha']:raise ValueError('Origem alterada')
    # Explicit preview export, not full-resolution restoration; bounded memory on large pages.
    preview=original.copy();preview.thumbnail((1800,1800));output=enhance(preview,params)
    f=BytesIO();output.save(f,format='PNG');raw=f.getvalue()
    ident=uuid.uuid4().hex
    dest=Path(root)/hashlib.sha256(project.encode()).hexdigest()/hashlib.sha256(page.encode()).hexdigest()/ident
    dest.mkdir(parents=True,exist_ok=False)
    (dest/'tratado.png').write_bytes(raw)
    receipt={'project':project,'page':page,'source_sha256':source['sha'],'preview_sha256':hashlib.sha256(raw).hexdigest(),'params':params,'source_dimensions':list(original.size),'preview_dimensions':list(output.size),'scope':'previsualizacao_nao_homologada','algorithm':'Pillow + NumPy Sauvola (quando habilitado)'}
    (dest/'receipt.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False),encoding='utf8')
    return dest,receipt

def crop_at(image,b):
    if not validbox(b):raise ValueError('Caixa sem coordenadas válidas da origem')
    w,h=image.size
    xy=tuple(round(v*(w if i%2==0 else h)) for i,v in enumerate(b))
    if xy[2]<=xy[0] or xy[3]<=xy[1]:raise ValueError('Recorte vazio')
    return image.crop(xy)

def transforms(img,inverted=False):
    if inverted:img=ImageOps.invert(ImageOps.grayscale(img))
    result={}
    for angle in (0,90,180,270):
        i=img.rotate(angle,expand=True)
        result[f'{angle}°']=i
        result[f'Espelho {angle}°']=ImageOps.mirror(i)
    return result

def profile(image):
    import cv2
    from .comparacao_atlas import perfil
    a=np.asarray(ImageOps.grayscale(image))
    _,mask=cv2.threshold(a,0,1,cv2.THRESH_BINARY_INV|cv2.THRESH_OTSU)
    return perfil(mask)

def crossing(a,b,invert=False):
    from .comparacao_atlas import comparar
    ta=transforms(a,invert);tb=transforms(b,False)
    def profiles(ts):
        out={}
        for n,i in ts.items():
            try:out[n]=profile(i)
            except ValueError:out[n]=None
        return out
    pa=profiles(ta);pb=profiles(tb)
    cells={}
    for na,x in pa.items():
        for nb,y in pb.items():
            cells[na,nb]=None if x is None or y is None else comparar(x,y)
    return ta,tb,cells

def indexed_graph(project,group=None,limit_pages=50,limit_groups=15,offset_pages=0,page_ids=None):
    """Actual candidate occurrence relations from existing project. Not semantic graph."""
    book=getattr(project,'book',None)
    if not book:return {'nodes':[],'edges':[],'total_pages':0,'total_groups':0,'scope':'no_indexed_archive'}
    groups=sorted(book.ocorrencias,key=lambda k:(-len(book.ocorrencias[k]),str(k)))
    selected=[group] if group in groups else groups[:limit_groups] if limit_groups is not None else groups
    counts={}
    for g in selected:
        for idx,line,k in book.ocorrencias[g]:
            if idx>=len(book.faces):continue
            f=book.faces[idx];ref=f['referencia']
            if page_ids is not None and f['id'] not in page_ids:continue
            if line.get('captura','').split(':')[1:2]!=[ref['sha256']]:continue
            if k>=len(line.get('caixas',[])) or not validbox(line['caixas'][k]):continue
            pair=(f['id'],g)
            counts[pair]=counts.get(pair,0)+1
    pages=sorted({p for p,g in counts},key=lambda p:book.indices[p])
    show_pages=pages[offset_pages:offset_pages+limit_pages] if limit_pages is not None else pages[offset_pages:]
    nodes=[{'id':'page:'+p,'type':'página candidata','label':book.nome(book.indices[p])} for p in show_pages]
    nodes.extend({'id':'group:'+g,'type':'grupo candidato','label':g} for g in selected if any(k[1]==g and k[0] in show_pages for k in counts))
    edges=[{'source':'page:'+p,'target':'group:'+g,'label':'ocorrência candidata','count':n} for (p,g),n in sorted(counts.items()) if p in show_pages]
    return {'nodes':nodes,'edges':edges,'total_pages':sum(1 for f in book.faces if page_ids is None or f['id'] in page_ids),'total_groups':len(groups),'related_pages':len(pages),'page_offset':offset_pages,'shown_pages':len(show_pages),'shown_groups':sum(n['type']=='grupo candidato' for n in nodes),'scope':'índice de ocorrências candidatas, não tradução nem semântica'}
