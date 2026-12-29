"""Editable page guides and geometric stroke paths. No inferred writing order."""
from pathlib import Path
import json,math,uuid
import numpy as np,cv2
from PIL import Image,ImageDraw
from .r18_digitization import stable,atomic,jsonbytes
from .projeto_revisao import digest
class GuideStore:
    def __init__(self,base,project,page,source):
        self.source=source;self.key=stable([project,page,source['sha']]);self.root=Path(base)/self.key;self.identity=dict(project=project,page=page,source_sha=source['sha'])
    def read(self):
        p=self.root/'current.json'
        if not p.is_file():return dict(self.identity,revision=0,guides=[])
        d=json.loads(p.read_text(encoding='utf8'));assert all(d.get(k)==v for k,v in self.identity.items());return d
    def write(self,d):
        if digest(self.source['path'])!=self.source['sha']:raise ValueError('Origem alterada')
        for g in d['guides']:
            if g['kind'] not in ('h','v','free') or len(g['points'])!=2 or any(not all(0<=v<=1 and math.isfinite(v) for v in p) for p in g['points']):raise ValueError('Guia invalida')
            if math.dist(*g['points'])<.01:raise ValueError('Guia curta demais')
        d=dict(d);d['revision']+=1;data=jsonbytes(d);atomic(self.root/'revisions'/f"{d['revision']:06d}-{stable(d)[:10]}.json",data);atomic(self.root/'current.json',data);return d

def thin(mask):
    """Zhang-Suen thin; maximum working grid 512px; bounded, no interpolation guessed."""
    im=mask.convert('L');im.thumbnail((512,512),Image.Resampling.NEAREST);a=np.pad((np.asarray(im)>127).astype(np.uint8),1)
    for _ in range(256):
        changed=False
        for phase in (0,1):
            p=a[1:-1,1:-1];nb=[a[:-2,1:-1],a[:-2,2:],a[1:-1,2:],a[2:,2:],a[2:,1:-1],a[2:,:-2],a[1:-1,:-2],a[:-2,:-2]]
            total=sum(nb);trans=sum((nb[i]==0)&(nb[(i+1)%8]==1) for i in range(8));p2,p4,p6,p8=nb[0],nb[2],nb[4],nb[6]
            cond=(p2*p4*p6==0)&(p4*p6*p8==0) if phase==0 else (p2*p4*p8==0)&(p2*p6*p8==0)
            delete=(p==1)&(total>=2)&(total<=6)&(trans==1)&cond
            if delete.any():p[delete]=0;changed=True
        if not changed:break
    return a[1:-1,1:-1]
def paths_from_mask(mask,max_paths=300):
    a=thin(mask);h,w=a.shape;pts={tuple(v) for v in np.argwhere(a>0)};adj={}
    for y,x in pts:
        nb=[]
        for dy,dx in ((-1,0),(1,0),(0,-1),(0,1),(-1,-1),(-1,1),(1,-1),(1,1)):
            q=(y+dy,x+dx)
            if q in pts and not (dy and dx and ((y+dy,x) in pts or (y,x+dx) in pts)):nb.append(q)
        adj[(y,x)]=sorted(nb)
    used=set();paths=[]
    def edge(p,q):return tuple(sorted((p,q)))
    def trace(p,q):
        seq=[p,q];used.add(edge(p,q));prev,cur=p,q
        while len(adj[cur])==2:
            nxt=next((z for z in adj[cur] if z!=prev),None)
            if nxt is None or edge(cur,nxt) in used:break
            seq.append(nxt);used.add(edge(cur,nxt));prev,cur=cur,nxt
        return seq
    for p in sorted(pts,key=lambda p:(len(adj[p])==2,p)):
        for q in adj[p]:
            if edge(p,q) in used:continue
            seq=trace(p,q)
            if len(seq)<2:continue
            xy=np.array([(x,y) for y,x in seq],dtype=np.float32).reshape(-1,1,2);simp=cv2.approxPolyDP(xy,1.2,False).reshape(-1,2)
            if len(simp)>=2:paths.append([[round(float(x)/max(1,w-1),6),round(float(y)/max(1,h-1),6)] for x,y in simp])
    paths.sort(key=lambda p:(-sum(math.dist(a,b) for a,b in zip(p,p[1:])),p[0]));truncated=len(paths)>max_paths
    raw=np.asarray(mask.convert('L'))>127;dist=cv2.distanceTransform(raw.astype(np.uint8),cv2.DIST_L2,3);thick=max(1,round(2*np.percentile(dist[dist>0],65))) if np.any(dist>0) else 1
    return paths[:max_paths],min(64,thick),truncated

def bezier_segments(path,strength=0.0):
    # Cardinal tangents with adjustable strength. Geometry only: no inferred historical pen order.
    if len(path)<2:return []
    k=max(0,min(1,float(strength)))/6;out=[]
    for i,(a,b) in enumerate(zip(path,path[1:])):
        prev=path[max(0,i-1)];nxt=path[min(len(path)-1,i+2)]
        c=[max(0,min(1,a[j]+k*(b[j]-prev[j]))) for j in (0,1)];d=[max(0,min(1,b[j]-k*(nxt[j]-a[j]))) for j in (0,1)];out.append((a,c,d,b))
    return out

def curve_points(path,strength=0.0):
    if strength<=0:return path
    points=[]
    for a,b,c,d in bezier_segments(path,strength):
        for i in range(13):
            t=i/12;u=1-t;points.append([u**3*a[j]+3*u*u*t*b[j]+3*u*t*t*c[j]+t**3*d[j] for j in (0,1)])
    return points

def rasterize_paths(paths,size,width,curve=0.0):
    w,h=size;im=Image.new('L',size,0);d=ImageDraw.Draw(im);width=max(1,min(64,int(width)))
    for path in paths:
        if len(path)<2:continue
        if any(not (0<=x<=1 and 0<=y<=1) for x,y in path):raise ValueError('No fora do simbolo')
        p=[(round(x*(w-1)),round(y*(h-1))) for x,y in curve_points(path,curve)];d.line(p,fill=255,width=width,joint='curve');r=width//2
        for x,y in (p[0],p[-1]):d.ellipse((x-r,y-r,x+r,y+r),fill=255)
    return im

def svg_paths(paths,size,width,curve=0.0):
    w,h=size
    def xy(p):return f'{p[0]*(w-1):.3f} {p[1]*(h-1):.3f}'
    values=[]
    for path in paths:
        if len(path)<2:continue
        d='M '+xy(path[0])
        if curve>0:d+=''.join(' C '+xy(b)+' '+xy(c)+' '+xy(z) for _,b,c,z in bezier_segments(path,curve))
        else:d+=''.join(' L '+xy(z) for z in path[1:])
        values.append(f'<path d="{d}"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}"><title>Candidate geometric stroke; writing direction unverified</title><g fill="none" stroke="#181818" stroke-width="{max(1,min(64,int(width)))}" stroke-linecap="round" stroke-linejoin="round">'+''.join(values)+'</g></svg>').encode('utf8')


def resolve_regions(index_groups,events):
    """Replay immutable structural events, preserving old region snapshots."""
    active={r['id']:dict(r) for r in index_groups};order=list(active)
    for e in events:
        if e.get('decision')!='Regi\u00e3o estrutural' or not e.get('symbol'):continue
        r=e['symbol']
        if r.get('operation') in ('merge','split','undo'):
            old=list(r.get('supersedes',[]));new=list(r.get('children',[]))
            if not old or len(set(old))!=len(old) or any(i not in active for i in old) or not new:continue
            ids=[x['id'] for x in new]
            if len(set(ids))!=len(ids) or any(i in active and i not in old for i in ids):continue
            at=min(order.index(i) for i in old);order=[i for i in order if i not in old]
            for i in old:active.pop(i,None)
            order[at:at]=ids
            for x in new:active[x['id']]=dict(x,manual=False,label=x.get('label','Revisao: grupo'))
        else:
            ident=r['id']
            if ident not in active:order.append(ident)
            active[ident]=dict(r,manual=False,label='Revisao: '+r.get('type','Indeterminado'))
    return [active[i] for i in order]
