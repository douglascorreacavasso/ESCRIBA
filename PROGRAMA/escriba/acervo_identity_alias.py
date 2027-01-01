"""Manifests and explicitly authorized corpus moves. Read-only resolution, no migration writes."""
from pathlib import Path, PureWindowsPath
import hashlib, json, re
SCHEMA='escriba.acervo-identity-alias/1'
REGISTRY='acervo-identities-v1.json'
def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def canonical(obj):return json.dumps(obj,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode()
def sha_file(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def valid_hash(x):return isinstance(x,str) and re.fullmatch(r'[a-f0-9]{64}',x) is not None
def no_redirect(p):
    return not p.is_symlink() and not (getattr(p,'is_junction',lambda:False)())
def safe_file(root,relative):
    root=Path(root).resolve(strict=True)
    q=PureWindowsPath(relative)
    if q.drive or q.is_absolute() or not q.parts or any(x in ('..','.') for x in q.parts):raise ValueError('Caminho inválido no acervo.')
    f=root
    for part in q.parts:
        f=f/part
        if not no_redirect(f):raise ValueError('Caminho redirecionado no acervo.')
    if not f.is_file() or not f.resolve(strict=True).is_relative_to(root):raise ValueError('Arquivo fora/ausente no acervo.')
    return f
def identity(base):
    root=Path(base)
    if not root.is_dir() or not no_redirect(root):raise ValueError('Raiz de acervo inválida.')
    raw=safe_file(root,'MANIFESTO.json').read_bytes()
    d=json.loads(raw.decode('utf-8-sig'))
    rows=[x for v in d['videos'] for x in v['imagens']]+d['fotos']
    if not rows:raise ValueError('Acervo vazio não identifica projeto.')
    seen=set();inventory=[]
    for row in rows:
        q=PureWindowsPath(row['arquivo']);k=q.as_posix()
        if k.casefold() in seen or not valid_hash(row['sha256']):raise ValueError('Manifesto divergente.')
        seen.add(k.casefold());f=safe_file(root,k)
        if sha_file(f)!=row['sha256']:raise ValueError('Arquivo alterado: '+k)
        inventory.append({'arquivo':k,'sha256':row['sha256'],'bytes':f.stat().st_size})
    inventory.sort(key=lambda r:r['arquivo'].casefold())
    return {'manifest_sha256':sha_bytes(raw),'inventory_sha256':sha_bytes(canonical(inventory)),'count':len(inventory)}
def old_namespace(ident,root_text):
    return ident+':'+sha_bytes(root_text.encode())
def plan_alias(ident,old_root_text,new_base,prior_identity,*,authority_digest):
    """Caller supplies independent prior corpus proof/authorized transition. No inference from names."""
    if ident!='@acervo' or not isinstance(old_root_text,str) or not old_root_text or not valid_hash(authority_digest):raise ValueError('Autoridade/identidade ausente.')
    if not isinstance(prior_identity,dict) or not valid_hash(prior_identity.get('manifest_sha256')) or not valid_hash(prior_identity.get('inventory_sha256')) or not isinstance(prior_identity.get('count'),int) or prior_identity['count']<1:raise ValueError('Prova de origem ausente.')
    new=Path(new_base).resolve(strict=True)
    actual=identity(new)
    if actual!=prior_identity:raise ValueError('Acervo diferente; não herdar projeto.')
    old=Path(old_root_text)
    if old.is_dir() and identity(old)!=prior_identity:raise ValueError('Origem existente diverge.')
    if str(new)==old_root_text:raise ValueError('Sem mudança de caminho.')
    rec={'schema':SCHEMA,'ident':ident,'old_root':old_root_text,'old_namespace':old_namespace(ident,old_root_text),'new_root':str(new),'identity':actual,'authority_digest':authority_digest}
    rec['alias_digest']=sha_bytes(canonical(rec))
    return rec
def resolve_acervo_namespace(ident,base,registry_path=None):
    """Resolve an explicitly registered move only after rechecking exact corpus bytes.
    Registry creation is separate, owner-approved, and not performed by this function.
    """
    root=Path(base).resolve(strict=True);fallback=old_namespace(ident,str(root))
    if ident!='@acervo':return fallback
    if registry_path is None:
        from .runtime_paths import raiz_usuario
        registry_path=raiz_usuario()/'CONFIGURACAO'/REGISTRY
    r=Path(registry_path)
    if not r.exists():return fallback
    if not no_redirect(r) or not r.is_file() or r.stat().st_size>1_000_000:raise ValueError('Registro de identidade inválido.')
    d=json.loads(r.read_text(encoding='utf8'))
    if d.get('schema')!=SCHEMA or not isinstance(d.get('aliases'),list):raise ValueError('Registro de identidade inválido.')
    matches=[a for a in d['aliases'] if isinstance(a,dict) and a.get('ident')==ident and a.get('new_root')==str(root)]
    if not matches:return fallback
    if len(matches)!=1:raise ValueError('Identidade ambígua; não abrir outro projeto.')
    a=matches[0];body={k:v for k,v in a.items() if k!='alias_digest'}
    if a.get('schema')!=SCHEMA or a.get('alias_digest')!=sha_bytes(canonical(body)) or not valid_hash(a.get('authority_digest')) or not isinstance(a.get('old_root'),str) or a.get('old_namespace')!=old_namespace(ident,a['old_root']):raise ValueError('Alias alterado/inválido.')
    if identity(root)!=a['identity']:raise ValueError('Acervo mudou; não herdar revisões.')
    return a['old_namespace']
