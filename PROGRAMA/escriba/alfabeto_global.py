"""Agrupamento visual conservador. Não atribui significado aos glifos."""
import hashlib
from collections import Counter
import cv2
import numpy as np

def perfil(img):
    if img is None or img.ndim != 2 or not img.size: return None
    if max(img.shape)>256:
        f=256/max(img.shape)
        img=cv2.resize(img,(max(1,round(img.shape[1]*f)),max(1,round(img.shape[0]*f))),interpolation=cv2.INTER_AREA)
    _,ink=cv2.threshold(img,0,255,cv2.THRESH_BINARY_INV|cv2.THRESH_OTSU)
    pts=cv2.findNonZero(ink)
    if pts is None or len(pts)<3: return None
    x,y,w,h=cv2.boundingRect(pts); ink=ink[y:y+h,x:x+w]
    if min(w,h)<2 or np.mean(ink>0)>.98: return None
    n,_,stats,_=cv2.connectedComponentsWithStats(ink)
    partes=sum(int(a>=2) for a in stats[1:,4])
    _,hier=cv2.findContours(ink,cv2.RETR_CCOMP,cv2.CHAIN_APPROX_SIMPLE)
    lacunas=sum(int(a[3]>=0) for a in hier[0]) if hier is not None else 0
    f=28/max(w,h)
    v=cv2.resize(ink,(max(1,round(w*f)),max(1,round(h*f))),interpolation=cv2.INTER_AREA)
    c=np.zeros((32,32),np.uint8); a=(32-v.shape[0])//2;b=(32-v.shape[1])//2
    c[a:a+v.shape[0],b:b+v.shape[1]]=v
    vetor=cv2.resize(c,(16,16),interpolation=cv2.INTER_AREA).astype(np.float32).ravel()/255
    return vetor,(partes,lacunas),float(np.log(w/h))

class Indice:
    def __init__(self):
        self.ids=[];self.v=[];self.top=[];self.aspect=[]
        self.cache=None
    def add(self,k,p):
        if p is None:return
        v,t,a=p; self.ids.append(k);self.v.append(v);self.top.append(t);self.aspect.append(a);self.cache=None
    def buscar(self,p,limite=.018,margem=.003):
        if p is None or not self.ids:return None
        v,t,a=p
        if self.cache is None:self.cache=(np.asarray(self.v,np.float32),np.asarray(self.top),np.asarray(self.aspect))
        vs,ts,ars=self.cache
        ok=np.all(ts==t,axis=1)&(np.abs(ars-a)<=.28)
        idx=np.flatnonzero(ok)
        if not len(idx):return None
        ds=np.mean((vs[idx]-v)**2,axis=1)
        ordem=np.argsort(ds,kind="stable")
        j=ordem[0]
        if ds[j]>limite:return None
        # compare second distinct group, not second exemplar of same group
        k=self.ids[idx[j]]
        for q in ordem[1:]:
            if self.ids[idx[q]]!=k:
                if ds[q]-ds[j]<margem:return None
                break
        return k

def agrupar(lab,ident,livro):
    grupos=livro["grupos"]; indice=Indice(); lookup={}
    paginas=lab.paginas(ident)
    registros={p:{s["id"]:s for s in lab.dados(ident,p)["simbolos"]} for p in paginas}
    def obter(chave):
        p,_,s=chave.partition("/")
        reg=registros.get(p,{}).get(s)
        if reg is None:return None
        return perfil(cv2.imread(str(lab.base/ident/p/reg["arquivo"]),0))
    for k,g in grupos.items():
        for m in g["membros"]:
            if m in lookup and lookup[m]!=k: raise ValueError("Membro em grupos conflitantes: "+m)
            lookup[m]=k
        # Fixed first current member; never revive empty groups, never overwrite corrections.
        for m in g["membros"][:1]:indice.add(k,obter(m))
    novos=0; associacoes=0; sem_perfil=0
    for p in paginas:
        for s,reg in registros[p].items():
            chave=p+"/"+s
            if chave in lookup:continue
            pr=obter(chave)
            k=indice.buscar(pr)
            if pr is None:
                sem_perfil+=1;continue
            if k is None:
                k="G"+hashlib.sha256(chave.encode()).hexdigest()[:16]
                while k in grupos:k+="x"
                grupos[k]={"centro":np.asarray(reg["descritor"]).ravel().tolist(),"membros":[],"leitura":"","origem":"visual_m74"}
                indice.add(k,pr);novos+=1
            else:associacoes+=1
            grupos[k]["membros"].append(chave);lookup[chave]=k
    livro["auditoria_alfabeto"]={"versao":"M7.4","novos_grupos":novos,"associacoes":associacoes,"recortes_sem_perfil":sem_perfil,"nota":"Associações visuais candidatas; nenhum significado inferido."}
    return grupos

def auditar(lab,ident):
    livro=lab.livro(ident); grupos=livro["grupos"]; vistos={}; conflitos=[]; vazios=[]; cruzados=0
    paginas=lab.paginas(ident)
    validos={p+"/"+s["id"] for p in paginas for s in lab.dados(ident,p)["simbolos"]}
    obsoletos=[]
    for k,g in grupos.items():
        if not g["membros"]:vazios.append(k)
        if len({m.partition("/")[0] for m in g["membros"]})>1:cruzados+=1
        for m in g["membros"]:
            if m not in validos:obsoletos.append(m)
            if m in vistos:conflitos.append(m)
            vistos[m]=k
    return {"grupos":len(grupos),"grupos_multiplas_paginas":cruzados,"grupos_vazios":vazios,"membros_duplicados":conflitos,"membros_obsoletos":obsoletos,"recortes_sem_grupo":len(validos-set(vistos)),"ultima_rodada":livro.get("auditoria_alfabeto"),"nota":"Auditoria somente leitura; grupos antigos não são reclassificados automaticamente."}
