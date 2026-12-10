import sys,tempfile,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from PIL import Image,ImageDraw
from escriba.laboratorio import Laboratorio
from escriba.investigacao import Investigacao,teste_sequencias
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'teste.png'; im=Image.new('RGB',(600,400),'white'); draw=ImageDraw.Draw(im)
    for x in range(60,500,35):
        draw.ellipse((x,80,x+15,110),outline='black',width=4)
        draw.rectangle((x,150,x+15,180),outline='black',width=4)
    im.save(p);l=Laboratorio(Path(d)/'dados');b=l.novo('Teste');pg=l.importar(b,p);l.agrupar(b)
    i=Investigacao(l,b,pg);W,H=i.dados['tamanho']
    a=i.regiao('elemento',[0,0,W//4,H//4]);r=i.regiao('receita',[0,H//2,W//2,H//3])
    i.pista('Hipótese',.6,a);i.relacionar(a,r,'possível')
    j=Investigacao(l,b,pg);assert j.estado()['pistas'][0]['confirmado']==False
    assert j.estado()['relacoes'][a+'|'+r]=='possível';assert j.matriz()
    j.excluir(a);assert not j.estado()['relacoes'];assert not j.estado()['pistas']
    assert teste_sequencias([list('ABCD'*20)]*4)['p']<=.05
    assert teste_sequencias([['A']])['estado']=='dados insuficientes'
print('Teste M2/M3 aprovado')
