"""Comparação de regiões selecionadas independentemente da narrativa.
Três tratamentos de tinta são hipóteses da mesma foto, não votos independentes.
"""
from pathlib import Path
import hashlib,json,math,itertools
import numpy as np
from .zoom_simbolos import ler_nativo,recorte
from .revisao_estrutural import perfis,comparar
from .lexico_evidencial import chave,digest
from .laboratorio import save

MODOS=('contraste_relativo','iluminacao','adaptativo')
LIMITE=64

def registrar(pasta,path,caixa,pagina,tipo='incerto'):
    p=Path(path); base=Path(pasta).resolve()
    if p.name!='original.bin' or p.resolve().parent.parent!=base:raise ValueError('Selecione foto importada deste livro.')
    r={'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'caixa':list(map(float,caixa)),'pagina':str(pagina).strip(),'tipo':tipo,'arquivo':p.parent.name}
    _validar(r); ident=chave(r['sha256'],r['caixa']);d=base/'recorrencias';d.mkdir(exist_ok=True)
    f=d/(ident+'.json');save(f,r);return f

def _validar(r):
    chave(r['sha256'],r['caixa'])
    if not isinstance(r['pagina'],str) or not r['pagina'].strip() or len(r['pagina'])>128:raise ValueError('Identifique a página lógica.')
    if r['tipo'] not in ('incerto','emblema','inscricao','controle_visual'):raise ValueError('Tipo inválido')

def listar(pasta):
    base=Path(pasta);fs=sorted((base/'recorrencias').glob('*.json'))
    if len(fs)>5000:raise ValueError('Mais de 5.000 registros locais.')
    out=[]
    for f in fs:
        if f.stat().st_size>10000:raise ValueError('Registro muito grande')
        r=json.loads(f.read_text(encoding='utf8'));_validar(r)
        if r['arquivo']!='p_'+r['sha256']:raise ValueError('Origem inválida')
        out.append((r,base/r['arquivo']/'original.bin'))
    return out

def preparar(crop):
    if min(crop.shape[:2])<40 or crop.shape[0]*crop.shape[1]>500000:raise ValueError('Região deve ter >=40 pixels em ambos os eixos e até 0,5 MP')
    return {k:v for k,v in perfis(crop).items() if k in MODOS and v is not None}

def contrastar(a,b):
    vals={k:comparar(a[k],b[k])['custo'] for k in MODOS if k in a and k in b}
    if len(vals)<3:return {'estado':'insuficiente','distancia':None,'tratamentos':vals}
    d=float(np.median(list(vals.values()))); dispersao=max(vals.values())-min(vals.values())
    return {'estado':'proximo_experimental' if max(vals.values())<=.65 and dispersao<=.22 else 'distante_no_modelo' if min(vals.values())>=.85 else 'inconclusivo','distancia':round(d,6),'dispersao':round(dispersao,6),'tratamentos':vals}

def investigar(itens):
    if not 2<=len(itens)<=LIMITE:raise ValueError('Selecione 2 a 64 regiões.')
    perf={}; ns={}; erros=[]; paginas={}; grupos={}
    for r,p in itens:
        _validar(r);k=chave(r['sha256'],r['caixa']);p=Path(p)
        if r['sha256'] in paginas and paginas[r['sha256']]!=r['pagina']:raise ValueError('Mesma foto com duas páginas lógicas.')
        if k in ns:
            if any(ns[k][f]!=r[f] for f in ('pagina','tipo')):raise ValueError('Região duplicada com metadados contraditórios.')
            continue
        paginas[r['sha256']]=r['pagina'];ns[k]={**r,'id':k,'significado':None,'pronuncia':None}
        try:
            if p.stat().st_size>40_000_000 or hashlib.sha256(p.read_bytes()).hexdigest()!=r['sha256']:raise ValueError('Origem alterada ou inválida')
            crop,_=recorte(ler_nativo(p),r['caixa'],0);perf[k]=preparar(crop);ns[k]['pixels_nativos']=list(crop.shape[:2]);ns[k]['tratamentos_validos']=len(perf[k])
        except (ValueError,OSError) as e:erros.append({'id':k,'erro':str(e)})
        grupos.setdefault(r['pagina'],[]).append(k)
    pares=[]
    for x,y in itertools.combinations(sorted(perf),2):
        a,b=ns[x],ns[y]
        if a['sha256']==b['sha256'] or a['pagina']==b['pagina']:continue
        rr=contrastar(perf[x],perf[y]);pares.append(dict(rr,origem=x,destino=y,controle_visual='controle_visual' in (a['tipo'],b['tipo']),transferencia_semantica=False))
    pares.sort(key=lambda r:(r['distancia'] is None,r['distancia'] if r['distancia'] is not None else 999,r['origem'],r['destino']))
    # Controles calibram a especificidade local; não são negativos linguísticos.
    for r in pares:
        if r['estado']!='proximo_experimental' or r['controle_visual']:continue
        concorr=[v['distancia'] for v in pares if v['controle_visual'] and v['distancia'] is not None and (r['origem'] in (v['origem'],v['destino']) or r['destino'] in (v['origem'],v['destino']))]
        r['controle_mais_proximo']=min(concorr) if concorr else None
        r['prioridade']='revisar' if concorr and min(concorr)>r['distancia']+.08 else 'controle_insuficiente_ou_concorrente'
    grafos=[]
    for pg,ids in sorted(grupos.items()):
        nos={};arestas=[]
        for k in ids:
            a=ns[k];f='foto:'+a['sha256'];i='inscricao:'+k
            nos[f]=dict(id=f,tipo='fotografia',sha256=a['sha256']);nos[i]=dict(id=i,tipo='inscricao',chave=k,caixa=a['caixa'],significado=None,pronuncia=None)
            arestas.append(dict(origem=f,destino=i,tipo='contem_regiao'))
        grafos.append(dict(versao=1,pagina_logica=pg,nos=list(nos.values()),arestas=arestas,hipoteses=[],fila=[]))
    return dict(versao=1,regioes=list(ns.values()),grafos=grafos,pares=pares,erros=erros,resumo=dict(regioes=len(ns),paginas=len(grupos),comparacoes=len(pares),proximos=sum(x['estado']=='proximo_experimental' for x in pares),distantes=sum(x['estado']=='distante_no_modelo' for x in pares),inconclusivos=sum(x['estado']=='inconclusivo' for x in pares),insuficientes=sum(x['estado']=='insuficiente' for x in pares),controles=sum(x['controle_visual'] for x in pares),significados_confirmados=0,pronuncias_confirmadas=0),aviso='Regiões selecionadas, não segmentação automática. Limiares experimentais não calibrados no livro. Controles visuais não são negativos linguísticos. Grafos por página não implicam independência semântica.')

def guardar(pasta,r):
    p=Path(pasta);f=p/('recorrencias_'+digest(r)[:24]+'.json');save(f,r)
    for g in r['grafos']:save(p/('grafo_investigativo_'+digest(g)[:24]+'.json'),g)
    return f
