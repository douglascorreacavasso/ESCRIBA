import sys, json, time, tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2, numpy as np
from escriba.preparo import preparar,preparar_legado
from escriba.recorte import recortar_pagina
cv2.setNumThreads(1)
def main(paths):
    rows=[]
    for path in paths:
        im=cv2.imread(path)
        if im is None:continue
        row={"foto":Path(path).name}
        for name,fn in [("M7",preparar_legado),("M7.1",preparar)]:
            try:
                start=time.monotonic()
                pp=fn(im,escala=1)
                with tempfile.TemporaryDirectory() as temp:
                    pag=recortar_pagina(pp,temp,salvar_recortes=False)
                row[name]={"recortes":len(pag["simbolos"]),"blocos":len(pag["blocos"]),"desenhos":len(pag["desenhos"]),"tracos":len(pag["tracos"]),"dimensoes":pag["tamanho"],"qualidade":pp.get("qualidade",{}),"segundos":round(time.monotonic()-start,3)}
            except Exception as e:row[name]={"erro":str(e)}
        rows.append(row)
    return rows
if __name__=="__main__": print(json.dumps(main(sys.argv[1:]),ensure_ascii=False))
