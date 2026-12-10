import tempfile,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from escriba.quadros import detectar,comparar,Quadros
from escriba.laboratorio import Laboratorio
with tempfile.TemporaryDirectory() as t:
    im=np.full((800,600,3),230,np.uint8)
    for x in (40,160,280,400):cv2.rectangle(im,(x,200),(x+75,275),(0,0,0),3)
    assert len(detectar(im))==4
    a=np.full((60,60,3),255,np.uint8);cv2.circle(a,(30,30),12,(0,0,0),2)
    b=np.full((150,150,3),255,np.uint8);b[30:90,40:100]=a
    assert comparar(a,b)['score']>.95
    f=Path(t)/'a.png';cv2.imwrite(str(f),im)
    lab=Laboratorio(Path(t)/'dados');l=lab.novo('Teste');pg=lab.importar(l,f)
    q=Quadros(lab,l,pg);q.adicionar('elemento',[40,200,75,75]);q.adicionar('receita',[160,200,75,75])
    assert len(q.matriz())==1 and len(Quadros(lab,l,pg).estado())==2
    try:q.perfil();raise AssertionError('sobrescrita')
    except ValueError:pass
    q.excluir('E1');assert len(q.estado())==1
print('Quadros: OK')
