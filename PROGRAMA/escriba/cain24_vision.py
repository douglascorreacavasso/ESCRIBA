
"""CAIN R24 fallback after ordinary extraction exhausts its contour strategies."""
from pathlib import Path
import json,hashlib,sqlite3,time,logging
import numpy as np
from PIL import Image
from . import cain24_service as engine
from .cain24_review import Experience,assets

def build_request(gray):
    # Quantified actual image properties determine legal transformation combinations.
    h,w=gray.shape;spread=float(np.percentile(gray,95)-np.percentile(gray,5))
    close=max(3,min(15,(min(h,w)//60)|1))
    actions=[]
    def add(id,role,req,assign):actions.append({'id':id,'role':role,'requires':req,'delta':[],'assign':assign})
    add('clahe','contrast-local',[[0,0,0]],[[0,1]])
    add('normalize','contrast-range',[[0,0,0]],[[0,2]])
    if spread>=12:add('smooth','contrast-denoise',[[0,0,0]],[[0,3]])
    add('otsu','threshold-global',[[0,1,3],[1,0,0]],[[1,1]])
    add('adaptive','threshold-local',[[0,1,3],[1,0,0]],[[1,2]])
    add('small-close','morph-small',[[1,1,2],[2,0,0]],[[2,1]])
    add('large-close','morph-large',[[1,1,2],[2,0,0]],[[2,2]])
    add('contour','extract',[[2,1,2],[3,0,0]],[[3,1]])
    q={'version':3,'goal':'plan','id':'escriba-vision-'+hashlib.sha256(gray.tobytes()).hexdigest()[:20],'context':{'domain':'document','initial':[0,0,0,0],'limits':[3,2,2,1],'target':[[3,1,1]],'actions':actions,'horizon':4},'constraints':{'budget':450,'alternatives':8}}
    return q,close

def apply_recipe(gray,recipe,close):
    import cv2
    im=gray.copy();binary=None
    for op in recipe:
        if op=='clahe':im=cv2.createCLAHE(clipLimit=2.,tileGridSize=(8,8)).apply(im)
        elif op=='normalize':im=cv2.normalize(im,None,0,255,cv2.NORM_MINMAX)
        elif op=='smooth':im=cv2.GaussianBlur(im,(5,5),0)
        elif op=='otsu':_,binary=cv2.threshold(im,0,255,cv2.THRESH_BINARY+cv2.THRESH_OTSU)
        elif op=='adaptive':
            block=max(11,min(51,(min(im.shape)//12)|1))
            binary=cv2.adaptiveThreshold(im,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY,block,-3)
        elif op in ('small-close','large-close'):
            k=3 if op=='small-close' else close
            binary=cv2.morphologyEx(binary,cv2.MORPH_CLOSE,np.ones((k,k),np.uint8))
        elif op=='contour':
            contours=cv2.findContours(binary,cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)[-2]
            for c in sorted(contours,key=cv2.contourArea,reverse=True)[:40]:
                poly=cv2.approxPolyDP(c,.025*cv2.arcLength(c,True),True)
                if len(poly)!=4 or not cv2.isContourConvex(poly):continue
                x,y,w,h=cv2.boundingRect(poly)
                yield [x,y,x+w,y+h],float(cv2.contourArea(c)/max(1,w*h))
        else:raise ValueError('Operação não autorizada.')

def independent_gate(gray,box,fill):
    h,w=gray.shape;x1,y1,x2,y2=box;bw=x2-x1;bh=y2-y1
    # A detection is only a candidate: all four edges need contrast support
    # on the untouched input, rectangular fill, non-border clipping and useful area.
    if not (.14<=bw*bh/(w*h)<=.85 and .45<=bw/max(1,bh)<=1.5 and fill>=.72):return False
    d=max(3,min(8,min(bw,bh)//28))
    if x1<d or y1<d or x2+d>w or y2+d>h:return False
    v=gray.astype(np.float32)
    edges=[
        (v[y1+d:y2-d,x1:x1+d],v[y1+d:y2-d,x1-d:x1]),
        (v[y1+d:y2-d,x2-d:x2],v[y1+d:y2-d,x2:x2+d]),
        (v[y1:y1+d,x1+d:x2-d],v[y1-d:y1,x1+d:x2-d]),
        (v[y2-d:y2,x1+d:x2-d],v[y2:y2+d,x1+d:x2-d])]
    contrast=[float(np.median(a)-np.median(b)) for a,b in edges]
    return min(contrast)>=7 and np.median(contrast)>=10

class Fallback:
    def __init__(self,profile,project):
        self.exp=Experience(profile,project);self.proof=None;self.disabled=False;self.calls=0;self.outcomes=0;self.known_cache={}
        with self.exp.connect() as c:
            c.execute('CREATE TABLE IF NOT EXISTS recipes(id TEXT PRIMARY KEY,payload TEXT NOT NULL,sha TEXT NOT NULL)')
            c.execute('CREATE TABLE IF NOT EXISTS vision_events(id TEXT PRIMARY KEY, recipe TEXT NOT NULL, ok INTEGER NOT NULL, receipt TEXT NOT NULL, at REAL NOT NULL)')
    def known(self,gray):
        q,close=build_request(gray);context=q['context'];ops={a['id']:a for a in context['actions']}
        cachekey=engine.digest(context['actions'])
        if cachekey in self.known_cache:return self.known_cache[cachekey],close
        vals=[]
        with self.exp.connect() as c:
            for rid,raw,sha in c.execute('SELECT id,payload,sha FROM recipes ORDER BY id LIMIT 32'):
                p=json.loads(raw)
                if engine.digest(p)!=sha or sha!=rid:raise ValueError('Receita corrompida.')
                path=p['recipe'];valid=True;state=list(context['initial']);roles=[]
                for op in path:
                    a=ops.get(op)
                    if a is None or not all(lo<=state[i]<=hi for i,lo,hi in a['requires']):valid=False;break
                    for i,v in a['assign']:state[i]=v
                    roles.append(a['role'])
                if not valid or len(path)>context['horizon'] or not all(lo<=state[i]<=hi for i,lo,hi in context['target']) or roles!=p['roles']:continue
                rec=c.execute('SELECT receipt FROM vision_events WHERE recipe=? AND ok=1 ORDER BY at LIMIT 1',(rid,)).fetchone()
                if rec:vals.append({'path':path,'roles':roles,'receipt':rec[0],'known':True})
            if vals:
                g=self.exp.graph(c,alternatives=vals)
                vals.sort(key=lambda a:-g['scores'].get('>'.join(a['roles']),.5))
        self.known_cache[cachekey]=vals
        return vals,close
    def plans(self,gray):
        q,close=build_request(gray)
        # Reuse validated generation only for the same discrete evidence class
        # in this scan, not a fixed list selected before seeing the image.
        key=engine.digest(q['context']['actions'])
        if self.proof and self.proof[0]==key:return self.proof[1],close
        if self.calls>=3:return [],close
        self.calls+=1
        result=engine.request(assets(),self.exp.root/'vision-r24-history',{'request':q,'mode':'adaptive'})
        engine.check_result(q,result['result'])
        vals=[{'path':a['path'],'roles':a['roles'],'receipt':result['receipt']['receipt']} for a in result['result']['alternatives']]
        with self.exp.connect() as c:
            g=self.exp.graph(c,alternatives=vals)
        vals.sort(key=lambda a:-g['scores'].get('>'.join(a['roles']),.5))
        self.proof=key,vals
        return vals,close
    def learn(self,recipe,source_sha,frame_sha,ok):
        if self.outcomes>=32:return
        payload={'recipe':recipe['path'],'roles':recipe['roles'],'validator':'four-original-edges-v1','engine':'CAIN R24'}
        key=engine.digest(payload);event=engine.digest({'recipe':key,'source':source_sha,'frame':frame_sha})
        with self.exp.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT 1 FROM vision_events WHERE id=?',(event,)).fetchone():return
            c.execute('INSERT INTO vision_events VALUES(?,?,?,?,?)',(event,key,int(ok),recipe['receipt'],time.time()))
            self.outcomes+=1
            if ok:
                added=c.execute('INSERT OR IGNORE INTO recipes VALUES(?,?,?)',(key,engine.canonical(payload),engine.digest(payload)))
                if added.rowcount:self.known_cache.clear()
            from datetime import datetime,timezone
            g=self.exp.graph(c,{'id':event,'roles':recipe['roles'],'ok':bool(ok),'at':datetime.now(timezone.utc).isoformat()})
            c.execute('INSERT OR REPLACE INTO graph VALUES(1,?,?)',(engine.canonical(g['state']),engine.digest(g['state'])))
    def extract(self,image,baseline,source_sha):
        # Standard success always wins. CAIN never replaces a valid known crop.
        if len(baseline)!=1 or baseline[0]['box']!=[0,0,*image.size] or min(image.size)<100 or self.disabled:return baseline
        try:
            import cv2
            scale=min(1.,1000/max(image.size))
            gray=np.asarray(image.convert('L').resize((round(image.width*scale),round(image.height*scale))))
            if float(np.percentile(gray,95)-np.percentile(gray,5))<6:return baseline
            known,close=self.known(gray)
            frame_sha=hashlib.sha256(gray.tobytes()).hexdigest()
            tested=set()
            def test(recipes):
                for recipe in recipes:
                    key=tuple(recipe['path'])
                    if key in tested:continue
                    tested.add(key)
                    chosen=next((b for b,fill in apply_recipe(gray,recipe['path'],close) if independent_gate(gray,b,fill)),None)
                    self.learn(recipe,source_sha,frame_sha,chosen is not None)
                    if chosen is not None:
                        box=[max(0,round(chosen[0]/scale)),max(0,round(chosen[1]/scale)),min(image.width,round(chosen[2]/scale)),min(image.height,round(chosen[3]/scale))]
                        label='receita reutilizada' if recipe.get('known') else 'nova receita sintetizada'
                        return [{'box':box,'image':image.crop(box),'method':'CAIN R24: '+label+'; candidato de contorno verificado; '+'+'.join(recipe['path'])}]
                return None
            prior=test(known)
            if prior:return prior
            recipes,close=self.plans(gray)
            return test(recipes) or baseline
        except Exception as exc:
            logging.warning('CAIN R24 vision fallback disabled for scan: %s%s',type(exc).__name__, (' - '+str(exc)) if str(exc).startswith('Aguardando recursos:') else '')
            self.disabled=True;return baseline

