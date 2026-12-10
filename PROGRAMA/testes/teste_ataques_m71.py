import sys, time, json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from escriba.qualidade_visual import girar,reflexos,orientar
cv2.setNumThreads(1)
def executar():
    rng=np.random.default_rng(711)
    counts={k:[0,0] for k in ("rotacao_exata","reflexo","inclinacao","perspectiva")}
    errors=[]; start=time.monotonic()
    for i in range(10000):
        tipo=list(counts)[i%4]
        try:
            h,w=48+int(rng.integers(0,24)),64+int(rng.integers(0,24))
            im=np.full((h,w,3),(170,130,100),np.uint8)
            for y in range(8,h-4,8):cv2.line(im,(3,y),(w-4,y),(90,70,55),1)
            cv2.circle(im,(w//2,h//2),5,(20,20,20),1)
            if tipo=="rotacao_exata":
                k=int(rng.integers(0,4));out,M=girar(im,k)
                assert np.array_equal(np.rot90(out,-k),im)
                x,y=int(rng.integers(w)),int(rng.integers(h));a,b,_=M@[x,y,1]
                assert np.array_equal(out[int(b),int(a)],im[y,x])
            elif tipo=="reflexo":
                x,y=int(rng.integers(6,w-6)),int(rng.integers(6,h-6))
                im[y-2:y+3,x-2:x+3]=255
                old=im.copy();m=reflexos(im)
                assert m[y,x]==255 and m[1,1]==0 and np.array_equal(im,old)
            elif tipo=="inclinacao":
                angle=float(rng.uniform(-12,12))
                A=cv2.getRotationMatrix2D((w/2,h/2),angle,1)
                src=cv2.warpAffine(im,A,(w,h),borderValue=(170,130,100))
                out,info,M=orientar(src,rotacao=0)
                assert out.shape[0]>=h and out.shape[1]>=w and np.isfinite(M).all()
                assert info["corte"]=="nenhum"
            else:
                delta=int(rng.integers(1,5))
                pts=np.float32([[delta,delta],[w-1-delta,2],[w-2,h-2],[2,h-1-delta]])
                out,info,M=orientar(im,rotacao=0,cantos=pts)
                assert info["corte"]=="manual" and np.isfinite(M).all() and min(out.shape[:2])>0
            counts[tipo][0]+=1
        except Exception as e:
            counts[tipo][1]+=1
            if len(errors)<20:errors.append([i,tipo,repr(e)])
    return dict(ciclos=10000,grupos=counts,erros=errors,segundos=round(time.monotonic()-start,2),nota="Ataques programaticos com semente fixa; invariantes limitados, nao medem traducao nem exatidao da orientacao automatica.")
if __name__=="__main__":print(json.dumps(executar(),ensure_ascii=False))
