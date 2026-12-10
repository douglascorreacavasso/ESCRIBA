from escriba.preparo import preparar
from escriba.atlas import construir
from escriba.comparacao_atlas import buscar
import cv2,sys,json
cv2.setNumThreads(1)
out=[]
for path in sys.argv[1:]:
    im=cv2.imread(path)
    k=min(1,1400/max(im.shape[:2]))
    if k<1:im=cv2.resize(im,None,fx=k,fy=k)
    m=preparar(im,escala=1)["tinta"]
    d=construir(m,"amostra")
    _,labels=cv2.connectedComponents((m>0).astype("uint8"),connectivity=8)
    cs=[c for c in d["componentes"] if c["tipo"]=="texto_candidato" and c["area"]>=30]
    sample=cs[::max(1,len(cs)//3)][:3]
    out.append({"componentes":len(d["componentes"]),"alvos":len(sample),"pares":[len(buscar(m,d["componentes"],labels,c)) for c in sample]})
print(json.dumps(out))
