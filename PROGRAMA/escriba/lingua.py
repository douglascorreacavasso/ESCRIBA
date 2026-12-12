"""Comparação exploratória de corpora locais, sem identificação automática."""
import hashlib, json, math, unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from datetime import datetime, timezone
from .laboratorio import save
from .investigacao import entropia, teste_sequencias

def texto_linhas(texto):
    return [[c for c in unicodedata.normalize('NFC', l).casefold() if unicodedata.category(c)[0] in 'LM'] for l in texto.splitlines() if l.strip()]

def perfil(linhas):
    c=Counter(x for l in linhas for x in l); n=sum(c.values())
    if n<100: raise ValueError('Amostra insuficiente: mínimo de 100 unidades.')
    ranks=sorted(c.values(),reverse=True)
    buckets=[sum(ranks[a:b])/n for a,b in [(0,1),(1,3),(3,7),(7,15),(15,31),(31,63),(63,len(ranks))]]
    pares=Counter((a,b) for l in linhas for a,b in zip(l,l[1:]))
    return dict(unidades=n,tipos=len(c),entropia=entropia(c),faixas=buckets,
                repeticao=sum(v for (a,b),v in pares.items() if a==b)/max(1,sum(pares.values())))

class Biblioteca:
    def __init__(self,pasta):
        self.pasta=Path(pasta);self.pasta.mkdir(parents=True,exist_ok=True)
    def importar(self,arquivo,idioma,escrita,fonte,licenca):
        if not all(s.strip() for s in (idioma,escrita,fonte,licenca)):raise ValueError('Preencha todos os metadados.')
        f=Path(arquivo)
        if f.stat().st_size>2_000_000:raise ValueError('Limite de 2 MB por corpus.')
        raw=f.read_bytes(); sha=hashlib.sha256(raw).hexdigest()
        dados=dict(idioma=idioma,escrita=escrita,fonte=fonte,licenca=licenca,sha256=sha,
          data=datetime.now(timezone.utc).isoformat(),perfil=perfil(texto_linhas(raw.decode('utf-8-sig'))))
        chave=hashlib.sha256(json.dumps([sha,idioma,escrita,fonte,licenca]).encode()).hexdigest()
        save(self.pasta/(chave+'.json'),dados)
        return dados
    def listar(self):
        return [json.loads(p.read_text(encoding='utf8')) for p in sorted(self.pasta.glob('*.json'))]
    def comparar(self,linhas):
        q=perfil(linhas); out=[]
        for p in self.listar():
            v=p['perfil']
            d=sum(abs(a-b) for a,b in zip(q['faixas'],v['faixas']))/2
            out.append(dict(idioma=p['idioma'],escrita=p['escrita'],fonte=p['fonte'],
              distancia=d,unidades=v['unidades'],diferenca_repeticao=abs(q['repeticao']-v['repeticao'])))
        return sorted(out,key=lambda x:x['distancia'])

def linhas_pagina(lab,b,p):
    lookup={m:k for k,g in lab.livro(b)['grupos'].items() for m in g['membros']}
    linhas=defaultdict(list)
    for s in lab.dados(b,p)['simbolos']:
        k=lookup.get(p+'/'+s['id'])
        if k:linhas[(s['bloco'],s['linha'])].append((s['bbox'][0],k))
    return [[k for _,k in sorted(l)] for l in linhas.values()]


def referencias_embutidas():
    """Amostras históricas locais, com proveniência e sem dependência de rede."""
    p=Path(__file__).with_name('referencias_base.json')
    if not p.is_file():return
    d=json.loads(p.read_text(encoding='utf8'))
    for row in d['referencias']:
        meta={k:v for k,v in row.items() if k!='texto'}
        txt=row['texto']
        yield meta,txt,hashlib.sha256(txt.encode('utf8')).hexdigest()

def comparar_amostras(linhas,refs,cancelar=lambda:False):
    """Compara inventário/frequência em janelas de mesmo tamanho, sem identificar idioma."""
    n=sum(map(len,linhas))
    if n<100:return dict(estado='aguarda_evidencia',motivo='Menos de 100 unidades agrupadas',unidades=n)
    from statistics import median
    # Janela de até 512 unidades; posições não são selecionadas pelo resultado.
    tamanho=min(512,n)
    def janelas(ls):
        flat=[t for l in ls for t in l]
        if len(flat)<tamanho:return []
        max_start=len(flat)-tamanho
        starts=sorted(set(round(max_start*i/7) for i in range(8)))
        # O perfil usado aqui é somente unigramas; não cria bigramas através de linhas.
        return [perfil([flat[i:i+tamanho]]) for i in starts]
    alvo=janelas(linhas)
    rows=[]
    for m,txt,h in refs:
        if cancelar():return dict(estado='pausado')
        ref=janelas(texto_linhas(txt))
        if not ref:
            rows.append(dict(idioma=m['idioma'],escrita=m['escrita'],tipo=m.get('tipo','não especificado'),sha256=h,estado='amostra_insuficiente'))
            continue
        ds=[sum(abs(a-b) for a,b in zip(p['faixas'],q['faixas']))/2 for p in alvo for q in ref]
        rows.append(dict(idioma=m['idioma'],escrita=m['escrita'],tipo=m.get('tipo','não especificado'),fonte=m['fonte'],sha256=h,estado='comparado',distancia_mediana=median(ds),distancia_min=min(ds),distancia_max=max(ds),janelas_referencia=len(ref),tipos_mediana=median([x['tipos'] for x in ref]),entropia_mediana=median([x['entropia'] for x in ref])))
    rows.sort(key=lambda x:(x['estado']!='comparado',x.get('distancia_mediana',2),x['idioma']))
    return dict(estado='executado_exploratorio' if any(x['estado']=='comparado' for x in rows) else 'aguarda_evidencia',unidades=n,tamanho_janela=tamanho,janelas_alvo=len(alvo),tipos_alvo_mediana=median([x['tipos'] for x in alvo]),entropia_alvo_mediana=median([x['entropia'] for x in alvo]),comparacoes=rows,sistema_identificado=None,idioma_identificado=None,
      aviso='Distância de frequências ordenadas em amostras de igual tamanho. Não mede semelhança de glifos, gramática ou significado. As janelas podem se sobrepor; não são intervalos de confiança. Glifos candidatos, letras e caracteres Han não são unidades necessariamente equivalentes. Referências literárias pequenas e desbalanceadas; não classifica a escrita nem o idioma.')
