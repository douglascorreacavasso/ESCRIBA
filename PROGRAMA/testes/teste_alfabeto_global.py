import sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import cv2,numpy as np
from escriba.alfabeto_global import perfil,Indice,auditar
from escriba.laboratorio import Laboratorio
rng=np.random.default_rng(74)
a=np.full((48,48),255,np.uint8);cv2.circle(a,(24,24),13,0,3)
b=np.full_like(a,255);cv2.line(b,(10,10),(38,38),0,3)
p,q=perfil(a),perfil(b)
assert p[1]!=q[1]
idx=Indice();idx.add("A",p);assert idx.buscar(p)=="A";assert idx.buscar(q) is None
idx.add("B",p);assert idx.buscar(p) is None
# 10k controlled cases: exact query, incompatible topology, aspect gate, ambiguous match.
for i in range(10000):
    v=rng.random(256,dtype=np.float32);t=(int(rng.integers(1,5)),int(rng.integers(0,3)));a=float(rng.uniform(-1,1))
    p=(v,t,a);ix=Indice();ix.add("A",p)
    mode=i%4
    if mode==0: assert ix.buscar(p)=="A"
    elif mode==1: assert ix.buscar((v,(t[0]+1,t[1]),a)) is None
    elif mode==2: assert ix.buscar((v,t,a+.5)) is None
    else:
        ix.add("B",p);assert ix.buscar(p) is None
with tempfile.TemporaryDirectory() as tmp:
    from PIL import Image,ImageDraw
    path=Path(tmp);l=Laboratorio(path/"dados");book=l.novo("Teste")
    for i in range(2):
        im=Image.new("RGB",(600,400),"white");d=ImageDraw.Draw(im)
        for x in range(60,500,35):d.ellipse((x,80+i*20,x+15,110+i*20),outline="black",width=4)
        f=path/f"{i}.png";im.save(f);l.importar(book,f,rotacao=0)
        gs=l.agrupar(book)
        if i==0:
            old={k:list(g["membros"]) for k,g in gs.items()}; k=next(iter(gs));l.corrigir(book,k,"A")
    after=l.livro(book)["grupos"]
    assert all(set(v)<=set(after[k]["membros"]) for k,v in old.items())
    assert after[k]["leitura"]=="A"
    assert l.agrupar(book)==after
    a=auditar(l,book);assert not a["membros_duplicados"] and not a["membros_obsoletos"]
    print("grupos compartilhados:",a["grupos_multiplas_paginas"])
print("M7.4: 10000 casos controlados aprovados; persistência incremental aprovada.")
