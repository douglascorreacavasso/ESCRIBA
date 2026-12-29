"""Reconstruct paper from color samples and confirmed masks, not photographs.
No final book export before a complete, explicitly reviewed page manifest."""
import io,hashlib
from pathlib import Path
import numpy as np
from PIL import Image,ImageFilter
from .r18_digitization import reconstruction_ready,stable,atomic,jsonbytes

def paper_palette(raw,tiles=12):
    rgb=np.asarray(raw.convert('RGB'));h,w=rgb.shape[:2];small=np.zeros((tiles,tiles,3),dtype=np.uint8)
    for y in range(tiles):
        for x in range(tiles):
            region=rgb[y*h//tiles:(y+1)*h//tiles,x*w//tiles:(x+1)*w//tiles].reshape(-1,3)
            if len(region)==0:raise ValueError('Imagem pequena demais para amostrar papel')
            l=region@np.array([.299,.587,.114]);lo,hi=np.percentile(l,[55,92]);sel=region[(l>=lo)&(l<=hi)];small[y,x]=np.median(sel if len(sel) else region,axis=0)
    return Image.fromarray(small,'RGB')
def reconstruct_page(raw,states,stores,expected_keys,page_reviewed=False,texture=None):
    if not reconstruction_ready(expected_keys,states,page_reviewed):raise ValueError('Pagina incompleta: todos os grupos e simbolos devem ser conferidos')
    if set(stores)!=set(expected_keys):raise ValueError('Origem incompleta')
    w,h=raw.size;paper=paper_palette(raw).resize((w,h),Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(max(2,min(w,h)/90))).convert('RGBA')
    if texture is not None:
        if texture.size!=(w,h):raise ValueError('Textura com dimensoes divergentes')
        paper=texture.convert('RGBA').copy()
    occupied=set();sources=set()
    for key in sorted(expected_keys,key=lambda k:states[k]['group_order']):
        st=states[key];sources.add((st['page'],st['source_sha']))
        if list(raw.size)!=st['page_size'] or st['group_order'] in occupied:raise ValueError('Ordem de grupo ou dimensoes divergentes')
        occupied.add(st['group_order'])
        for r in sorted(st['symbols'].values(),key=lambda x:(x['line'],x['ordinal'])):
            if not r.get('confirmed'):raise ValueError('Simbolo nao confirmado')
            mask=stores[key].mask(r);x0,y0,x1,y1=r['page_box'];left,top,right,bottom=round(x0*w),round(y0*h),round(x1*w),round(y1*h)
            if not (0<=left<right<=w and 0<=top<bottom<=h and mask.size==(right-left,bottom-top)):raise ValueError('Mascara sem correspondencia espacial')
            from .r21_colors import physical_layer_from_record
            layer=physical_layer_from_record(raw.crop((left,top,right,bottom)),mask,r)
            paper.alpha_composite(layer,(left,top))
    if len(sources)!=1:raise ValueError('Grupos de paginas ou fotografias diferentes')
    return paper.convert('RGB')
def export_book(pages,expected_page_ids,explicit_review,output):
    if not expected_page_ids or not explicit_review or len(set(expected_page_ids))!=len(expected_page_ids) or set(pages)!=set(expected_page_ids):raise ValueError('Livro incompleto: exportacao bloqueada')
    ordered=[]
    for ident in expected_page_ids:
        row=pages[ident]
        if not row.get('reviewed') or not isinstance(row.get('reconstructed'),Image.Image):raise ValueError('Pagina nao homologada')
        ordered.append(row['reconstructed'].convert('RGB'))
    b=io.BytesIO();ordered[0].save(b,format='PDF',save_all=True,append_images=ordered[1:],resolution=144.0);data=b.getvalue();atomic(Path(output),data);return {'pages':len(ordered),'sha256':hashlib.sha256(data).hexdigest(),'source':'reconstructed confirmed masks + sampled paper palette','photo_export':False}
