"""Auditoria visual local, exclusivamente geometrica; protege origem e impede promoção linguística."""
import hashlib,json,math,re
from pathlib import Path
from .laboratorio import save
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def bbox(q,dims):
    if not isinstance(q,list) or len(q)!=4 or any(type(v) not in (int,float) or not math.isfinite(v) for v in q):raise ValueError('invalid bbox')
    x,y,X,Y=q;w,h=dims
    if not 0<=x<X<=w or not 0<=y<Y<=h:raise ValueError('bbox outside source')
    return q
def import_review(root, audit, reference, native_reports):
    """Append-only: no crop/semantic update of stable source. Every native ID receives explicit state."""
    root=Path(root); root.mkdir(parents=True,exist_ok=True)
    if audit.get('no_translation_claim') is not True or audit.get('visual_sha')!=sha(reference):raise ValueError('reference pin')
    frozen={v['sample']:v for v in json.loads(Path(reference).read_text(encoding='utf8'))}
    out=[];seen=set()
    for row in audit['rows']:
        key=row['sample'];rf=frozen[key];srcsha=row['sha256']
        if srcsha!=rf['sha256'] or not re.fullmatch('[a-f0-9]{64}',srcsha) or key in seen:raise ValueError('scope')
        seen.add(key)
        file=Path(native_reports[key]);raw=json.loads(file.read_text(encoding='utf8'))
        ids={x['id']:x for x in raw['simbolos']}
        if len(ids)!=len(raw['simbolos']) or len(ids)!=row['full_symbol_count']:raise ValueError('native scope count')
        joined={v['native_id']:v for v in row['full_native_roi_feedback']}
        if not set(joined)<=set(ids):raise ValueError('native ID not in source')
        for k,v in joined.items():
            if v['native_bbox']!=ids[k]['bbox']:raise ValueError('native bbox changed')
        refs={q['ref_id']:q for q in rf['reference']}
        review=row['full_reviews']
        if len(review)!=len(refs) or {v['ref_id'] for v in review}!=set(refs):raise ValueError('reference mismatch')
        links={}
        for vr in review:
            r=refs[vr['ref_id']]
            if vr['bbox_xyxy']!=r['bbox_xyxy'] or vr['status_visual']!=r['visual_status']:raise ValueError('visual reference changed')
            for h in vr['hits']:
                if h['native_id'] not in ids or h['native_bbox']!=ids[h['native_id']]['bbox']:raise ValueError('native match changed')
                links.setdefault(h['native_id'],[]).append(vr['ref_id'])
        native_feedback=[]
        for k,v in ids.items():
            if k in joined:
                related=links.get(k,[])
                state='reviewed_geometry_match' if any(vr['decision']=='recorte_geometrico_aprovado' and any(q['native_id']==k for q in vr['hits']) for vr in review) else ('reviewed_geometry_disagreement_or_ambiguous' if related else 'pending_no_visual_reference')
            else:
                state='pending_outside_reviewed_roi';related=[]
            native_feedback.append({'native_id':k,'native_bbox':v['bbox'],'state':state,'ref_ids':related,'semantic_approved':False})
        row_review={'schema':'escriba.visual_audit.feedback/v1','source_sha256':srcsha,'sample':key,'roi':rf['roi'],'native_report_sha256':sha(file),'reference_sha256':sha(reference),'source_pts':row['source_pts'],'page_label_seen':row['page_label_seen'],'native_symbols':native_feedback,'manual_refs':review,'automatic_training':False,'semantic_approved':False,'manual_geometry_separate':True}
        rid=digest(row_review);dest=root/(rid+'.json')
        if dest.exists():
            if json.loads(dest.read_text(encoding='utf8'))!=row_review:raise ValueError('receipt collision')
        else:save(dest,row_review)
        out.append({'sample':key,'receipt_id':rid,'source_sha256':srcsha,'native_symbols':len(native_feedback),'pending_outside':row['full_other_symbols_not_reviewed'],'refs':len(review)})
    if seen!=set(frozen):raise ValueError('missing sample')
    return out

def attach_review(lab,book,page,receipt):
    """Bind existing receipt to native imported page; reject SHA and scanner ID changes."""
    data=lab.dados(book,page);r=json.loads(Path(receipt).read_text(encoding='utf8'))
    if r.get('schema')!='escriba.visual_audit.feedback/v1' or r.get('automatic_training') is not False or r.get('semantic_approved') is not False:raise ValueError('invalid audit')
    if page!='p_'+r['source_sha256']:raise ValueError('page scope')
    folder=lab.base/book/page
    if sha(folder/'original.bin')!=r['source_sha256']:raise ValueError('source changed')
    old={s['id']:s['bbox'] for s in data['simbolos']}
    new={s['native_id']:s['native_bbox'] for s in r['native_symbols']}
    if len(new)!=len(r['native_symbols']) or new!=old or any(v.get('semantic_approved') is not False for v in r['native_symbols']):raise ValueError('native scope changed')
    folder=folder/'feedback_visual';folder.mkdir(exist_ok=True)
    target=folder/(digest(r)+'.json')
    if target.exists() and json.loads(target.read_text(encoding='utf8'))!=r:raise ValueError('receipt conflict')
    if not target.exists():save(target,r)
    return target


def import_page_triage(root,receipt,source,native_report=None):
    """Verified page triage only. Does not mark a single symbol read or train."""
    p=Path(receipt);data=json.loads(p.read_text(encoding='utf8'))
    if data.get('schema')!='escriba.visual_audit.page_triage/v1' or data.get('symbol_reviewed') is not False or data.get('reading_approved') is not False:raise ValueError('invalid triage')
    if sha(source)!=data['sha256'] or p.stem!=digest(data):raise ValueError('source or receipt digest')
    if data.get('kind')=='full':
        if native_report is None or sha(native_report)!=data['native_scanner']['native_report_sha256']:raise ValueError('scanner scope')
        native=json.loads(Path(native_report).read_text(encoding='utf8'))['simbolos']
        q=data.get('pending_native_ids',[])
        a={x['id']:x['bbox'] for x in native};b={x['native_id']:x['native_bbox'] for x in q}
        if a!=b or len(b)!=len(q) or any(x.get('semantic_approved') is not False for x in q):raise ValueError('queue scope')
    elif data.get('kind') not in ('duplicate','detail') or native_report is not None:raise ValueError('invalid relation')
    root=Path(root);root.mkdir(parents=True,exist_ok=True);dest=root/(p.stem+'.json')
    if dest.exists():
        if json.loads(dest.read_text(encoding='utf8'))!=data:raise ValueError('triage conflict')
    else:save(dest,data)
    return dest
