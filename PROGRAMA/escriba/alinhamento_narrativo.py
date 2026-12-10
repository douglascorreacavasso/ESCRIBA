"""Alinhamento narrativo condicional: não decifra nem assume cobertura real."""
from functools import lru_cache
from .lexico_evidencial import normal, chave
from .laboratorio import save
from pathlib import Path
import uuid, math

def alinhar(ids, eventos, modelo, direcao, restricoes=None):
    ids=list(ids); eventos=list(eventos); restricoes=restricoes or {}
    if not 1<=len(ids)<=50 or not 1<=len(eventos)<=50 or len(set(ids))!=len(ids) or len(set(eventos))!=len(eventos) or None in eventos:
        raise ValueError("Série/eventos inválidos (1–50, IDs únicos).")
    if modelo not in ('lacuna','desdobramento') or direcao not in ('direta','inversa'):
        raise ValueError("Modelo/direção inválidos")
    if any(k not in ids or v not in eventos for k,v in restricoes.items()):
        raise ValueError("Restrição fora da série.")
    if direcao=='inversa': ids.reverse()
    n,m=len(ids),len(eventos)
    def trans(i,j):
        if i==n:return []
        out=[]
        if j<m:out.append((eventos[j],j+1))
        if modelo=='lacuna':out.append((None,j))
        elif j:out.append((eventos[j-1],j))
        return [(e,k) for e,k in out if ids[i] not in restricoes or restricoes[ids[i]]==e]
    @lru_cache(None)
    def total(i,j):
        if i==n:return int(j==m)
        return sum(total(i+1,k) for e,k in trans(i,j))
    num=total(0,0); prefix={0:1}; slots={}
    for i,s in enumerate(ids):
        nxt={}; counts={}
        for j,v in prefix.items():
            for e,k in trans(i,j):
                q=total(i+1,k)
                if not q:continue
                counts[e]=counts.get(e,0)+v*q
                nxt[k]=nxt.get(k,0)+v
        slots[s]=[{'evento':e,'arranjos':v} for e,v in counts.items()]
        prefix=nxt
    return dict(modelo=modelo,direcao=direcao,arranjos=num,posicoes=slots,restricoes=restricoes,
                significado=None,pronuncia=None)

def investigar(r, restricoes=None, pista_final=None, pasta=None):
    # O usuário pode declarar cronologia; a direção continua testada separadamente.
    itens=r['serie']['itens']
    itens=sorted(itens,key=lambda x:x['posicao_visual'])
    if not itens or len({a['posicao_visual'] for a in itens})!=len(itens):raise ValueError('Posições inválidas')
    evs=[e for e in r['narrativa']['eventos'] if e.get('fase')=='apos_marco' and e.get('mal_candidato')]
    evs.sort(key=lambda x:x['intervalo'][0])
    ids=[a['id'] for a in itens]; eids=[e['id'] for e in evs]
    if not evs:raise ValueError('Nenhum acontecimento candidato após o marco.')
    cenarios=[alinhar(ids,eids,m,d,restricoes) for m in ('lacuna','desdobramento') for d in ('direta','inversa')]
    por_evento={e['id']:e for e in evs}
    out=[]
    for a in itens:
        s=a['id']; candidatos=set(); lacuna=False
        for c in cenarios:
            for x in c['posicoes'][s]:
                if x['evento'] is None:lacuna=True
                else:candidatos.add(x['evento'])
        conceitos=sorted({normal(v) for e in candidatos for v in por_evento[e].get('conceitos',[])})
        # Geometry supports only a role as adjacent label, not type of writing.
        f,l=a['figura'],a['legenda']
        if any(len(b)!=4 or not all(math.isfinite(float(v)) for v in b) or not (0<=b[0]<b[2]<=1 and 0<=b[1]<b[3]<=1) for b in (f,l)):
            raise ValueError('Caixas inválidas')
        overlap=max(0,min(f[2],l[2])-max(f[0],l[0]))
        papel='rotulo_espacial_candidato' if overlap>=.5*(f[2]-f[0]) and l[1]>=f[3]-.01 and l[1]-f[3]<=.15 else 'funcao_indeterminada'
        out.append(dict(id=s,figura=f,legenda=l,papel=papel,tipos_linguisticos_possiveis=['fonograma','logograma','ideograma','emblema','misto'],
                        eventos=[e for e in eids if e in candidatos],conceitos=conceitos,lacuna_possivel=lacuna,
                        significado=None,pronuncia=None))
    diagnostico=None
    if pista_final:
        c=normal(str(pista_final).strip())
        if not c:raise ValueError('Pista vazia')
        diagnostico={'conceito':c,'tipo':'pista_usuario_nao_confirmada','posicao':'ultima_cronologica',
                     'cenarios':[],'aviso':'Incompatibilidade pode indicar relato incompleto ou extração lexical insuficiente, não refutação da pista.'}
        for a in cenarios:
            ultima=ids[-1] if a['direcao']=='direta' else ids[0]
            comp=sum(x['arranjos'] for x in a['posicoes'][ultima] if x['evento'] is not None and c in [normal(v) for v in por_evento[x['evento']].get('conceitos',[])])
            sem=sum(x['arranjos'] for x in a['posicoes'][ultima] if x['evento'] is None)
            diagnostico['cenarios'].append(dict(modelo=a['modelo'],direcao=a['direcao'],inscricao=ultima,compativeis_literalmente=comp,lacuna=sem,arranjos=a['arranjos']))
    resultado=dict(pista_final_diagnostico=diagnostico,versao=1,origem=r.get('origem'),ordem_declarada=r.get('ordem_declarada'),eventos=evs,cenarios=cenarios,
                inscricoes=out,pistas_usuario=r.get('pistas_usuario',''),estado='condicional',
                significados_confirmados=0,pronuncias_confirmadas=0,
                aviso='Modelos exploratórios pressupõem cobertura de todos os eventos elegíveis e ordem cronológica. Lacuna = evento não descrito; desdobramento = duas ou mais inscrições por evento. Não são modelos exaustivos. Contagens não são probabilidades. Rótulo espacial não comprova função linguística. Restrições são hipóteses explícitas, não confirmações.')
    from .semantica_indireta import complementar
    resultado["semantica_indireta"]=complementar(resultado)
    from .conceitos_contextuais import investigar as contexto
    completos=[e for e in evs if isinstance(e.get("texto"),str)]
    resultado["conceitos_contextuais"]=contexto(completos,r.get("texto_fonte"),pasta)
    return resultado
def guardar(pasta,r):
    f=Path(pasta)/('alinhamento_narrativo_'+uuid.uuid4().hex+'.json')
    save(f,r);return f
