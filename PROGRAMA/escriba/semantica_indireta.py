"""Inferências locais e revisáveis sobre relatos em português, não sobre glifos.
Regras conservadoras, sem inferir correferência entre frases. Nenhuma tradução.
"""
import re
from .narrativas import normal

# Regras sobre a mesma cláusula. Não são um modelo geral de compreensão.
ACOES={
 'morte': r'\b(?:matou|assassinou|executou|foi morto|foi morta)\b',
 'roubo': r'\b(?:roubou|furtou|subtraiu|roubando)\b',
 'ataque': r'\b(?:atacou|atacaram|agrediu)\b',
 'rejeicao': r'\b(?:rejeitou|repudiou|abandonou)\b',
}
RELACAO=r'\b(?:s(?:eu|ua)s? (?:mulher|esposa|marido|filh[oa]s?|irma[oa]|amig[oa])|(?:a|o) (?:esposa|marido|filh[oa]|amig[oa]) d[eo]l[ea])\b'
MOTIVO=r'\b(?:para (?:ficar com|tomar|obter|herdar|se apoderar d[eo])|por (?:interesse|dinheiro|ganancia|ouro))\b'
BENS=r'\b(?:cofre|ouro|dinheiro|riqueza|fortuna|bens|heranca|patrimonio)\b'
# Uma frase com esses marcadores exige análise de escopo mais profunda.
INCERTEZA=r'\b(?:nao|nunca|jamais|nem|talvez|supostamente|possivelmente|poderia|teria|teriam|se|imaginou|sonhou|acusou|suspeitou|disse|alegou|tentou|queria|planejou|mas|porem|embora|ou)\b|[?\"“”]'
# Sujeito familiar, verbo e objeto pessoal; evita inferir traição por matar terceiro.
VINCULO_ACAO=RELACAO+r'\s+(?:(?:o|a)\s+(?:matou|assassinou|roubou|furtou|atacou)|(?:matou|assassinou|roubou|furtou|atacou)\s+(?:o marido|a esposa|o pai|a mae|o filho|a filha))\b'

def analisar_evento(e):
    texto=e.get('texto',''); s=normal(texto); base=e['intervalo'][0]; literal=list(e.get('conceitos',[]))
    if not isinstance(texto,str) or e['intervalo'][1]-base!=len(texto):
        raise ValueError('Intervalo incompatível com trecho narrativo.')
    # NFD may change offsets for some unicode strings: never publish invalid spans.
    def trecho(m):
        if len(s)!=len(texto):return {'texto':texto,'intervalo':list(e['intervalo']),'granularidade':'evento'}
        return {'texto':texto[m.start():m.end()],'intervalo':[base+m.start(),base+m.end()],'granularidade':'trecho'}
    bloqueio=re.search(INCERTEZA,s)
    ac=[{'conceito':k,'evidencia':trecho(m)} for k,p in ACOES.items() if (m:=re.search(p,s))]
    v=re.search(VINCULO_ACAO,s); mot=re.search(MOTIVO,s); bens=re.search(BENS,s)
    infer=[]
    def registrar(c,regra,ms):
        if c not in literal:infer.append({'conceito':c,'regra':regra,'tipo':'inferencia_contextual_nao_validada','evidencias':[trecho(m) for m in ms]})
    if not bloqueio:
        if mot and bens and mot.start()<bens.start() and any(a['conceito'] in ('morte','roubo','ataque') for a in ac):
            registrar('interesse_material','MOTIVO_MATERIAL',[mot,bens])
        if v and mot and bens and v.end()<=mot.start()<bens.start() and not s[v.end():mot.start()].strip():
            registrar('traicao','VINCULO_PESSOAL_DANO_INTERESSE',[v,mot,bens])
    return {'evento':e['id'],'fase':e.get('fase'),'conceitos_literais':literal,'acoes_candidatas':ac,
            'inferencias':infer,'escopo_incerto':bool(bloqueio),'motivo_bloqueio':trecho(bloqueio) if bloqueio else None,
            'significado':None,'pronuncia':None}

def investigar(eventos):
    return [analisar_evento(e) for e in eventos if isinstance(e.get('texto'),str) and 'intervalo' in e]

def complementar(alinhamento):
    """Não altera arranjos, conceitos literais ou decisões; diagnóstico paralelo."""
    perfis=investigar(alinhamento['eventos']); por={x['evento']:x for x in perfis}
    pista=alinhamento.get('pista_final_diagnostico'); diag=[]
    if pista:
        c=normal(pista['conceito'])
        for a,p in zip(alinhamento['cenarios'],pista['cenarios']):
            adicionais=0; fontes=[]
            for x in a['posicoes'][p['inscricao']]:
                perfil=por.get(x['evento'],{})
                if any(z['conceito']==c for z in perfil.get('inferencias',[])):
                    adicionais+=x['arranjos'];fontes.append(x['evento'])
            diag.append(dict(modelo=a['modelo'],direcao=a['direcao'],inscricao=p['inscricao'],arranjos=a['arranjos'],
                compativeis_literalmente=p['compativeis_literalmente'],compativeis_por_inferencia=adicionais,
                lacuna=p['lacuna'],eventos_inferidos=fontes))
    return dict(versao=1,perfis=perfis,diagnostico_pista=diag,
                aviso='Inferências de regras na mesma cláusula; não confirmam intenção real, significado de glifo ou direção. Ações e motivos são candidatos. Negação, fala relatada e ambiguidade bloqueiam inferência, mas não corrigem a extração lexical antiga.')
