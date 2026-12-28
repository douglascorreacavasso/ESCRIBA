
from pathlib import Path
import os,sys,json,time
import numpy as np
from PIL import Image,ImageDraw
q=Path(sys.argv[1]);q.mkdir()
os.environ['ESCRIBA_DADOS']=str(q/'dados')
os.environ['LOCALAPPDATA']=str(q/'profile')
os.environ['PYTHONDONTWRITEBYTECODE']='1'
from escriba.r21_mining import MiningStore,MiningScanner,ScanPlan,faces_from_frame,sha256
from escriba.cain24_vision import Fallback,independent_gate
from escriba.cain24_review import Experience
ck=[]
def check(n,v):
    assert v,n
    ck.append(n)
s=MiningStore(q/'host')
rng=np.random.default_rng(123)
# Synthetic paper rectangle deliberately below standard Canny contrast.
shapes=[]
for i in range(4):
    a=np.full((600,800),120,np.float32)+rng.normal(0,1.2,(600,800))
    x1,y1,x2,y2=180+i*7,55+i*3,580+i*7,545+i*3
    a[y1:y2,x1:x2]+=18+2*i
    a=np.clip(a,0,255).astype(np.uint8)
    im=Image.fromarray(a).convert('RGB');f=q/f'paper-{i}.png';im.save(f)
    shapes.append((f,[x1,y1,x2,y2]))
orig={str(f):sha256(f) for f,_ in shapes}
def iou(a,b):
    x=max(0,min(a[2],b[2])-max(a[0],b[0]));y=max(0,min(a[3],b[3])-max(a[1],b[1]));both=x*y
    return both/((a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-both)
successes=[]
for f,expected in shapes:
    im=Image.open(f).convert('RGB')
    normal=faces_from_frame(im)
    sid=s.source(f)
    scanner=MiningScanner(s,sid,ScanPlan(ocr=False))
    scanner.run()
    rows=[r for r in s.candidates() if r['source']==sid]
    successes.append({'file':f.name,'normal':normal[0]['box'],'host':rows[0]['box'],'iou':iou(rows[0]['box'],expected),'method':rows[0]['method']})
print(json.dumps(successes,ensure_ascii=False),flush=True)
check('normal-exhaustion-at-least-1',any(row['normal']==[0,0,800,600] for row in successes))
check('new-source-cain-crop-at-least-1',any(row['method'].startswith('CAIN R24') and row['iou']>=.9 for row in successes))
check('new-synthesis-first',successes[0]['method'].startswith('CAIN R24: nova receita sintetizada'))
check('reuse-beyond-first',all(row['method'].startswith('CAIN R24: receita reutilizada') and row['iou']>=.9 for row in successes[1:]))
check('all-candidates-not-confirmed',s.accounting()['confirmed_unique']==0)
check('sources-unchanged',all(sha256(Path(f))==h for f,h in orig.items()))
# Negative controls: flat, random, border-clipped; normal successful dark-on-white should be preserved.
neg=[]
for name,arr in [('flat',np.full((600,800),140,np.uint8)),('noise',rng.integers(112,145,(600,800),dtype=np.uint8)),('clipped',np.pad(np.full((600,400),150,np.uint8),((0,0),(0,400)),constant_values=120))]:
    f=q/(name+'.png');Image.fromarray(arr).save(f);sid=s.source(f);MiningScanner(s,sid,ScanPlan(ocr=False)).run()
    rs=[r for r in s.candidates() if r['source']==sid]
    check('negative-'+name,all(not r['method'].startswith('CAIN R24') for r in rs))
    neg.append({'case':name,'method':rs[0]['method']})
proj=Experience(q/'CAIN_ESCRIBA_R24_VISION',str(s.root.resolve()))
with proj.connect() as c:
    n=c.execute('select count(*) from recipes').fetchone()[0]
    events=c.execute('select count(*) from vision_events').fetchone()[0]
    g=json.loads(c.execute('select state from graph').fetchone()[0])
    check('accepted-library',n>0)
    check('graph-outcomes-persisted',events>0 and len(g['eventos'])==events)
    check('database-integrity',c.execute('pragma integrity_check').fetchone()[0]=='ok')
check('project-isolation',Experience(q/'CAIN_ESCRIBA_R24_VISION','unrelated project').db.resolve()!=proj.db.resolve())
r={'checks':ck,'positive':successes,'negative':neg,'recipes':n,'events':events,'graph':len(g['eventos'])}
(q/'proof.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf8')
print(json.dumps(r,ensure_ascii=False),flush=True)

