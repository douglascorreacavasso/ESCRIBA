"""Offline PT-BR spelling via pinned VERO and Spylls; explicit conservative grammar suggestions."""
from pathlib import Path
import sys,hashlib,json,re,itertools,threading
ROOT=Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent.parent))
RESOURCE=ROOT/'ptbr_resources'
_LOCK=threading.RLock();_ENGINE=None
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def engine():
    global _ENGINE
    with _LOCK:
        if _ENGINE is not None:return _ENGINE
        pins=json.loads((RESOURCE/'SHA256.json').read_text(encoding='utf8'))
        for k in ('pt_BR.dic','pt_BR.aff'):
            if sha(RESOURCE/k)!=pins[k]:raise ValueError('Recurso PT-BR alterado ou incompleto')
        try:
            from spylls.hunspell import Dictionary
        except ImportError:
            isolated=ROOT/'ptbr_vendor'
            if not isolated.is_dir():raise
            # Only the pinned, separately extracted local dependency is used.
            sys.path.insert(0,str(isolated))
            from spylls.hunspell import Dictionary
        _ENGINE=Dictionary.from_files(str(RESOURCE/'pt_BR'))
        return _ENGINE
def available():return (RESOURCE/'pt_BR.dic').is_file() and (RESOURCE/'pt_BR.aff').is_file()
def preserve_case(before,after):
    return after.upper() if before.isupper() else after[:1].upper()+after[1:] if before[:1].isupper() else after
def grammar(text):
    # Deliberately limited local rules. Never rewrite automatically or claim full syntax.
    verbs={'eu':'vou','nós':'vamos','eles':'vão','elas':'vão'}
    out=[]
    for m in re.finditer(r'\b(eu|nós|eles|elas)\s+(vai)\b',text,re.IGNORECASE):
        expected=verbs[m.group(1).casefold()]
        out.append(dict(span=list(m.span(2)),original=m.group(2),alternatives=[preserve_case(m.group(2),expected)],kind='gramática',rule='PT-CONC-IR-01',explanation='Concordância explícita do pronome com o presente do verbo ir; confira contexto e citação.',confirmed=False))
    for m in re.finditer(r'\b(as|os)\s+(menina|menino|livro|caderno)\b',text,re.IGNORECASE):
        # Only known plural inflections of this short lexical rule; gender match required.
        d,n=m.group(1).casefold(),m.group(2).casefold()
        if (d=='as' and n!='menina') or (d=='os' and n=='menina'):continue
        out.append(dict(span=list(m.span(2)),original=m.group(2),alternatives=[preserve_case(m.group(2),n+'s')],kind='gramática',rule='PT-CONC-NOM-02',explanation='Artigo plural seguido de substantivo explícito no singular; confira a leitura original.',confirmed=False))
    return out
def review(text,cancel=lambda:False):
    d=engine();pins=json.loads((RESOURCE/'SHA256.json').read_text(encoding='utf8'));out=grammar(text);cache={}
    for m in re.finditer(r"[^\W\d_]+(?:[-'][^\W\d_]+)*",text,re.UNICODE):
        if cancel():return None
        w=m.group()
        if w not in cache:
            with _LOCK:
                ok=d.lookup(w);alts=[] if ok else list(itertools.islice(d.suggest(w),5))
            cache[w]=alts
        options=cache[w]
        if options:out.append(dict(span=list(m.span()),original=w,alternatives=options,kind='ortografia',rule='VERO-HUNSPELL',explanation='Forma não encontrada pelo léxico VERO + afixos. Alternativas do motor, sem probabilidade; nomes próprios e transcrições podem ser válidos.',dictionary_sha=pins['pt_BR.dic'],aff_sha=pins['pt_BR.aff'],confirmed=False))
    return sorted(out,key=lambda x:(x['span'][0],x['kind']))
