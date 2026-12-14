"""Contraste de estruturas gráficas entre leituras concorrentes.
Treino e reserva fixos por face candidata; não identifica morfemas ou idioma.
"""
import json,random,sqlite3
from pathlib import Path
from collections import defaultdict
from contextlib import closing
from .livro_digital import digest,canon
from .linguistica_autonoma import unidades
from .gramatica import analisar_unidades,investigar_raizes
from .leitura_experimental import cenarios,medir
from .leitura_multivista import combinar
from .retroativo import gravar

VERSAO=1
NOME='GRAMATICA_CONCORRENTE.json'
GAP=.65
CONTROLES=19
MAX_RESERVA=2000

def preparar(c,prior,multi,fam,cancelar):
    p,a,b,_=combinar(c,prior,multi,cancelar) or (None,None,None,None)
    if p is None:return None
    props=fam.get('propostas_grupos_existentes',[])
    mix=combinar(c,prior,multi+props,cancelar)
    if mix is None:return None
    p,_,rec,_=mix
    grupos=fam.get('descoberta',{}).get('familias',[])
    extra=[dict(m,grupo_candidato=g['id'],confirmado=False,significado=None)
           for g in grupos for m in g['membros']]
    alt=dict(p,grupos=p['grupos']+grupos,
        variantes_caligraficas=dict(p['variantes_caligraficas'],propostas=p['variantes_caligraficas']['propostas']+extra))
    f=cenarios(c,alt,cancelar)
    if f is None:return None
    return {'base':c['linhas'],'variantes_multivista':b['linhas'],
            'descritores_recuperados':rec['linhas'],'familias_experimentais':f['linhas']}

def testar(linhas,reserva,cancelar=lambda:False,progresso=lambda s:None):
    # Limites espaciais fixos. Nenhuma busca por melhor limiar na reserva.
    rows=[r for r in unidades({'linhas':linhas},GAP) if 2<=len(r[2])<=64]
    tr=[r for r in rows if r[0] not in reserva];te=[r for r in rows if r[0] in reserva]
    formas={r[2] for r in tr}
    novos=[r for r in te if r[2] not in formas]
    # Orçamento e ordenação estáveis. A reserva não escolhe candidatos.
    novos.sort(key=lambda r:digest([r[0],r[1],r[3]]))
    teste=novos[:MAX_RESERVA]
    if cancelar():return dict(estado='pausado')
    g=analisar_unidades(tr,'registrada',suporte=2,limite=100)
    roots=investigar_raizes(tr,teste,cancelar)
    if cancelar() or roots.get('estado')=='pausado':return dict(estado='pausado')
    afixos={(a['tipo'],tuple(a['grupos'])):a for a in g['afixos_candidatos']}
    bases=defaultdict(set)
    for _,_,v,_ in tr:
        for n in range(1,min(3,len(v)-1)+1):
            for lado,k,b in [('prefixo',v[:n],v[n:]),('sufixo',v[-n:],v[:-n])]:
                if (lado,k) in afixos:bases[lado,k].add(b)
    rc={tuple(r['grupos']) for r in roots['candidatos']}
    contextos=defaultdict(set)
    def trechos(v):
        for n in range(2,min(6,len(v)-1)+1):
            for i in range(len(v)-n+1):
                k=v[i:i+n]
                if k in rc:yield k,(v[:i],v[i+n:])
    for v in formas:
        if cancelar():return dict(estado='pausado')
        for k,ctx in trechos(v):contextos[k].add(ctx)
    def achar(v):
        # Formas exatas já vistas no treino nunca contam como nova evidência.
        if v in formas:return set(),set()
        aa=set()
        for n in range(1,min(3,len(v)-1)+1):
            for lado,k,b in [('prefixo',v[:n],v[n:]),('sufixo',v[-n:],v[:-n])]:
                if (lado,k) in afixos and b not in bases[lado,k]:aa.add((lado,k))
        rr={k for k,ctx in trechos(v) if ctx not in contextos[k]}
        return aa,rr
    evid_a=defaultdict(list);evid_r=defaultdict(list);docs_a=defaultdict(set);docs_r=defaultdict(set)
    obs_a=obs_r=0
    for f,pos,v,ids in teste:
        if cancelar():return dict(estado='pausado')
        aa,rr=achar(v);obs_a+=bool(aa);obs_r+=bool(rr)
        for ks,ev,ds in [(aa,evid_a,docs_a),(rr,evid_r,docs_r)]:
            for k in sorted(ks):
                ds[k].add(f)
                if len(ev[k])<5:ev[k].append(dict(face_candidata=f,linha=pos[0],segmento=pos[1],indices=list(ids),forma=list(v)))
    controle=[]
    # A permutação conserva os símbolos de cada segmento e seu tamanho, mas
    # rompe a ordem. Denominador constante no cenário, inclusive coincidências com treino.
    if teste and (afixos or rc):
        rng=random.Random(42)
        for i in range(CONTROLES):
            a=r=0
            for _,_,v,_ in teste:
                if cancelar():return dict(estado='pausado')
                z=list(v);rng.shuffle(z);aa,rr=achar(tuple(z));a+=bool(aa);r+=bool(rr)
            controle.append(dict(afixos=a,raizes=r))
        progresso('Gramática concorrente: 19 controles de ordem concluídos')
    def metrica(n,k):
        return dict(unidades_com_evidencia=n,
            fracao=round(n/max(1,len(teste)),6),media_controle=round(sum(x[k] for x in controle)/len(controle),6) if controle else None,
            p_exploratorio=round((1+sum(x[k]>=n for x in controle))/(1+len(controle)),6) if controle else None)
    # Prefixos e sufixos são relativos à ordem registrada. A ordem invertida
    # troca seus nomes, sem oferecer uma evidência independente de direção.
    return dict(estado='executado_exploratorio' if tr and teste and (afixos or rc) else 'aguarda_evidencia',
        treino=len(tr),reserva=len(te),duplicadas_excluidas=len(te)-len(novos),reserva_testada=len(teste),
        reserva_fora_orcamento=max(0,len(novos)-len(teste)),tipos_treino=len(formas),
        afixos=[dict(a,grupos_reserva=len(docs_a[k]),evidencias=evid_a[k],confirmado=False,significado=None) for k,a in afixos.items()],
        raizes=roots,afixos_com_evidencia=sum(bool(v) for v in docs_a.values()),
        raizes_com_evidencia=sum(bool(v) for v in docs_r.values()),
        metrica_afixos=metrica(obs_a,'afixos'),metrica_raizes=metrica(obs_r,'raizes'),controles=controle,
        motivo=None if tr and teste and (afixos or rc) else 'Treino, reserva inédita ou padrões elegíveis insuficientes')

def executar(out,c,prior,multi,fam,cancelar=lambda:False,progresso=lambda s:None):
    if cancelar():return dict(estado='pausado')
    out=Path(out);dest=out/NOME
    cs=preparar(c,prior,multi,fam,cancelar)
    if cs is None:return dict(estado='pausado')
    faces=sorted({l['face_candidata'] for l in c['linhas']},key=digest)
    reserva=set(faces[::5]) if len(faces)>=3 else set()
    resultados={};novos=0;reuso=0
    with closing(sqlite3.connect(out/'gramatica_concorrente.sqlite3')) as db:
        db.execute('CREATE TABLE IF NOT EXISTS cenarios(chave TEXT PRIMARY KEY,resultado TEXT)')
        for nome,ls in cs.items():
            if cancelar():return dict(estado='pausado')
            # Identidade dos dados, não o nome do cenário: cenários iguais reaproveitam a mesma análise.
            key=digest([VERSAO,GAP,CONTROLES,MAX_RESERVA,ls,sorted(reserva)])
            row=db.execute('SELECT resultado FROM cenarios WHERE chave=?',(key,)).fetchone()
            if row:r=json.loads(row[0]);reuso+=1
            else:
                progresso('Gramática concorrente — '+nome)
                r=testar(ls,reserva,cancelar,progresso)
                if cancelar() or r['estado']=='pausado':return dict(estado='pausado')
                with db:db.execute('INSERT OR REPLACE INTO cenarios VALUES(?,?)',(key,canon(r)))
                novos+=1
            resultados[nome]=dict(chave=key,medidas=medir(ls),resultado=r)
    d=dict(versao=VERSAO,estado='executado_exploratorio',grupos_treino=sorted(set(faces)-reserva),grupos_reserva=sorted(reserva),
        limiar_gap=GAP,cenarios=resultados,analises_novas=novos,analises_retomadas=reuso,traducoes_confirmadas=0,
        aviso='Partição fixa de grupos candidatos, não faces físicas confirmadas. Classificação gráfica foi ajustada no acervo inteiro; reserva linguística não é validação externa. Denominadores podem mudar entre cenários; controles descritivos sem correção de testes múltiplos. Nenhum melhor cenário ou direção selecionado, nenhuma palavra ou morfema confirmado.')
    if cancelar():return dict(estado='pausado')
    gravar(dest,d)
    return dict(estado=d['estado'],analises_novas=novos,analises_retomadas=reuso,traducoes_confirmadas=0,
        cenarios={k:dict(estado=v['resultado']['estado'],medidas=v['medidas'],afixos_com_evidencia=v['resultado']['afixos_com_evidencia'],
            raizes_com_evidencia=v['resultado']['raizes_com_evidencia'],reserva_testada=v['resultado']['reserva_testada']) for k,v in resultados.items()})
