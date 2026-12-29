"""Project-index statistics and existing experimental linguistic engines.
No language identification or semantic translation is inferred."
"""
from collections import Counter,defaultdict
import hashlib,json,math
from .projeto_revisao import validbox
from .investigacao import entropia,teste_sequencias

def runs(project,first=0,last=None,page_ids=None):
    book=getattr(project,'book',None)
    if not book:return []
    out=[]
    for i,f in enumerate(book.faces):
        if i<first or (last is not None and i>=last):continue
        if page_ids is not None and f['id'] not in page_ids:continue
        if f.get('detalhe_pendente'):continue
        sha=f['referencia']['sha256']
        for line in book.linhas.get(f['id'],[]):
            if line.get('captura','').split(':')[1:2]!=[sha]:continue
            tok=[];boxes=[];begin=0
            def flush():
                if tok:
                    b=[min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes)]
                    out.append({'id':f'{f["id"]}:{line["id"]}:{begin}','page_index':i,'page_id':f['id'],'source_sha256':sha,'tokens':tok.copy(),'boxes':boxes.copy(),'box':b})
            for j,(t,b) in enumerate(zip(line.get('tokens',[]),line.get('caixas',[]))):
                if t and validbox(b):
                    if not tok:begin=j
                    tok.append(t);boxes.append(b)
                else:flush();tok.clear();boxes.clear()
            flush()
    return out

def sequence_summary(items,n=99):
    seq=[r['tokens'] for r in items];counts=Counter(v for l in seq for v in l)
    pairs=Counter((a,b) for l in seq for a,b in zip(l,l[1:]));orig=Counter()
    pages=defaultdict(set);where=defaultdict(list)
    for r in items:
        for t in r['tokens']:pages[t].add(r['page_index'])
        for a,b in zip(r['tokens'],r['tokens'][1:]):orig[a]+=1;where[a,b].append(r['page_index'])
    transitions=[{'from':a,'to':b,'count':v,'conditional_frequency':v/orig[a],'pages':sorted(set(where[a,b]))} for (a,b),v in sorted(pairs.items(),key=lambda x:(-x[1],x[0]))]
    gaps={g:{'pages':sorted(ps),'intervals':[b-a for a,b in zip(sorted(ps),sorted(ps)[1:])]} for g,ps in pages.items()}
    return {'units':sum(counts.values()),'groups':len(counts),'pairs':sum(pairs.values()),'entropy_bits':entropia(counts),'zipf':[[t,v] for t,v in counts.most_common()],'transitions':transitions,'gaps':gaps,'permutation':teste_sequencias(seq,n) if n is not None else {'estado':'controle não solicitado'},'scope':'ordem candidata do índice, não página física confirmada ou tradução'}
def native_composition(crop):
    import cv2,numpy as np
    from .revisao_estrutural import mascaras
    from .composicao_fonetica import analisar_mascaras
    data=cv2.cvtColor(np.asarray(crop.convert('RGB')),cv2.COLOR_RGB2BGR)
    if min(data.shape[:2])<3 or data.shape[0]*data.shape[1]>500000:raise ValueError('Recorte entre 3 px e 0,5 MP')
    ms=mascaras(data);result=analisar_mascaras(ms)
    return ms,result
def native_graphic_profile(crop):
    import cv2,numpy as np
    from .perfil_fonetico import analisar
    data=cv2.cvtColor(np.asarray(crop.convert('RGB')),cv2.COLOR_RGB2BGR)
    return analisar(data)
def native_decipher(items,corpus,steps=300,pistas=None):
    from .decifracao import decifrar
    r=decifrar([x['tokens'] for x in items],corpus,pistas=pistas,passos=steps,semente=42)
    r['source_runs']=[x['id'] for x in items]
    return r
