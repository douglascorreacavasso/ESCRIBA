"""Contraste semântico por página lógica; nunca traduz por semelhança parcial."""
import json, math
from contextlib import closing
from .lexico_evidencial import conectar, chave
from .narrativas import normal


def registrar(pasta, tipo, dados):
    # Registro append-only, reconstrução determinística e validação antes de gravar.
    with closing(conectar(pasta)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS contexto_eventos(seq INTEGER PRIMARY KEY AUTOINCREMENT,tipo TEXT NOT NULL,dados TEXT NOT NULL)')
        db.execute('BEGIN IMMEDIATE')
        eventos=[(t,json.loads(d)) for t,d in db.execute('SELECT tipo,dados FROM contexto_eventos ORDER BY seq')]
        estado(eventos+[(tipo,dados)])
        db.execute('INSERT INTO contexto_eventos(tipo,dados) VALUES (?,?)',(tipo,json.dumps(dados,ensure_ascii=False,allow_nan=False)))


def carregar(pasta):
    with closing(conectar(pasta)) as db:
        db.execute('CREATE TABLE IF NOT EXISTS contexto_eventos(seq INTEGER PRIMARY KEY AUTOINCREMENT,tipo TEXT NOT NULL,dados TEXT NOT NULL)')
        return [(t,json.loads(d)) for t,d in db.execute('SELECT tipo,dados FROM contexto_eventos ORDER BY seq')]


def texto(v):
    if not isinstance(v,str) or not v.strip() or len(v)>4000:raise ValueError('Texto obrigatório (até 4000 caracteres).')
    return v.strip()


def estado(eventos):
    paginas={}; fotos={}; temas={}; ocorrencias={}
    for tipo,d in eventos:
        p=texto(d['pagina']); nota=texto(d['nota'])
        if tipo=='foto':
            sha=d['sha256'];chave(sha,[0,0,1,1])
            if sha in fotos and fotos[sha]!=p:raise ValueError('Fotografia já pertence a outra página lógica.')
            fotos[sha]=p;paginas.setdefault(p,set()).add(sha)
        elif tipo=='tema':
            if p not in paginas:raise ValueError('Cadastre a página primeiro.')
            c=normal(texto(d['conceito'])); v=d['estado']
            if v not in ('presente','ausente','desconhecido'):raise ValueError('Estado temático inválido.')
            temas[p,c]=(v,nota)
        elif tipo=='ocorrencia':
            if p not in paginas:raise ValueError('Cadastre a página primeiro.')
            k=d['inscricao'];chave(k,[0,0,1,1]);v=d['estado']
            if v not in ('presente_revisado','ausente_revisado','incerto'):raise ValueError('Estado gráfico inválido.')
            if v=='presente_revisado':
                if fotos.get(d['sha256'])!=p:raise ValueError('Fotografia não pertence à página.')
                chave(d['sha256'],d['caixa'])
            ocorrencias[p,k]=(v,nota,d)
        else:raise ValueError('Tipo de registro inválido.')
    return paginas,fotos,temas,ocorrencias


def fisher(a,b,c,d):
    # Cauda unilateral de enriquecimento; descritiva, sem correção de testes múltiplos.
    n=a+b+c+d; r=a+b; h=a+c
    if not n:return None
    den=math.comb(n,r)
    return sum(math.comb(h,k)*math.comb(n-h,r-k) for k in range(max(a,r-(n-h)),min(h,r)+1))/den


def investigar(lexico,eventos):
    paginas,fotos,temas,oc=estado(eventos)
    origem=fotos.get(lexico['origem_sha256']); resultados=[];links=[]
    for a in lexico['inscricoes']:
        k=a['chave']; conceitos={c['conceito'] for c in a['conceitos'] if c.get('estado')!='rejeitado_usuario'}; parc=[]
        for link in lexico.get('ocorrencias_parciais',[]):
            if link['origem']!=k:continue
            p=fotos.get(link['sha256']);parc.append(dict(link,pagina_logica=p,usada_como_presenca=False))
        for c in sorted(conceitos):
            grupos={s:[] for s in ('alvo_presente','alvo_ausente','controle_presente','controle_ausente','tema_desconhecido','grafia_desconhecida','origem_excluida')}
            for p in sorted(paginas):
                # Sem identificação da página de origem, não há independência verificável.
                if origem is None or p==origem:grupos['origem_excluida'].append(p);continue
                t=temas.get((p,c),('desconhecido',''))[0];g=oc.get((p,k),('incerto','',{}))[0]
                if t=='desconhecido':grupos['tema_desconhecido'].append(p);continue
                if g=='incerto':grupos['grafia_desconhecida'].append(p);continue
                grupos[('alvo' if t=='presente' else 'controle')+'_'+('presente' if g=='presente_revisado' else 'ausente')].append(p)
            x,y,z,w=[len(grupos[s]) for s in ('alvo_presente','alvo_ausente','controle_presente','controle_ausente')]
            suficiente=x+y>=2 and z+w>=2
            contraste=x/(x+y)-z/(z+w) if suficiente else None
            resultados.append(dict(inscricao=a['id'],chave=k,conceito=c,grupos=grupos,contagens=[x,y,z,w],contraste=contraste,p_descritivo=fisher(x,y,z,w) if suficiente else None,estado='contraste_exploratorio' if suficiente else 'evidencia_insuficiente',significado=None,pronuncia=None))
        a_parc=dict(id=a['id'],candidatos=parc,paginas_logicas_candidatas=sorted({v['pagina_logica'] for v in parc if v['pagina_logica'] and v['pagina_logica']!=origem}))
        # keep links per inscription independent of candidate semantic count
        links.append(a_parc)
    return dict(versao=1,origem_logica=origem,paginas_logicas=len(paginas),fotos=len(fotos),resultados=resultados,links=links,comparacoes_com_controle=sum(r['contraste'] is not None for r in resultados),significados_confirmados=0,aviso='Só presença/ausência explicitamente revisadas entram no contraste. Ausência de candidato não equivale a ausência de símbolo. Página lógica não é fonte linguística independente. Estatística exploratória, sem correção por múltiplos testes.')
