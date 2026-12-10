"""Vocabulário de contexto em português. Não é dicionário de glifos.
Correspondências lexicais, escopo conservador e conectores explícitos, com origem.
"""
import re, sqlite3, json, hashlib, uuid, unicodedata
from pathlib import Path
from contextlib import closing
from .laboratorio import save

# Formas finitas, não prefixos: 'material' não é morte.
BASE={
 'invasao':'invasão|invadiram|invadiu|invasões',
 'ataque':'ataque|ataques|atacou|atacaram|agressão|agrediu|guerra',
 'rejeicao':'rejeição|rejeitou|repudiou|não gostar|não gostava|culpá-lo|culparam',
 'roubo':'roubo|roubou|roubar|roubá-lo|roubando|furto|furtou|furtar|subtraiu',
 'traicao':'traição|traiu|traíram|deslealdade|desleal',
 'morte':'morte|mortes|matou|matar|assassinou|assassinato|foi morto|foi morta|morreu',
 'perda':'perda|perdeu|ruína|arruinou',
 'amor':'amor|amava|amavam|amou',
 'desejo':'desejo|desejou|gostaria|queria|cobiça|ganância',
 'riqueza':'riqueza|fortuna|patrimônio|ouro|dinheiro|cofre|bens',
 'tempestade':'tempestade|chuva',
 'medo':'medo|temor|temia|receio',
 'tristeza':'tristeza|triste|pesar',
 'energia':'energia|energias', 'luz':'luz|luminosidade',
 'frequencia':'frequência|frequências', 'quimica':'química|químico',
 'projecao':'projeção|projetar', 'conexao':'conexão|conexões|ligação',
}
def normal(s):return ''.join(c for c in unicodedata.normalize('NFD',s.casefold()) if unicodedata.category(c)!='Mn')
def tokens(s):
    # Inclui marcas combinantes internas, sem transformar offsets originais.
    return [(normal(m.group()),m.start(),m.end()) for m in re.finditer(r'(?:[^\W\d_][\u0300-\u036f]*)+',s,re.UNICODE)]
def forma(s):return ' '.join(x[0] for x in tokens(s))
def banco(pasta):
    db=sqlite3.connect(Path(pasta)/'conceitos_contextuais.sqlite3',timeout=10)
    db.execute('CREATE TABLE IF NOT EXISTS revisoes(seq INTEGER PRIMARY KEY, termo TEXT NOT NULL, conceito TEXT NOT NULL, decisao TEXT NOT NULL, justificativa TEXT NOT NULL)')
    return db

def revisar(pasta,termo,conceito,decisao,justificativa):
    t,c=forma(termo),forma(conceito); j=justificativa.strip()
    if not t or not c or len(t)>120 or len(c)>100 or len(t.split())>8 or not j or len(j)>2000 or decisao not in ('propor','rejeitar'):
        raise ValueError('Termo, conceito, decisão ou justificativa inválidos.')
    with closing(banco(pasta)) as db, db:
        db.execute('INSERT INTO revisoes(termo,conceito,decisao,justificativa) VALUES (?,?,?,?)',(t,c,decisao,j))

def catalogo(pasta=None):
    ativos={}
    for c,ss in BASE.items():
        for s in ss.split('|'):ativos.setdefault(forma(s),{})[c]={'origem':'regra_base','conceito':c}
    hist=[]
    if pasta is not None:
        with closing(banco(pasta)) as db:
            for seq,t,c,d,j in db.execute('SELECT seq,termo,conceito,decisao,justificativa FROM revisoes ORDER BY seq'):
                hist.append(dict(seq=seq,termo=t,conceito=c,decisao=d,justificativa=j))
                a=ativos.setdefault(t,{})
                if d=='rejeitar':a.pop(c,None)
                else:a[c]=dict(origem='pista_usuario',conceito=c,revisao=seq,justificativa=j)
    return ativos,hist

# Prioriza escopo incerto sobre assertividade; não interpreta correferência.
MARCAS={ 'negado':{'nao','nunca','jamais','nem'},'tentativa':{'tentou','tentaram','tentativa','planejou','pretendia'},
 'incerto':{'talvez','supostamente','possivelmente','teria','teriam','poderia','se'},
 'relatado':{'disse','alegou','acusou','suspeitou','afirmou','contou'}}
CONSEQUENCIA=('por isso','por esse motivo','em consequência','consequentemente','devido a isso')

def analisar_evento(e,ativos):
    s=e['texto']; off,end=e['intervalo']
    if not isinstance(s,str) or not isinstance(off,int) or off<0 or end-off!=len(s):raise ValueError('Intervalo inválido')
    ts=tokens(s); vals=[x[0] for x in ts]; encontrados=[]; i=0
    while i<len(ts):
        match=None
        for n in range(min(8,len(ts)-i),0,-1):
            k=' '.join(vals[i:i+n]); a,b=ts[i][1],ts[i+n-1][2]
            if not ativos.get(k):continue
            # Não combinar palavras de frases/cláusulas distintas.
            if re.search(r'[.!?;,:\n]',s[a:b]):continue
            match=(n,k,a,b);break
        if match is None:i+=1;continue
        n,k,a,b=match
        marcas={m for j,v in enumerate(vals) if not i<=j<i+n for m,vs in MARCAS.items() if v in vs}
        if 'pelas mortes' in normal(s) and k=='mortes':marcas.add('referencia_contextual')
        if '?' in s or '"' in s or '“' in s:marcas.add('incerto')
        estado='mencao_contextual' if not marcas else 'escopo_revisar'
        candidatos=list(ativos[k].values()); amb=len(candidatos)>1
        encontrados.append(dict(texto=s[a:b],intervalo=[off+a,off+b],termo=k,candidatos=candidatos,
          estado='ambiguo' if amb else estado,marcadores=sorted(marcas),significado_glifo=None))
        i+=n
    return dict(evento=e['id'],fase=e.get('fase'),mencoes=encontrados,conceitos_anteriores=e.get('conceitos',[]),
                significado=None,pronuncia=None)

def investigar(eventos,texto=None,pasta=None):
    ativos,hist=catalogo(pasta); es=sorted(eventos,key=lambda e:e['intervalo'][0]); vistos=set(); perfis=[]; prev=None; ligacoes=[]
    for e in es:
        a,b=e['intervalo']; eid=e['id']
        if eid in vistos or (prev is not None and a<prev['intervalo'][1]):raise ValueError('Eventos duplicados ou sobrepostos')
        if texto is not None and (a<0 or b>len(texto) or texto[a:b]!=e['texto']):raise ValueError('Trecho não confere com fonte')
        p=analisar_evento(e,ativos)
        if texto is not None and texto[b:b+1]=='?':
            for m in p['mencoes']:
                m['marcadores']=sorted(set(m['marcadores'])|{'incerto'})
                if m['estado']!='ambiguo':m['estado']='escopo_revisar'
        perfis.append(p);vistos.add(eid)
        # Somente conectores no início do evento, com adjacência verificada na fonte.
        if prev is not None and texto is not None and prev.get('fase')==e.get('fase') and not re.search(r'[^\s.!?;,]',texto[prev['intervalo'][1]:a]):
            for con in CONSEQUENCIA:
                tt=tokens(e['texto']); n=len(forma(con).split())
                if ' '.join(x[0] for x in tt[:n])!=forma(con):continue
                if not tt or e['texto'][:tt[0][1]].strip():continue
                escopo=any(v in vs for v,_,_ in tt for vs in MARCAS.values())
                if not escopo and '?' not in e['texto'] and texto[b:b+1]!='?' and texto[prev['intervalo'][1]:prev['intervalo'][1]+1]!='?' and not any(v in vs for v,_,_ in tokens(prev['texto']) for vs in MARCAS.values()):
                    x,y=tt[0][1],tt[n-1][2]
                    ligacoes.append(dict(origem=prev['id'],destino=eid,tipo='consequencia_explicita_candidata',texto=e['texto'][x:y],intervalo=[a+x,a+y],confirmada=False))
                break
        prev=e
    return dict(versao=1,perfis=perfis,relacoes=ligacoes,revisoes_vocabulario=hist,fonte_sha256=hashlib.sha256(texto.encode()).hexdigest() if texto is not None else None,
                significados_confirmados=0,pronuncias_confirmadas=0,aviso='Menções e conectores em português; sinônimos candidatos, não equivalência universal. Escopo conservador, sem correferência. Não transfere conceitos a glifos.')

def analisar_texto(texto,pasta=None):
    if not isinstance(texto,str) or not texto.strip() or len(texto)>100000:raise ValueError('Informe texto de até 100 mil caracteres')
    es=[]
    for m in re.finditer(r'[^.!?;\n]+',texto):
        s=m.group().strip()
        if s:
            a=m.start()+m.group().find(s);es.append(dict(id=f'E{a}',texto=s,intervalo=[a,a+len(s)],fase='indeterminada'))
    return investigar(es,texto,pasta)

def guardar(pasta,r):
    f=Path(pasta)/('conceitos_contextuais_'+uuid.uuid4().hex+'.json');save(f,r);return f
