"""Combinações gráficas em treino/reserva; nenhum componente é grafema confirmado."""
from collections import defaultdict,Counter
from itertools import combinations
import random
from .livro_digital import digest
from .contextos_componentes import investigar as investigar_contextos

CONTROLES=19
LIMITE_PADROES=200

def publico(r):
    return {k:r[k] for k in ('id','ocorrencia','face_candidata','sha256_fonte','caixa','caixa_grade','grupo','tipo')}

def relacao(a,b):
    # Ordem das classes fixa; posição relativa na grade, não ordem de escrita.
    x,y,X,Y=a['caixa_grade'];u,v,U,V=b['caixa_grade']
    dx=(u+U-x-X)/2;dy=(v+V-y-Y)/2
    if max(abs(dx),abs(dy))<4:return 'sobreposto'
    if abs(dx)>1.5*abs(dy):return 'direita' if dx>0 else 'esquerda'
    if abs(dy)>1.5*abs(dx):return 'abaixo' if dy>0 else 'acima'
    return ('abaixo' if dy>0 else 'acima')+'_'+('direita' if dx>0 else 'esquerda')

def motivos(slots,classes):
    # Apenas partes da mesma ocorrência, nunca unir fragmentos de símbolos vizinhos.
    d=defaultdict(list)
    for r in slots:
        if r['id'] in classes:d[r['ocorrencia']].append(r)
    for occ,rs in sorted(d.items()):
        vistos=set()
        for a,b in combinations(rs,2):
            ca,cb=classes[a['id']],classes[b['id']]
            if ca==cb:continue
            if ca>cb:a,b=b,a;ca,cb=cb,ca
            k=(ca,cb,relacao(a,b))
            if k not in vistos:
                vistos.add(k);yield k,a,b

def investigar(rows,arestas,cancelar=lambda:False,progresso=lambda s:None,reserva=None,corpus=None):
    # Partição anterior ao aprendizado de classes. Permite reserva explícita só nos testes.
    faces=sorted({r['face_candidata'] for r in rows},key=digest)
    if reserva is None:reserva=set(faces[::5]) if len(faces)>=5 else set()
    else:reserva=set(reserva)
    tr={r['id']:r for r in rows if r['face_candidata'] not in reserva}
    te={r['id']:r for r in rows if r['face_candidata'] in reserva}
    adj=defaultdict(set)
    for a,b in arestas:
        if cancelar():return None
        adj[a].add(b);adj[b].add(a)
    # Componentes conexos exclusivamente no treino; só aceitar cliques completas.
    vistos=set();classes={};familias=[];recusas=Counter();membros={}
    for i in sorted(tr):
        if cancelar():return None
        if i in vistos:continue
        stack=[i];vistos.add(i);g=[]
        while stack:
            u=stack.pop();g.append(u)
            for v in sorted(adj[u]&tr.keys()):
                if v not in vistos:vistos.add(v);stack.append(v)
        fs={tr[x]['face_candidata'] for x in g}
        if len(fs)<3:recusas['suporte_insuficiente']+=len(g);continue
        if len(g)>64 or any(len(adj[x]&set(g))!=len(g)-1 for x in g):
            recusas['cadeia_ou_ambiguidade']+=len(g);continue
        k='PARTE_'+digest(sorted(g))[:20];membros[k]=set(g)
        for x in g:classes[x]=k
        familias.append(dict(id=k,faces_treino=len(fs),membros=[publico(tr[x]) for x in sorted(g)],confirmado=False))
    # A reserva não altera classes nem protótipos. Só atribuir se todos os membros
    # forem apoios diretos e uma única classe passar.
    atrib={};amb=0
    for i in sorted(te):
        if cancelar():return None
        cs={classes[j] for j in adj[i] if j in classes}
        ok=[k for k in sorted(cs) if membros[k]<=adj[i]]
        if len(ok)==1:atrib[i]=ok[0]
        elif len(ok)>1:amb+=1
    # Aprender padrões com dois grupos de faces e ocorrências distintas.
    docs=defaultdict(set);exemplos=defaultdict(list)
    for k,a,b in motivos(list(tr.values()),classes):
        docs[k].add(a['face_candidata'])
        if len(exemplos[k])<5:exemplos[k].append([publico(a),publico(b)])
    ks=sorted((k for k in docs if len(docs[k])>=2),key=lambda k:(-len(docs[k]),k))
    ret=set(ks[:LIMITE_PADROES])
    # Excluir ocorrências de reserva com família gráfica inteira já observada no treino.
    # Assim uma mera repetição do mesmo símbolo conhecido não conta como combinação nova.
    grupos_treino={r['grupo'] for r in tr.values() if r['grupo'] is not None}
    slots=[r for i,r in te.items() if i in atrib and r['grupo'] not in grupos_treino]
    slots.sort(key=lambda r:r['id'])
    byface=defaultdict(list)
    for r in slots:byface[r['face_candidata']].append(r['id'])
    obs=defaultdict(set);ev=defaultdict(list);nobs=set();poss=set()
    for k,a,b in motivos(slots,atrib):
        if cancelar():return None
        poss.add(a['ocorrencia'])
        if k not in ret:continue
        obs[k].add(a['face_candidata']);nobs.add(a['ocorrencia'])
        if len(ev[k])<5:ev[k].append([publico(a),publico(b)])
    ctrl=[]
    # Permutar rótulos nos lugares ocupados, dentro da própria face. Preserva
    # número de partes classificadas por ocorrência e inventário local da face.
    moveis=sum(len(ids) for ids in byface.values() if len({atrib[i] for i in ids})>=2)
    if ret and poss and moveis:
        rng=random.Random(42)
        for _ in range(CONTROLES):
            if cancelar():return None
            perm=dict(atrib)
            for f,ids in sorted(byface.items()):
                vals=[atrib[i] for i in ids];rng.shuffle(vals);perm.update(zip(ids,vals))
            ctrl.append(len({a['ocorrencia'] for k,a,b in motivos(slots,perm) if k in ret}))
        progresso('Combinações gráficas: 19 controles de permutação concluídos')
    padroes=[dict(classes=list(k[:2]),relacao=k[2],faces_treino=len(docs[k]),faces_reserva=len(obs[k]),
        exemplos_treino=exemplos[k],evidencias_reserva=ev[k],confirmado=False,significado=None) for k in ks[:LIMITE_PADROES]]
    # Denominador fixo: todas as ocorrências com ao menos dois slots classificados.
    counts=Counter(r['ocorrencia'] for r in slots);den=sum(v>=2 for v in counts.values())
    contextos=investigar_contextos(corpus,list(tr.values()),list(te.values()),classes,atrib,cancelar,progresso)
    if contextos is None:return None
    return dict(estado='executado_exploratorio' if ctrl else 'aguarda_evidencia',familias_treino=familias,
        contextos_componentes=contextos,
        partes_treino=len(tr),partes_reserva=len(te),partes_classificadas_reserva=len(atrib),partes_ambiguas_reserva=amb,
        partes_reserva_excluidas_grupo_conhecido=len(atrib)-len(slots),partes_moveis=moveis,
        grupos_treino=sorted(set(faces)-reserva),grupos_reserva=sorted(reserva),recusas=dict(recusas),
        padroes_elegiveis=len(ks),padroes_testados=len(padroes),padroes_com_evidencia=sum(bool(obs[k]) for k in ret),
        ocorrencias_reserva_elegiveis=den,ocorrencias_reserva_com_evidencia=len(nobs),controles=ctrl,
        p_exploratorio=round((1+sum(v>=len(nobs) for v in ctrl))/(1+len(ctrl)),6) if ctrl else None,
        padroes=padroes,traducoes_confirmadas=0,
        aviso='Combinações de partes gráficas, não palavras ou morfemas. Classes aprendidas só no treino, reserva por face candidata e não face física verificada; extração e seleção global anteriores podem introduzir dependência. Controle conserva rótulos por face e posições, não comprova língua. P exploratório sem correção de múltiplos testes. Sem atribuição automática de significado.')
