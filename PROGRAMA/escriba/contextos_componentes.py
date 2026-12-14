"""Contextos de componentes gráficos, sem atribuição de som ou significado."""
from collections import defaultdict,Counter
import random
from .livro_digital import digest
from .correlacao_textual import caixa

CONTROLES=39
LIMITE=200

def vizinhos(c,cancelar):
    # Identidade exata de fonte e caixa, conforme o catálogo posicional.
    idx=defaultdict(list)
    for l in c['linhas']:
        if cancelar():return None
        ts=l['tokens'];bs=l['caixas']
        if len(ts)!=len(bs):raise ValueError('Comprimento de tokens e caixas divergente')
        sha=l['captura'].split(':')
        if len(sha)!=3 or sha[0]!='1' or sha[2]!='imagem':continue
        for i,b in enumerate(bs):
            if b is None:continue
            b=caixa(b)
            if b is None:continue
            k=digest([sha[1],b])[:24]
            row=dict(ocorrencia=k,sha256_fonte=sha[1],face_candidata=l['face_candidata'],
                linha=l['id'],indice=i,caixa=list(b),grupo=ts[i],contexto=None)
            # Só vizinhos imediatamente contíguos, com caixas e grupos originais.
            if 0<i<len(ts)-1 and ts[i-1] is not None and ts[i+1] is not None:
                a=caixa(bs[i-1]) if bs[i-1] is not None else None
                z=caixa(bs[i+1]) if bs[i+1] is not None else None
                if a is not None and z is not None:
                    def perto(x,y):
                        gap=y[0]-x[2]
                        return 0<=gap<=.65*max(x[2]-x[0],y[2]-y[0])
                    if perto(a,b) and perto(b,z):
                        row['contexto']=[ts[i-1],ts[i+1]]
                        row['caixas_vizinhas']=[list(a),list(z)]
            idx[k].append(row)
    return idx

def reunir(rows,classes,idx,cancelar):
    slots=defaultdict(list)
    for r in rows:
        if cancelar():return None
        if r['id'] in classes:slots[r['ocorrencia']].append(r)
    ret=[];rec=Counter()
    for occ,parts in sorted(slots.items()):
        if cancelar():return None
        loc=idx.get(occ,[])
        if len(loc)!=1:rec['local_ausente_ou_ambiguo']+=1;continue
        l=loc[0]
        if any(p['face_candidata']!=l['face_candidata'] or p['sha256_fonte']!=l['sha256_fonte']
            or caixa(p['caixa'])!=tuple(l['caixa']) or p['grupo']!=l['grupo'] for p in parts):
            rec['proveniencia_divergente']+=1;continue
        if l['contexto'] is None:rec['sem_vizinhos_contiguos']+=1;continue
        # Assinatura parcial: apenas componentes classificados, nunca ausência de componente.
        sig=tuple(sorted({classes[p['id']] for p in parts}))
        ret.append(dict(l,classes=list(sig),partes=[dict(id=p['id'],classe=classes[p['id']],caixa_grade=p['caixa_grade']) for p in parts]))
    return ret,dict(rec)

def investigar(c,tr,te,classes,atrib,cancelar=lambda:False,progresso=lambda s:None):
    if cancelar():return None
    if c is None:return dict(estado='aguarda_corpus',padroes_testados=0,padroes_com_evidencia=0,
        reserva_elegivel=0,reserva_com_evidencia=0,controles=[],traducoes_confirmadas=0)
    idx=vizinhos(c,cancelar)
    if idx is None:return None
    a=reunir(tr,classes,idx,cancelar);b=reunir(te,atrib,idx,cancelar)
    if a is None or b is None:return None
    treino,rt=a;reserva,rr=b
    docs=defaultdict(set);grupos=defaultdict(set);formas=defaultdict(set);ev=defaultdict(list)
    # Exigir dois grupos centrais diferentes e conhecidos no treino para
    # procurar componentes comuns em símbolos distintos no mesmo contexto.
    for r in treino:
        if cancelar():return None
        if r['grupo'] is None:continue
        for k in r['classes']:
            key=(*r['contexto'],k)
            docs[key].add(r['face_candidata']);grupos[key].add(r['grupo'])
            formas[key].add(tuple(r['classes']))
            if len(ev[key])<5:ev[key].append(r)
    ks=sorted((k for k in docs if len(docs[k])>=2 and len(grupos[k])>=2),
        key=lambda k:(-len(docs[k]),-len(grupos[k]),k))
    ret=set(ks[:LIMITE]);contextos={k[:2] for k in ret}
    conhecidos={r['grupo'] for r in tr if r['grupo'] is not None}
    # Reserva de grupo central não visto no treino; não confundir repetição
    # integral conhecida com reutilização do componente. Desconhecidos continuam candidatos.
    novos=[r for r in reserva if r['grupo'] not in conhecidos and tuple(r['contexto']) in contextos]
    obs=defaultdict(list);df=defaultdict(set);novas_assinaturas=defaultdict(set)
    acertos=set()
    for r in novos:
        if cancelar():return None
        for cl in r['classes']:
            k=(*r['contexto'],cl)
            if k not in ret:continue
            acertos.add(r['ocorrencia']);df[k].add(r['face_candidata'])
            if tuple(r['classes']) not in formas[k]:novas_assinaturas[k].add(tuple(r['classes']))
            if len(obs[k])<5:obs[k].append(r)
    # Permutar assinaturas parciais inteiras entre ocorrências da mesma face
    # com igual quantidade de classes: preserva coocorrências internas e inventário.
    # Usar toda a reserva de contexto novo/antigo elegível a grupo, não só acertos.
    pool=[r for r in reserva if r['grupo'] not in conhecidos]
    buckets=defaultdict(list)
    for r in pool:buckets[(r['face_candidata'],len(r['classes']))].append(r)
    moveis=sum(len(rs) for rs in buckets.values() if len({tuple(r['classes']) for r in rs})>1)
    ctrl=[]
    if ret and novos and moveis:
        rng=random.Random(42)
        for _ in range(CONTROLES):
            if cancelar():return None
            total=0
            for _,rs in sorted(buckets.items()):
                sigs=[r['classes'] for r in rs];rng.shuffle(sigs)
                for r,sig in zip(rs,sigs):
                    if any((*r['contexto'],k) in ret for k in sig):total+=1
            ctrl.append(total)
        progresso('Contextos de componentes: 39 permutações concluídas')
    return dict(estado='executado_exploratorio' if ctrl else 'aguarda_evidencia',
        ocorrencias_treino=len(treino),ocorrencias_reserva=len(reserva),recusas_treino=rt,recusas_reserva=rr,
        padroes_elegiveis=len(ks),padroes_testados=len(ret),padroes_com_evidencia=sum(bool(df[k]) for k in ret),
        padroes_com_assinatura_nova=sum(bool(novas_assinaturas[k]) for k in ret),
        reserva_elegivel=len(novos),reserva_com_evidencia=len(acertos),reserva_grupo_desconhecido=sum(r['grupo'] is None for r in novos),
        assinaturas_moveis=moveis,controles=ctrl,
        p_exploratorio=round((1+sum(x>=len(acertos) for x in ctrl))/(1+len(ctrl)),6) if ctrl else None,
        padroes=[dict(vizinhos=list(k[:2]),classe=k[2],faces_treino=len(docs[k]),
            grupos_centrais_treino=sorted(grupos[k]),assinaturas_treino=[list(s) for s in sorted(formas[k])],
            faces_reserva=len(df[k]),assinaturas_novas=[list(s) for s in sorted(novas_assinaturas[k])],
            exemplos_treino=ev[k],evidencias_reserva=obs[k],confirmado=False,significado=None) for k in ks[:LIMITE]],
        traducoes_confirmadas=0,
        aviso='Contextos de vizinhos gráficos originais, sem atravessar lacunas, com limites espaciais fixos. Assinaturas parciais não demonstram ausência ou mudança de morfema. Reserva por face candidata, reconhecimento original global; sem independência física comprovada. Permutações descritivas, sem ajuste múltiplo. Não inferir idioma, som ou significado.')
