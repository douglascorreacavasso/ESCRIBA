"""Rodada adaptativa: descritores recuperados e famílias gráficas ainda desconhecidas.
Nenhuma família nova é promovida ao catálogo original ou usada como treino.
"""
import hashlib,json,sqlite3
from collections import defaultdict,Counter
from contextlib import closing
from pathlib import Path
import numpy as np
from .correlacao_textual import caixa
from .livro_digital import digest,canon
from .texto_prioritario import VERSAO as V_TEXTO,investigar_variantes
from .leitura_multivista import combinar
from .leitura_experimental import cenarios,medir
from .segmentacao_concorrente import investigar_corpus
from .retroativo import gravar

VERSAO=1
NOME='FAMILIAS_EXPERIMENTAIS.json'
LIMITE=6000
LIMIAR=.16
LIMIAR_CONHECIDO=.24

def valido(d):
    a=np.asarray(d,dtype=np.float32)
    return a.shape==(144,) and np.isfinite(a).all() and (a>=0).all() and (a<=1).all() and a.sum()>0

def chave(x):return (x['captura'],caixa(x['caixa']))

def dados(out,c,prior,cancelar):
    locais=defaultdict(list);faces={}
    for l in c['linhas']:
        f=l['face_candidata'];ident=l['captura'];faces[ident]=f
        for t,b in zip(l['tokens'],l['caixas']):
            if b is not None:locais[(ident,caixa(b))].append(t)
    donos={chave(m) for g in prior['grupos'] for m in g['membros']}
    elegiveis={k for k,ts in locais.items() if len(ts)==1 and ts[0] is None and k not in donos}
    # Exemplar original ou componente sem grupo, nunca um preenchimento proposto.
    descr={};origem={};permitidos=donos|elegiveis
    with closing(sqlite3.connect(out/'checkpoint.sqlite3')) as old,closing(sqlite3.connect(out/'texto_prioritario.sqlite3')) as db:
        for ident in sorted(faces):
            if cancelar():return None
            row=old.execute('SELECT resultado FROM tarefas WHERE id=?',(ident,)).fetchone()
            if not row:continue
            k=f'{V_TEXTO}:{ident}:'+hashlib.sha256(row[0].encode()).hexdigest()
            v=db.execute('SELECT resultado FROM extracao WHERE chave=?',(k,)).fetchone()
            if not v:continue
            for d in json.loads(v[0]).get('descritores',[]):
                k=(ident,caixa(d['caixa']))
                if k in permitidos and valido(d['descritor']):
                    descr[k]=d['descritor'];origem[k]='original'
    for d in prior.get('recuperacao_descritores',{}).get('itens',[]):
        if cancelar():return None
        if d.get('estado')!='descritor_candidato' or d.get('confirmado') is not False:continue
        k=chave(d)
        if k in elegiveis and k not in descr and d.get('sha256_fonte')==k[0].split(':')[1] and valido(d['descritor']):
            descr[k]=d['descritor'];origem[k]='dupla_binarizacao'
    return faces,elegiveis,donos,descr,origem

def custo(mat,q):
    l=np.abs(mat-q).sum(axis=1)
    return 2*l/np.maximum(2e-6,mat.sum(axis=1)+q.sum()+l)

def familias(rows,conhecidos,cancelar=lambda:False,progresso=lambda s:None):
    """Componentes totalmente conectados: não agrupar A~B~C se A não combina com C."""
    rows=sorted(rows,key=lambda r:(r['captura'],tuple(r['caixa'])))
    total=len(rows);rows=rows[:LIMITE];excluidos=0
    km=np.asarray(conhecidos,dtype=np.float32).reshape(-1,144)
    ret=[]
    for r in rows:
        if cancelar():return dict(estado='pausado')
        q=np.asarray(r['descritor'],np.float32)
        # Qualquer proximidade com grupo existente bloqueia família nova, mesmo sem dois apoios.
        if len(km) and float(custo(km,q).min())<=LIMIAR_CONHECIDO:
            excluidos+=1;continue
        ret.append(r)
    rows=ret;n=len(rows);mat=np.asarray([r['descritor'] for r in rows],np.float32).reshape(-1,144)
    pai=list(range(n));grau=[0]*n;maximo=[0.]*n;pares=0
    def raiz(i):
        while pai[i]!=i:pai[i]=pai[pai[i]];i=pai[i]
        return i
    for i in range(n):
        if cancelar():return dict(estado='pausado')
        d=custo(mat[i+1:],mat[i])
        for v in np.flatnonzero(d<=LIMIAR):
            j=i+1+int(v);cost=float(d[v]);a,b=raiz(i),raiz(j)
            if a!=b:pai[b]=a
            grau[i]+=1;grau[j]+=1;maximo[i]=max(maximo[i],cost);maximo[j]=max(maximo[j],cost);pares+=1
        if (i+1)%100==0:progresso(f'Famílias desconhecidas: {i+1}/{n} componentes comparados')
    comps=defaultdict(list)
    for i in range(n):comps[raiz(i)].append(i)
    grupos=[];recusas=Counter()
    for ids in comps.values():
        if cancelar():return dict(estado='pausado')
        if len(ids)<3 or len({rows[i]['face_candidata'] for i in ids})<3:recusas['suporte_insuficiente']+=len(ids);continue
        if len(ids)>64 or any(grau[i]!=len(ids)-1 for i in ids):recusas['cadeia_ou_ambiguidade']+=len(ids);continue
        membros=[{k:v for k,v in rows[i].items() if k!='descritor'} for i in ids]
        grupos.append(dict(id='EXP_'+digest([(m['captura'],m['caixa']) for m in membros])[:20],
            membros=membros,faces_candidatas=len({m['face_candidata'] for m in membros}),custo_maximo=round(max(maximo[i] for i in ids),6),
            confirmado=False,significado=None))
    return dict(estado='executado_exploratorio',alvos=total,fora_orcamento=max(0,total-LIMITE),
        proximos_de_grupos_existentes=excluidos,avaliados=n,pares_medidos=n*(n-1)//2,pares_proximos=pares,
        recusas=dict(recusas),familias=grupos)

def executar(out,c,prior,novas,cancelar=lambda:False,progresso=lambda s:None):
    out=Path(out);dest=out/NOME
    d=dados(out,c,prior,cancelar)
    if d is None:return dict(estado='pausado')
    faces,elegiveis,donos,desc,origem=d
    antigos=prior.get('variantes_caligraficas',{}).get('propostas',[])+novas
    ocupados={chave(x) for x in antigos if x.get('confirmado') is False}
    recuperados={k for k in desc if origem[k]=='dupla_binarizacao' and k in elegiveis}
    # Descritores recuperados concorrem com propostas anteriores, sem substituir seus dados.
    caps=defaultdict(list)
    for k in sorted(donos|recuperados):
        if k in desc:caps[k[0]].append(dict(caixa=list(k[1]),descritor=desc[k]))
    caps=[dict(id=i,face_candidata=faces[i],resultado=dict(descritores=v)) for i,v in sorted(caps.items()) if i in faces]
    key=digest([VERSAO,c,prior['grupos'],antigos,
        prior.get('recuperacao_descritores',{}).get('itens',[]),prior.get('segmentacao_grafica',{}).get('itens',[]),
        [(k,desc[k],origem[k]) for k in sorted(desc)]])
    if cancelar():return dict(estado='pausado')
    if dest.is_file():
        try:
            old=json.loads(dest.read_text(encoding='utf8'))
            if old.get('chave')==key and old.get('estado')=='executado_exploratorio':
                return resumo(old,True)
        except (ValueError,OSError):pass
    vr={}
    if recuperados:
        progresso('Rodada adaptativa 1 — associando descritores recuperados aos grupos existentes')
        with closing(sqlite3.connect(out/'familias_experimentais.sqlite3')) as db:
            vr=investigar_variantes(caps,prior['grupos'],cancelar,progresso,db,key)
        if cancelar() or vr.get('estado')=='pausado':return dict(estado='pausado')
    props=[dict(x,origem='descritor_dupla_binarizacao') for x in vr.get('propostas',[]) if chave(x) in recuperados]
    # Segunda rodada só em ocorrências sem qualquer associação candidata, inclusive conflitante.
    bloqueados=ocupados|{chave(x) for x in props}
    rows=[dict(captura=k[0],caixa=list(k[1]),face_candidata=faces[k[0]],descritor=desc[k],origem=origem[k])
          for k in sorted(elegiveis-bloqueados) if k in desc]
    progresso('Rodada adaptativa 2 — procurando famílias desconhecidas sem cadeias transitivas')
    fam=familias(rows,[desc[k] for k in sorted(donos) if k in desc],cancelar,progresso)
    if cancelar() or fam['estado']=='pausado':return dict(estado='pausado')
    mix=combinar(c,prior,novas+props,cancelar)
    if mix is None:return dict(estado='pausado')
    p,_,a,_=mix
    # Famílias novas entram apenas neste terceiro cenário, sem realimentar classificadores.
    extra=[dict(m,grupo_candidato=g['id'],confirmado=False,significado=None) for g in fam['familias'] for m in g['membros']]
    alt=dict(p,grupos=p['grupos']+fam['familias'],
        variantes_caligraficas=dict(p['variantes_caligraficas'],propostas=p['variantes_caligraficas']['propostas']+extra))
    b=cenarios(c,alt,cancelar)
    if b is None:return dict(estado='pausado')
    seg=investigar_corpus({'linhas':b['linhas']},cancelar,progresso) if extra else dict(estado='sem_familias_novas')
    if cancelar() or seg['estado']=='pausado':return dict(estado='pausado')
    antes=combinar(c,prior,novas,cancelar)
    if antes is None:return dict(estado='pausado')
    r=dict(versao=VERSAO,chave=key,estado='executado_exploratorio',
        rodadas_executadas=2,alvos_sem_grupo=len(elegiveis),descritores_recuperados=len(recuperados),
        propostas_grupos_existentes=props,correspondencia={k:v for k,v in vr.items() if k!='propostas'},
        descoberta=fam,comparacao=dict(anterior=medir(antes[2]['linhas']),grupos_existentes=medir(a['linhas']),familias_experimentais=medir(b['linhas'])),
        linhas_alteradas=b['alteradas'],segmentacao=seg,traducoes_confirmadas=0,
        aviso='Famílias gráficas candidatas, não grafemas ou palavras. Distância descritiva não calibrada; grupos de vistas podem duplicar faces físicas. Sem treino circular, sem alteração do corpus. Duas rodadas finitas; orçamento de 6000 ocorrências para descoberta, sem execução indefinida.')
    gravar(dest,r);return resumo(r,False)

def resumo(r,reuso):
    d=r['descoberta']
    return dict(estado=r['estado'],retomada=reuso,rodadas_executadas=r['rodadas_executadas'],alvos_sem_grupo=r['alvos_sem_grupo'],
        descritores_recuperados=r['descritores_recuperados'],propostas_grupos_existentes=len(r['propostas_grupos_existentes']),
        familias_novas=len(d['familias']),ocorrencias_novas=sum(len(g['membros']) for g in d['familias']),
        pares_medidos=d['pares_medidos'],fora_orcamento=d['fora_orcamento'],comparacao=r['comparacao'],traducoes_confirmadas=0)
