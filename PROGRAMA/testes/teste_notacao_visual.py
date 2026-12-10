import cv2,numpy as np
from escriba.notacao_visual import detectar
from escriba.mesa_traducao import iou

def run():
    cv2.setNumThreads(1)
    for dx,dy in [(0,0),(13,9),(26,17)]:
        im=np.full((240,400,3),240,np.uint8)
        cv2.rectangle(im,(30+dx,25+dy),(105+dx,100+dy),(20,20,20),3)
        cv2.line(im,(160+dx,70+dy),(185+dx,70+dy),(20,20,20),3)
        cv2.line(im,(160+dx,82+dy),(185+dx,82+dy),(20,20,20),3)
        original=im.copy();a=detectar(im)
        for bb,kind in [((30+dx,25+dy,105+dx,100+dy),'moldura'),((158+dx,68+dy,188+dx,85+dy),'duas')]:
            box=[v/(400 if i%2==0 else 240) for i,v in enumerate(bb)]
            assert any(q['funcao_candidata'].startswith(kind) and iou(box,q['caixa'])>.5 for q in a),(kind,a)
        assert np.array_equal(im,original)
    blank=np.full((240,400,3),240,np.uint8); assert detectar(blank)==[]
    cv2.line(blank,(160,70),(185,70),(20,20,20),3);assert not any(q['funcao_candidata'].startswith('duas') for q in detectar(blank))
    print('3 deslocamentos, imagem vazia e barra única: OK')
if __name__=='__main__':run()
