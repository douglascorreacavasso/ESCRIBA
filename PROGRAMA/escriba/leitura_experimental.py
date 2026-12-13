"""Leitura concorrente com proveniência, sem alterar corpus ou promover glifos."""
from collections import Counter,defaultdict
import hashlib,json
from .correlacao_textual import caixa
from .decifracao_faces import decifrar
from .segmentacao_concorrente import investigar_corpus

VERSAO=1

def chave(c,b):
    return (c,caixa(b))

def medir(linhas):
    runs=Counter();pares=defaultdict(set);n=0;adj=0;completas=0
    for l in linhas:
        s=l['tokens'];prev=None;k=0
        for t in s+[None]:
            if t is None:
                if k:runs[k]+=1
                prev=None;k=0
            else:
                n+=1;k+=1
                if prev is not None:
                    adj+=1;pares[(prev,t)].add(l['face_candidata'])
                prev=t
        completas+=int(all(t is not None for t in s))
    return dict(unidades=n,pares_adjacentes=adj,segmentos_por_tamanho=dict(sorted(runs.items())),
        maior_segmento=max(runs,default=0),linhas_sem_lacunas=completas,
        pares_recorrentes=sum(len(v)>=2 for v in pares.values()))

def cenarios(c,prior,cancelar=lambda:False):
    """Só preenche uma caixa sem grupo se proposta inequívoca no relatório.
    A lacuna espacial sem caixa nunca é preenchida. Cortes e descritores sem
    associação a grupo entram apenas na fila de revisão.
    """
    grupos={g['id'] for g in prior['grupos']}
    idx=defaultdict(list);rec=defaultdict(list);seg=defaultdict(list)
    for x in prior.get('variantes_caligraficas',{}).get('propostas',[]):
        if x.get('confirmado') is False and x.get('grupo_candidato') in grupos:
            idx[chave(x['captura'],x['caixa'])].append(x)
    for x in prior.get('recuperacao_descritores',{}).get('itens',[]):
        if x.get('estado')=='descritor_candidato':rec[chave(x['captura'],x['caixa'])].append(x)
    for x in prior.get('segmentacao_grafica',{}).get('itens',[]):
        if x.get('alternativas'):seg[chave(x['captura'],x['caixa'])].append(x)
    linhas=[];alteradas=[];fila=[];counts=Counter()
    for l in c['linhas']:
        if cancelar():return None
        tokens=l['tokens'][:];mud=[]
        for i,(t,b) in enumerate(zip(tokens,l['caixas'])):
            if t is not None or b is None:continue
            k=chave(l['captura'],b);vs=idx[k];rs=rec[k];ss=seg[k]
            if not (vs or rs or ss):continue
            gs={v['grupo_candidato'] for v in vs}
            if vs:counts['variantes']+=1
            if rs:counts['descritores']+=1
            if ss:counts['cortes']+=1
            # Não resolver propostas incompatíveis ou combinar corte com substituição.
            # Cenário de variantes é avaliado isoladamente dos cortes; a caixa fica original.
            if len(gs)==1:
                tokens[i]=next(iter(gs));mud.append(i);counts['preenchimentos']+=1
            fila.append(dict(linha=l['id'],captura=l['captura'],face_candidata=l['face_candidata'],
                rotulos=l.get('rotulos',[]),indice=i,caixa=b,grupos_candidatos=sorted(gs),
                variantes=vs,descritores=rs,cortes=ss,confirmado=False,significado=None))
        linhas.append(dict(l,tokens=tokens))
        if mud:alteradas.append(dict(linha=l['id'],captura=l['captura'],face_candidata=l['face_candidata'],
            caixas=l['caixas'],original=l['tokens'],alternativa=tokens,indices_propostos=mud,confirmado=False))
    return dict(linhas=linhas,alteradas=alteradas,fila=fila,contagens=dict(counts))

def segmentos_por_face(linhas,inverter=False):
    faces=defaultdict(list)
    for l in linhas:
        s=[]
        for t in l['tokens']+[None]:
            if t is None:
                if len(s)>=3:faces[l['face_candidata']].append(s[::-1] if inverter else s[:])
                s=[]
            else:s.append(t)
    return dict(faces)

def testar_substituicao(linhas,refs,cancelar):
    """Usa motor existente sem chamar faces candidatas de canônicas.
    Tenta apenas segmentos de >=3 unidades; não relaxa limites do decifrador.
    """
    testes=[]
    for inversa in (False,True):
        faces=segmentos_por_face(linhas,inversa)
        ordem=sorted(faces,key=lambda f:hashlib.sha256(f.encode()).hexdigest())
        reserva=ordem[::5]
        for meta,txt,h in refs[:5]:
            if cancelar():return None
            row=dict(idioma=meta['idioma'],sha256=h,direcao='inversa' if inversa else 'registrada',confirmado=False)
            try:
                d=decifrar(faces,reserva,txt,passos=1000,semente=42)
                row.update(estado='hipotese_monoalfabetica_nao_validada',resultado=d)
            except ValueError as e:row.update(estado='incompativel_ou_insuficiente',motivo=str(e))
            testes.append(row)
    return testes

def investigar(c,prior,refs,cancelar=lambda:False,progresso=lambda s:None):
    alt=cenarios(c,prior,cancelar)
    if alt is None:return dict(estado='pausado')
    base=medir(c['linhas']);alternativa=medir(alt['linhas'])
    progresso('Leitura experimental: comparando cenários gráficos e testando substituição')
    testes_base=testar_substituicao(c['linhas'],refs,cancelar)
    if testes_base is None:return dict(estado='pausado')
    testes_alt=testar_substituicao(alt['linhas'],refs,cancelar) if alt['alteradas'] else []
    if testes_alt is None:return dict(estado='pausado')
    # Reaproveita o mesmo motor de motivos, mesma partição determinística e controles.
    seg=investigar_corpus({'linhas':alt['linhas']},cancelar,progresso) if alt['alteradas'] else dict(estado='sem_alteracoes')
    if cancelar() or seg.get('estado')=='pausado':return dict(estado='pausado')
    return dict(estado='executado_exploratorio',base=base,alternativa=alternativa,contagens=alt['contagens'],
        linhas_alteradas=alt['alteradas'],fila_revisao=alt['fila'],substituicao_base=testes_base,
        substituicao_alternativa=testes_alt,segmentacao_alternativa=seg,traducoes_confirmadas=0,
        aviso='Cenários dependem de grupos de vistas candidatos e descritores não revisados. Substituição pode ser recusada por inventário ou amostra insuficiente. Motivos e preenchimentos não confirmam grafemas, palavras, idioma ou tradução; não escolher parâmetros pela reserva.')
