"""Testa corpus com lacunas, controles, bloqueios e retomada da fila."""
import sys,tempfile,json,sqlite3,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba import linguistica_autonoma as la
from escriba import ia_planejador as ia
A=[.10,.20,.18,.30];B=[.20,.20,.28,.30];C=[.30,.20,.38,.30];L=[.08,.18,.40,.32]
with tempfile.TemporaryDirectory() as td:
    base=Path(td);out=base/'_ESCRIBA_RETROATIVO';out.mkdir()
    ia.raiz_usuario=lambda:base
    ia.incorporado=lambda:base/'sem_pacote'
    groups=[];glyphs={'A':[],'C':[]}
    old=sqlite3.connect(out/'checkpoint.sqlite3');old.execute('CREATE TABLE tarefas(id TEXT PRIMARY KEY,resultado TEXT)')
    db=sqlite3.connect(out/'texto_prioritario.sqlite3');db.execute('CREATE TABLE extracao(chave TEXT PRIMARY KEY,resultado TEXT)')
    for i,label in enumerate(('12','21')):
        h=str(i+1)*64;ident='1:'+h+':imagem'
        r={'estado':'preanalise_concluida','candidatos':[{'tipo':'indefinido','caixa':x} for x in (A,B,C)]+[{'tipo':'texto','caixa':L}],'descritores':[]}
        raw=json.dumps(r);old.execute('INSERT INTO tarefas VALUES(?,?)',(ident,raw))
        db.execute('INSERT INTO extracao VALUES(?,?)',(f'{la.V_TEXTO}:{ident}:'+hashlib.sha256(raw.encode()).hexdigest(),raw))
        groups.append({'id':f'F{i}','referencia':{'sha256':h},'rotulos_candidatos':[label]})
        for k,b in [('A',A),('C',C)]:glyphs[k].append({'captura':ident,'caixa':b})
    old.commit();old.close();db.commit();db.close()
    (out/'RECONCILIACAO_FACES.json').write_text(json.dumps({'grupos':groups}),encoding='utf8')
    (out/'TEXTOS_PRIORITARIOS.json').write_text(json.dumps({'estado':'concluido_com_revisao','grupos':[{'id':k,'membros':v} for k,v in glyphs.items()]}),encoding='utf8')
    r=la.executar(base,out)
    assert r['estado']=='fila_linguistica_com_pendencias' and r['linhas_provisorias']==2 and r['traducoes_confirmadas']==0,r
    assert set(r['etapas'])==set(ia.ACOES) and all(x['estado']=='motor_deterministico' for x in r['planejador']),r
    c=la.load(out/'CORPUS_PROVISORIO.json');assert all(x['tokens']==['A',None,'C'] for x in c['linhas']),c
    assert r['etapas']['frequencias']['motivos']==[],r
    assert r['etapas']['validacao']['estado']=='aguarda_evidencia'
    exp=r['etapas']['validacao']['leitura_experimental']
    assert exp['estado']=='executado_exploratorio' and exp['base']==exp['alternativa'] and exp['traducoes_confirmadas']==0
    assert len(exp['substituicao_base'])==10 and all(x['estado']=='incompativel_ou_insuficiente' for x in exp['substituicao_base'])
    assert r['referencias_embutidas']==5 and r['referencias_unicas']==5
    assert la.executar(base,out)['retomadas']==6
    assert la.executar(base,out,lambda:True)['estado']=='pausado'
    cc={'linhas':[{'tokens':['A','B','A','B','A','B'],'face_candidata':f'F{i}','rotulos':[]} for i in range(20)]}
    assert la.estrutura(cc,lambda:False)['permutacoes']==99
    assert la.estrutura(cc,lambda:True)['estado']=='pausado'
    # Tres particoes alternativas, duas orientacoes, sem atravessar lacunas.
    linhas=[]
    for i in range(20):
        linhas.append(dict(id=str(i),face_candidata='F'+str(i),rotulos=[],tokens=['A','B'+str(i),'C',None,'D'],caixas=[[.1,.2,.15,.3],[.16,.2,.21,.3],[.22,.2,.27,.3],None,[.4,.2,.45,.3]]))
    c={'linhas':linhas}
    assert all(None not in x[2] and not ('C' in x[2] and 'D' in x[2]) for x in la.unidades(c,.65))
    g=la.gramatica_provisoria(c,lambda:False)
    assert len(g['cenarios'])==6 and not set(g['grupos_treino'])&set(g['grupos_reserva'])
    assert g['melhor_direcao'] is None
    assert any(a['bases_novas']>0 for s in g['cenarios'] for a in s['teste_afixos'])
    # Motivos aprendidos apenas no treino; linhas únicas na reserva.
    from escriba.segmentacao_concorrente import investigar_corpus
    linhas=[dict(id=str(i),face_candidata='F'+str(i),tokens=['A','B','C','D']*5+[None,'X'+str(i)]) for i in range(20)]
    s=investigar_corpus({'linhas':linhas})
    assert s['estado']=='executado_exploratorio' and s['permutacoes']==19,s
    assert not set(s['grupos_treino'])&set(s['grupos_reserva'])
    assert s['cobertura']>s['controle_media'] and not s['confirmado']
    for e in s['evidencias']:
        for p in e['caminhos']:
            assert not any(a<=20<b and t=='candidato' for a,b,t,_,_ in p['segmentos'])
    assert investigar_corpus({'linhas':linhas},lambda:True)['estado']=='pausado'
    for l in linhas:l['tokens']=['A','B','C','D']*5
    assert investigar_corpus({'linhas':linhas})['estado']=='aguarda_evidencia'
    from escriba.lingua import referencias_embutidas,comparar_amostras,texto_linhas
    refs=list(referencias_embutidas())
    assert len(refs)==5 and len({h for _,_,h in refs})==5
    assert {m['id'] for m,_,_ in refs}=={'pt','en','de','fr','zh'}
    assert all(m['blob_sha'] and m['licenca'] and sum(map(len,texto_linhas(t)))>=4000 for m,t,_ in refs)
    assert all('\ufffd' not in t for _,t,_ in refs)
    amostra=[x for l in texto_linhas(refs[0][1]) for x in l][:512]
    comp=comparar_amostras([amostra],refs)
    assert comp['tamanho_janela']==512 and comp['idioma_identificado'] is None and comp['sistema_identificado'] is None
    assert len(comp['comparacoes'])==5
    assert next(x for x in comp['comparacoes'] if x['idioma']==refs[0][0]['idioma'])['distancia_min']<1e-12
    assert comparar_amostras([amostra],refs,lambda:True)['estado']=='pausado'
    assert comparar_amostras([['A']],refs)['estado']=='aguarda_evidencia'
    from escriba.gramatica import investigar_raizes
    tr=[('F'+str(i),('L'+str(i),0),(str(i),'R','Z','S'+str(i)),('0','1','2','3')) for i in range(8)]
    te=[('T',('L9',0),('N','R','Z','M'),('0','1','2','3')),('T2',('L10',0),tr[0][2],('0','1','2','3')),('T3',('L11',0),('R',None,'Z','M'),('0','1','2','3'))]
    root=investigar_raizes(tr,te)
    assert root['formas_reserva_excluidas']==1 and root['unidades_reserva_novas']==1
    hit=next(x for x in root['candidatos'] if x['grupos']==['R','Z'])
    assert hit['formas_treino']==8 and hit['formas_novas']==1 and hit['significado'] is None
    assert hit['evidencias_reserva'][0]['simbolos']==['1','2']
    assert investigar_raizes(tr,te,lambda:True)['estado']=='pausado'
    assert investigar_raizes(tr,[])['estado']=='aguarda_evidencia'
    try:investigar_raizes(tr,tr)
    except ValueError:pass
    else:raise AssertionError('Vazamento entre partições')
    assert 'raizes_distribucionais' in g
    from escriba.lexico_evidencial import investigar_corpus as investigar_lexico
    h1='1'*64;h2='2'*64;h3='3'*64
    cc={'linhas':[dict(id='L1',captura='1:'+h1+':imagem',face_candidata='F1',rotulos=['12'],tokens=['A','B','C'],caixas=[A,B,C]),
        dict(id='L2',captura='1:'+h2+':imagem',face_candidata='F2',rotulos=['21'],tokens=['A','B','C'],caixas=[A,B,C]),
        dict(id='L3',captura='1:'+h3+':imagem',face_candidata='F3',rotulos=[],tokens=['A',None,'B'],caixas=[A,None,C])]}
    a=dict(sha256=h1,caixas=[A,B],conceito='Sol',fonte='Pista de teste',revisado_usuario=True)
    alt=dict(a,conceito='luz')
    bad=dict(a,caixas=[A,C])
    result=investigar_lexico(cc,[a,a,alt,bad,dict(a,revisado_usuario=False)])
    assert result['ancoras_aceitas']==2 and len(result['rejeitadas'])==2
    x=result['hipoteses'][0]
    assert x['interpretacoes_concorrentes'] and x['ocorrencias_em_outros_grupos']==1 and x['significado'] is None and not x['confirmado']
    assert x['ocorrencias'][0]['sha256']==h2
    assert investigar_lexico(cc,[],lambda:True)['estado']=='pausado'
    assert la.contextos(cc)['candidatos_revisao_total']==2
    assert la.contextos(cc,[a])['lexico_localizado']['sequencias_ancoradas']==1
    (base/'ANCORAS_SEMANTICAS.json').write_text(json.dumps([a]),encoding='utf8')
    assert la.executar(base,out)['retomadas']==5
    assert la.executar(base,out)['retomadas']==6
    # Simula GPU falhando, CPU elegível, resposta inválida e modo desativado.
    root=base/'IA_LOCAL';root.mkdir()
    (root/'modelo.gguf').touch()
    ext='.exe' if ia.os.name=='nt' else ''
    for backend in ('vulkan','cpu'):
        p=root/'runtime'/backend;p.mkdir(parents=True)
        (p/('llama-completion'+ext)).touch()
    calls=[]
    inferir_original=ia.inferir
    def fake(exe,modelo,layers,disponiveis,metricas,cancelar):
        calls.append(layers)
        if layers:return None,{'estado':'runtime_indisponivel'}
        return disponiveis[-1],{'estado':'ia_local'}
    ia.inferir=fake
    assert ia.escolher(['frequencias','estrutura'],{})[0]=='estrutura' and calls==[99,0]
    (root/'config.json').write_text('{"modo":"cpu"}')
    calls.clear()
    assert ia.escolher(['frequencias','estrutura'],{})[0]=='estrutura' and calls==[0]
    ia.inferir=lambda *a:('fora_da_fila',{'estado':'ia_local'})
    assert ia.escolher(['frequencias'],{})[1]['estado']=='motor_deterministico'
    (root/'config.json').write_text('{"modo":"desativado"}')
    assert not ia.opcoes() and ia.escolher(['frequencias'],{})[1]['estado']=='motor_deterministico'
    ia.inferir=inferir_original
print('Fila linguística, lacunas, bloqueios, retomada, controle por permutação: OK')


# Integração do acervo automático: fotos existentes, camadas e texto sem duplicação.
from escriba.livro_pesquisado import LivroPesquisado
from PIL import Image
with tempfile.TemporaryDirectory() as td:
    base=Path(td);out=base/'_ESCRIBA_RETROATIVO';out.mkdir()
    for n in ('a.png','b.png'):Image.new('RGB',(200,100),'white').save(base/n)
    ref={'arquivo':'a.png','sha256':hashlib.sha256((base/'a.png').read_bytes()).hexdigest()}
    alt={'arquivo':'b.png','sha256':'b'*64}
    (out/'RECONCILIACAO_FACES.json').write_text(json.dumps({'grupos':[{'id':'F','referencia':ref,'vistas':[ref,alt],'detalhes':[],'rotulos_candidatos':['12']}],'faces_fisicas_esperadas':200,'faces_confirmadas':0}),encoding='utf8')
    (out/'CORPUS_PROVISORIO.json').write_text(json.dumps({'linhas':[{'id':'L1','captura':'1:'+ref['sha256']+':imagem','face_candidata':'F','faixa':[.1,.1,.9,.5],'tokens':['A',None],'caixas':[[.2,.2,.3,.4],[.4,.2,.5,.4]]}]}),encoding='utf8')
    l=LivroPesquisado(base)
    assert len(l.faces)==1 and l.confirmadas==0 and len(l.vistas(0))==2
    assert l.imagem(0,True).tobytes()!=l.imagem(0,False).tobytes()
    assert l.imagem(0,True,vista=1).tobytes()==l.imagem(0,False,vista=1).tobytes()
    assert 'A □' in l.texto(0)
    linha,j=l.localizar(0,.25,.25);assert j==0 and len(l.ocorrencias['A'])==1
    assert l.localizar(0,.45,.25) is None
    assert l.registrar_pista(0,linha,j,1,'Sol','Fixture de revisão')
    assert not l.registrar_pista(0,linha,j,1,'Sol','Fixture de revisão')
    assert len(json.loads((base/'ANCORAS_SEMANTICAS.json').read_text(encoding='utf8')))==1
    try:l.selecao(0,linha,j,2)
    except ValueError:pass
    else:raise AssertionError('Âncora atravessou lacuna')
    (base/'a.png').write_bytes(b'fonte alterada')
    try:l.registrar_pista(0,linha,j,1,'Luz','Fixture')
    except ValueError:pass
    else:raise AssertionError('Aceitou fotografia alterada')
    from escriba.exportacao import exportar
    (out/'RELATORIO.json').write_text('{}',encoding='utf8')
    destino=base/'externo';destino.mkdir()
    d=exportar(base,destino)
    assert (d/'RELATORIO.json').is_file() and (d/'CORPUS_PROVISORIO.json').is_file() and (d/'ANCORAS_SEMANTICAS.json').is_file()
    assert len(list(destino.glob('RESULTADOS_INVESTIGACAO/RELATORIOS_*')))==1
    assert exportar(base,destino)==d
print('Biblioteca automática, vistas, marcações e destino externo: OK')

# Alternativas não substituem tokens existentes nem lacunas espaciais.
from escriba.leitura_experimental import cenarios,medir,investigar
cc={'linhas':[dict(id='L',captura='1:'+('1'*64)+':imagem',face_candidata='F',tokens=['A',None,None,'C'],caixas=[A,B,None,C])]}
cap=cc['linhas'][0]['captura']
v=dict(captura=cap,caixa=B,grupo_candidato='A',confirmado=False)
prior=dict(grupos=[dict(id='A'),dict(id='C')],variantes_caligraficas=dict(propostas=[v]),recuperacao_descritores=dict(itens=[]),segmentacao_grafica=dict(itens=[]))
orig=json.dumps(cc,sort_keys=True)
a=cenarios(cc,prior)
assert a['linhas'][0]['tokens']==['A','A',None,'C'] and a['contagens']['preenchimentos']==1
assert medir(a['linhas'])['pares_adjacentes']==1 and medir(cc['linhas'])['pares_adjacentes']==0
assert json.dumps(cc,sort_keys=True)==orig and len(a['fila'])==1
prior['variantes_caligraficas']['propostas'].append(dict(v,grupo_candidato='C'))
assert cenarios(cc,prior)['linhas'][0]['tokens']==cc['linhas'][0]['tokens']
assert investigar(cc,prior,[],lambda:True)['estado']=='pausado'
print('Leitura alternativa, conflitos, lacunas e isolamento: OK')

# Livro digital: traços reais, posição, rejeição de branco, cache, exportação e pausa.
from escriba.livro_digital import gerar as gerar_livro, rastrear, ARQUIVO
import cv2,numpy as np,zipfile
with tempfile.TemporaryDirectory() as td:
    base=Path(td);out=base/'_ESCRIBA_RETROATIVO';out.mkdir()
    im=np.full((120,200,3),255,np.uint8);cv2.line(im,(40,32),(40,75),(0,0,0),4);cv2.line(im,(40,75),(65,75),(0,0,0),4)
    path=base/'a.png';cv2.imwrite(str(path),im);h=hashlib.sha256(path.read_bytes()).hexdigest()
    ref=dict(sha256=h,arquivo='a.png');g=dict(id='F',referencia=ref,vistas=[ref],detalhes=[],rotulos_candidatos=[])
    rr={'grupos':[g]};cc={'linhas':[dict(id='L',face_candidata='F',captura='1:'+h+':imagem',tokens=['A',None,None],caixas=[[.1,.15,.45,.8],[.55,.2,.9,.8],None])]}
    x=gerar_livro(base,out,rr,cc);assert x['regioes']==2 and x['vetorizados']==1,x
    y=gerar_livro(base,out,rr,cc);assert y['retomadas']==1 and y['vetorizados']==1,y
    with zipfile.ZipFile(out/ARQUIVO) as z:
        idx=json.loads(z.read('INDICE.json'));p=idx['paginas'][0];m=json.loads(z.read(p['dados']));s=z.read(p['svg']).decode()
        assert m['simbolos'][0]['pixels']==[20,18,90,96] and m['simbolos'][0]['grupo']=='A'
        assert m['simbolos'][1]['estado']=='contraste_insuficiente' and s.count('<path ')==1 and 'translate(20 18)' in s
        assert z.testzip() is None
    assert gerar_livro(base,out,rr,cc,lambda:True)['estado']=='pausado' and (out/ARQUIVO).is_file()
    (out/'RECONCILIACAO_FACES.json').write_text(json.dumps(rr),encoding='utf8')
    assert LivroPesquisado(base).imagem_digital(0).size==(200,120)
    dst=base/'externo';dst.mkdir();dest=exportar(base,dst);assert (dest/ARQUIVO).is_file()
    assert rastrear(np.full((20,20),255,np.uint8))[1] is None
    from escriba.desenho_simbolos import recorte,salvar,mascara,historico
    cat=json.loads((out/'CATALOGO_SIMBOLOS.json').read_text(encoding='utf8'))
    assert cat['ocorrencias']==2 and cat['familias_candidatas']==1 and cat['sem_grupo']==1
    assert cat['grupos'][0]['exemplar_candidato']==m['simbolos'][0]['id']
    assert (dest/'CATALOGO_SIMBOLOS.json').is_file()
    row=m['simbolos'][0];gray,auto,info=recorte(base,ref,row)
    alter=auto.copy();alter[0,0]=1-auto[0,0]
    v=salvar(base,ref,row,alter,'Revisão sintética')
    assert np.array_equal(mascara(v),alter) and not v['confirmado']
    assert v['pixels_adicionados']+v['pixels_removidos']==1
    assert salvar(base,ref,row,alter,'Repetida')['id']==v['id'] and len(historico(base))==1
    v2=salvar(base,ref,row,auto,'Restaurar');assert v2['anterior']==v['id']
    assert len(historico(base))==2 and LivroPesquisado(base).dados_digitais(0)['simbolos']==m['simbolos']
    assert (exportar(base,dst)/'REVISOES_DESENHO.json').is_file()
    path.write_bytes(b'alterada')
    try:salvar(base,ref,row,auto,'Invalida')
    except ValueError:pass
    else:raise AssertionError('Fonte alterada aceita')
print('Livro digital, origem, posição, rejeições, cache e exportação: OK')
