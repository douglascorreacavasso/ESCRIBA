import sys, time, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from escriba.qualidade_visual import girar,reflexos,orientar
cv2.setNumThreads(1)
def executar():
    rng=np.random.default_rng(712)
    stats={k:[0,0] for k in ("orientacao_pagina","papel_claro","reflexo_local","geometria_invalida")}
    erros=[];inicio=time.monotonic()
    for i in range(10000):
        tipo=list(stats)[i%4]
        try:
            h,w=int(rng.integers(70,100)),int(rng.integers(40,58))
            im=np.full((h,w,3),(210,180,150),np.uint8)
            for y in range(7,h-5,7):cv2.line(im,(4,y),(w-5,y),(130,110,90),1)
            if tipo=="orientacao_pagina":
                # 0 and clockwise 90: the expected result is portrait; 180 remains flagged.
                k=int(rng.choice([0,3]));src=np.ascontiguousarray(np.rot90(im,k))
                out,info,M=orientar(src)
                assert info["rotacao_ccw"] in (0,90) and out.shape[0]>out.shape[1]
                assert info["ambigua_180"] and info["revisar_orientacao"]
            elif tipo=="papel_claro":
                b=int(rng.integers(220,256));im[:]=b
                assert not np.count_nonzero(reflexos(im))
            elif tipo=="reflexo_local":
                im[:]=(170,130,100);x=int(rng.integers(7,w-7));y=int(rng.integers(7,h-7));im[y-2:y+3,x-2:x+3]=255
                assert reflexos(im)[y,x]==255
            else:
                pts=np.float32([[0,0],[w-1,0],[w-1,h-1],[-int(rng.integers(1,5)),h-1]])
                try:orientar(im,rotacao=0,cantos=pts)
                except ValueError:pass
                else:raise AssertionError("Canto externo aceito")
            stats[tipo][0]+=1
        except Exception as e:
            stats[tipo][1]+=1
            if len(erros)<20:erros.append([i,tipo,repr(e)])
    return dict(ciclos=10000,grupos=stats,erros=erros,segundos=round(time.monotonic()-inicio,2),nota="Bateria adicional sobre rotacao sugerida, papel claro, reflexos locais e rejeicao de cantos externos. Nao mede OCR, traducao ou agentes independentes.")
if __name__=="__main__":print(json.dumps(executar(),ensure_ascii=False))
