import cv2,numpy as np,tempfile,hashlib
from pathlib import Path
from escriba.varredura_faixa import propostas
from escriba.mesa_traducao import Mesa,iou

def main():
    cv2.setNumThreads(1)
    im=np.full((300,800,3),230,np.uint8)
    for y in (90,125,160):cv2.line(im,(0,y),(799,y),(188,188,188),1)
    boxes=[]
    for x in (100,300,500,700):
        cv2.ellipse(im,(x,125),(16,23),0,25,310,(30,30,30),4)
        cv2.circle(im,(x+23,146),4,(30,30,30),-1)
        boxes.append([(x-20)/800,98/300,(x+30)/800,153/300])
    reg=[.02,.29,.98,.55]; orig=im.copy();a=propostas(im,reg)
    assert all(max(iou(b,q['caixa']) for q in a)>.45 for b in boxes)
    assert np.array_equal(im,orig) and not propostas(im,[0,0,1,1])
    assert all(q['tipo']=='indefinido' and q['estado']=='pendente' for q in a)
    with tempfile.TemporaryDirectory() as td:
        p=Path(td);f=p/'orig.png';cv2.imwrite(str(f),im);sha=hashlib.sha256(f.read_bytes()).hexdigest();m=Mesa(p/'db',f);m.scan(reg);n=len(m.dados['auto']);m.scan(reg);assert len(m.dados['auto'])==n
        q=next(q for q in m.dados['auto'] if q.get('metodo'));m.revisar(q['id'],False);m.scan(reg);assert m.get(q['id'])['estado']=='rejeitada';assert hashlib.sha256(f.read_bytes()).hexdigest()==sha
    print('OK: quatro grupos sintéticos, hipóteses, deduplicação, rejeição persistente, original preservado')
if __name__=='__main__':main()
