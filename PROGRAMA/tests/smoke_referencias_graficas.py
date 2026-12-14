"""Amostras sintéticas somente para testar forma e isolamento do acervo."""
import sys,tempfile,json,cv2,numpy as np,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.referencias_graficas import importar,biblioteca,forma,comparar,executar,PASTA
from escriba.livro_digital import gerar,rastrear
from escriba.estrutura_glifos import estruturar,distancia,elegivel,descrever
from escriba.reconciliacao_automatica import fontes
from escriba.retroativo import inventario
with tempfile.TemporaryDirectory() as td:
    root=Path(td);base=root/'acervo';base.mkdir();out=base/'_ESCRIBA_RETROATIVO';out.mkdir()
    g=np.full((120,120),255,np.uint8);cv2.line(g,(35,25),(35,92),0,7);cv2.line(g,(35,92),(94,92),0,7)
    b=np.full_like(g,255);cv2.circle(b,(60,60),32,0,6)
    assert cv2.imwrite(str(root/'l.png'),g) and cv2.imwrite(str(root/'o.png'),b)
    meta=dict(sistema='controle_sintetico',modo='teste',rotulo='L',fonte='gerado no teste',licenca='teste sintético',colecao='controle')
    a=importar(base,root/'l.png',meta);assert importar(base,root/'l.png',meta)==a
    importar(base,root/'o.png',dict(meta,rotulo='O'))
    try:importar(base,root/'l.png',dict(meta,rotulo='X'))
    except ValueError:pass
    else:raise AssertionError('Rótulo duplicado conflitante aceito')
    refs,erros,n=biblioteca(base,lambda:False)
    assert len(refs)==2 and not erros
    q=forma(rastrear(g)[1]);v=comparar(q,refs)
    assert v['candidatos'][0]['concordancia_estrutural']
    assert elegivel(distancia(q['estrutura'],q['estrutura']))
    assert not elegivel(distancia(q['estrutura'],forma(rastrear(b)[1])['estrutura']))
    s=np.zeros((44,44),np.uint8);cv2.line(s,(5,22),(38,22),1,3);cv2.line(s,(22,5),(22,38),1,3)
    z=descrever(estruturar(s));assert z['extremidades']==4 and z['ramificacoes']>=1,z
    assert v['estado']=='semelhanca_candidata' and v['candidatos'][0]['referencia']['rotulo']=='L',v
    assert cv2.imwrite(str(base/'pagina.png'),g)
    assert len(list(fontes(base)))==1 and len(list(inventario(base)))==1
    sha=hashlib.sha256((base/'pagina.png').read_bytes()).hexdigest()
    ref=dict(arquivo='pagina.png',sha256=sha)
    rr=dict(grupos=[dict(id='F',referencia=ref)])
    c=dict(linhas=[dict(id='L',face_candidata='F',captura='1:'+sha+':imagem',tokens=['G'],caixas=[[0,0,1,1]])])
    gerar(base,out,rr,c)
    old=(out/'LIVRO_DIGITAL.zip').read_bytes()
    r=executar(base,out,rr);assert r['comparados']==1 and r['estados']['semelhanca_candidata']==1,r
    assert r['estruturas_internas']['esqueletos']==1 and r['componentes_reutilizados']['partes_extraidas']>=0
    assert executar(base,out,rr)['retomada'] and (out/'LIVRO_DIGITAL.zip').read_bytes()==old
    (base/PASTA/a['arquivo']).write_bytes(b'alterado')
    refs,erros,n=biblioteca(base,lambda:False);assert len(refs)==1 and len(erros)==1
    assert executar(base,out,rr,lambda:True)['estado']=='pausado'
    # Sem referências, a descrição interna ainda é feita.
    for f in (base/PASTA).glob('*.json'):f.unlink()
    r=executar(base,out,rr);assert r['estado']=='aguarda_referencias' and r['comparados']==0 and r['estruturas_internas']['esqueletos']==1,r
    # Duas fontes distintas, um símbolo sem grupo, mesma estrutura estática.
    g2=g.copy();g2[0,0]=254
    assert cv2.imwrite(str(base/'pagina2.png'),g2)
    sha2=hashlib.sha256((base/'pagina2.png').read_bytes()).hexdigest()
    rr['grupos'].append(dict(id='F2',referencia=dict(arquivo='pagina2.png',sha256=sha2)))
    c['linhas'].append(dict(id='L2',face_candidata='F2',captura='1:'+sha2+':imagem',tokens=[None],caixas=[[0,0,1,1]]))
    gerar(base,out,rr,c)
    r=executar(base,out,rr);assert r['estruturas_internas']['pares_medidos']==1 and r['estruturas_internas']['pares_candidatos']==1,r
    d=json.loads((out/'COMPARACAO_GRAFICA_EXTERNA.json').read_text(encoding='utf8'))
    assert len(d['estruturas_internas']['hipoteses'])==1 and d['estruturas_internas']['hipoteses'][0]['confirmado'] is False
print('Referências gráficas: importação, SHA, comparação, isolamento e retomada OK')
