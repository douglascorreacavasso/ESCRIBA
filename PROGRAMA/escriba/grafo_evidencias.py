"""Grafo de evidências da investigação atual, sem propagação de certezas."""
import json,re
from collections import Counter,defaultdict
from pathlib import Path
from .livro_digital import digest
from .correlacao_textual import caixa
from .retroativo import gravar

VERSAO=3
NOME='GRAFO_EVIDENCIAS.json'
# Apenas relatórios produzidos/retomados na execução atual.
FONTES={'texto_prioritario':'TEXTOS_PRIORITARIOS.json','leitura_multivista':'LEITURA_MULTIVISTA.json',
    'familias_experimentais':'FAMILIAS_EXPERIMENTAIS.json','referencias_graficas':'COMPARACAO_GRAFICA_EXTERNA.json',
    'pistas_contextuais':'PISTAS_CONTEXTUAIS.json','gramatica_concorrente':'GRAMATICA_CONCORRENTE.json',
    'hipoteses_escrita':'HIPOTESES_ESCRITA.json'}
LIMITE_FILA=200
SHA=re.compile(r'[a-f0-9]{64}\Z')

def caixa_segura(b):
    try:return caixa(b)
    except (TypeError,ValueError,OverflowError):return None

def construir(rr,c,rel,cancelar=lambda:False,progresso=lambda s:None):
    nodes={};edges=set();rec=Counter();fila=defaultdict(list)
    loc=defaultdict(list);byid=defaultdict(list);linhas={};props=defaultdict(lambda:defaultdict(set))
    def no(tipo,k,**attrs):
        i=tipo+':'+digest(k)[:32]
        if i not in nodes:nodes[i]=dict(id=i,tipo=tipo,**attrs)
        return i
    def link(a,b,t,fonte):
        if a in nodes and b in nodes:edges.add((a,b,t,fonte))
        else:rec['aresta_sem_no']+=1
    def tarefa(tipo,alvo,prioridade,motivo,acao,**kw):
        fila[tipo].append(dict(tipo=tipo,alvo=alvo,prioridade=prioridade,motivo=motivo,acao=acao,**kw))
    faces={};referencias=defaultdict(set);faces_referencia={}
    for g in rr['grupos']:
        if cancelar():return None
        f=g['id'];r=g['referencia'];i=no('face',f,face_candidata=f,confirmada=bool(g.get('face_fisica_confirmada')),rotulos=g.get('rotulos_candidatos',[]))
        faces[f]=i
        h=r['sha256'];referencias[h].add(f);faces_referencia[f]=h
        for papel,rs in [('referencia',[r]),('vista',g.get('vistas',[])),('detalhe',g.get('detalhes',[]))]:
            for v in rs:
                h=v['sha256'];j=no('fotografia',h,sha256=h,arquivo=v.get('arquivo'))
                link(i,j,papel,'reconciliacao')
    # Uma ocorrência pode ser ambígua quando aparece em mais de uma linha.
    linhas_por_chave=Counter((l.get('face_candidata'),l.get('captura'),l.get('id')) for l in c['linhas']
                            if isinstance(l,dict) and all(isinstance(l.get(k),str) for k in ('face_candidata','captura','id')))
    for l in c['linhas']:
        if cancelar():return None
        if not isinstance(l,dict) or not all(isinstance(l.get(k),str) and l[k] for k in ('face_candidata','captura','id')):
            rec['linha_invalida']+=1;continue
        f=l['face_candidata'];cap=l['captura'];sha=cap.split(':')
        if f not in faces or len(sha)!=3 or sha[0]!='1' or sha[2]!='imagem' or not SHA.fullmatch(sha[1]):
            rec['linha_sem_proveniencia']+=1;continue
        # O corpus utiliza somente a vista de referência da face candidata.
        # Um SHA compartilhado por mais de uma face nunca prova identidade.
        if faces_referencia[f]!=sha[1] or referencias[sha[1]]!={f}:
            rec['captura_sem_referencia_univoca']+=1;continue
        if linhas_por_chave[(f,cap,l['id'])]!=1:
            rec['linha_duplicada']+=1;continue
        if not isinstance(l.get('tokens'),list) or not isinstance(l.get('caixas'),list) or len(l['tokens'])!=len(l['caixas']):rec['linha_invalida']+=1;continue
        li=no('linha',[f,cap,l['id']],linha=l['id'],captura=cap,face_candidata=f);linhas[li]=l
        link(faces[f],li,'contem_linha','corpus')
        prev=None
        for i,(t,b) in enumerate(zip(l['tokens'],l['caixas'])):
            if b is None:
                prev=None;rec['lacunas_espaciais']+=1;continue
            b=caixa_segura(b)
            if b is None:prev=None;rec['caixa_invalida']+=1;continue
            oid=digest([sha[1],b])[:24]
            o=no('ocorrencia',[li,i],ocorrencia=oid,captura=cap,face_candidata=f,linha=l['id'],indice=i,caixa=list(b),grupo_original=t)
            loc[(cap,b)].append(o);byid[oid].append(o)
            link(li,o,'contem_ocorrencia','corpus')
            if t is not None:
                g=no('grupo',t,grupo=t,confirmado=False);link(o,g,'agrupamento_original','corpus')
            if prev is not None:link(prev,o,'vizinho_registrado','corpus')
            prev=o
    def localizar(cap,b,face=None):
        if b is None:return None
        bs=caixa_segura(b)
        xs=loc.get((cap,bs),[])
        if len(xs)!=1:rec['localizacao_nao_univoca']+=1;return None
        x=xs[0]
        if face is not None and nodes[x]['face_candidata']!=face:
            rec['proveniencia_divergente']+=1;return None
        return x
    def porid(oid,face=None,sha=None):
        xs=byid.get(oid,[])
        if len(xs)!=1:rec['ocorrencia_nao_univoca']+=1;return None
        x=xs[0];r=nodes[x]
        if (face is not None and r['face_candidata']!=face) or (sha is not None and r['captura']!='1:'+sha+':imagem'):
            rec['proveniencia_divergente']+=1;return None
        return x
    prior=rel.get('texto_prioritario',{});fam=rel.get('familias_experimentais',{})
    originais={g['id'] for g in prior.get('grupos',[])}
    for g in originais:no('grupo',g,grupo=g,confirmado=False)
    for motor,rs in [('variantes',prior.get('variantes_caligraficas',{}).get('propostas',[])),
                     ('multivista',rel.get('leitura_multivista',{}).get('propostas',[])),
                     ('descritor_recuperado',fam.get('propostas_grupos_existentes',[]))]:
        for r in rs:
            if cancelar():return None
            o=localizar(r['captura'],r['caixa'],r.get('face_candidata'));g=r.get('grupo_candidato')
            if o is None or r.get('confirmado') is not False or g not in originais or nodes[o]['grupo_original'] is not None:continue
            p=no('hipotese',[motor,o,g],motor=motor,grupo_candidato=g,confirmado=False,significado=None)
            link(o,p,'tem_proposta',motor);link(p,no('grupo',g),'sugere_grupo',motor);props[o][g].add(motor)
    for g in fam.get('descoberta',{}).get('familias',[]):
        if cancelar():return None
        if g.get('confirmado') is not False:continue
        f=no('familia_experimental',g['id'],grupo=g['id'],confirmado=False)
        for r in g['membros']:
            o=localizar(r['captura'],r['caixa'],r.get('face_candidata'))
            if o is not None and nodes[o]['grupo_original'] is None:link(o,f,'membro_candidato','familias_experimentais')
    graf=rel.get('referencias_graficas',{})
    for r in graf.get('estruturas_internas',{}).get('hipoteses',[]):
        if cancelar():return None
        o=porid(r['ocorrencia'],r.get('face_candidata'),r.get('sha256_fonte'))
        if o is None:continue
        for a in r.get('candidatos',[]):
            j=porid(a['ocorrencia'],a.get('face_candidata'),a.get('sha256_fonte'))
            if j is not None:link(o,j,'semelhanca_estrutural_candidata','referencias_graficas')
    comp=graf.get('componentes_reutilizados',{})
    comb=comp.get('combinacoes',{})
    for g in comb.get('familias_treino',[]):
        if cancelar():return None
        f=no('classe_componente',g['id'],classe=g['id'],confirmado=False)
        for r in g['membros']:
            o=porid(r['ocorrencia'],r.get('face_candidata'),r.get('sha256_fonte'))
            if o is None:continue
            p=no('componente',r['id'],caixa_grade=r['caixa_grade'],confirmado=False)
            link(o,p,'parte_candidata','componentes');link(p,f,'classe_candidata','componentes')
    for r in comb.get('padroes',[]):
        if cancelar():return None
        p=no('padrao_composicao',[r['classes'],r['relacao']],relacao=r['relacao'],confirmado=False,faces_reserva=r['faces_reserva'])
        for k in r['classes']:link(p,no('classe_componente',k,classe=k,confirmado=False),'usa_classe','combinacoes')
    for r in comb.get('contextos_componentes',{}).get('padroes',[]):
        if cancelar():return None
        p=no('padrao_contextual',[r['vizinhos'],r['classe']],confirmado=False,faces_reserva=r['faces_reserva'])
        link(p,no('classe_componente',r['classe'],classe=r['classe'],confirmado=False),'usa_classe','contextos')
        for lado,k in zip(('vizinho_esquerdo','vizinho_direito'),r['vizinhos']):
            link(p,no('grupo',k,grupo=k,confirmado=False),lado,'contextos')
    for nome,v in rel.get('pistas_contextuais',{}).get('cenarios',{}).items():
        for t in v.get('temas',[]):
            if cancelar():return None
            p=no('pista_tematica',t['id'],tema=t['tema'],rotulo=t['rotulo'],confirmado=False,origem='relato_contextual')
            for x in t.get('localizacoes',[]):
                if x['face_candidata'] in faces:link(p,faces[x['face_candidata']],'localizacao_candidata','pistas_'+nome)
            if nome=='base' and t['estado']!='fila_contextual':
                tarefa('localizar_pista',p,80,t['estado'],'revisar_rotulo_e_regiao')
            for r in t.get('candidatos',[]):
                s=no('sequencia',r['sequencia'],grupos=r['sequencia'],confirmado=False)
                link(p,s,'concentracao_contextual_nao_semantica','pistas_'+nome)
                for k in r['sequencia']:link(s,no('grupo',k,grupo=k,confirmado=False),'inclui_grupo','pistas_'+nome)
    for r in rel.get('hipoteses_escrita',{}).get('hipoteses',[]):
        i=no('hipotese_escrita',r['id'],hipotese=r['hipotese'],estado=r['estado'],confirmado=False)
        if r['estado'].startswith('aguarda_'):tarefa('referencia_ausente',i,75,r['estado'],'obter_referencia_documentada')
    # Prioridade de revisão, não probabilidade de tradução. Não executar ação
    # externa nem promover hipóteses; filas são limitadas por categoria.
    for i,r in nodes.items():
        if cancelar():return None
        if r['tipo']!='ocorrencia' or r['grupo_original'] is not None:continue
        if len(loc[(r['captura'],tuple(r['caixa']))])!=1:
            tarefa('localizacao_ambigua',i,100,'caixa_repetida','revisar_segmentacao');continue
        gs=props[i]
        if len(gs)>1:tarefa('conflito',i,100,'grupos_candidatos_divergentes','comparar_recortes_e_apoios',grupos=sorted(gs))
        elif len(gs)==1:
            k=next(iter(gs));tarefa('revisar_proposta',i,70+min(10,5*len(gs[k])),'associacao_nao_confirmada','revisar_grupo_candidato',grupo=k,motores=sorted(gs[k]))
        else:tarefa('sem_grupo',i,40,'sem_associacao_candidata','aprofundar_recorte')
    # Prioridade local: preservar distribuição de categorias, sem ocultar excedentes.
    saida=[];contagens={}
    for k,rs in sorted(fila.items()):
        rs.sort(key=lambda r:(-r['prioridade'],r['alvo']))
        contagens[k]=dict(total=len(rs),selecionadas=min(LIMITE_FILA,len(rs)),fora_limite=max(0,len(rs)-LIMITE_FILA))
        saida.extend(rs[:LIMITE_FILA])
    saida.sort(key=lambda r:(-r['prioridade'],r['tipo'],r['alvo']))
    progresso('Grafo integrado — evidências e prioridades consolidadas')
    return dict(versao=VERSAO,estado='executado_exploratorio',nos=sorted(nodes.values(),key=lambda r:r['id']),
        arestas=[dict(origem=a,destino=b,relacao=t,fonte=f) for a,b,t,f in sorted(edges)],
        tipos_nos=dict(Counter(r['tipo'] for r in nodes.values())),recusas=dict(rec),
        prioridades=saida,contagens_fila=contagens,traducoes_confirmadas=0,
        aviso='Grafo de evidências candidatas, não grafo de fatos semânticos. Pontuação heurística de revisão, não confiança. Fila não executa novas buscas sozinha; não altera corpus. Vizinhança registrada não determina direção de leitura. Fontes podem representar a mesma face física.')

def executar(out,rr,c,etapas,cancelar=lambda:False,progresso=lambda s:None):
    if cancelar():return dict(estado='pausado')
    out=Path(out);dest=out/NOME;rel={};ausentes=[]
    for k,n in FONTES.items():
        if cancelar():return dict(estado='pausado')
        if etapas.get(k,{}).get('estado') not in ('concluido_com_revisao','executado_exploratorio','executado_com_pendencias','aguarda_referencias','aguarda_recortes'):
            ausentes.append(k);continue
        p=out/n
        if not p.is_file():ausentes.append(k);continue
        rel[k]=json.loads(p.read_text(encoding='utf8'))
    # Hash apenas dos campos efetivamente consumidos pelo grafo.
    # Telemetria de retomada e tempos dos motores não são evidências.
    # Projetar o resultado determinístico para excluir inclusive telemetria aninhada.
    d=construir(rr,c,rel,cancelar,progresso)
    if d is None or cancelar():return dict(estado='pausado')
    key=digest([VERSAO,d,sorted(rel),ausentes])
    d.update(chave=key,relatorios_usados=[FONTES[k] for k in rel],etapas_ausentes=ausentes)
    if dest.is_file():
        try:
            old=json.loads(dest.read_text(encoding='utf8'))
            # A chave armazenada é um índice, não autenticação do conteúdo.
            # Reusar apenas o artefato derivado inteiro, já recalculado.
            if old==d:return resumo(old,True)
        except (OSError,ValueError):pass
    gravar(dest,d);return resumo(d,False)

def resumo(d,reuso):
    return dict(estado=d['estado'],retomada=reuso,nos=len(d['nos']),arestas=len(d['arestas']),tipos_nos=d['tipos_nos'],
        contagens_fila=d['contagens_fila'],etapas_ausentes=d['etapas_ausentes'],traducoes_confirmadas=0)
