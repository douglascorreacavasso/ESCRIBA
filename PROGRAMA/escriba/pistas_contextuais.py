"""Pistas de conteúdo e contraste gráfico. Não atribui palavras por tema."""
import json
from pathlib import Path
from collections import Counter,defaultdict
from .livro_digital import digest
from .leitura_multivista import combinar
from .lexico_evidencial import investigar_corpus as lexico
from .retroativo import gravar

VERSAO=1
NOME='PISTAS_CONTEXTUAIS.json'
# Pistas previamente registradas no projeto, ampliadas pelo relato do usuário.
# Rótulos são referências de pesquisa, não páginas identificadas ou leituras validadas.
TEMAS=[
    dict(id='sol',rotulo='12',tema='Divindade equivalente ao Sol',conceitos=['Sol','divindade']),
    dict(id='sementes',rotulo='21',tema='Sete sementes douradas; sete males; traição ao final',conceitos=['sete sementes','ouro','tempestade','invasão','filho','esposa','traição']),
    dict(id='portal',rotulo='27',tema='Portal',conceitos=['portal']),
    dict(id='alquimia',rotulo='58',tema='Alquimia; oito elementos e quatro receitas, conforme relato',conceitos=['elemento','combinação','receita']),
    dict(id='projecao',rotulo='68',tema='Projeção mental',conceitos=['projeção','mente']),
    dict(id='mundos',rotulo='81',tema='Mundos',conceitos=['mundos']),
    dict(id='holograma',rotulo='82',tema='Holograma sólido 3D por laser e frequência',conceitos=['holograma','laser','frequência']),
    dict(id='processador',rotulo='85',tema='Cristal e anel metálico em plataforma magnética',conceitos=['processador','cristal','anel','magnetismo']),
    dict(id='dedos',rotulo='88',tema='Pontos de energia da mão esquerda',conceitos=['mão','dedos','energia']),
    dict(id='partituras',rotulo=None,tema='Página com símbolos rítmicos; rótulo não localizado',conceitos=['ritmo','notação musical']),
    dict(id='serie_sete',rotulo=None,tema='Série de sete símbolos associados aos sete males; localização pendente',conceitos=['sete símbolos','traição'])
]

def rotulos(g):
    obs=set(map(str,g.get('rotulos_candidatos',[])))
    rev=set(map(str,g.get('faces_revisadas_nas_fontes',[])))
    return obs,rev

def indexar(c,cancelar):
    pres=defaultdict(set);oc=defaultdict(Counter);evid=defaultdict(lambda:defaultdict(list));faces=set();linhas=Counter()
    for l in c['linhas']:
        if cancelar():return None
        f=l['face_candidata'];linhas[f]+=1
        ts=l['tokens'];bs=l['caixas']
        if len(ts)!=len(bs):raise ValueError('Caixas incompatíveis')
        if any(t is not None and b is not None for t,b in zip(ts,bs)):faces.add(f)
        for i in range(len(ts)):
            for n in range(1,5):
                k=tuple(ts[i:i+n]);cs=bs[i:i+n]
                if len(k)!=n or None in k or any(b is None for b in cs):break
                pres[k].add(f);oc[k][f]+=1
                if len(evid[k][f])<3:evid[k][f].append(dict(linha=l['id'],captura=l['captura'],face_candidata=f,caixas=cs))
    return pres,oc,evid,faces,linhas

def investigar(c,rr,pistas=TEMAS,cancelar=lambda:False):
    ix=indexar(c,cancelar)
    if ix is None:return dict(estado='pausado')
    pres,oc,evid,faces,linhas=ix
    grupos={g['id']:g for g in rr['grupos']}
    # Excluir rótulos discordantes e referências em conflito do contraste.
    conflitos={h for x in rr.get('conflitos',[]) for h in (x['a'],x['b'])}
    elegiveis={f for f,g in grupos.items() if len(set.union(*rotulos(g)))<=1 and g['referencia']['sha256'] not in conflitos}
    resultados=[]
    for p in pistas:
        if cancelar():return dict(estado='pausado')
        label=p['rotulo'];loc=[];ambiguos=[];alvo=set()
        if label is not None:
            for f,g in sorted(grupos.items()):
                o,r=rotulos(g)
                if label not in o|r:continue
                row=dict(face_candidata=f,sha256=g['referencia']['sha256'],arquivo=g['referencia']['arquivo'],
                    rotulos_observados=sorted(o),rotulos_revisados=sorted(r),linhas=linhas[f],com_unidades=f in faces)
                if f not in elegiveis:ambiguos.append(row)
                else:loc.append(row);alvo.add(f)
        a=alvo&faces;bg=(faces&elegiveis)-alvo
        rows=[]
        if a and bg:
            for k,fs in pres.items():
                if cancelar():return dict(estado='pausado')
                af=fs&a;bf=fs&bg
                if not af:continue
                # Uma ocorrência por grupo para a medida de concentração.
                # Suavização fixa evita razão infinita; é ranking descritivo, não p-valor.
                p1=(len(af)+.5)/(len(a)+1);p0=(len(bf)+.5)/(len(bg)+1)
                rows.append(dict(sequencia=list(k),tamanho=len(k),grupos_alvo=len(af),grupos_contraste=len(bf),
                    ocorrencias_alvo=sum(oc[k][f] for f in af),ocorrencias_contraste=sum(oc[k][f] for f in bf),
                    razao_presenca=round(p1/p0,6),presenca_alvo=round(len(af)/len(a),6),
                    presenca_contraste=round(len(bf)/len(bg),6),significado=None,confirmado=False,
                    _alvo=sorted(af),_bg=sorted(bf)))
            # Mantém padrões exclusivos e recorrentes em filas distintas.
            rows.sort(key=lambda x:(-x['razao_presenca'],-x['grupos_alvo'],-x['tamanho'],-x['ocorrencias_alvo'],x['sequencia']))
        sel=[]
        for tipo in ('recorrente','restrito_ao_alvo'):
            rs=[x for x in rows if (x['grupos_contraste']>0)==(tipo=='recorrente') and x['razao_presenca']>1]
            for x in rs[:20]:
                k=tuple(x['sequencia'])
                x=dict(x,tipo=tipo,evidencias_alvo=[e for f in x['_alvo'][:5] for e in evid[k][f]],
                    evidencias_contraste=[e for f in x['_bg'][:5] for e in evid[k][f]])
                del x['_alvo'],x['_bg'];sel.append(x)
        estado='rotulo_nao_informado' if label is None else 'rotulo_nao_localizado' if not loc and not ambiguos else 'rotulo_ambiguo' if not loc else 'sem_unidades_graficas' if not a else 'sem_contraste' if not bg else 'fila_contextual'
        resultados.append(dict(p,estado=estado,localizacoes=loc,localizacoes_ambiguas=ambiguos,
            grupos_alvo_com_unidades=len(a),grupos_contraste_com_unidades=len(bg),
            padroes_avaliados=len(rows),candidatos=sel,significado=None,
            nota='Uma pista de página não localiza uma palavra; razão de presença é apenas prioridade de revisão.'))
    return dict(estado='executado_exploratorio',temas=resultados,grupos_com_unidades=len(faces),
        temas_localizados=sum(bool(t['localizacoes']) for t in resultados),
        temas_com_unidades=sum(t['grupos_alvo_com_unidades']>0 for t in resultados),
        candidatos=sum(len(t['candidatos']) for t in resultados),traducoes_confirmadas=0)

def executar(base,out,rr,c,prior,novas,cancelar=lambda:False,progresso=lambda s:None):
    if cancelar():return dict(estado='pausado')
    base=Path(base);out=Path(out);dest=out/NOME
    arq=base/'ANCORAS_SEMANTICAS.json';anc=[];erro=None
    if arq.is_file():
        try:
            if arq.stat().st_size>2_000_000:raise ValueError('Âncoras acima do limite')
            anc=json.loads(arq.read_text(encoding='utf8'))
            if not isinstance(anc,list) or len(anc)>500:raise ValueError('Esperada lista de até 500 âncoras')
        except (OSError,ValueError) as e:anc=[];erro=str(e)
    key=digest([VERSAO,TEMAS,c,rr['grupos'],rr.get('conflitos',[]),prior['grupos'],
        prior.get('variantes_caligraficas',{}).get('propostas',[]),novas,anc,erro])
    if dest.is_file():
        try:
            old=json.loads(dest.read_text(encoding='utf8'))
            if old.get('chave')==key and old.get('estado')=='executado_exploratorio':return resumo(old,True)
        except (OSError,ValueError):pass
    if cancelar():return dict(estado='pausado')
    mix=combinar(c,prior,novas,cancelar)
    if mix is None:return dict(estado='pausado')
    _,a,b,_=mix
    progresso('Pistas contextuais — localizando rótulos e padrões sem atribuir significado')
    cen={}
    for nome,linhas in [('base',c['linhas']),('alternativa',b['linhas'])]:
        v=dict(c,linhas=linhas)
        r=investigar(v,rr,cancelar=cancelar)
        if cancelar() or r['estado']=='pausado':return dict(estado='pausado')
        r['lexico_localizado']=lexico(v,anc,cancelar)
        if cancelar() or r['lexico_localizado']['estado']=='pausado':return dict(estado='pausado')
        cen[nome]=r
    d=dict(versao=VERSAO,chave=key,estado='executado_exploratorio',cenarios=cen,erro_ancoras=erro,
        origem_pistas='Contextos prévios do projeto e relatos do usuário; nenhum rótulo ou conceito constitui tradução.',
        aviso='Grupos candidatos podem repetir faces físicas. Contraste descritivo sem validação estatística ou semântica. Âncoras são pistas revisadas pelo usuário, não traduções. Nenhuma atribuição automática de conceito a uma sequência.',
        traducoes_confirmadas=0)
    gravar(dest,d);return resumo(d,False)

def resumo(d,reuso):
    return dict(estado=d['estado'],retomada=reuso,erro_ancoras=d['erro_ancoras'],traducoes_confirmadas=0,
        cenarios={k:dict(temas_localizados=v['temas_localizados'],temas_com_unidades=v['temas_com_unidades'],
            candidatos=v['candidatos'],ancoras_aceitas=v['lexico_localizado']['ancoras_aceitas']) for k,v in d['cenarios'].items()})
