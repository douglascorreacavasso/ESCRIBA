"""Auditoria intergrafos do mesmo livro. Não une alfabetos nem propaga significados."""
from collections import defaultdict
from pathlib import Path
import json
from .lexico_evidencial import digest
from .laboratorio import save

LIMITE_GRAFOS=64
LIMITE_REGISTROS=100000

def cruzar(grafos):
    if not 1<=len(grafos)<=LIMITE_GRAFOS:raise ValueError('Selecione de 1 a 64 grafos do mesmo livro.')
    unicos={}; total=0
    for g in grafos:
        total+=sum(len(g[k]) for k in ('nos','arestas','hipoteses','fila'))
        if total>LIMITE_REGISTROS:raise ValueError('Limite de registros excedido; divida a análise.')
        unicos[digest(g)]=g
    ns=defaultdict(dict); es=defaultdict(set); hs=defaultdict(dict); fontes=set(); fotos=set(); tarefas=defaultdict(dict)
    estados=defaultdict(lambda:defaultdict(set)); ligacoes=defaultdict(set); origens=defaultdict(set)
    for gid,g in sorted(unicos.items()):
        idx={n['id']:n for n in g['nos']}
        if len(idx)!=len(g['nos']):raise ValueError('Nós duplicados dentro do grafo.')
        for n in idx.values():
            ns[n['id']][digest(n)]=n
            if n['tipo']=='relato_usuario':fontes.add(n['id'])
            if n['tipo']=='fotografia':fotos.add(n['id'])
        for e in g['arestas']:
            x,y,t=e['origem'],e['destino'],e['tipo']
            if x not in idx or y not in idx:raise ValueError('Aresta sem nó.')
            es[digest(e)].add(gid)
            if t in ('observacao_revisada','contexto_revisado'):
                estados[t,x,y][e.get('estado','desconhecido')].add(gid)
            if t=='foto_da_pagina':estados[t,y,'pagina'][x].add(gid)
            if t=='semelhanca_parcial' and idx[x]['tipo']=='inscricao' and idx[y]['tipo']=='regiao_candidata':ligacoes[y].add(x)
            if t=='contem_regiao' and idx[x]['tipo']=='fotografia':origens[y].add(x)
        for h in g['hipoteses']:
            k=(h['chave'],h['conceito']);hs[k][digest(h)]=h
        for t in g['fila']:tarefas[t['id']][digest(t)]=t
    conflitos=[]; pontes=[]; fila=[]
    def tarefa(tipo,alvo,prioridade,motivo):
        fila.append(dict(id=digest([tipo,alvo]),tipo=tipo,alvo=alvo,prioridade=prioridade,motivo=motivo,estado='aguarda_revisao',significado=None,pronuncia=None))
    for k,vs in sorted(estados.items()):
        if k[0]=='foto_da_pagina':contradicao=len(vs)>1
        else:contradicao={'presente','ausente'}<=set(vs) or {'alvo','controle'}<=set(vs)
        if contradicao:
            c=dict(tipo=k[0],origem=k[1],destino=k[2],estados={v:sorted(s) for v,s in sorted(vs.items())})
            conflitos.append(c);tarefa('reconciliar_observacoes',list(k),100,'Revisões incompatíveis; podem representar versões antigas. Não contar como votos.')
    for k,vs in sorted(ns.items()):
        if len(vs)>1:
            conflitos.append(dict(tipo='divergencia_de_metadados',no=k,variantes=list(vs.values())))
            tarefa('revisar_metadados',k,95,'Mesmo identificador com metadados diferentes.')
    for k,vs in sorted(hs.items()):
        st={v.get('estado') for v in vs.values()}
        if 'rejeitado_usuario' in st and len(st)>1:
            conflitos.append(dict(tipo='divergencia_de_revisao_semantica',chave=k[0],conceito=k[1],estados=sorted(map(str,st))))
            tarefa('revisar_hipotese',list(k),95,'Há revisão de rejeição e outro estado; não promover nenhum automaticamente.')
    for reg,ins in sorted(ligacoes.items()):
        fs=set().union(*(origens[i] for i in ins))
        if len(ins)>1 and len(fs)>1:
            pontes.append(dict(regiao=reg,inscricoes=sorted(ins),fotos_origem=sorted(fs),transferencia_semantica=False))
            tarefa('comparar_ponte_grafica',reg,85,'Região candidata compartilhada por inscrições de fotos distintas; conferir equivalência integral.')
    # Uma janela candidata pode posteriormente ser cadastrada como inscrição.
    # O identificador de recorte é compartilhado, mas a função e a leitura não são.
    for reg,ins in sorted(ligacoes.items()):
        alvo='inscricao:'+reg.split(':',1)[1]
        if alvo not in ns or alvo in ins or len(origens[reg])!=1 or origens[reg]!=origens[alvo]:continue
        for src in sorted(ins):
            if len(origens[src])!=1 or origens[src]==origens[alvo]:continue
            ponte=dict(regiao=reg,inscricoes=[src,alvo],fotos_origem=sorted(origens[src]|origens[alvo]),transferencia_semantica=False,tipo='recorte_exato_cadastrado')
            pontes.append(ponte);tarefa('revisar_recorte_cadastrado',[src,alvo],90,'A janela candidata foi cadastrada como inscrição noutra investigação; comparar sem transferir significado.')
    fila.sort(key=lambda x:(-x['prioridade'],x['id']))
    return dict(versao=1,resumo=dict(grafos_recebidos=len(grafos),grafos_distintos=len(unicos),duplicatas=len(grafos)-len(unicos),nos_distintos=len(ns),arestas_distintas=len(es),hipoteses_distintas=len(hs),relatos_distintos=len(fontes),fotografias_distintas=len(fotos),tarefas_anteriores_distintas=len(tarefas),conflitos=len(conflitos),pontes=len(pontes),novas_tarefas=len(fila),significados_confirmados=0,pronuncias_confirmadas=0),conflitos=conflitos,pontes=pontes,fila=fila,hipoteses=[dict(chave=k[0],conceito=k[1],variantes=list(v.values()),significado=None,pronuncia=None) for k,v in sorted(hs.items())],aviso='Mesmo livro somente. Identidades de regiões exatas, não famílias gráficas. Relatórios antigos podem divergir de revisões atuais; nenhuma contagem representa fontes linguísticas independentes. Não transfere significado por pontes, nem executa automaticamente tarefas de revisão.')

def listar_grafos(pasta):
    out=[]
    for p in sorted(Path(pasta).glob('grafo_investigativo_*.json'),key=lambda p:p.name):
        if p.stat().st_size<=8_000_000:out.append(p)
    return out

def ler_grafos(arquivos):
    if not 1<=len(arquivos)<=LIMITE_GRAFOS:raise ValueError('Selecione de 1 a 64 grafos.')
    if sum(p.stat().st_size for p in arquivos)>32_000_000:raise ValueError('Lote excede 32 MB; divida a investigação.')
    return [json.loads(p.read_text(encoding='utf8')) for p in arquivos]

def guardar(pasta,r):
    p=Path(pasta)/('cruzamento_grafos_'+digest(r)[:24]+'.json');save(p,r);return p
