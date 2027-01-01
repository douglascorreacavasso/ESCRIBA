"""Offline review-only remap planner for native R21 mining journal. Never writes."""
from pathlib import Path, PureWindowsPath
import copy,json
from .acervo_identity_alias import valid_hash,sha_bytes,sha_file,no_redirect,safe_file
def checked(p,approved_roots,sha):
    f=Path(p)
    if not f.is_file() or not no_redirect(f) or not valid_hash(sha):raise ValueError('Fonte ausente/inválida.')
    r=f.resolve(strict=True)
    b=next((b for b in approved_roots if r.is_relative_to(b)),None)
    if b is None:raise ValueError('Fonte fora do escopo.')
    # Check the supplied lexical path as well as resolved root.
    cursor=Path(p).absolute()
    # Windows may represent the same approved directory by an 8.3 name.
    # Walk the supplied lexical ancestors, reject reparse points, and require
    # a physically identical approved root; never substitute another root.
    while True:
        if not no_redirect(cursor):raise ValueError('Caminho de fonte redirecionado.')
        if cursor.resolve(strict=True)==b:break
        parent=cursor.parent
        if parent==cursor:raise ValueError('Caminho fora da raiz aprovada.')
        cursor=parent
    if sha_file(r)!=sha:raise ValueError('SHA divergente.')
    return r
def plan_r21_remap(state_bytes,*,expected_state_sha256,new_journal_root,source_map,approved_source_roots):
    if sha_bytes(state_bytes)!=expected_state_sha256:raise ValueError('Journal original mudou.')
    old=json.loads(state_bytes.decode('utf-8-sig'))
    if old.get('schema')!=1 or not isinstance(old.get('sources'),dict) or not isinstance(old.get('candidates'),dict):raise ValueError('Journal inválido.')
    root=Path(new_journal_root)
    if not root.is_dir() or not no_redirect(root):raise ValueError('Destino de journal inválido.')
    root=root.resolve(strict=True)
    raw_roots=[Path(x) for x in approved_source_roots]
    if any(not x.is_dir() or not no_redirect(x) for x in raw_roots):raise ValueError('Raiz de fonte inválida.')
    roots=[x.resolve(strict=True) for x in raw_roots]
    if not roots:raise ValueError('Escopo de fontes ausente.')
    next_state=copy.deepcopy(old);errors=[];source_ok=0;candidate_ok=0;map_cache={}
    for sid,row in next_state['sources'].items():
        try:
            if sid!=row['sha256'] or not valid_hash(sid):raise ValueError('Identidade de fonte inválida.')
            target=checked(source_map[sid],roots,sid);st=target.stat()
            if st.st_size!=row['size']:raise ValueError('Tamanho divergente.')
            row['path']=str(target);row['mtime_ns']=st.st_mtime_ns;map_cache[sid]=target;source_ok+=1
        except (OSError,KeyError,ValueError,TypeError):errors.append({'kind':'source','id':sid,'reason':'missing_or_hash_or_scope_mismatch'})
    for cid,row in next_state['candidates'].items():
        try:
            if row.get('id')!=cid or row.get('source') not in map_cache:raise ValueError('Fonte não verificada.')
            q=PureWindowsPath(row['image']);image_sha=row['image_sha256']
            if q.is_absolute() or q.drive:
                target=checked(source_map[image_sha],roots,image_sha);row['image']=str(target)
            else:
                f=safe_file(root,row['image'])
                if sha_file(f)!=image_sha:raise ValueError('Recorte divergente.')
            candidate_ok+=1
        except (OSError,KeyError,ValueError,TypeError):errors.append({'kind':'candidate','id':cid,'reason':'missing_or_hash_or_scope_mismatch'})
    for k in ('session','feedback','checkpoint','book_config','updated','expected_leaves','expected_faces'):
        if next_state.get(k)!=old.get(k):raise ValueError('Histórico alterado.')
    result={'schema':'escriba.r21-remap-plan/1','state':'hold' if errors else 'verified_review_only','source_count':len(old['sources']),'source_verified':source_ok,'candidate_count':len(old['candidates']),'candidate_verified':candidate_ok,'errors':errors,'source_state_sha256':expected_state_sha256,'production_changed':False,'objective_complete':False}
    if not errors:result['proposed_state']=next_state
    return result
