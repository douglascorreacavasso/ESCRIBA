"""R23: explicit annotation exemplars, source-bound and never automatic confirmations."""
from __future__ import annotations
import math,uuid,json
from pathlib import Path

def normalize(kind,points):
    if kind not in ('pagina','numeral','simbolo'):raise ValueError('Tipo de anotação inválido.')
    if not isinstance(points,list) or not 2<=len(points)<=2000:raise ValueError('Marque uma área visível.')
    out=[]
    for p in points:
        if not isinstance(p,(tuple,list)) or len(p)!=2 or not all(isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and 0<=v<=1 for v in p):raise ValueError('Coordenada fora da imagem.')
        out.append([round(float(v),6) for v in p])
    box=[min(p[0] for p in out),min(p[1] for p in out),max(p[0] for p in out),max(p[1] for p in out)]
    if kind=='simbolo':box=[max(0.,box[0]-.008),max(0.,box[1]-.008),min(1.,box[2]+.008),min(1.,box[3]+.008)]
    if box[2]-box[0]<.002 or box[3]-box[1]<.002:raise ValueError('Marque uma área maior.')
    if kind=='pagina' and len(out)<3:raise ValueError('Contorne a página com pelo menos três pontos.')
    return out,box

def similar_examples(store,cid,kind,max_distance=4):
    from .r21_mining import _distance
    rec=store.state['candidates'][cid];matches=[]
    for k,r in store.state['candidates'].items():
        if k==cid or r['source']!=rec['source'] or r.get('status') in ('discard','illegible'):continue
        # A perceptual hash is not physical identity. This proposes a review location only.
        d=_distance(rec['dhash'],r['dhash'])
        if d>max_distance or rec['pixel_sha256']==r['pixel_sha256']:continue
        for a in r.get('annotations',[]):
            if a['kind']==kind and not a.get('deleted'):matches.append((d,a))
    if not matches:return None
    matches.sort(key=lambda x:(x[0],x[1]['at']))
    d,a=matches[0]
    # Abstain on equal-distance conflicting regions.
    if any(x==d and v['box']!=a['box'] for x,v in matches[1:]):return None
    return {'kind':kind,'box':a['box'],'exemplar_id':a['id'],'distance':d,'status':'suggestion_only'}
