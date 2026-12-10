"""Frequência local de curvas e motivos. Não é frequência de letras ou fonemas."""
import itertools,math
from pathlib import Path
import numpy as np
from . import reconhecimento_adaptativo as adapt, tracos_locais as tracos
from .lexico_evidencial import digest
from .laboratorio import save
from .recorrencias import MODOS

class Indice:
    def __init__(self,ns,ps,modo):
        self.ns=ns;self.modo=modo
        self.partes={k:{p['id']:p for p in v[modo]['parts']} for k,v in ps.items() if modo in v and v[modo]['parts']}
        self.cache={};self.relcache={}
    def candidatos(self,a,i,b):
        key=(a,i,b)
        if key not in self.cache:
            p=self.partes[a][i];self.cache[key]=tuple(j for j,q in self.partes[b].items() if (d:=tracos.distancia(p,q)) is not None and d<=.075)
        return self.cache[key]
    def motivo(self,a,i,j,b):
        key=(a,i,j,b)
        if key not in self.relcache:
            x,y=self.partes[a][i],self.partes[a][j]
            self.relcache[key]=any(k!=l and adapt._relation(x,y,self.partes[b][k],self.partes[b][l]) is not None for k,l in itertools.product(self.candidatos(a,i,b),self.candidatos(a,j,b)))
        return self.relcache[key]
    def perfil(self,a,ids,b):
        excl={self.ns[a]['pagina'],self.ns[b]['pagina']}
        others={k for k in self.partes if self.ns[k]['pagina'] not in excl and self.ns[k]['sha256'] not in {self.ns[a]['sha256'],self.ns[b]['sha256']}}
        pages={self.ns[k]['pagina'] for k in others};n=len(pages)
        def freq(keys,func):
            out=[]
            for item in keys:
                hit={self.ns[k]['pagina'] for k in others if func(item,k)}
                raw=math.log((n+1)/(len(hit)+1))/math.log(n+1) if n else 0
                out.append(dict(partes=list(item),paginas_com_candidato=sorted(hit),frequencia=len(hit),raridade=round(raw*n/(n+4),6)))
            return out
        curvas=freq([(i,) for i in ids],lambda t,k:bool(self.candidatos(a,t[0],k)))
        motivos=freq(list(itertools.combinations(ids,2)),lambda t,k:self.motivo(a,*t,k))
        media=lambda z:float(np.mean([v['raridade'] for v in z])) if z else 0.
        return dict(paginas_avaliadas=sorted(pages),n=n,curvas=curvas,motivos=motivos,raridade_curvas=round(media(curvas),6),raridade_motivos=round(media(motivos),6))

def auditar(r,ns,ps):
    indices={m:Indice(ns,ps,m) for m in MODOS}
    for p in r['pares']:
        a,b=p['origem'],p['destino']
        for m,v in p['tratamentos'].items():
            ix=indices[m];ids=[x['a'] for x in v['pares']];js=[x['b'] for x in v['pares']]
            if len(ids)<2 or a not in ix.partes or b not in ix.partes:
                v['distintividade']=dict(estado='sem_motivo',escore=0.);continue
            x,y=ix.perfil(a,ids,b),ix.perfil(b,js,a)
            rarity=min(.4*x['raridade_curvas']+.6*x['raridade_motivos'],.4*y['raridade_curvas']+.6*y['raridade_motivos'])
            n=min(x['n'],y['n']);adequado=n>=4
            weighted=v['escore']*(.25+.75*rarity) if adequado else v['escore']
            v['distintividade']=dict(estado='amostra_local' if adequado else 'amostra_insuficiente',origem=x,destino=y,raridade=round(rarity,6),escore=round(weighted,6))

def investigar(itens):
    r=adapt.investigar(itens,auditoria=auditar);r['motor']='assinaturas_distintivas'
    for p in r['pares']:
        ds=[v['distintividade'] for v in p['tratamentos'].values()];p['distintivo_pior']=min(d['escore'] for d in ds);p['distintivo_mediano']=round(float(np.median([d['escore'] for d in ds])),6);p['amostra_adequada_tres']=all(d['estado']=='amostra_local' for d in ds)
    r['pares'].sort(key=lambda p:(not p['amostra_adequada_tres'],-p['distintivo_pior'],-p['distintivo_mediano'],p['origem'],p['destino']))
    for p in r['pares']:
        ctr=[q for q in r['pares'] if q is not p and q['controle_visual'] and {p['origem'],p['destino']}&{q['origem'],q['destino']}]
        p['controles_distintivos_concorrentes']=sum(q['amostra_adequada_tres'] and q['distintivo_pior']>=p['distintivo_pior'] for q in ctr);p['controles_com_amostra_adequada']=sum(q['amostra_adequada_tres'] for q in ctr);p['prioridade_distintiva']=p['amostra_adequada_tres'] and p['motivo_adaptativo_tres'] and not p['controle_visual'] and p['controles_com_amostra_adequada']>0 and not p['controles_distintivos_concorrentes']
    r['resumo'].update(amostras_adequadas_tres=sum(p['amostra_adequada_tres'] for p in r['pares']),prioridades_distintivas=sum(p['prioridade_distintiva'] for p in r['pares']))
    r['aviso']='Frequência condicional às regiões e curvas elegíveis selecionadas, não ao livro completo. Exclui as duas páginas do par; conta cada página uma vez. Frequência de motivos de duas curvas, não do símbolo completo. Ausência de candidato não prova ausência do traço; segmentação e limites influenciam. Tratamentos correlacionados, controles não são negativos linguísticos. Peso heurístico, não calibrado; nenhum significado ou fonema atribuído.'
    return r

def guardar(pasta,r):
    f=Path(pasta)/('assinaturas_distintivas_'+digest(r)[:24]+'.json');save(f,r);return f
