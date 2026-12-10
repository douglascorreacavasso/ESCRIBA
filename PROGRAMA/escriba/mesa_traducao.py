"""Mesa colaborativa: anotações e hipóteses independentes da extração automática."""
import hashlib, json, uuid, math, time
from pathlib import Path
import cv2
import numpy as np
from .laboratorio import save
from .zoom_simbolos import ler_nativo
TIPOS=('símbolo','texto','emblema','desenho','misto','indefinido')

def caixa(v):
    x,y,X,Y=map(float,v)
    if not all(map(math.isfinite,(x,y,X,Y))) or not 0<=x<X<=1 or not 0<=y<Y<=1: raise ValueError('Marcação inválida')
    return [x,y,X,Y]

def iou(a,b):
    x,y,X,Y=a; u,v,U,V=b
    i=max(0,min(X,U)-max(x,u))*max(0,min(Y,V)-max(y,v))
    return i/((X-x)*(Y-y)+(U-u)*(V-v)-i)

def assinatura(im,b,tracos=()):
    h,w=im.shape[:2];x,y,X,Y=caixa(b); a,c=int(x*w),min(w,math.ceil(X*w)); d,e=int(y*h),min(h,math.ceil(Y*h))
    if tracos:
        z=np.zeros((128,128),np.uint8)
        for t in tracos:
            pts=np.array([[(p[0]-x)/(X-x)*127,(p[1]-y)/(Y-y)*127] for p in t],np.float32).round().astype(np.int32)
            if len(pts)>1:cv2.polylines(z,[pts],False,255,2)
    else:
        g=cv2.cvtColor(im[d:e,a:c],cv2.COLOR_BGR2GRAY)
        if min(g.shape)<3:return None
        s=min(1,256/max(g.shape));g=cv2.resize(g,None,fx=s,fy=s,interpolation=cv2.INTER_AREA) if s<1 else g
        _,z=cv2.threshold(g,0,255,cv2.THRESH_BINARY_INV|cv2.THRESH_OTSU)
    yy,xx=np.where(z>0)
    if len(xx)<5 or len(xx)>.8*z.size:return None
    z=z[yy.min():yy.max()+1,xx.min():xx.max()+1];h,w=z.shape;s=28/max(h,w)
    r=cv2.resize(z,(max(1,round(w*s)),max(1,round(h*s))),interpolation=cv2.INTER_AREA); out=np.zeros((32,32),np.uint8);y,x=(32-r.shape[0])//2,(32-r.shape[1])//2;out[y:y+r.shape[0],x:x+r.shape[1]]=r
    return (cv2.resize(out,(12,12),interpolation=cv2.INTER_AREA)/255).round(3).ravel().tolist()

def sugerir(desc,exemplos):
    if desc is None:return None
    a=np.asarray(desc); scores={}
    for e in exemplos:
        if e['tipo'] not in TIPOS or e['tipo']=='indefinido':continue
        b=np.asarray(e['descritor']);dist=float(np.abs(a-b).sum()/max(1e-6,np.maximum(a,b).sum()))
        if dist<scores.get(e['tipo'],(2,None))[0]:scores[e['tipo']]=(dist,e['id'])
    ranking=sorted((d,t,i) for t,(d,i) in scores.items())
    if not ranking or ranking[0][0]>.42:return None
    d,t,i=ranking[0];ambiguo=len(ranking)>1 and ranking[1][0]-d<.10
    return {'tipo':None if ambiguo else t,'distancia':round(d,4),'exemplo':i,'ambiguo':ambiguo,'alternativas':[r[1] for r in ranking if r[0]-d<.10]}

def escanear(im,exemplos=(),regiao=(0,0,1,1),limite=120):
    x,y,X,Y=caixa(regiao);h,w=im.shape[:2];a,b,c,d=int(x*w),int(y*h),math.ceil(X*w),math.ceil(Y*h)
    crop=im[b:d,a:c];s=min(1,1100/max(crop.shape[:2]));g=cv2.cvtColor(crop,cv2.COLOR_BGR2GRAY)
    if s<1:g=cv2.resize(g,None,fx=s,fy=s,interpolation=cv2.INTER_AREA)
    if min(g.shape)<5:return []
    k=min(41,(min(g.shape)//2)|1);k=max(3,k)
    mask=cv2.adaptiveThreshold(g,255,cv2.ADAPTIVE_THRESH_GAUSSIAN_C,cv2.THRESH_BINARY_INV,k,11)
    n,_,st,_=cv2.connectedComponentsWithStats(mask,connectivity=8); H,W=g.shape
    cand=[]
    for px,py,pw,ph,area in st[1:]:
        if area<12 or min(pw,ph)<3 or pw>W*.94 or ph>H*.94:continue
        if pw>12*ph or ph>15*pw:continue
        cand.append((int(area),[int(px),int(py),int(pw),int(ph)]))
    # Linhas de texto são hipóteses distintas, sem apagar os componentes individuais.
    local=(X-x)*(Y-y)<.20
    line=cv2.dilate(mask,cv2.getStructuringElement(cv2.MORPH_RECT,(max(5,round(W*(.08 if local else .018))),3)))
    _,_,ls,_=cv2.connectedComponentsWithStats(line,connectivity=8)
    lines=[(int(area),[int(px),int(py),int(pw),int(ph)]) for px,py,pw,ph,area in ls[1:] if pw>(1.5 if local else 3)*ph and 12<ph<H*(.8 if local else .15) and pw<W*(1.01 if local else .95) and area>80]
    out=[]
    for tip,items,cap in [('indefinido',cand,limite),('texto',lines,min(40,limite))]:
        for _,(px,py,pw,ph) in sorted(items,reverse=True)[:cap]:
            bb=[max(x,(a+px/s)/w),max(y,(b+py/s)/h),min(X,(a+(px+pw)/s)/w),min(Y,(b+(py+ph)/s)/h)]
            if bb[2]<=bb[0] or bb[3]<=bb[1]:continue
            key=hashlib.sha256((tip+str([round(v,5) for v in bb])).encode()).hexdigest()[:16]
            sug=sugerir(assinatura(im,bb),exemplos) if exemplos else None
            out.append({'id':'a_'+key,'caixa':bb,'tipo':tip,'sugestao':sug,'origem':'automática','estado':'pendente'})
    return out

def comparar(humanas,auto):
    h=[r for r in humanas if r.get('estado')!='excluída'];a=[r for r in auto if r.get('estado')!='rejeitada']; usedh=set();useda=set();pares=[]
    for score,i,j in sorted(((iou(x['caixa'],y['caixa']),i,j) for i,x in enumerate(h) for j,y in enumerate(a)),reverse=True):
        if score<.45:break
        if i in usedh or j in useda:continue
        usedh.add(i);useda.add(j);pares.append({'humana':h[i]['id'],'automatica':a[j]['id'],'iou':round(score,4),'tipo_igual':h[i]['tipo']==a[j]['tipo']})
    return {'pares':pares,'so_humano':[x['id'] for i,x in enumerate(h) if i not in usedh],'so_programa':[x['id'] for j,x in enumerate(a) if j not in useda],'aviso':'Sobreposição espacial, não equivalência linguística.'}

class Mesa:
    def __init__(self, pasta, fonte):
        self.pasta=Path(pasta);self.pasta.mkdir(parents=True,exist_ok=True);self.fonte=Path(fonte);self.im=ler_nativo(fonte)
        self.sha=hashlib.sha256(self.fonte.read_bytes()).hexdigest();self.path=self.pasta/(self.sha+'.json');self.mem=self.pasta/'exemplos.json'
        self.dados=json.loads(self.path.read_text(encoding='utf8')) if self.path.exists() else {'sha256':self.sha,'rotulo':self.fonte.name,'humanas':[],'auto':[],'hipoteses':[],'historico':[],'lingua':'desconhecida'}
        if self.dados['sha256']!=self.sha:raise ValueError('Origem alterada')
    def gravar(self,acao):
        self.dados['historico'].append({'acao':acao,'hora':time.time()});save(self.path,self.dados)
    def exemplos(self):return json.loads(self.mem.read_text(encoding='utf8')) if self.mem.exists() else []
    def marcar(self,b,tipo,forma='oval',origem='humana'):
        if tipo not in TIPOS or forma not in ('oval','retângulo'):raise ValueError('Tipo inválido')
        r={'id':'h_'+uuid.uuid4().hex[:12],'caixa':caixa(b),'tipo':tipo,'forma':forma,'origem':origem,'tracos':[],'estado':'ativa','certeza':'não sei' if tipo=='indefinido' else 'provável'};self.dados['humanas'].append(r);self.gravar('marcação '+r['id']);return r
    def get(self,id):return next(r for r in self.dados['humanas']+self.dados['auto'] if r['id']==id)
    def scan(self,regiao=(0,0,1,1)):
        novos=escanear(self.im,self.exemplos(),regiao)
        from .varredura_faixa import propostas
        novos.extend(propostas(self.im,regiao))
        antigas={r['id']:r for r in self.dados['auto']}
        for r in novos:
            if r['id'] in antigas:r['estado']=antigas[r['id']]['estado']
            antigas[r['id']]=r
        self.dados['auto']=list(antigas.values());self.gravar('varredura');return comparar(self.dados['humanas'],self.dados['auto'])
    def revisar(self,id,aceitar,tipo=None):
        r=self.get(id)
        if r['origem']!='automática':raise ValueError('Selecione candidato automático')
        if r['estado']!='pendente':raise ValueError('Candidato já revisado')
        if aceitar:
            if tipo not in TIPOS:raise ValueError('Escolha uma categoria')
            h=self.marcar(r['caixa'],tipo,origem='revisão humana de '+id);r['estado']='aceita';self.gravar('aceita '+id);return h
        r['estado']='rejeitada';self.gravar('rejeita '+id)
    def invalidar_exemplo(self,id):
        es=self.exemplos();eid=self.sha+':'+id
        if any(e['id']==eid for e in es):save(self.mem,[e for e in es if e['id']!=eid])
    def reclassificar(self,id,tipo):
        r=self.get(id)
        if not id.startswith('h_') or r['estado']!='ativa' or tipo not in TIPOS:raise ValueError('Marcação inválida')
        self.invalidar_exemplo(id);r['tipo']=tipo;r['certeza']='não sei' if tipo=='indefinido' else 'provável';self.gravar('reclassificação '+id)
    def excluir(self,id):
        r=self.get(id)
        if not id.startswith('h_'):raise ValueError('Use rejeitar')
        self.invalidar_exemplo(id);r['estado']='excluída';self.gravar('exclusão '+id)
    def traco(self,id,pts):
        r=self.get(id)
        if not id.startswith('h_') or r['estado']!='ativa' or len(pts)<2:raise ValueError('Selecione marca humana e desenhe')
        x,y,X,Y=r['caixa'];p=[[float(a),float(b)] for a,b in pts if x<=a<=X and y<=b<=Y]
        if len(p)<2:raise ValueError('Trace dentro da marcação')
        self.invalidar_exemplo(id);r['tracos'].append(p);self.gravar('traço corrigido '+id)
    def ensinar(self,id,usar_traco=False):
        r=self.get(id)
        if not id.startswith('h_') or r['tipo']=='indefinido' or r['estado']!='ativa':raise ValueError('Marque e classifique primeiro')
        if usar_traco and not r['tracos']:raise ValueError('Nenhum traço corrigido')
        desc=assinatura(self.im,r['caixa'],r['tracos'] if usar_traco else ())
        if desc is None:raise ValueError('Forma insuficiente')
        es=self.exemplos(); eid=self.sha+':'+id;es=[e for e in es if e['id']!=eid];es.append({'id':eid,'tipo':r['tipo'],'descritor':desc,'fonte':'traço humano' if usar_traco else 'recorte revisado'});save(self.mem,es);self.gravar('ensino '+id)
    def investigar_hipoteses(self,id):
        r=self.get(id);a=assinatura(self.im,r['caixa']);out=[]
        if a is None:return out
        a=np.asarray(a)
        for h in self.dados['hipoteses']:
            if h['regiao']==id or h['estado']=='rejeitada' or h.get('origem')=='comparação automática':continue
            base=self.get(h['regiao'])
            if base['estado'] in ('excluída','rejeitada') or iou(base['caixa'],r['caixa'])>.45:continue
            b=assinatura(self.im,base['caixa'])
            if b is None:continue
            b=np.asarray(b);d=float(np.abs(a-b).sum()/max(1e-6,np.maximum(a,b).sum()))
            if d<=.35:out.append({'hipotese_origem':h['id'],'texto':h['texto'],'tipo':h['tipo'],'distancia':round(d,4),'aviso':'Semelhança visual apenas; não confirma significado.'})
        return sorted(out,key=lambda x:x['distancia'])[:15]
    def hipotese(self,id,texto,evidencia,tipo='significado',estado='candidata'):
        self.get(id)
        if not texto.strip() or not evidencia.strip() or tipo not in ('significado','leitura','língua','função') or estado not in ('candidata','rejeitada','validada pelo usuário'):raise ValueError('Informe proposta e evidência')
        self.dados['hipoteses'].append({'id':uuid.uuid4().hex[:12],'regiao':id,'texto':texto,'evidencia':evidencia,'tipo':tipo,'estado':estado});self.gravar('hipótese '+id)
