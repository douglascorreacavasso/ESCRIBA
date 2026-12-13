"""Ciclo linguístico local, com lacunas explícitas e tarefas retomáveis."""
import hashlib,json,math,random,sqlite3,re
from pathlib import Path
from collections import Counter,defaultdict
from contextlib import closing
from .retroativo import gravar
from .correlacao_textual import caixa
from .investigacao import entropia,condicional
from .lingua import perfil,texto_linhas,referencias_embutidas,comparar_amostras
from .validacao_transcricao import preparar,separar
from .decifracao_faces import decifrar
from .ia_planejador import escolher
from .gramatica import analisar_unidades,investigar_raizes
from .segmentacao_concorrente import investigar_corpus
from .texto_prioritario import VERSAO as V_TEXTO
from .lexico_evidencial import investigar_corpus as investigar_lexico
from .leitura_experimental import investigar as investigar_leitura, VERSAO as V_LEITURA

VERSAO=1
def load(p):return json.loads(p.read_text(encoding='utf8'))
def hashfile(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def canon(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(canon(x).encode()).hexdigest()

def corpus(rr,prior,registros,cancelar=lambda:False):
    grupos={g['referencia']['sha256']:g for g in rr['grupos']}
    donos={}
    for g in prior['grupos']:
        for m in g['membros']:
            k=(m['captura'],caixa(m['caixa']))
            if k in donos and donos[k]!=g['id']:raise ValueError('Glifo candidato em grupos conflitantes')
            donos[k]=g['id']
    linhas=[];total=0;ignoradas=0
    for ident,r in sorted(registros.items()):
        if cancelar():return None
        h=ident.split(':')[1]
        g=grupos.get(h)
        if g is None:continue
        fs=[caixa(x['caixa']) for x in r['candidatos'] if x['tipo']=='texto'];fs=sorted(set(x for x in fs if x))
        # Inclui todos os componentes candidatos, inclusive os que não receberam descritor.
        # Assim uma lacuna detectada não vira uma falsa adjacência.
        by=defaultdict(list)
        for b in sorted(set(caixa(x['caixa']) for x in r['candidatos'] if x['tipo']=='indefinido')-{None}):
            x,y=(b[0]+b[2])/2,(b[1]+b[3])/2
            opts=[l for l in fs if l[0]<=x<=l[2] and l[1]<=y<=l[3] and b[3]-b[1]<=1.25*(l[3]-l[1])]
            if not opts:continue
            l=min(opts,key=lambda l:((l[2]-l[0])*(l[3]-l[1]),l))
            by[l].append((b,donos.get((ident,b))))
        for l,items in sorted(by.items()):
            items.sort(key=lambda x:(x[0][0]+x[0][2],x[0][1]))
            if len(items)<2:ignoradas+=1;continue
            tokens=[];boxes=[];prev=None
            for b,k in items:
                if prev is not None:
                    gap=b[0]-prev[2]
                    if gap>1.5*max(b[2]-b[0],prev[2]-prev[0]) or gap<-.2*min(b[2]-b[0],prev[2]-prev[0]):
                        tokens.append(None);boxes.append(None)
                tokens.append(k);boxes.append(list(b));prev=b
            total+=len(items)
            linhas.append(dict(id=digest([ident,l])[:20],captura=ident,face_candidata=g['id'],rotulos=g.get('rotulos_candidatos',[]),faixa=list(l),tokens=tokens,caixas=boxes,ordem_validada=False))
    return dict(linhas=linhas,componentes=total,linhas_curtas_excluidas=ignoradas,estado='provisorio',aviso='Componentes graficos e faixas candidatas; null representa lacuna ou sobreposicao. Ordem espacial esquerda-direita nao e ordem linguistica comprovada.')

def segmentos(linhas):
    for l in linhas:
        seq=[]
        for t in l['tokens']+[None]:
            if t is None:
                if seq:yield l,seq
                seq=[]
            else:seq.append(t)

def frequencias(c):
    seq=list(segmentos(c['linhas']))
    cnt=Counter(t for _,s in seq for t in s)
    suporte=defaultdict(set);pos=defaultdict(Counter);gram=defaultdict(set);oc=Counter()
    for l,s in seq:
        for t in s:suporte[t].add(l['face_candidata'])
        # Os extremos são da sequência observada, não necessariamente da palavra.
        pos[s[0]]['inicio']+=1;pos[s[-1]]['fim']+=1
        for n in range(2,5):
            for i in range(len(s)-n+1):
                k=tuple(s[i:i+n]);gram[k].add(l['face_candidata']);oc[k]+=1
    return dict(estado='executado_exploratorio',unidades=sum(cnt.values()),tipos=len(cnt),entropia=entropia(cnt),
      grupos=[dict(id=t,n=n,faces_candidatas=len(suporte[t]),extremos=dict(pos[t])) for t,n in cnt.most_common()],
      motivos=[dict(seq=list(k),ocorrencias=oc[k],faces_candidatas=len(gram[k])) for k in sorted(gram,key=lambda k:(-len(gram[k]),-oc[k],k)) if len(gram[k])>=2],
      aviso='Frequencia de grupos graficos, nao inventario fonetico; faces candidatas podem repetir a mesma face real.')

def estrutura(c,cancelar):
    ss=[s for _,s in segmentos(c['linhas']) if len(s)>=2]
    # Limite determinístico de trabalho por rodada, explicitado no relatório.
    rng=random.Random(42);rng.shuffle(ss);total=len(ss);ss=ss[:4000]
    n=sum(len(s)-1 for s in ss)
    if n<30:return dict(estado='aguarda_evidencia',motivo='Menos de 30 pares contiguos candidatos',pares=n)
    obs=condicional(ss);null=[]
    for _ in range(99):
        if cancelar():return dict(estado='pausado')
        shuffled=[s[:] for s in ss]
        for s in shuffled:rng.shuffle(s)
        null.append(condicional(shuffled))
    return dict(estado='executado_exploratorio',pares=n,segmentos=len(ss),segmentos_disponiveis=total,entropia_condicional=obs,
       controle_media=sum(null)/len(null),p_exploratorio=(1+sum(x<=obs+1e-9 for x in null))/100,permutacoes=99,
       direcao='indeterminada',aviso='Permutacoes dentro dos segmentos preservam frequencia e comprimento. Dependencia grafica nao identifica idioma; amostra nao canonica, p nao e prova linguistica.')

def contextos(c,ancoras=(),cancelar=lambda:False):
    # Temas da página são pistas, não rótulos de palavras.
    temas={'12':'divindade equivalente ao Sol','21':'sete sementes e males; traicao no final','27':'portal','58':'alquimia','68':'projecao mental','81':'mundos','82':'holograma solido','85':'processador','88':'pontos dos dedos'}
    docs=defaultdict(set);por_rotulo=defaultdict(set);contagem=Counter();evid=defaultdict(list)
    rotulos_disponiveis=set()
    for l in c['linhas']:
        if cancelar():return dict(estado='pausado')
        labels=set(l['rotulos'])&temas.keys()
        rotulos_disponiveis.update(labels)
        ts=l['tokens']
        for i in range(len(ts)-1):
            k=tuple(ts[i:i+2])
            if None in k:continue
            docs[k].add(l['face_candidata'])
            if len(labels)!=1:continue
            label=next(iter(labels))
            por_rotulo[k].add(label);contagem[k]+=1
            if len(evid[k])<5:
                evid[k].append(dict(rotulo=label,face_candidata=l['face_candidata'],linha=l['id'],captura=l['captura'],caixas=l['caixas'][i:i+2]))
    rows=[dict(seq=list(k),rotulos=sorted(v),ocorrencias=contagem[k],temas=[temas[x] for x in sorted(v)],significado=None) for k,v in por_rotulo.items() if len(v)>=2]
    rows.sort(key=lambda x:(-len(x['rotulos']),-x['ocorrencias'],x['seq']))
    # Fila de revisão: prioriza padrões de páginas temáticas que podem ser procurados
    # em outros grupos candidatos, sem atribuir-lhes automaticamente um conceito.
    ks=[k for k in por_rotulo if len(docs[k])>=2]
    ks.sort(key=lambda k:(len(por_rotulo[k]),-len(docs[k]),-contagem[k],k))
    fila=[dict(seq=list(k),rotulos=sorted(por_rotulo[k]),temas=[temas[x] for x in sorted(por_rotulo[k])],grupos_candidatos=len(docs[k]),evidencias=evid[k],significado=None) for k in ks[:200]]
    lex=investigar_lexico(c,list(ancoras),cancelar)
    if cancelar() or lex.get('estado')=='pausado':return dict(estado='pausado')
    return dict(estado='executado_exploratorio',rotulos_contextuais_disponiveis=sorted(rotulos_disponiveis),contrastes=rows,fila_revisao_semantica=fila,candidatos_revisao_total=len(ks),lexico_localizado=lex,
       aviso='Temas são pistas de página; rótulos observados não são faces validadas. Nenhuma palavra é localizada semanticamente pelo tema.')

def unidades(c,limiar):
    # Não atravessar lacunas, sobreposições nem limites detectados.
    for l in c['linhas']:
        buf=[];ids=[];prev=None;n=0
        for i,(t,b) in enumerate(zip(l['tokens'],l['caixas'])):
            corte=t is None or b is None
            if not corte and prev is not None:
                gap=b[0]-prev[2]
                corte=gap>limiar*max(b[2]-b[0],prev[2]-prev[0]) or gap<0
            if corte and buf:
                yield l['face_candidata'],(l['id'],n),tuple(buf),tuple(ids)
                n+=1;buf=[];ids=[]
            if t is None or b is None:prev=None;continue
            buf.append(t);ids.append(str(i));prev=b
        if buf:yield l['face_candidata'],(l['id'],n),tuple(buf),tuple(ids)

def gramatica_provisoria(c,cancelar):
    faces=sorted({l['face_candidata'] for l in c['linhas']},key=lambda x:digest(x))
    if len(faces)<3:return dict(estado='aguarda_evidencia',motivo='Menos de tres grupos candidatos para particao')
    reserva=set(faces[::5]);cenarios=[]
    for limiar in (.35,.65,1.0):
        rows=list(unidades(c,limiar))
        treino=[r for r in rows if r[0] not in reserva]
        teste=[r for r in rows if r[0] in reserva]
        if not treino or not teste:continue
        for direcao in ('registrada','inversa'):
            if cancelar():return dict(estado='pausado')
            g=analisar_unidades(treino,direcao,suporte=2,limite=100)
            seq=lambda r:r[2] if direcao=='registrada' else r[2][::-1]
            bases=defaultdict(set)
            for row in treino:
                v=seq(row)
                for n in range(1,min(3,len(v)-1)+1):
                    bases[('prefixo',v[:n])].add(v[n:])
                    bases[('sufixo',v[-n:])].add(v[:-n])
            # Avalia afixos escolhidos exclusivamente no treino em bases inéditas.
            evid=[]
            for a in g['afixos_candidatos']:
                side=a['tipo'];k=tuple(a['grupos']);novas=set();grupos=set();oc=0
                for row in teste:
                    v=seq(row);n=len(k)
                    if len(v)<=n:continue
                    p,b=(v[:n],v[n:]) if side=='prefixo' else (v[-n:],v[:-n])
                    if p==k and b not in bases[(side,k)]:
                        novas.add(b);grupos.add(row[0]);oc+=1
                evid.append(dict(tipo=side,grupos=list(k),bases_novas=len(novas),grupos_reservados=len(grupos),ocorrencias=oc))
            cenarios.append(dict(limiar_gap=limiar,direcao=direcao,unidades_treino=len(treino),unidades_reserva=len(teste),gramatica=g,teste_afixos=evid))
    # Raízes internas: cenário fixado antes de observar a reserva; não selecionar por desempenho.
    rows=list(unidades(c,.65))
    raizes=investigar_raizes([r for r in rows if r[0] not in reserva],[r for r in rows if r[0] in reserva],cancelar)
    if cancelar() or raizes.get('estado')=='pausado':return dict(estado='pausado')
    return dict(raizes_distribucionais=raizes,estado='executado_exploratorio' if cenarios else 'aguarda_evidencia',grupos_treino=sorted(set(faces)-reserva),grupos_reserva=sorted(reserva),cenarios=cenarios,melhor_direcao=None,
      aviso='Segmentos por espaco, nao palavras. Reserva por grupo candidato, sem garantia de independencia fisica. Afixos em bases novas sao evidencia exploratoria; nao definem morfemas, direcao ou traducao. Cenarios nao selecionados pelo conjunto reservado.')

def referencias(base):
    # Corpus de referência fornecido localmente com metadados explícitos.
    p=base/'REFERENCIAS_LINGUISTICAS'
    for f in sorted(p.glob('*.json')):
        if f.stat().st_size>100000:continue
        try:
            m=load(f)
            if not all(isinstance(m.get(k),str) and m[k].strip() for k in ('idioma','escrita','fonte','licenca','arquivo')):continue
            q=(p/m['arquivo']).resolve()
            if not q.is_relative_to(p.resolve()) or not q.is_file() or q.stat().st_size>2_000_000:continue
            yield m,q.read_text(encoding='utf-8-sig'),hashfile(q)
        except (ValueError,OSError,TypeError):continue

def validacao(base,c,refs,cancelar):
    p=base/'TRANSCRICAO_REVISADA.json'
    ss=[s for _,s in segmentos(c['linhas'])]
    tipologia=comparar_amostras(ss,refs[:32],cancelar)
    if cancelar():return dict(estado='pausado')
    tipologia['referencias_disponiveis']=len(refs)
    tipologia['referencias_no_orcamento']=min(32,len(refs))
    # Campo legado preservado como vista do resultado único, sem uma segunda comparação.
    comparacao_provisoria=[dict(idioma=x['idioma'],escrita=x['escrita'],sha256=x['sha256'],distancia_perfil=x['distancia_mediana'],estado='perfil_grafico_nao_identificacao') for x in tipologia.get('comparacoes',[]) if x['estado']=='comparado']
    if not p.is_file():return dict(estado='aguarda_evidencia',motivo='Sem transcricao com glifos, faces e ordem revisados; substituicao nao executada.',comparacoes_provisorias=comparacao_provisoria,tipologia=tipologia,referencias_disponiveis=len(refs))
    try:
        can=preparar(load(p));div=separar(can)
    except (ValueError,KeyError,TypeError) as e:return dict(estado='aguarda_evidencia',motivo=str(e),tipologia=tipologia)
    if not refs:return dict(estado='aguarda_evidencia',motivo='Nenhum corpus linguistico de referencia local com fonte/licenca.',tipologia=tipologia)
    comparacoes=[];tests=[]
    # Um máximo explícito por rodada; não usa dados reservados na otimização.
    q=perfil(div['treino'])
    for meta,txt,h in refs[:8]:
        if cancelar():return dict(estado='pausado')
        try:
            v=perfil(texto_linhas(txt))
            comparacoes.append(dict(idioma=meta['idioma'],escrita=meta['escrita'],sha256=h,distancia_perfil=sum(abs(a-b) for a,b in zip(q['faixas'],v['faixas']))/2))
            d=decifrar(can['faces'],div['faces_validacao'],txt,passos=1000,semente=42)
            tests.append(dict(idioma=meta['idioma'],sha256=h,resultado=d,estado='hipotese_monoalfabetica'))
        except ValueError as e:tests.append(dict(idioma=meta['idioma'],sha256=h,estado='incompativel_ou_insuficiente',motivo=str(e)))
    return dict(estado='executado_exploratorio',comparacoes_provisorias=comparacao_provisoria,tipologia=tipologia,comparacoes=comparacoes,testes=tests,referencias_disponiveis=len(refs),referencias_testadas=min(8,len(refs)),aviso='Comparacao de perfil e hipotese de substituicao apenas; nao confirma idioma. Resultados nao promovidos a dicionario.')

def executar(base,out,cancelar=lambda:False,progresso=lambda s:None):
    base=Path(base);out=Path(out)
    paths=[out/n for n in ('RECONCILIACAO_FACES.json','TEXTOS_PRIORITARIOS.json','texto_prioritario.sqlite3','checkpoint.sqlite3')]
    if not all(p.is_file() for p in paths):return dict(estado='aguarda_evidencia',motivo='Aprofundamento textual ainda nao disponivel.')
    rr,prior=map(load,paths[:2])
    if prior.get('estado')!='concluido_com_revisao':return dict(estado='aguarda_evidencia',motivo='Fase textual incompleta.')
    registros={}
    with closing(sqlite3.connect(paths[3])) as old,closing(sqlite3.connect(paths[2])) as db:
        for g in rr['grupos']:
            if cancelar():return dict(estado='pausado')
            ident='1:'+g['referencia']['sha256']+':imagem'
            row=old.execute('SELECT resultado FROM tarefas WHERE id=?',(ident,)).fetchone()
            if not row:continue
            key=f'{V_TEXTO}:{ident}:'+hashlib.sha256(row[0].encode()).hexdigest()
            r=db.execute('SELECT resultado FROM extracao WHERE chave=?',(key,)).fetchone()
            if r:registros[ident]=json.loads(r[0])
    c=corpus(rr,prior,registros,cancelar)
    if c is None:return dict(estado='pausado')
    gravar(out/'CORPUS_PROVISORIO.json',c)
    locais=list(referencias(base));embutidas=list(referencias_embutidas());rev=base/'TRANSCRICAO_REVISADA.json'
    refs=[];vistos=set()
    for m,t,h in locais+embutidas:
        if h not in vistos:refs.append((m,t,h));vistos.add(h)
    key=digest([VERSAO,c,[(m,h) for m,_,h in locais],hashfile(rev) if rev.is_file() else None])
    # As etapas anteriores não dependem da biblioteca incorporada; manter seus checkpoints.
    chave_validacao=digest([key,'validacao-3',V_LEITURA,[(m,h) for m,_,h in refs],
        [prior.get('variantes_caligraficas',{}).get('propostas',[]),
         prior.get('recuperacao_descritores',{}).get('itens',[]),prior.get('segmentacao_grafica',{}).get('itens',[])]])
    arq_ancoras=base/'ANCORAS_SEMANTICAS.json'
    ancoras=[];erro_ancoras=None
    if arq_ancoras.is_file():
        try:
            if arq_ancoras.stat().st_size>2_000_000:raise ValueError('Âncoras excedem 2 MB')
            ancoras=load(arq_ancoras)
            if not isinstance(ancoras,list) or len(ancoras)>500:raise ValueError('Esperada lista de até 500 âncoras')
        except (ValueError,OSError) as e:erro_ancoras=str(e);ancoras=[]
    def tarefa_contextos():
        if erro_ancoras:return dict(estado='erro',motivo=erro_ancoras)
        return contextos(c,ancoras,cancelar)
    def tarefa_validacao():
        r=validacao(base,c,refs,cancelar)
        if cancelar() or r.get('estado')=='pausado':return dict(estado='pausado')
        exp=investigar_leitura(c,prior,refs,cancelar,progresso)
        if cancelar() or exp.get('estado')=='pausado':return dict(estado='pausado')
        r['leitura_experimental']=exp
        return r
    def chave_etapa(a):
        if a=='validacao':return chave_validacao
        if a=='gramatica':return digest([key,'gramatica-2'])
        if a=='contextos':return digest([key,'contextos-2',ancoras,erro_ancoras])
        return key
    tasks={'frequencias':lambda:frequencias(c),'estrutura':lambda:estrutura(c,cancelar),'contextos':tarefa_contextos,'gramatica':lambda:gramatica_provisoria(c,cancelar),'segmentacao':lambda:investigar_corpus(c,cancelar,progresso),'validacao':tarefa_validacao}
    feitos={};decisoes=[];cache=0
    with closing(sqlite3.connect(out/'linguistica.sqlite3',timeout=30)) as db:
        db.execute('PRAGMA journal_mode=WAL')
        db.execute('CREATE TABLE IF NOT EXISTS etapas(chave TEXT,tarefa TEXT,r TEXT,PRIMARY KEY(chave,tarefa))')
        while len(feitos)<len(tasks) and not cancelar():
            pendentes=[a for a in tasks if a not in feitos]
            # Aproveitar resultados antes de consultar o modelo.
            for a in pendentes[:]:
                row=db.execute('SELECT r FROM etapas WHERE chave=? AND tarefa=?',(chave_etapa(a),a)).fetchone()
                if row:feitos[a]=json.loads(row[0]);pendentes.remove(a);cache+=1
            if not pendentes:break
            a,d=escolher(pendentes,{'linhas':len(c['linhas']),'componentes':c['componentes'],'concluidas':list(feitos)},cancelar)
            if cancelar():break
            decisoes.append(d);progresso('Linguistica: '+a)
            try:r=tasks[a]()
            except Exception as e:r=dict(estado='erro',motivo=str(e))
            if r.get('estado')=='pausado' or cancelar():break
            if r.get('estado')!='erro':
                with db:db.execute('INSERT OR REPLACE INTO etapas VALUES(?,?,?)',(chave_etapa(a),a,canon(r)))
            feitos[a]=r
    pendencias=[dict(tarefa=a,motivo=r.get('motivo',r['estado'])) for a,r in feitos.items() if r['estado'] in ('aguarda_evidencia','erro')]
    lex=feitos.get('contextos',{}).get('lexico_localizado',{})
    if lex.get('estado')=='aguarda_evidencia':pendencias.append(dict(tarefa='lexico_localizado',motivo=lex['motivo']))
    cobertura=dict(componentes=c['componentes'],tokens_identificados=sum(t is not None for l in c['linhas'] for t in l['tokens']),lacunas=sum(t is None for l in c['linhas'] for t in l['tokens']),grupos_com_linhas=len({l['face_candidata'] for l in c['linhas']}))
    cobertura['componentes_sem_grupo']=sum(t is None and b is not None for l in c['linhas'] for t,b in zip(l['tokens'],l['caixas']))
    cobertura['quebras_espaciais']=sum(b is None for l in c['linhas'] for b in l['caixas'])
    cobertura['percentual_agrupado']=round(100*cobertura['tokens_identificados']/max(1,c['componentes']),2)
    result=dict(versao=VERSAO,cobertura=cobertura,referencias_locais=len(locais),referencias_embutidas=len(embutidas),referencias_unicas=len(refs),estado='pausado' if cancelar() else 'fila_linguistica_com_pendencias' if pendencias else 'fila_linguistica_esgotada',linhas_provisorias=len(c['linhas']),componentes=c['componentes'],etapas=feitos,retomadas=cache,planejador=decisoes,pendencias=pendencias,nao_executadas=[a for a in tasks if a not in feitos],traducoes_confirmadas=0,aviso='Fim da fila implementada, nao fim da decifracao. A estatistica de formas nao estabelece significado. Novos dados invalidam o checkpoint por hash.')
    gravar(out/'RELATORIO_LINGUISTICO.json',result)
    return result
