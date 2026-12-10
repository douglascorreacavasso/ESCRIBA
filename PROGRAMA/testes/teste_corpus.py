import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from escriba.corpus import candidatos,importar_verificado,resumo,sugestoes_antigas
from escriba.laboratorio import Laboratorio
cv2.setNumThreads(1)
rng=np.random.default_rng(73)
with tempfile.TemporaryDirectory() as d:
    p=Path(d)
    ref=np.full((500,350,3),220,np.uint8)
    for i in range(150):
        x,y=rng.integers([15,15],[335,485])
        cv2.putText(ref,str(i%31),(int(x),int(y)),cv2.FONT_HERSHEY_SIMPLEX,.35,(10,20,30),1)
    a=p/'a.png';b=p/'b.png';c=p/'c.png'
    cv2.imwrite(str(a),ref)
    cv2.imwrite(str(b),np.rot90(ref).copy())
    cv2.imwrite(str(c),np.full_like(ref,210))
    lab=Laboratorio(p/'data');book=lab.novo('Teste')
    page=importar_verificado(lab,book,a,rotacao=0)
    lab.agrupar(book); antes=resumo(lab,book)
    assert candidatos(lab,book,a)[0]['exato']
    assert candidatos(lab,book,b)[0]['pagina']==page
    assert not candidatos(lab,book,c)
    assert importar_verificado(lab,book,b,pagina=page)==page
    assert candidatos(lab,book,b)[0]['exato']
    assert resumo(lab,book)==antes
    assert len(lab.paginas(book))==1
    other=importar_verificado(lab,book,c,rotacao=0)
    assert other!=page and resumo(lab,book)['paginas']==2
    assert not sugestoes_antigas(lab,book)
print('Corpus: identidade exata, sugestão geométrica, anexação, contagem e isolamento aprovados')
