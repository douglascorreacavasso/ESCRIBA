"""Native synthetic tests: no actual corpus, no package install."""
import cv2,numpy as np,json,sys
from pathlib import Path
from escriba.vision_adapter import hough_segments
from escriba.qualidade_visual import eixo,orientar
from escriba.laboratorio import Laboratorio
q=Path(sys.argv[1]);q.mkdir(exist_ok=False);checks={}
def ok(name,cond):assert cond,name;checks[name]=True
ok('none',hough_segments(None).shape==(0,4))
ok('empty2d',hough_segments(np.empty((0,4))).shape==(0,4))
l=np.array([[0,1,22,1],[1,0,1,22]],dtype=np.int32)
ok('2d3d_equal',np.array_equal(hough_segments(l),hough_segments(l[:,None,:])))
for arr in (np.ones((2,3)),np.array([[0,np.nan,2,3]])):
 try:hough_segments(arr)
 except ValueError:pass
 else:raise AssertionError('bad shape or NaN')
checks['invalid_rejected']=True
im=np.full((420,600,3),255,np.uint8)
for y in (100,180,260):
 for x in (100,180,260,340,420):cv2.rectangle(im,(x,y),(x+25,y+24),(20,20,20),2);cv2.line(im,(x,y),(x+25,y+24),(20,20,20),2)
ok('actual_empty_hough',eixo(im)==(0.,0.,0.))
horizontal=np.full((400,400,3),255,np.uint8);cv2.line(horizontal,(30,200),(360,200),(0,0,0),3)
h,v,a=eixo(horizontal);ok('native_horizontal',h>v and abs(a)<2)
vert=np.ascontiguousarray(np.rot90(horizontal));h,v,a=eixo(vert);ok('native_vertical',v>h)
for ang in (0,90,180,270):
 out,info,M=orientar(im,ang);ok('rotation_'+str(ang),info['rotacao_ccw']==ang and np.isfinite(M).all())
source=q/'synthetic.png';cv2.imwrite(str(source),im)
lab=Laboratorio(q/'books');b=lab.novo('QA synthetic')
try:
 pg=lab.importar(b,source,rotacao=0);ok('full_native_import',pg in lab.paginas(b))
 report={'runtime':cv2.__version__,'checks':checks,'full_native_import':True}
except Exception as e:
 report={'runtime':cv2.__version__,'checks':checks,'full_native_import':False,'error':type(e).__name__+': '+str(e)}
(q/'proof.json').write_text(json.dumps(report,indent=2),encoding='utf8')
print(json.dumps(report))
