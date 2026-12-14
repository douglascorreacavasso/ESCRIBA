"""Hipóteses de escrita: classes distribucionais, não fonemas.
Um modelo de duas classes é testável sem inventar vogais ou consoantes.
"""
import json,random,sqlite3
from pathlib import Path
from contextlib import closing
from collections import Counter,defaultdict
from statistics import mean
from .livro_digital import digest,canon
from .gramatica_concorrente import preparar
from .linguistica_autonoma import referencias,referencias_embutidas
from .lingua import comparar_amostras
from .retroativo import gravar

VERSAO=1
NOME='HIPOTESES_ESCRITA.json'
CONTROLES=99
MAX_TIPOS=512
MAX_TREINO=12000
MAX_RESERVA=4000

def segmentos(linhas,cancelar):
    rows=[]
    for l in linhas:
        if cancelar():return None
        ts=l['tokens'];bs=l['caixas']
        if len(ts)!=len(bs):raise ValueError('Caixas e tokens incompatíveis')
        buf=[]
        for t,b in zip(ts+[None],bs+[None]):
            if t is None or b is None:
                if buf:rows.append((l['face_candidata'],l['id'],tuple(buf)));buf=[]
            else:buf.append(t)
    return rows

def aprender(tr,cancelar):
    cnt=Counter();docs=defaultdict(set)
    for f,_,s in tr:
        cnt.update(s)
        for t in set(s):docs[t].add(f)
    tipos=sorted((t for t in cnt if cnt[t]>=3 and len(docs[t])>=2),key=lambda t:(-cnt[t],t))[:MAX_TIPOS]
    elig=set(tipos);arestas=defaultdict(Counter);n=0
    for _,_,s in tr:
        if cancelar():return None
        for a,b in zip(s,s[1:]):
            if a in elig and b in elig:
                n+=1
                if a!=b:arestas[a][b]+=1;arestas[b][a]+=1
    ativos=[t for t in tipos if arestas[t]]
    if n<100 or len(ativos)<4:return dict(estado='aguarda_evidencia',pares_treino=n,tipos_elegiveis=len(ativos))
    # Max-cut aproximado, quatro inicializações determinísticas. Seleção só no treino.
    best=None
    for seed in range(4):
        rng=random.Random(42+seed);cls={t:rng.randrange(2) for t in ativos}
        ordem=sorted(ativos,key=lambda t:(-sum(arestas[t].values()),t))
        for _ in range(20):
            if cancelar():return None
            mudou=False
            for t in ordem:
                saldo=sum(v if cls[t]==cls[u] else -v for u,v in arestas[t].items())
                if saldo>0:cls[t]=1-cls[t];mudou=True
            if not mudou:break
        score=sum(v for t in ativos for u,v in arestas[t].items() if cls[t]!=cls[u])//2
        if best is None or score>best[0]:best=(score,cls)
    score,cls=best
    # Canonizar a troca arbitrária A/B. Rótulos não correspondem a sons.
    if cls[min(cls)]==1:cls={t:1-v for t,v in cls.items()}
    return dict(estado='treinado',pares_treino=n,tipos_elegiveis=len(ativos),
        classes={t:'A' if cls[t]==0 else 'B' for t in sorted(cls)},
        alternancia_treino=round(score/n,6),reinicios=4)

def testar(rows,reserva,cancelar=lambda:False,progresso=lambda s:None):
    tr=[r for r in rows if r[0] not in reserva]
    te=[r for r in rows if r[0] in reserva]
    # Não reaproveitar segmentos visualmente idênticos entre treino e reserva.
    tr.sort(key=lambda r:digest(r));tr=tr[:MAX_TREINO]
    formas={r[2] for r in tr}
    novos=[r for r in te if r[2] not in formas]
    novos.sort(key=lambda r:digest(r));teste=novos[:MAX_RESERVA]
    m=aprender(tr,cancelar)
    if m is None or cancelar():return dict(estado='pausado')
    d=dict(m,segmentos_treino=len(tr),segmentos_reserva=len(te),
        duplicados_excluidos=len(te)-len(novos),reserva_testada=len(teste),
        reserva_fora_orcamento=max(0,len(novos)-len(teste)),fonemas_confirmados=0)
    if m['estado']!='treinado':return d
    cls=m['classes'];runs=[];evid=[];total=0
    for f,l,s in teste:
        if cancelar():return dict(estado='pausado')
        total+=max(0,len(s)-1);buf=[]
        for t in s+(None,):
            if t not in cls:
                if len(buf)>=2:
                    runs.append(tuple(buf))
                    if len(evid)<30:evid.append(dict(face_candidata=f,linha=l,grupos=buf[:],classes=[cls[x] for x in buf]))
                buf=[]
            else:buf.append(t)
    n=sum(len(s)-1 for s in runs)
    d.update(pares_reserva_total=total,pares_reserva_classificados=n,cobertura_reserva=round(n/max(1,total),6),evidencias=evid)
    if n<30:
        d.update(estado='aguarda_evidencia',motivo='Menos de 30 pares reservados com classes conhecidas')
        return d
    def alterna(s):return sum(cls[a]!=cls[b] for a,b in zip(s,s[1:]))
    obs=sum(alterna(s) for s in runs)
    rng=random.Random(42);controle=[]
    for _ in range(CONTROLES):
        if cancelar():return dict(estado='pausado')
        x=0
        for s in runs:
            if cancelar():return dict(estado='pausado')
            z=list(s);rng.shuffle(z);x+=alterna(z)
        controle.append(x/n)
    p=(1+sum(v>=obs/n for v in controle))/(1+len(controle))
    d.update(estado='executado_exploratorio',alternancia_reserva=round(obs/n,6),
        media_controle=round(mean(controle),6),p_exploratorio=round(p,6),permutacoes=len(controle),
        controles=[round(x,6) for x in controle])
    return d

def executar(base,out,c,prior,multi,fam,cancelar=lambda:False,progresso=lambda s:None):
    if cancelar():return dict(estado='pausado')
    base=Path(base);out=Path(out)
    cs=preparar(c,prior,multi,fam,cancelar)
    if cs is None:return dict(estado='pausado')
    faces=sorted({l['face_candidata'] for l in c['linhas']},key=digest)
    reserva=set(faces[::5]) if len(faces)>=3 else set()
    refs=[];vistos=set()
    for m,t,h in list(referencias(base))+list(referencias_embutidas()):
        if h not in vistos:refs.append((m,t,h));vistos.add(h)
    refs=refs[:32];results={};novos=0;reuso=0
    with closing(sqlite3.connect(out/'hipoteses_escrita.sqlite3')) as db:
        db.execute('CREATE TABLE IF NOT EXISTS cenarios(chave TEXT PRIMARY KEY,resultado TEXT)')
        for nome,ls in cs.items():
            if cancelar():return dict(estado='pausado')
            rows=segmentos(ls,cancelar)
            if rows is None:return dict(estado='pausado')
            key=digest([VERSAO,rows,sorted(reserva),[(m,h) for m,_,h in refs],
                CONTROLES,MAX_TIPOS,MAX_TREINO,MAX_RESERVA])
            old=db.execute('SELECT resultado FROM cenarios WHERE chave=?',(key,)).fetchone()
            if old:r=json.loads(old[0]);reuso+=1
            else:
                progresso('Hipóteses de escrita — '+nome)
                a=testar(rows,reserva,cancelar,progresso)
                if cancelar() or a['estado']=='pausado':return dict(estado='pausado')
                b=comparar_amostras([list(s) for _,_,s in rows],refs,cancelar)
                if cancelar() or b['estado']=='pausado':return dict(estado='pausado')
                r=dict(classes_distribucionais=a,comparacao_frequencias=b)
                with db:db.execute('INSERT OR REPLACE INTO cenarios VALUES(?,?)',(key,canon(r)))
                novos+=1
            results[nome]=r
    d=dict(versao=VERSAO,estado='executado_exploratorio',cenarios=results,
        grupos_treino=sorted(set(faces)-reserva),grupos_reserva=sorted(reserva),
        referencias_textuais=[dict(idioma=m['idioma'],escrita=m['escrita'],fonte=m['fonte'],sha256=h) for m,_,h in refs],
        hipoteses=[
            dict(id='classes',hipotese='Duas classes distribucionais alternantes',estado='testada_experimentalmente',
                nota='Resultados por cenário; se amostra insuficiente, o teste não é concluído. Não equivale a vogais e consoantes.'),
            dict(id='han_cursivo',hipotese='Semelhança com caligrafia chinesa cursiva',estado='aguarda_referencias_visuais',
                nota='A referência textual Han não contém imagens de caligrafia nem rótulos de traços.'),
            dict(id='elfico',hipotese='Semelhança com escrita élfica',estado='aguarda_referencias_visuais_e_modo',
                nota='É necessário definir o sistema e modo de escrita e possuir amostras com correspondências documentadas.'),
            dict(id='cantada',hipotese='Escrita cantada ou fonética',estado='aguarda_ancoras_foneticas',
                nota='Sem áudio associado ou pares símbolo-som verificáveis, não atribuir pronúncia.'),
            dict(id='mista',hipotese='Combinação de tradições gráficas',estado='nao_testada_visualmente')],
        analises_novas=novos,analises_retomadas=reuso,fonemas_confirmados=0,traducoes_confirmadas=0,
        aviso='Classes A/B são partição exploratória de transições, aprendida no treino; não são fonemas. Reserva por grupo candidato, não validação independente de reconhecimento gráfico. Permutações preservam inventário de cada trecho e lacunas; p não ajustado por múltiplos cenários. Perfis textuais não medem forma de escrita, não permitem identificar chinês cursivo, escrita élfica ou idioma. Nenhuma hipótese selecionada.')
    if cancelar():return dict(estado='pausado')
    gravar(out/NOME,d)
    return dict(estado=d['estado'],analises_novas=novos,analises_retomadas=reuso,fonemas_confirmados=0,traducoes_confirmadas=0,
        cenarios={k:dict(estado=v['classes_distribucionais']['estado'],
            pares_reserva=v['classes_distribucionais'].get('pares_reserva_classificados',0),
            alternancia=v['classes_distribucionais'].get('alternancia_reserva'),
            comparacao_textual=v['comparacao_frequencias']['estado']) for k,v in results.items()})
