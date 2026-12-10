import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.lingua import Biblioteca,perfil,texto_linhas
from escriba.investigacao import teste_sequencias
with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp);f=p/'texto.txt';f.write_text('abacaba'*100,encoding='utf8')
    b=Biblioteca(p/'bib');b.importar(f,'sintético','latino','gerado no teste','livre')
    b.importar(f,'sintético','latino','gerado no teste','livre')
    assert len(b.listar())==1
    ls=texto_linhas('xyxzx yx'*100)
    # mesma distribuição sob renomeação
    assert b.comparar(texto_linhas('xyxzxyx'*100))[0]['distancia']==0
    assert teste_sequencias(ls)['p']<=.05
    try:perfil([['a']])
    except ValueError:pass
    else:raise AssertionError('amostra curta aceita')
print('M3A: testes OK')
