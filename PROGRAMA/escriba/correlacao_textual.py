"""Correlacoes posicionais entre faces candidatas. Nao atribui significado ou som."""
import hashlib,json
from pathlib import Path
from collections import defaultdict,Counter
from .retroativo import gravar

VERSAO=1
LIMIAR=.28

def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()

def caixa(b):
    if len(b)!=4:return None
    x,y,X,Y=map(float,b)
    if not 0<=x<X<=1 or not 0<=y<Y<=1:return None
    return tuple(round(v,7) for v in (x,y,X,Y))

def correlacionar(capturas,recorrencias,reconciliacao,cancelar=lambda:False,progresso=lambda s:None):
    # Somente uma vista de referencia por agrupamento; evita inflar recorrencias por zoom.
    referencias={g['referencia']['sha256']:g['id'] for g in reconciliacao.get('grupos',[])}
    conflitos={h for c in reconciliacao.get('conflitos',[]) for h in (c['a'],c['b'])}
    refs={c['id']:c for c in capturas if c.get('sha256_fonte') in referencias and c['sha256_fonte'] not in conflitos and c.get('frame') is None and c.get('resultado',{}).get('estado')=='preanalise_concluida'}
    faces={k:referencias[c['sha256_fonte']] for k,c in refs.items()}
    nodes={}
    for ident,c in refs.items():
        for d in c['resultado'].get('descritores',[]):
            b=caixa(d['caixa'])
            if b:nodes[(ident,b)]=faces[ident]
    directed={}
    for r in recorrencias:
        if cancelar():return {'estado':'pausado','versao':VERSAO}
        a=(r['origem'],caixa(r['caixa_origem']));b=(r['destino'],caixa(r['caixa_destino']))
        if a in nodes and b in nodes and nodes[a]!=nodes[b] and 0<=r['custo']<=LIMIAR:
            directed[(a,b)]=min(r['custo'],directed.get((a,b),1.))
    eq=defaultdict(dict)
    for (a,b),d in directed.items():
        if (b,a) in directed:
            eq[a][b]=max(d,directed[b,a])
    # Exige vinculo reciproco direto com referencia, sem cadeia transitiva.
    groups=[];owner={}
    for a in sorted(eq,key=lambda n:(-len({nodes[b] for b in eq[n]}),-len(eq[n]),n)):
        if cancelar():return {'estado':'pausado','versao':VERSAO}
        if a in owner:continue
        membros=[a]+[b for b in sorted(eq[a],key=lambda n:(eq[a][n],n)) if b not in owner]
        if len({nodes[b] for b in membros})<2:continue
        gid='G'+hashlib.sha256(json.dumps(a).encode()).hexdigest()[:14]
        for b in membros:owner[b]=gid
        groups.append({'id':gid,'faces_candidatas':len({nodes[b] for b in membros}),'membros':[{'captura':b[0],'caixa':list(b[1]),'face_candidata':nodes[b],'distancia_reciproca':0 if b==a else eq[a][b]} for b in membros],'significado':None,'fonema':None})
    por_captura=defaultdict(list)
    for n,gid in owner.items():por_captura[n[0]].append((n[1],gid))
    sequences=[];freq=defaultdict(list)
    for ident,c in sorted(refs.items()):
        if cancelar():return {'estado':'pausado','versao':VERSAO}
        boxes=por_captura.get(ident,[])
        lines=[caixa(x['caixa']) for x in c['resultado'].get('candidatos',[]) if x['tipo']=='texto']
        lines=[x for x in lines if x]
        # Atribui cada simbolo a no maximo uma faixa, pela menor area.
        byline=defaultdict(list)
        for b,gid in boxes:
            cx=(b[0]+b[2])/2;cy=(b[1]+b[3])/2
            possible=[l for l in lines if l[0]<=cx<=l[2] and l[1]<=cy<=l[3] and (b[3]-b[1])<=1.25*(l[3]-l[1])]
            if possible:byline[min(possible,key=lambda l:(l[2]-l[0])*(l[3]-l[1]))].append((b,gid))
        for l,items in sorted(byline.items()):
            items.sort(key=lambda v:(v[0][0]+v[0][2],v[0][1]))
            # Quebra em lacunas e sobreposicoes; nao inventa adjacencia de glifos omitidos.
            for i in range(len(items)):
                for n in (2,3):
                    sub=items[i:i+n]
                    if len(sub)!=n:continue
                    if any(not -.2*min(a[2]-a[0],b[2]-b[0])<=b[0]-a[2]<=1.5*max(a[2]-a[0],b[2]-b[0]) for (a,_),(b,_) in zip(sub,sub[1:])):continue
                    # Uma caixa intermediaria nao agrupada impede afirmar contiguidade.
                    inter=False
                    for d in c['resultado'].get('descritores',[]):
                        db=caixa(d['caixa'])
                        if not db or any(db==x for x,_ in sub):continue
                        cx=(db[0]+db[2])/2;cy=(db[1]+db[3])/2
                        if l[1]<=cy<=l[3] and (sub[0][0][0]+sub[0][0][2])/2<cx<(sub[-1][0][0]+sub[-1][0][2])/2:inter=True;break
                    if inter:continue
                    seq=tuple(g for _,g in sub)
                    freq[seq].append({'captura':ident,'face_candidata':faces[ident],'faixa':list(l),'caixas':[list(b) for b,_ in sub]})
        progresso(f'Correlacao textual: {len(sequences)+1} de {len(refs)} referencias')
        sequences.append(ident)
    rec=[]
    for seq,occ in freq.items():
        support=len({o['face_candidata'] for o in occ})
        if support>=2:rec.append({'sequencia_visual':list(seq),'ordem_inversa_alternativa':list(reversed(seq)),'faces_candidatas':support,'ocorrencias':len(occ),'evidencias':occ,'significado':None})
    rec.sort(key=lambda r:(-r['faces_candidatas'],-r['ocorrencias'],r['sequencia_visual']))
    return {'versao':VERSAO,'estado':'concluido_com_revisao','referencias_analisadas':len(refs),'regioes':len(nodes),'pares_reciprocos':sum(map(len,eq.values()))//2,'limiar_exploratorio':LIMIAR,'grupos_graficos':len(groups),'sequencias_recorrentes':len(rec),'grupos':groups,'sequencias':rec,'traducoes_confirmadas':0,'aviso':'Correspondencias de forma e ordem espacial, nao palavras nem fonemas. Uma referencia por grupo candidato; grupos de faces e segmentacao ainda nao confirmados. Busca restrita aos descritores e recorrencias da fase anterior; limiar exploratorio nao calibrado linguisticamente.'}

def executar(out,cancelar=lambda:False,progresso=lambda s:None):
    out=Path(out);names=('capturas.json','recorrencias.json','RECONCILIACAO_FACES.json')
    paths=[out/n for n in names]
    if not all(p.is_file() for p in paths):return {'estado':'aguarda_evidencia','motivo':'Arquivos da primeira analise ausentes'}
    chave={p.name:digest(p) for p in paths}
    dest=out/'CORRELACOES_TEXTUAIS.json'
    if dest.is_file():
        try:
            r=json.loads(dest.read_text(encoding='utf8'))
            if r.get('versao')==VERSAO and r.get('fontes')==chave and r.get('estado')=='concluido_com_revisao':
                progresso('Correlacoes textuais recuperadas do checkpoint');return r
        except (ValueError,OSError):pass
    r=correlacionar(*(json.loads(p.read_text(encoding='utf8')) for p in paths),cancelar,progresso)
    r['fontes']=chave
    if r['estado']!='pausado':gravar(dest,r)
    return r
