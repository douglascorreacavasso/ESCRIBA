"""Investiga leituras com máscaras recuperadas, isoladas do corpus original."""
import hashlib,json,sqlite3,zipfile
from collections import defaultdict,Counter
from contextlib import closing
from pathlib import Path
import cv2,numpy as np
from .correlacao_textual import caixa
from .livro_digital import digest,canon
from .mesa_traducao import assinatura
from .texto_prioritario import VERSAO as V_TEXTO,investigar_variantes
from .leitura_experimental import cenarios,medir,investigar
from .linguistica_autonoma import referencias,referencias_embutidas
from .retroativo import gravar
from .multivista import ARQUIVO as MULTIVISTA,INDICE as META

VERSAO=1
NOME='LEITURA_MULTIVISTA.json'

def descritor(z,r):
    if r.get('estado')!='recuperado_candidato' or r.get('confirmado') is not False:
        raise ValueError('Máscara não elegível')
    if len(set(r['fontes']))!=2 or r['iou_vistas']<.82:raise ValueError('Apoio multivista insuficiente')
    info=z.getinfo(r['mascara'])
    if info.file_size>400000:raise ValueError('Máscara acima do limite')
    m=cv2.imdecode(np.frombuffer(z.read(info),np.uint8),cv2.IMREAD_GRAYSCALE)
    if m is None or list(m.shape[::-1])!=r['dimensoes'] or max(m.shape)>384 or not np.isin(m,[0,255]).all():
        raise ValueError('Máscara incompatível')
    b=(m>0).astype(np.uint8)
    if hashlib.sha256(b.tobytes()).hexdigest()!=r['sha256_mascara'] or int(b.sum())!=r['pixels_tinta']:
        raise ValueError('Integridade da máscara divergente')
    # Mesma assinatura 12x12 dos exemplares existentes; fundo branco, tinta escura.
    return assinatura(cv2.cvtColor(255-m,cv2.COLOR_GRAY2BGR),(0,0,1,1))

def referencias_graficas(out,prior,cancelar):
    """Apenas membros dos grupos originais, nunca variantes propostas como treino."""
    membros=defaultdict(dict)
    for g in prior['grupos']:
        for m in g['membros']:
            membros[m['captura']][caixa(m['caixa'])]=m['face_candidata']
    caps={}
    with closing(sqlite3.connect(out/'checkpoint.sqlite3')) as old,closing(sqlite3.connect(out/'texto_prioritario.sqlite3')) as db:
        for ident,bs in sorted(membros.items()):
            if cancelar():return None
            row=old.execute('SELECT resultado FROM tarefas WHERE id=?',(ident,)).fetchone()
            if not row:continue
            key=f'{V_TEXTO}:{ident}:'+hashlib.sha256(row[0].encode()).hexdigest()
            v=db.execute('SELECT resultado FROM extracao WHERE chave=?',(key,)).fetchone()
            if not v:continue
            ds=[d for d in json.loads(v[0]).get('descritores',[]) if caixa(d['caixa']) in bs]
            if ds:caps[ident]=dict(id=ident,face_candidata=next(iter(bs.values())),resultado=dict(descritores=ds))
    return caps

def alvos(c,meta,z,caps,cancelar):
    locais=defaultdict(list)
    for l in c['linhas']:
        for i,(t,b) in enumerate(zip(l['tokens'],l['caixas'])):
            if b is not None:locais[(l['captura'],caixa(b))].append((l['face_candidata'],t))
    rows={};erros=[];cont=Counter()
    for f in meta['faces']:
        sha=f['sha256_referencia'];ident='1:'+sha+':imagem'
        aceitas={a['sha256'] for a in f['apoios'] if a.get('aceito') is True}
        for r in f['recuperados']:
            if cancelar():return None
            cont['recuperados']+=1
            try:
                b=caixa(r['caixa']);k=(ident,b)
                if b is None or r['ocorrencia']!=digest([sha,b])[:24] or not set(r['fontes'])<=aceitas or sha in r['fontes']:
                    raise ValueError('Origem ou identidade incompatível')
                local=locais.get(k,[])
                if len(local)!=1 or local[0][0]!=f['face_candidata']:raise ValueError('Caixa ausente ou ambígua no corpus')
                if local[0][1] is not None:
                    cont['ja_agrupados']+=1;continue
                if r['grupo'] is not None:raise ValueError('Grupo da máscara não corresponde ao corpus')
                if k in rows:raise ValueError('Ocorrência repetida')
                d=descritor(z,r)
                if d is None:cont['assinatura_inviavel']+=1;continue
                cap=caps.setdefault(ident,dict(id=ident,face_candidata=f['face_candidata'],resultado=dict(descritores=[])))
                if cap['face_candidata']!=f['face_candidata']:raise ValueError('Face incompatível')
                cap['resultado']['descritores'].append(dict(caixa=list(b),descritor=d))
                rows[k]=r
                cont['descritores']+=1
            except (KeyError,ValueError,TypeError,cv2.error) as e:
                erros.append(dict(ocorrencia=r.get('ocorrencia'),motivo=str(e)))
    return rows,dict(cont),erros

def combinar(c,prior,novas,cancelar=lambda:False):
    """Propostas concorrentes; divergência deixa a caixa sem token."""
    antigas=prior.get('variantes_caligraficas',{}).get('propostas',[])
    p=dict(prior,variantes_caligraficas=dict(prior.get('variantes_caligraficas',{}),propostas=antigas+novas))
    a=cenarios(c,prior,cancelar);b=cenarios(c,p,cancelar)
    if a is None or b is None:return None
    anterior=medir(a['linhas']);novo=medir(b['linhas'])
    acrescimos=perdas=0
    for x,y in zip(a['linhas'],b['linhas']):
        for t,u in zip(x['tokens'],y['tokens']):
            acrescimos+=int(t is None and u is not None);perdas+=int(t is not None and u is None)
    return p,a,b,dict(anterior=anterior,novo=novo,acrescimos=acrescimos,conflitos_reabertos=perdas)

def executar(base,out,c,prior,cancelar=lambda:False,progresso=lambda s:None):
    base=Path(base);out=Path(out);dest=out/NOME
    if cancelar():return dict(estado='pausado')
    with zipfile.ZipFile(out/MULTIVISTA) as z:
        meta=json.loads(z.read(META))
        caps=referencias_graficas(out,prior,cancelar) if meta['regioes_recuperadas'] else {}
        if caps is None:return dict(estado='pausado')
        a=alvos(c,meta,z,caps,cancelar)
    if a is None:return dict(estado='pausado')
    rows,cont,erros=a
    refs=[];vistos=set()
    for m,t,h in list(referencias(base))+list(referencias_embutidas()):
        if h not in vistos:refs.append((m,t,h));vistos.add(h)
    # Conteúdo das máscaras validado antes de usar o cache; contadores de retomada não entram.
    key=digest([VERSAO,c,prior['grupos'],prior.get('variantes_caligraficas',{}).get('propostas',[]),
        prior.get('recuperacao_descritores',{}).get('itens',[]),prior.get('segmentacao_grafica',{}).get('itens',[]),
        caps,[r for _,r in sorted(rows.items())],cont,erros,[(m,h) for m,_,h in refs]])
    if dest.is_file() and not erros:
        try:
            old=json.loads(dest.read_text(encoding='utf8'))
            if old.get('chave')==key and old.get('estado')=='executado_exploratorio':
                progresso('Leitura multivista recuperada do checkpoint')
                return resumo(old,True)
        except (OSError,ValueError):pass
    novas=[];vr={}
    if rows:
        with closing(sqlite3.connect(out/'leitura_multivista.sqlite3')) as db:
            vr=investigar_variantes(list(caps.values()),prior['grupos'],cancelar,progresso,db,key)
        if cancelar() or vr.get('estado')=='pausado':return dict(estado='pausado')
        for x in vr['propostas']:
            r=rows.get((x['captura'],caixa(x['caixa'])))
            if r is not None:novas.append(dict(x,origem='mascara_multivista',ocorrencia=r['ocorrencia'],
                fontes_multivista=r['fontes'],sha256_mascara=r['sha256_mascara']))
    mix=combinar(c,prior,novas,cancelar)
    if mix is None:return dict(estado='pausado')
    p,a,b,comparacao=mix
    mudou=any(x['tokens']!=y['tokens'] for x,y in zip(a['linhas'],b['linhas']))
    leitura=investigar(c,p,refs,cancelar,progresso) if mudou else dict(estado='sem_novas_alteracoes')
    if cancelar() or leitura.get('estado')=='pausado':return dict(estado='pausado')
    d=dict(versao=VERSAO,chave=key,estado='executado_com_pendencias' if erros else 'executado_exploratorio',
        contagens=cont,propostas=novas,erros=erros,comparacao=comparacao,leitura=leitura,
        correspondencia={k:v for k,v in vr.items() if k!='propostas'},traducoes_confirmadas=0,
        aviso='Apenas cenário concorrente. Duas vistas e dois grupos de apoio não confirmam grafema ou significado. Agrupamento de formas usa o acervo inteiro, portanto resultados linguísticos não são validação independente. O corpus e os desenhos originais permanecem intactos.')
    gravar(dest,d);return resumo(d,False)

def resumo(d,reuso):
    return dict(estado=d['estado'],contagens=d['contagens'],propostas=len(d['propostas']),
        erros=len(d['erros']),comparacao=d['comparacao'],leitura_estado=d['leitura']['estado'],
        retomada=reuso,traducoes_confirmadas=0)
