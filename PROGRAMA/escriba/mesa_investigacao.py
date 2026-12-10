"""Revisão visual sem pressupor leitura; contexto separado da localização."""
import hashlib, json, uuid, time, re
from pathlib import Path
import numpy as np
from .mesa_traducao import assinatura, iou, caixa, comparar
from .conceitos_contextuais import analisar_texto
from .laboratorio import save

CERTEZAS=('não sei','provável','identificação visual revisada')
ESCOPOS=('página inteira','algum trecho da página','região selecionada')
NATUREZAS=('resumo aproximado','conteúdo indireto','possível trecho literal','assunto geral')
RELACOES=('mesma forma','variação caligráfica','formas diferentes','incerta')

def ativo(m,id):
    r=m.get(id)
    if r['estado'] in ('excluída','rejeitada'):raise ValueError('Região inativa')
    return r

def qualificar(m,id,certeza,nota='',nova_caixa=None):
    r=ativo(m,id)
    if not id.startswith('h_') or certeza not in CERTEZAS:raise ValueError('Selecione marca humana e nível de certeza')
    if nova_caixa is not None:
        b=caixa(nova_caixa)
        if any(not(b[0]<=x<=b[2] and b[1]<=y<=b[3]) for t in r.get('tracos',[]) for x,y in t):raise ValueError('A nova área excluiria traços; limpe-os primeiro')
        m.invalidar_exemplo(id);r['caixa']=b
    r.setdefault('qualificacoes',[]).append({'certeza':certeza,'nota':nota.strip(),'caixa':list(r['caixa']),'tipo':r['tipo']});r['certeza']=certeza
    m.gravar('qualificação visual '+id);return r

def contexto(m,texto,escopo,natureza,regiao=None):
    texto=texto.strip()
    if not texto or len(texto)>20000 or escopo not in ESCOPOS or natureza not in NATUREZAS:raise ValueError('Contexto inválido')
    if escopo=='região selecionada':ativo(m,regiao)
    elif regiao is not None:raise ValueError('Contexto geral não possui localização exata')
    c={'id':uuid.uuid4().hex[:12],'texto':texto,'escopo':escopo,'natureza':natureza,'regiao':regiao,'estado':'ativo','origem':'relato humano','traducao_confirmada':None}
    m.dados.setdefault('contextos',[]).append(c);m.gravar('contexto '+c['id']);return c

def retirar_contexto(m,id):
    c=next(x for x in m.dados.get('contextos',[]) if x['id']==id);c['estado']='retirado';m.gravar('retirada de contexto '+id)

def relacionar(m,a,b,tipo,nota=''):
    if a==b or tipo not in RELACOES:raise ValueError('Selecione duas regiões distintas e relação visual')
    if any(not x.startswith('h_') for x in (a,b)):raise ValueError('Revise as duas marcações antes de relacionar')
    ativo(m,a);ativo(m,b);a,b=sorted((a,b));r={'a':a,'b':b,'tipo':tipo,'nota':nota.strip(),'hora':time.time(),'significado':None}
    m.dados.setdefault('relacoes_visuais',[]).append(r);m.gravar('relação visual');return r

def relacoes_atuais(m):
    d={}
    for r in m.dados.get('relacoes_visuais',[]):d[(r['a'],r['b'])]=r
    return d

def descritor(m,r):
    return assinatura(m.im,r['caixa'],r.get('tracos',[]))

def dist(a,b):
    a,b=np.asarray(a),np.asarray(b)
    if a.shape!=(144,) or b.shape!=(144,) or not np.isfinite(a).all() or not np.isfinite(b).all():return None
    return float(np.abs(a-b).sum()/max(1e-6,np.maximum(a,b).sum()))

def investigar(m,id=None,limite=80,referencias=None):
    if not 1<=limite<=200:raise ValueError('Limite inválido')
    rs=[r for r in m.dados['humanas'] if r['estado']=='ativa']
    if id is not None:alvos=[ativo(m,id)]
    else:alvos=(rs or [r for r in m.dados['auto'] if r['estado'] not in ('rejeitada','aceita')])[:limite]
    # Base de exemplares visuais: mesmo espaço de trabalho, sem misturar livros.
    base=[]; vistos=set()
    for r in rs[:500]:
        a=descritor(m,r)
        if a is not None:
            k=m.sha+':'+r['id'];vistos.add(k);base.append({'id':k,'regiao':r['id'],'sha256':m.sha,'descritor':a,'tipo':r['tipo'],'origem':'marcação humana','certeza':r.get('certeza','não sei'),'revisao':hashlib.sha256(json.dumps([r['caixa'],r.get('tracos',[]),r['tipo'],r.get('certeza')],sort_keys=True).encode()).hexdigest()})
    # Atualiza o índice da face sem exigir que sua leitura ou categoria seja conhecida.
    save(m.pasta/('indice_visual_'+m.sha+'.json'),base)
    for p in sorted(m.pasta.glob('indice_visual_*.json'))[:200]:
        if p.name=='indice_visual_'+m.sha+'.json':continue
        # O índice só é aceito se ainda corresponde ao estado salvo da outra face.
        try:
            sha=p.stem.removeprefix('indice_visual_'); d=json.loads((m.pasta/(sha+'.json')).read_text(encoding='utf8')); atual={r['id']:r for r in d['humanas'] if r['estado']=='ativa'}
            for e in json.loads(p.read_text(encoding='utf8')):
                if len(base)>=5000:break
                if e['id'] not in vistos and e['regiao'] in atual and e['sha256']==sha and e.get('revisao')==hashlib.sha256(json.dumps([atual[e['regiao']]['caixa'],atual[e['regiao']].get('tracos',[]),atual[e['regiao']]['tipo'],atual[e['regiao']].get('certeza')],sort_keys=True).encode()).hexdigest():
                    vistos.add(e['id']);base.append(e)
        except (OSError,ValueError,KeyError,TypeError):continue
    for e in m.exemplos()[:5000]:
        if len(base)>=5000:break
        if e['id'] not in vistos:
            vistos.add(e['id']);base.append({**e,'sha256':e['id'].split(':')[0],'regiao':e['id'].split(':')[-1]})
    rel=relacoes_atuais(m);out=[];incompletos=0
    for r in alvos:
        a=descritor(m,r);matches=[];ref=[]
        if a is None:incompletos+=1
        for e in base:
            if e['id']==m.sha+':'+r['id']:continue
            local=e['sha256']==m.sha
            if local:
                try:other=ativo(m,e['regiao'])
                except (ValueError,StopIteration):continue
                if iou(other['caixa'],r['caixa'])>.45 and tuple(sorted((r['id'],e['regiao']))) not in rel:continue
            par=tuple(sorted((r['id'],e['regiao']))) if local else None
            revisao=rel.get(par);d=dist(a,e['descritor']) if a is not None else None
            if revisao or (d is not None and d<=.42):
                matches.append({'regiao':e['regiao'],'sha256':e['sha256'],'tipo':e['tipo'],'distancia':round(d,4) if d is not None else None,'revisao_visual':revisao['tipo'] if revisao else None,'estado':'rejeitada visualmente' if revisao and revisao['tipo']=='formas diferentes' else 'candidata gráfica','significado':None})
        # Revisões explícitas continuam visíveis mesmo se uma assinatura não puder ser calculada.
        for par,revisao in rel.items():
            if r['id'] not in par:continue
            outro=par[1] if par[0]==r['id'] else par[0]
            if any(x['sha256']==m.sha and x['regiao']==outro for x in matches):continue
            try:o=ativo(m,outro)
            except (ValueError,StopIteration):continue
            matches.append({'regiao':outro,'sha256':m.sha,'tipo':o['tipo'],'distancia':None,'revisao_visual':revisao['tipo'],'estado':'rejeitada visualmente' if revisao['tipo']=='formas diferentes' else 'revisão humana','significado':None})
        matches.sort(key=lambda q:(q['revisao_visual'] is None,q['distancia'] if q['distancia'] is not None else 2,q['regiao']))
        if referencias is not None and Path(referencias).is_dir():
            from .referencia_fonetica import buscar_referencias
            from .revisao_estrutural import mascaras
            from .zoom_simbolos import recorte
            try:crop,_=recorte(m.im,r['caixa'],margem=0)
            except ValueError:crop=None
            if crop is not None and min(crop.shape[:2])>=5:
                try:ref=buscar_referencias(referencias,mascaras(crop)['contraste_relativo'])
                except (ValueError,TypeError,KeyError):ref=[]
        out.append({'regiao':r['id'],'tipo_visual':r['tipo'],'certeza':r.get('certeza','não sei'),'assinatura_disponivel':a is not None,'comparacoes':matches[:20],'total_candidatas':len(matches),'referencias_foneticas':ref,'significado':None,'leitura':None})
    ctx=[]
    from .semantica_indireta import analisar_evento
    for c in m.dados.get('contextos',[]):
        if c['estado']!='ativo':continue
        if c['regiao'] is not None:
            try:ativo(m,c['regiao'])
            except (ValueError,StopIteration):continue
        analise=analisar_texto(c['texto']);conceitos=sorted({x['conceito'] for p in analise['perfis'] for v in p['mencoes'] for x in v['candidatos']})
        inferencias=[]
        for mat in re.finditer(r'[^.!?;\n]+',c['texto']):
            e={'id':str(mat.start()),'texto':mat.group(),'intervalo':[mat.start(),mat.end()]}
            if c['texto'][mat.end():mat.end()+1]=='?':continue
            inferencias.extend(analisar_evento(e)['inferencias'])
        ctx.append({**c,'inferencias_indiretas':inferencias,'conceitos_candidatos':conceitos,'localizacao_confirmada':False,'aviso':'Contexto não constitui tradução nem alinhamento de palavra.'})
    # Somente confronta conceitos com hipóteses previamente cadastradas e independentes;
    # não inventa um alinhamento de regiões quando o usuário não conhece a localização.
    for c in ctx:
        termos=set(c['conceitos_candidatos'])|{x['conceito'] for x in c['inferencias_indiretas']}
        c['hipoteses_para_confrontar']=[]
        for h in m.dados['hipoteses']:
            if h['estado']=='rejeitada' or h['tipo']!='significado' or h.get('origem')=='comparação automática':continue
            if c['regiao'] is not None and c['regiao']!=h['regiao']:continue
            try:ativo(m,h['regiao'])
            except (ValueError,StopIteration):continue
            a=analisar_texto(h['texto']);hs={x['conceito'] for p in a['perfis'] for v in p['mencoes'] for x in v['candidatos']}
            if hs&termos:c['hipoteses_para_confrontar'].append({'id':h['id'],'regiao':h['regiao'],'texto':h['texto'],'conceitos_comuns':sorted(hs&termos),'estado':'compatibilidade contextual, não prova'})
    result={'versao':2,'sha256':m.sha,'alvos':out,'contextos_separados':ctx,'base_visual':len(base),'marcacoes_ativas':len(rs),'comparacao_varredura':comparar(rs,m.dados['auto']),'limite_atingido':id is None and (len(rs) if rs else len(m.dados['auto']))>limite,'assinaturas_indisponiveis':incompletos,'traducoes_confirmadas':0,'aviso':'Semelhança visual e contexto são evidências distintas. Não atribui conceitos a regiões automaticamente.'}
    p=m.pasta/('analise_mesa_'+uuid.uuid4().hex+'.json');save(p,result);return result,p
