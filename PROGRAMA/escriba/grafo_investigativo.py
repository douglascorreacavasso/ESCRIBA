"""Grafo tipado e fila determinística de investigação. Não é um tradutor.
Cada análise é um retrato reconstruível; nenhuma aresta implica equivalência.
"""
from pathlib import Path
import json, uuid
from .lexico_evidencial import chave, digest, listar, avaliar, normal
from .contextos_cruzados import investigar as contraste, carregar
from .laboratorio import save


def compativel(l, a):
    if not a or (a.get('origem') or {}).get('sha256') != l['origem_sha256']:return False
    try:
        x={i['id']:i['chave'] for i in l['inscricoes']}
        y={i['id']:chave(l['origem_sha256'],i['legenda']) for i in a['inscricoes']}
        def ev(xs):return sorted((e['id'],e['texto'],tuple(e['intervalo'])) for e in xs)
        return x==y and len(x)==len(l['inscricoes'])==len(a['inscricoes']) and ev(l['eventos_elegiveis'])==ev(a['eventos'])
    except (KeyError,TypeError,ValueError):return False


def construir(l, c=None, a=None):
    sha=l['origem_sha256']; fonte=l['fonte_narrativa']; origem='foto:'+sha; narrativa='relato:'+fonte
    if a is not None and not compativel(l,a):raise ValueError('Alinhamento de outra região ou relato; reconstrua a análise.')
    ns={}; es={}; tarefas={}; hip=[]
    def no(k,t,**d):
        if k in ns and ns[k]['tipo']!=t:raise ValueError('Colisão de identificador')
        ns.setdefault(k,dict(id=k,tipo=t,**d));return k
    def aresta(x,y,t,**d):
        if x not in ns or y not in ns:raise ValueError('Aresta sem nó')
        v=dict(origem=x,destino=y,tipo=t,**d);es[digest(v)]=v
    def tarefa(t,ch,prior,**d):
        k=digest([t,ch]);tarefas[k]=dict(id=k,tipo=t,prioridade=prior,**d)
    no(origem,'fotografia',sha256=sha);no(narrativa,'relato_usuario',identificador=fonte)
    aresta(narrativa,origem,'contextualiza',independente=False)
    eventos={e['id']:e for e in l['eventos_elegiveis']};
    for eid,e in eventos.items():
        k=no(narrativa+':'+eid,'evento',texto=e['texto'],intervalo=e['intervalo']);aresta(narrativa,k,'trecho_do_relato')
    alin={x['id']:x for x in a['inscricoes']} if a else {}
    cs={(x['chave'],normal(x['conceito'])):x for x in (c or {}).get('resultados',[])}
    # Contraste precisa pertencer às chaves atuais; rejeitar mistura de análises.
    validas={x['chave'] for x in l['inscricoes']}
    if any(k not in validas for k,_ in cs):raise ValueError('Contraste de outra investigação')
    ids={x['id']:x for x in l['inscricoes']}
    if len(ids)!=len(l['inscricoes']) or len(validas)!=len(ids):raise ValueError('Inscrições duplicadas')
    for x in l['inscricoes']:
        k=x['chave']; s=no('inscricao:'+k,'inscricao',rotulo=x['id'],caixa=x['caixa']);aresta(origem,s,'contem_regiao')
        if a:
            for eid in alin[x['id']]['eventos']:
                if eid in eventos:aresta(s,narrativa+':'+eid,'alinhamento_condicional',fonte=narrativa)
        for h in x['conceitos']:
            nome=normal(h['conceito']); co=no('conceito:'+nome,'conceito',rotulo=nome)
            estado=h.get('estado','contextual_nao_localizado'); r=cs.get((k,nome)); grupos=(r or {}).get('grupos',{})
            # Nunca inferir presença via arestas parciais ou contar derivados do relato.
            cc=(r or {}).get('contraste') if estado!='rejeitado_usuario' else None
            escopo='nao_avaliado' if x['id'] not in alin else ('contemplado' if nome in alin[x['id']]['conceitos'] else 'fora_do_modelo')
            aresta(s,co,'hipotese_semantica',estado=estado,modelo=escopo,fonte=narrativa,traducao_confirmada=False)
            for e in h.get('evidencias',[]):
                eid=e.get('evento')
                if eid in eventos and e.get('fonte_narrativa')==fonte:aresta(narrativa+':'+eid,co,'mencao_contextual',fonte=narrativa)
            hip.append(dict(inscricao=x['id'],chave=k,conceito=nome,estado=estado,modelo=escopo,contraste=cc,significado=None,pronuncia=None))
            if estado=='rejeitado_usuario':continue
            for grupo in ('alvo_presente','alvo_ausente','controle_presente','controle_ausente','tema_desconhecido','grafia_desconhecida'):
                for p in grupos.get(grupo,[]):
                    pn=no('pagina:'+p,'pagina_logica',rotulo=p)
                    if grupo in ('tema_desconhecido','grafia_desconhecida'):continue
                    aresta(pn,s,'observacao_revisada',estado=grupo.rsplit('_',1)[1]);aresta(pn,co,'contexto_revisado',estado=grupo.split('_')[0])
            if cc is None and not grupos: # não há um contraste cadastrado
                tarefa('cadastrar_controles',k,60,inscricao=x['id'],motivo='Cadastrar páginas e revisar a presença ou ausência da inscrição inteira.')
    # Partes internas não são letras conhecidas; não herdam o significado do todo.
    for rel in l.get('relacoes_graficas',[]):
        partes=[]
        for campo in ('origem','destino'):
            parte=rel[campo]; dono=parte.split(':',1)[0]
            if dono not in ids:break
            pai='inscricao:'+ids[dono]['chave']; pn=no(pai+':parte:'+parte,'parte_grafica',rotulo=parte)
            aresta(pai,pn,'componente_candidato');partes.append(pn)
        if len(partes)==2:aresta(*partes,'forma_parcial',transferencia_semantica=False)
    if a:
        # As inferências e o vocabulário são derivados da mesma narrativa, não novos votos.
        for perfil in a.get('semantica_indireta',{}).get('perfis',[]):
            eid=perfil.get('evento')
            if eid not in eventos:continue
            for inf in perfil.get('inferencias',[]):
                nome=normal(inf['conceito']); co=no('conceito:'+nome,'conceito',rotulo=nome)
                aresta(narrativa+':'+eid,co,'inferencia_contextual',regra=inf.get('regra'),fonte=narrativa,confirmada=False)
        for perfil in a.get('conceitos_contextuais',{}).get('perfis',[]):
            eid=perfil.get('evento')
            if eid not in eventos:continue
            for mencao in perfil.get('mencoes',[]):
                for cand in mencao.get('candidatos',[]):
                    nome=normal(cand['conceito']);co=no('conceito:'+nome,'conceito',rotulo=nome)
                    aresta(narrativa+':'+eid,co,'mencao_lexical',estado=mencao.get('estado'),intervalo=mencao.get('intervalo'),fonte=narrativa,confirmada=False)
        for rel in a.get('conceitos_contextuais',{}).get('relacoes',[]):
            x,y=rel.get('origem'),rel.get('destino')
            if x in eventos and y in eventos:aresta(narrativa+':'+x,narrativa+':'+y,'consequencia_explicita_candidata',fonte=narrativa,confirmada=False)
    # O contraste pode acrescentar regiões novas ao léxico anterior; união por identidade da região.
    links=list(l.get('ocorrencias_parciais',[]));links.extend(v for q in (c or {}).get('links',[]) for v in q.get('candidatos',[]))
    unicos={}
    for v in links:
        if v.get('origem') not in validas or not v.get('mesma_regiao_da_serie') or v.get('sha256')==sha:continue
        dest=chave(v['sha256'],v['caixa']); key=(v['origem'],dest)
        old=unicos.get(key,{})
        # Preferir registro com página lógica; não interpretar nome de arquivo como página.
        unicos[key]=dict(old,**v) if v.get('pagina_logica') or not old else old
    for (k,d),v in sorted(unicos.items()):
        fs=no('foto:'+v['sha256'],'fotografia',sha256=v['sha256']); reg=no('regiao:'+d,'regiao_candidata',caixa=v['caixa']);aresta(fs,reg,'contem_regiao')
        p=v.get('pagina_logica');
        if p:aresta(no('pagina:'+p,'pagina_logica',rotulo=p),fs,'foto_da_pagina')
        aresta('inscricao:'+k,reg,'semelhanca_parcial',transferencia_semantica=False)
        tarefa('revisar_inscricao_inteira',[k,d],85 if p else 75,inscricao=v.get('id'),pagina=p,sha256=v['sha256'],caixa=v['caixa'],motivo='Conferir símbolo inteiro na resolução nativa; parte semelhante não sustenta significado.')
    if a:
        if any(x.get('lacuna_possivel') for x in alin.values()):tarefa('completar_relato',fonte,100,motivo='Há lacunas possíveis; solicitar o relato completo sem inventar eventos.')
        direcoes={x['direcao'] for x in a['cenarios'] if x['arranjos']>0}
        if len(direcoes)>1:tarefa('direcao_de_leitura',fonte,95,motivo='Ambas as direções ainda são compatíveis; procurar âncora de orientação.')
        if not direcoes:tarefa('revisar_modelo',fonte,100,motivo='Nenhum arranjo no modelo escolhido; revisar pressupostos.')
    else:tarefa('alinhar_narrativa',fonte,90,motivo='Executar alinhamento para esta mesma série e relato.')
    for x in l['inscricoes']:
        if not any(h['chave']==x['chave'] and h['contraste'] is not None for h in hip):
            tarefa('cadastrar_controles',x['chave'],60,inscricao=x['id'],motivo='Faltam controles temáticos e ocorrências integrais explicitamente revisadas.')
    fila=sorted(tarefas.values(),key=lambda z:(-z['prioridade'],z['tipo'],z['id']))
    return dict(versao=1,nos=list(ns.values()),arestas=list(es.values()),hipoteses=hip,fila=fila,
      resumo=dict(nos=len(ns),arestas=len(es),hipoteses=len(hip),ocorrencias_parciais=len(unicos),tarefas=len(fila),relatos_distintos=1,contrastes_avaliaveis=sum(x['contraste'] is not None for x in hip),significados_confirmados=0,pronuncias_confirmadas=0),
      aviso='Fila com prioridades heurísticas, não probabilidades. Relato, léxico e alinhamento derivados não são evidências independentes. Não há propagação semântica por arestas nem tradução automática.')


def reconstruir(pasta, ident, alinhamento=None, *, revisao_lab=None):
    l=dict(listar(pasta))[ident];l=avaliar(pasta,l)
    g=construir(l,contraste(l,carregar(pasta)),alinhamento)
    if revisao_lab is not None:
        from .aprender_revisao import sugerir
        g['fila_lab']=sugerir(g,revisao_lab['manuscrito'],revisao_lab.get('revisoes',[]))
    return g


def guardar(pasta,r):
    f=Path(pasta)/('grafo_investigativo_'+uuid.uuid4().hex+'.json');save(f,r);return f
