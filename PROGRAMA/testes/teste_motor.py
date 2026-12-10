import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from escriba.laboratorio import Laboratorio
from PIL import Image,ImageDraw
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'teste.png'; im=Image.new('RGB',(600,400),'white'); draw=ImageDraw.Draw(im)
    for x in range(60,500,35):
        draw.ellipse((x,80,x+15,110),outline='black',width=4)
        draw.rectangle((x,150,x+15,180),outline='black',width=4)
    im.save(p)
    l=Laboratorio(Path(d)/'dados'); b=l.novo('Teste'); pg=l.importar(b,p)
    assert l.importar(b,p)==pg
    gs=l.agrupar(b); assert gs
    k=next(iter(gs)); l.corrigir(b,k,'A'); assert 'A' in l.analise(b,pg)['transcricao']
    l.desfazer(b); assert l.livro(b)['grupos'][k]['leitura']==''
    if len(gs)>1:
        d2=next(x for x in gs if x!=k); m=gs[k]['membros'][0]; l.mover(b,m,d2); assert m in l.livro(b)['grupos'][d2]['membros']; l.desfazer(b); assert m in l.livro(b)['grupos'][k]['membros']
print('Teste funcional aprovado')
