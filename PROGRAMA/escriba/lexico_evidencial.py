"""Léxico investigativo: hipóteses contextuais, não traduções. Dados locais por livro."""
import hashlib, json, math, sqlite3, unicodedata
from pathlib import Path
from contextlib import closing
from collections import defaultdict,Counter
from .narrativas import normal


def digest(x):
    return hashlib.sha256(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def chave(sha,caixa):
    if not isinstance(sha,str) or len(sha)!=64 or any(c not in '0123456789abcdef' for c in sha):raise ValueError('Hash inválido')
    if len(caixa)!=4:raise ValueError('Caixa inválida')
    x,y,X,Y=map(float,caixa)
    if not all(map(math.isfinite,(x,y,X,Y))) or not (0<=x<X<=1 and 0<=y<Y<=1):raise ValueError('Caixa inválida')
    return digest([sha,[round(v,8) for v in (x,y,X,Y)]])


def construir(raizes, narrativa=None):
    """Não propaga conceitos via arestas gráficas; uma narrativa = uma fonte."""
    sha=raizes['origem_sha256']; nr=narrativa or {}; n=nr.get('narrativa',raizes.get('narrativa') or {})
    if nr and nr.get('origem',{}).get('sha256')!=sha:raise ValueError('Narrativa e raízes de origens diferentes')
    ns=raizes['nos']; evs={e['id']:e for e in n.get('eventos',[]) if e.get('fase')=='apos_marco' and (not nr.get('somente_males',True) or e.get('mal_candidato'))}
    fonte=digest([sha,n,nr.get('texto_fonte','')]); nos=[]; vistos=set()
    for a in ns:
        k=chave(sha,a['caixa'])
        if k in vistos:raise ValueError('Inscrição duplicada')
        vistos.add(k); cs={}
        for eid in dict.fromkeys(a.get('eventos_candidatos',[])):
            if eid not in evs:continue
            e=evs[eid]
            for c in e.get('conceitos',[]):
                c=normal(c.strip());cs.setdefault(c,[]).append({'evento':eid,'trecho':e['texto'],'fonte_narrativa':fonte})
        nos.append({'id':a['id'],'chave':k,'caixa':a['caixa'],'conceitos':[{'conceito':c,'evidencias':v,'fontes_independentes_confirmadas':0,'estado':'contextual_nao_localizado'} for c,v in sorted(cs.items())], 'significado':None,'pronuncia':None})
    # Diferenciação dentro da série, não frequência de linguagem: se todas
    # as inscrições recebem o conceito, ele não identifica nenhuma delas.
    contagem={}
    for a in nos:
        for v in a['conceitos']:contagem[v['conceito']]=contagem.get(v['conceito'],0)+1
    for a in nos:
        for v in a['conceitos']:
            v['inscricoes_com_mesmo_contexto']=contagem[v['conceito']]
            v['total_inscricoes']=len(nos)
            v['contexto_indiscriminado']=contagem[v['conceito']]==len(nos)
    # Arestas preservadas como relações de forma, sem inferência transitiva.
    links=[]; partes={p['id'] for a in ns for p in a.get('partes',[])}
    for r in raizes.get('relacoes',[]):
        if r['origem'] in partes and r['destino'] in partes:links.append(dict(r,tipo='forma_parcial',transferencia_semantica=False))
    externos=[]; byid={a['id']:a for a in nos}
    for a in raizes.get('cruzamento',{}).get('avaliacoes',[]):
        if not a.get('pares') or a['id'] not in byid:continue
        original=chave(sha,a['caixa_origem']); destino=chave(a['sha256'],a['caixa'])
        if a['sha256']==sha:continue
        externos.append({'id':a['id'],'origem':original,'destino':destino,'pagina':a['pagina'],'sha256':a['sha256'],'caixa':a['caixa'],'pares':a['pares'],'alertas':a.get('alertas',[]),'mesma_regiao_da_serie':original==byid[a['id']]['chave'],'transferencia_semantica':False})
    return {'versao':1,'origem_sha256':sha,'fonte_narrativa':fonte,'inscricoes':nos,'relacoes_graficas':links,'ocorrencias_parciais':externos,'pistas_usuario':nr.get('pistas_usuario',raizes.get('pistas_usuario','')),'eventos_elegiveis':list(evs.values()),'conceitos_contextuais_distintos':len(contagem),'conceitos_indiscriminados':sorted(c for c,n in contagem.items() if n==len(nos)),'estado':'experimental','aviso':'Contexto de página não localiza palavra. Fotografias distintas não provam fontes independentes. Nenhuma leitura automática.'}


def conectar(pasta):
    db=sqlite3.connect(Path(pasta)/'lexico_evidencial.sqlite3',timeout=10)
    db.execute('PRAGMA journal_mode=WAL')
    db.executescript('CREATE TABLE IF NOT EXISTS analises(id TEXT PRIMARY KEY, dados TEXT NOT NULL); CREATE TABLE IF NOT EXISTS revisoes(seq INTEGER PRIMARY KEY AUTOINCREMENT, chave TEXT NOT NULL, conceito TEXT NOT NULL, decisao TEXT NOT NULL, nota TEXT NOT NULL);')
    return db


def salvar(pasta,r):
    ident=digest(r)
    with closing(conectar(pasta)) as db, db:
        db.execute('INSERT OR IGNORE INTO analises VALUES (?,?)',(ident,json.dumps(r,ensure_ascii=False)))
    return ident


def revisar(pasta,k,conceito,decisao,nota):
    conceito=normal(conceito.strip());nota=nota.strip()
    if decisao not in ('pista','rejeitado','incerto') or not conceito or len(conceito)>100 or not nota or len(nota)>4000:raise ValueError('Informe conceito, decisão e justificativa.')
    with closing(conectar(pasta)) as db,db:
        if not any(k==a['chave'] for (d,) in db.execute('SELECT dados FROM analises') for a in json.loads(d)['inscricoes']):raise ValueError('Inscrição desconhecida')
        db.execute('INSERT INTO revisoes(chave,conceito,decisao,nota) VALUES (?,?,?,?)',(k,conceito,decisao,nota))


def listar(pasta):
    with closing(conectar(pasta)) as db:
        return [(i,json.loads(d)) for i,d in db.execute('SELECT id,dados FROM analises ORDER BY rowid DESC')]


def avaliar(pasta,r):
    with closing(conectar(pasta)) as db:
        rev=db.execute('SELECT seq,chave,conceito,decisao,nota FROM revisoes ORDER BY seq').fetchall()
    out=[]
    for a in r['inscricoes']:
        hist=[dict(seq=i,conceito=c,decisao=d,nota=n) for i,k,c,d,n in rev if k==a['chave']]; ult={v['conceito']:v for v in hist}
        cs={v['conceito']:dict(v) for v in a['conceitos']}
        for c,v in ult.items():
            cs.setdefault(c,{'conceito':c,'evidencias':[],'fontes_independentes_confirmadas':0})
            cs[c]['estado']={'pista':'pista_usuario_nao_confirmada','rejeitado':'rejeitado_usuario','incerto':'incerto_usuario'}[v['decisao']]
        out.append(dict(a,conceitos=list(cs.values()),historico=hist,significado=None,pronuncia=None))
    return dict(r,inscricoes=out)


def investigar_corpus(corpus, ancoras, cancelar=lambda:False):
    """Pistas semânticas localizadas, com busca de sequências sem atravessar lacunas.

    A fonte é a referência declarada pelo usuário, não uma confirmação de leitura.
    Não escreve no léxico revisado nem promove uma hipótese a tradução.
    """
    if not isinstance(ancoras,list) or len(ancoras)>500:
        raise ValueError('Esperada lista de até 500 âncoras')
    if cancelar():return dict(estado='pausado')
    if not ancoras:return dict(estado='aguarda_evidencia',motivo='Nenhuma pista semântica localizada elegível',ancoras_recebidas=0,ancoras_aceitas=0,rejeitadas=[],sequencias_ancoradas=0,interpretacoes_concorrentes=0,hipoteses=[],traducoes_confirmadas=0)
    indice=defaultdict(list); linhas=[]
    for l in corpus['linhas']:
        if cancelar():return dict(estado='pausado')
        ts=l['tokens'];bs=l['caixas']
        if len(ts)!=len(bs):raise ValueError('Caixas e unidades incompatíveis')
        sha=l['captura'].split(':')[1]
        for i,b in enumerate(bs):
            if b is not None and ts[i] is not None:
                indice[chave(sha,b)].append((l,i))
        linhas.append((sha,l))
    hipoteses=defaultdict(list);rejeitadas=[];vistos=set()
    for n,a in enumerate(ancoras):
        if cancelar():return dict(estado='pausado')
        try:
            if not isinstance(a,dict):raise ValueError('Registro inválido')
            sha=a['sha256'];cs=a['caixas'];conceito=normal(a['conceito'].strip());fonte=a['fonte'].strip()
            if not conceito or len(conceito)>160 or not fonte or len(fonte)>1000:raise ValueError('Conceito ou fonte inválida')
            if not isinstance(cs,list) or not 1<=len(cs)<=8:raise ValueError('Marque de 1 a 8 caixas contíguas')
            if a.get('revisado_usuario') is not True:raise ValueError('Pista localizada ainda não revisada pelo usuário')
            ids=[chave(sha,b) for b in cs]
            if len(set(ids))!=len(ids):raise ValueError('Caixa repetida')
            locais=[indice.get(k,[]) for k in ids]
            if any(len(x)!=1 for x in locais):raise ValueError('Caixa ausente, ambígua ou sem grupo gráfico')
            l,i=locais[0][0];ordem=sorted(x[0][1] for x in locais)
            if any(x[0][0]['id']!=l['id'] for x in locais) or ordem!=list(range(ordem[0],ordem[0]+len(ids))):raise ValueError('Caixas não contíguas na mesma linha')
            i=ordem[0];seq=tuple(l['tokens'][i:i+len(ids)])
            if None in seq:raise ValueError('Lacuna na inscrição')
            ident=digest([sha,sorted(ids),conceito,fonte])
            if ident in vistos:continue
            vistos.add(ident)
            hipoteses[seq].append(dict(id=ident,conceito=conceito,fonte=fonte,sha256=sha,linha=l['id'],face_candidata=l['face_candidata'],caixas=l['caixas'][i:i+len(seq)],estado='pista_usuario_nao_confirmada'))
        except (KeyError,ValueError,TypeError,AttributeError) as e:
            rejeitadas.append(dict(indice=n,motivo=str(e)))
    por_primeiro=defaultdict(list)
    for k in hipoteses:por_primeiro[k[0]].append(k)
    origens={k:{a['face_candidata'] for a in hs} for k,hs in hipoteses.items()}
    achados=defaultdict(list);totais=Counter();grupos=defaultdict(set)
    for sha,l in linhas:
        if cancelar():return dict(estado='pausado')
        for i,t in enumerate(l['tokens']):
            for k in por_primeiro.get(t,()):
                if tuple(l['tokens'][i:i+len(k)])!=k:continue
                caixas=l['caixas'][i:i+len(k)]
                if any(b is None for b in caixas):continue
                # Não usar outras fotos da mesma face candidata como novas evidências.
                if l['face_candidata'] in origens[k]:continue
                totais[k]+=1;grupos[k].add(l['face_candidata'])
                if len(achados[k])<30:
                    achados[k].append(dict(sha256=sha,face_candidata=l['face_candidata'],linha=l['id'],caixas=caixas,rotulos=l.get('rotulos',[]),estado='correspondencia_grafica_nao_semantica'))
    rows=[]
    for k,hs in sorted(hipoteses.items()):
        conceitos=sorted({a['conceito'] for a in hs})
        rows.append(dict(sequencia=list(k),conceitos_candidatos=conceitos,ancoras=hs,
            interpretacoes_concorrentes=len(conceitos)>1,ocorrencias_em_outros_grupos=totais[k],
            grupos_candidatos_distintos=len(grupos[k]),ocorrencias=achados[k],
            ocorrencias_omitidas=max(0,totais[k]-len(achados[k])),significado=None,confirmado=False))
    return dict(estado='executado_exploratorio' if rows else 'aguarda_evidencia',
        motivo=None if rows else 'Nenhuma pista semântica localizada elegível',
        ancoras_recebidas=len(ancoras),ancoras_aceitas=len(vistos),rejeitadas=rejeitadas,
        sequencias_ancoradas=len(rows),interpretacoes_concorrentes=sum(x['interpretacoes_concorrentes'] for x in rows),
        hipoteses=rows,traducoes_confirmadas=0,
        aviso='Pistas localizadas são declarações do usuário, não traduções confirmadas. Correspondência de sequência não transfere significado. Orientação espacial não validada; grupos candidatos podem representar a mesma face física.')
