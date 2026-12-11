"""Comparação temporal descritiva de marcas, com controles por face e estrato."""
import re
from collections import defaultdict
from statistics import mean


def texto(x):
    if type(x) is not str or not x or len(x)>128 or x.strip()!=x or not x.isprintable():
        raise ValueError('Texto inválido')
    return x


def inteiro(x, a, b):
    if type(x) is not int or not a<=x<=b: raise ValueError('Inteiro fora do limite')
    return x


def comparar(registros, corte, minimo=3):
    """Uma observação agregada por face e grupo independente.

    ordem é ordem de produção revisada, não ordem de captura ou paginação.
    Cada oportunidade revisada tem exatamente uma classe: simples, dupla,
    outra ou ambigua. Estrato é protocolo/contexto/qualidade comparável.
    Nenhum resultado confirma equivalência, causalidade ou significado.
    """
    inteiro(corte,1,199); inteiro(minimo,2,100)
    if type(registros) is not list or len(registros)>200: raise ValueError('Lote inválido')
    ids=set(); hashes=set(); grupos=set(); ordens=set(); blocos=defaultdict(lambda:[[],[]]); excluidos={}
    campos=('face','grupo','sha256','ordem','estrato','revisado','oportunidades','simples','dupla','outra','ambigua')
    for r in registros:
        if type(r) is not dict or set(r)!=set(campos): raise ValueError('Registro inválido')
        f,g,h,e=(texto(r[k]) for k in ('face','grupo','sha256','estrato'))
        if re.fullmatch('[0-9a-f]{64}',h) is None: raise ValueError('Hash inválido')
        if f in ids or h in hashes or g in grupos: raise ValueError('Face, fonte ou grupo repetido')
        ids.add(f); hashes.add(h); grupos.add(g)
        o=r['ordem']; n=inteiro(r['oportunidades'],0,100000)
        if o is not None:
            inteiro(o,1,200)
            if o in ordens: raise ValueError('Ordem repetida')
            ordens.add(o)
        s,d,t,a=(inteiro(r[k],0,n) for k in ('simples','dupla','outra','ambigua'))
        if s+d+t+a!=n: raise ValueError('Contagem não fecha')
        if type(r['revisado']) is not bool: raise ValueError('Revisão inválida')
        razoes=[]
        if not r['revisado']: razoes.append('sem_revisao')
        if o is None: razoes.append('ordem_desconhecida')
        if n==0: razoes.append('sem_oportunidades')
        if n and a/n>.2: razoes.append('ambiguidade_alta')
        if razoes: excluidos[f]=razoes; continue
        blocos[e][int(o>corte)].append((f,n,s,d,a))
    def resumo(rs):
        if not rs: return None
        return dict(faces=sorted(r[0] for r in rs), n=len(rs), oportunidades=sum(r[1] for r in rs),
                    dupla_min=mean(r[3]/r[1] for r in rs), dupla_max=mean((r[3]+r[4])/r[1] for r in rs),
                    simples_min=mean(r[2]/r[1] for r in rs), simples_max=mean((r[2]+r[4])/r[1] for r in rs))
    saida=[]
    for e,(a,b) in sorted(blocos.items()):
        x,y=resumo(a),resumo(b); faixa=None; estado='insuficiente'
        if len(a)>=minimo and len(b)>=minimo:
            faixa=[y['dupla_min']-x['dupla_max'], y['dupla_max']-x['dupla_min']]
            estado='queda_descritiva' if faixa[1]<0 else ('aumento_descritivo' if faixa[0]>0 else 'indeterminado')
        saida.append(dict(estrato=e,antes=x,depois=y,delta_dupla=faixa,estado=estado))
    return dict(corte=corte,minimo=minimo,estratos=saida,excluidos=excluidos,confirmado=False,
                aviso='Intervalos de ambiguidade, não intervalos de confiança. Faces com pesos iguais; sem combinar estratos. Ordem, independência e cobertura dependem de revisão externa.')
