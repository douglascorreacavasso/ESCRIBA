"""Sessões de evidência: testes sintéticos, não prints de uma máquina real."""
import sys,tempfile,json,zipfile,hashlib
from pathlib import Path
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.evidencias_execucao import Sessao,ARQUIVO,INDICE
from escriba.exportacao import exportar
with tempfile.TemporaryDirectory() as td:
    p=Path(td);out=p/'_ESCRIBA_RETROATIVO';out.mkdir()
    s=Sessao(out,'teste',True,maximo=3)
    im=Image.new('RGB',(80,60),'white');im.putpixel((10,10),(0,0,0))
    s.captura(lambda:im,'inicio',True)
    s.captura(lambda:im,'periodica') # respeita intervalo
    def erro():raise RuntimeError('Sem janela de teste')
    s.captura(erro,'falha',True)
    s.captura(lambda:im,'limite',True) # reserva uma tentativa final
    s.captura(lambda:im,'fim',True,True)
    d=s.concluir('concluido',{'capturas':2})
    assert len(d['capturas'])==2 and d['falhas_captura']==1 and d['tentativas_captura']==3,d
    with zipfile.ZipFile(out/ARQUIVO) as z:
        assert z.testzip() is None and len(z.namelist())==4
        for a in d['capturas']:assert hashlib.sha256(z.read(a['arquivo'])).hexdigest()==a['sha256']
    dest=p/'externo';dest.mkdir();q=exportar(p,dest)
    assert (q/ARQUIVO).is_file() and (q/INDICE).is_file()
    s2=Sessao(out,'sem prints',False)
    s2.captura(lambda:im,'inicio',True);r=s2.concluir('pausado')
    assert not r['capturas'] and s.pasta.is_dir() and s2.pasta!=s.pasta
    assert json.loads((out/INDICE).read_text(encoding='utf8'))['estado']=='pausado'
print('Diário, limite, falha, hash, pausa, histórico e exportação: OK (imagens sintéticas)')
