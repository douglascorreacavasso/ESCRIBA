"""R21 — leitores de livro dedicados, sem listas laterais.

Leitura paginada e tridimensional usam imagens reais com proporção preservada.
Camada reconstruída só existe quando BookReview valida o selo. Tradução
permanece indisponível sem tradução comprovada. Marcadores são persistidos
por página e origem; não alteram o manuscrito.
"""
from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
import hashlib
import json
import math
import os
import time
import uuid
import tkinter as tk
from tkinter import ttk,simpledialog
import numpy as np
from PIL import Image,ImageDraw,ImageFont,ImageFilter,ImageOps,ImageTk

BG="#FAF7F3";BLUE="#164FBC";INK="#203B64";MUTED="#60758A"
MAX_CACHE=7


def spread_indices(index,count,double=True):
    if count<=0:return ()
    idx=max(0,min(count-1,int(index)))
    if not double:return (idx,)
    first=idx-(idx%2)
    return (first,first+1 if first+1<count else None)


def advance_index(index,count,delta,double=True):
    if count<=0:return 0
    index=max(0,min(count-1,int(index)))
    if not double:return max(0,min(count-1,index+int(delta)))
    return max(0,min((count-1)//2*2,index-index%2+2*int(delta)))


def paper_placeholder(label="Página pendente",size=(420,620)):
    im=Image.new("RGB",size,"#F6F1E5");d=ImageDraw.Draw(im);font=_font(17)
    text=label[:70];box=d.textbbox((0,0),text,font=font)
    d.text(((size[0]-(box[2]-box[0]))/2,size[1]/2),text,font=font,fill="#78869A")
    return im


def _font(size):
    for name in ("segoeui.ttf","DejaVuSans.ttf","arial.ttf"):
        try:return ImageFont.truetype(name,size)
        except OSError:pass
    return ImageFont.load_default()


def compose_book(images,width,height,zoom=1.,pan=(0.,0.),bg=BG,thumbnail=False):
    """Compose actual pages with covers; each source uses its original aspect.

    No simulated handwriting or replacement of missing faces. Blank last leaf
    is explicit. Zoom may crop the visible preview but never rescales axes separately.
    """
    width=max(80,int(width));height=max(80,int(height));imgs=list(images)
    if not imgs:imgs=[paper_placeholder("Nenhuma página indexada")]
    ratios=[im.width/im.height for im in imgs if im is not None]
    base_ratio=float(np.median(ratios)) if ratios else .68
    ratios=[(im.width/im.height if im is not None else base_ratio) for im in imgs]
    margin=4 if thumbnail else 14;spine=2 if len(imgs)==2 else 0
    available_w=max(32,width-2*margin);available_h=max(32,height-2*margin)
    ph=max(15,min(available_h-8, (available_w-10-spine)/sum(ratios)))
    ph*=max(.4,min(3.5,float(zoom)))
    widths=[max(2,int(ph*r)) for r in ratios];ph=max(2,int(ph));total=sum(widths)+spine
    x=round((width-total)/2+pan[0]);y=round((height-ph)/2+pan[1])
    canvas=Image.new("RGB",(width,height),bg);sh=Image.new("L",canvas.size,0);d=ImageDraw.Draw(sh)
    d.rounded_rectangle((x-5,y-4,x+total+8,y+ph+10),radius=5,fill=82)
    sh=sh.filter(ImageFilter.GaussianBlur(3 if thumbnail else 10));canvas.paste("#32455F",(0,0,width,height),sh)
    d=ImageDraw.Draw(canvas)
    d.rounded_rectangle((x-6,y-5,x+total+6,y+ph+6),radius=7 if not thumbnail else 2,fill="#27598A",outline="#1C446E",width=1)
    d.rectangle((x-2,y-1,x+total+2,y+ph+3),fill="#DDD5C4")
    pageboxes=[];cursor=x
    for i,(im,pw) in enumerate(zip(imgs,widths)):
        source=im if im is not None else Image.new("RGB",(pw,ph),"#F6F1E7")
        texture=ImageOps.contain(source.convert("RGB"),(pw,ph),Image.Resampling.LANCZOS)
        canvas.paste(texture,(cursor+(pw-texture.width)//2,y+(ph-texture.height)//2))
        d=ImageDraw.Draw(canvas);d.rectangle((cursor,y,cursor+pw-1,y+ph-1),outline="#B9B4A6",width=1)
        pageboxes.append((cursor,y,cursor+pw,y+ph));cursor+=pw+spine
        if i==0 and len(imgs)==2:
            d.line((cursor-1,y,cursor-1,y+ph),fill="#9E927D",width=2)
    return canvas,pageboxes


def fit_book_scene(scene,width,height,margin=14):
    """Fit actual R19 covers and page bow, instead of keeping zoom at 1."""
    width=max(300,int(width));height=max(240,int(height));gap=.012
    lo_x,hi_x=-1.14-gap-.035,1.14+gap+.035
    lo_y,hi_y=-.835-.045,.835+.045
    world=np.array([[x,y,z] for x in (lo_x,hi_x) for y in (lo_y,hi_y) for z in (-.145,max(.03,scene.curvature))])
    scene.zoom=1.;scene.pan=(0.,0.)
    v=scene.camera(world,width,height);span=v[:,:2].max(axis=0)-v[:,:2].min(axis=0)
    scene.zoom=max(.25,min(4.,(width-2*margin)/max(1,span[0]),(height-2*margin)/max(1,span[1])))
    v=scene.camera(world,width,height);center=(v[:,:2].min(axis=0)+v[:,:2].max(axis=0))/2
    scene.pan=(float(width/2-center[0]),float(height/2-center[1]))
    return scene.zoom


class BookmarkStore:
    def __init__(self,root,namespace):
        self.namespace=str(namespace)
        key=hashlib.sha256(self.namespace.encode("utf8")).hexdigest()[:28]
        self.path=Path(root)/"LEITURA_R21"/key/"marcadores.json"

    def load(self):
        if not self.path.is_file():return {}
        data=json.loads(self.path.read_text(encoding="utf8"))
        if data.get("namespace")!=self.namespace or not isinstance(data.get("marks"),dict):
            raise ValueError("Marcadores de outro projeto")
        return data["marks"]

    def toggle(self,page,source_sha,name):
        if not isinstance(source_sha,str) or len(source_sha)!=64 or any(c not in "0123456789abcdefABCDEF" for c in source_sha):
            raise ValueError("Página sem SHA de origem verificável")
        marks=self.load();page=str(page);source_sha=source_sha.lower()
        marked=marks.get(page,{}).get("source_sha")==source_sha
        if marked:marks.pop(page,None)
        else:marks[page]={"name":str(name),"source_sha":source_sha,"at":time.time()}
        self.path.parent.mkdir(parents=True,exist_ok=True);tmp=self.path.with_name(self.path.name+"."+uuid.uuid4().hex+".tmp")
        try:
            with tmp.open("x",encoding="utf8") as f:
                json.dump({"namespace":self.namespace,"marks":marks},f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
            os.replace(tmp,self.path)
        finally:
            if tmp.exists():tmp.unlink()
        return not marked

    def marked(self,page,sha):
        return self.load().get(str(page),{}).get("source_sha")==str(sha).lower()


class ThumbReel:
    """Real page spread thumbnails, lazily painted for the visible x range."""
    def __init__(self,parent,reader):
        self.reader=reader;self.frame=ttk.Frame(parent,padding=(6,3),style="Reader.Card.TFrame")
        row=ttk.Frame(self.frame,style="Reader.Card.TFrame");row.pack(fill="x")
        ttk.Button(row,text="‹",width=3,style="Reader.Small.TButton",command=lambda:self.shift(-3)).pack(side="left",padx=(0,3))
        self.canvas=tk.Canvas(row,height=63,background="#F8FAFD",highlightthickness=0);self.canvas.pack(side="left",fill="x",expand=True)
        ttk.Button(row,text="›",width=3,style="Reader.Small.TButton",command=lambda:self.shift(3)).pack(side="right",padx=(3,0))
        self.sb=ttk.Scrollbar(self.frame,orient="horizontal",command=self.xview);self.sb.pack(fill="x")
        self.canvas.configure(xscrollcommand=self.sb.set);self.canvas.bind("<Configure>",lambda e:self.render())
        self.canvas.bind("<MouseWheel>",lambda e:self.shift(-1 if e.delta>0 else 1))
        self.canvas.bind("<Button-4>",lambda e:self.shift(-1));self.canvas.bind("<Button-5>",lambda e:self.shift(1))
        self.photos=[];self.tile_width=132;self.groups=[]

    def rebuild(self):
        n=len(self.reader.w.rows);step=2 if self.reader.double else 1
        self.groups=[spread_indices(i,n,self.reader.double) for i in range(0,n,step)]
        self.canvas.configure(scrollregion=(0,0,len(self.groups)*self.tile_width,63));self.ensure()

    def ensure(self):
        if not self.groups:return
        index=self.reader.w.book_index;group=index//(2 if self.reader.double else 1)
        current=max(0,self.canvas.canvasx(0));wide=max(1,self.canvas.winfo_width());start=group*self.tile_width
        if start<current:self.canvas.xview_moveto(start/max(1,len(self.groups)*self.tile_width))
        elif start+self.tile_width>current+wide:
            self.canvas.xview_moveto(max(0,start+self.tile_width-wide)/max(1,len(self.groups)*self.tile_width))
        self.render()

    def xview(self,*args):self.canvas.xview(*args);self.render()
    def shift(self,n):
        self.canvas.xview_scroll(n,"units");self.render()

    def render(self):
        if not self.canvas.winfo_exists():return
        self.canvas.delete("all");self.photos=[]
        if not self.groups:return
        x0=max(0,int(self.canvas.canvasx(0)));x1=x0+self.canvas.winfo_width()
        start=max(0,x0//self.tile_width);end=min(len(self.groups),x1//self.tile_width+2)
        selected=self.reader.w.book_index//(2 if self.reader.double else 1)
        for k in range(start,end):
            pages=self.groups[k];x=k*self.tile_width+5;active=k==selected
            self.canvas.create_rectangle(x,2,x+self.tile_width-10,60,fill="#E8F0FF" if active else "#FFFFFF",outline="#2463D2" if active else "#D3DFEB",width=2 if active else 1,tags=(f"p{k}",))
            photo=ImageTk.PhotoImage(self.reader.thumbnail(pages),master=self.canvas);self.photos.append(photo)
            self.canvas.create_image(x+(self.tile_width-10)//2,26,image=photo,tags=(f"p{k}",))
            self.canvas.create_text(x+(self.tile_width-10)//2,55,text=self.reader.page_range(pages),fill=INK,font=("Segoe UI",8),tags=(f"p{k}",))
            self.canvas.tag_bind(f"p{k}","<Button-1>",lambda e,p=pages:self.reader.jump(p[0]))


class ReaderArt:
    def __init__(self,workspace,host,three_d=False):
        self.w=workspace;self.host=host;self.three_d=three_d;self.double=True if three_d else getattr(workspace,"r21_reader_double",True)
        self.layer=getattr(workspace,"r21_reader_layer","Original")
        if self.layer not in ("Original","Reconstruído"):self.layer="Original"
        self.zoom=1.;self.pan=(0.,0.);self.fit_pending=True;self.draw_id=None;self.play=False;self.turning=False;self.fullscreen=False
        self.pages_cache=OrderedDict();self.thumb_cache=OrderedDict();self.drag=None;self.errors=[]
        from .r19_book3d import BookReview,BookScene
        self.review=BookReview(workspace);self.scene=BookScene()
        # Angle comparable to the approved landscape spread, with real geometry.
        self.scene.binding="Livro encadernado";self.scene.yaw=-6.;self.scene.pitch=-68.;self.scene.roll=-2.;self.scene.curvature=.07
        self.bookmarks=BookmarkStore(workspace.app.lab.base.parent,workspace.proj.namespace)
        st=ttk.Style(host)
        st.configure("Reader.Card.TFrame",background="#FFFFFF",borderwidth=1,relief="solid",bordercolor="#DCE5EF")
        st.configure("Reader.Title.TLabel",font=("Segoe UI Semibold",16),background="#FFFFFF",foreground=INK)
        st.configure("Reader.Sub.TLabel",font=("Segoe UI",9),background="#FFFFFF",foreground=MUTED)
        st.configure("Reader.Button.TButton",font=("Segoe UI Semibold",10),padding=(10,5),background="#FFFFFF",foreground="#22579E",borderwidth=1)
        st.configure("Reader.Small.TButton",font=("Segoe UI",9),padding=(5,4),background="#F7F9FC",foreground=INK,borderwidth=1)
        st.configure("Reader.Active.TButton",font=("Segoe UI Semibold",10),padding=(10,5),background=BLUE,foreground="#FFFFFF",borderwidth=1)
        st.map("Reader.Active.TButton",background=[("active","#205FD0")],foreground=[("active","#FFFFFF")])
        self.frame=ttk.Frame(host,style="Reader.Card.TFrame",padding=(8,4));self.frame.pack(fill="both",expand=True)
        top=ttk.Frame(self.frame,style="Reader.Card.TFrame",padding=(5,4));top.pack(fill="x",pady=(0,4))
        ttk.Button(top,text="‹ Biblioteca",style="Reader.Button.TButton",command=self.back).pack(side="left",padx=(0,9))
        title=ttk.Frame(top);title.pack(side="left",fill="x",expand=True)
        ttk.Label(title,text=(workspace.proj.name[:33]+"…" if len(workspace.proj.name)>34 else workspace.proj.name),style="Reader.Title.TLabel").pack(anchor="w")
        ttk.Label(title,text="Leitura 3D" if three_d else "Leitura paginada",style="Reader.Sub.TLabel").pack(anchor="w")
        self.layer_buttons={}
        for name in ("Original","Reconstruído","Tradução"):
            b=ttk.Button(top,text=name if name!="Tradução" else "Tradução (indisp.)",
                style="Reader.Active.TButton" if self.layer==name else "Reader.Button.TButton",
                command=lambda n=name:self.set_layer(n),state="disabled" if name=="Tradução" else "normal")
            b.pack(side="left",padx=3);self.layer_buttons[name]=b
        ttk.Separator(top,orient="vertical").pack(side="left",fill="y",padx=6)
        self.layout_buttons={}
        if not three_d:
            for name,d in (("Uma página",False),("Duas páginas",True)):
                b=ttk.Button(top,text=name,style="Reader.Active.TButton" if self.double==d else "Reader.Button.TButton",command=lambda d=d:self.set_double(d))
                b.pack(side="left",padx=2);self.layout_buttons[d]=b
        self.switch_button=ttk.Button(top,text="Leitura paginada" if three_d else "Livro 3D",style="Reader.Button.TButton",command=self.switch)
        self.switch_button.pack(side="right",padx=(5,0))
        footer=ttk.Frame(self.frame,style="Reader.Card.TFrame");footer.pack(side="bottom",fill="x")
        self.status=tk.StringVar(value="")
        ttk.Label(footer,textvariable=self.status,style="Reader.Sub.TLabel").pack(side="bottom",fill="x",pady=(3,1))
        if not three_d:
            self.reel=ThumbReel(footer,self);self.reel.frame.pack(side="bottom",fill="x",pady=(0,3))
        else:self.reel=None
        self.nav=ttk.Frame(footer,padding=(4,3));self.nav.pack(side="bottom",fill="x")
        self.prev_button=ttk.Button(self.nav,text="‹ Anterior",style="Reader.Button.TButton",command=lambda:self.advance(-1));self.prev_button.pack(side="left",padx=2)
        self.page_label=tk.StringVar(value="")
        ttk.Label(self.nav,textvariable=self.page_label,width=16,anchor="center",style="Reader.Sub.TLabel").pack(side="left",padx=3)
        self.next_button=ttk.Button(self.nav,text="Próxima ›",style="Reader.Button.TButton",command=lambda:self.advance(1));self.next_button.pack(side="left",padx=2)
        ttk.Button(self.nav,text="Ir para página",style="Reader.Button.TButton",command=self.jump_dialog).pack(side="left",padx=5)
        if three_d:
            self.play_button=ttk.Button(self.nav,text="▶ Folhear auto",style="Reader.Button.TButton",command=self.toggle_play);self.play_button.pack(side="left",padx=3)
        else:
            self.reel_toggle_button=ttk.Button(self.nav,text="Ocultar miniaturas",style="Reader.Small.TButton",command=self.toggle_reel);self.reel_toggle_button.pack(side="left",padx=3)
        self.mark_button=ttk.Button(self.nav,text="◇ Marcar",style="Reader.Button.TButton",command=self.toggle_mark);self.mark_button.pack(side="right",padx=2)
        ttk.Button(self.nav,text="Marcadores",style="Reader.Small.TButton",command=self.show_marks).pack(side="right",padx=2)
        if not three_d:
            for name,cmd in (("Enquadrar",self.fit),("+",lambda:self.change_zoom(1.15)),("−",lambda:self.change_zoom(1/1.15))):
                ttk.Button(self.nav,text=name,style="Reader.Button.TButton",command=cmd).pack(side="right",padx=2)
        # Reader3D gets its own centered camera ribbon and the rest is viewport.
        self.camera_buttons={}
        if three_d:
            cameras=ttk.Frame(self.frame,style="Reader.Card.TFrame",padding=(4,3));cameras.pack(fill="x",pady=(0,3))
            middle=ttk.Frame(cameras);middle.pack(anchor="center")
            for name,code in (("Frente","Frente"),("Lado","Lado"),("Topo","Topo"),("Perspectiva","Obliqua")):
                b=ttk.Button(middle,text=name,style="Reader.Active.TButton" if code=="Obliqua" else "Reader.Button.TButton",command=lambda n=code:self.camera_preset(n))
                b.pack(side="left",padx=2);self.camera_buttons[code]=b
            ttk.Button(middle,text="Enquadrar",style="Reader.Button.TButton",command=self.fit).pack(side="left",padx=6)
            ttk.Button(middle,text="−",width=3,style="Reader.Button.TButton",command=lambda:self.change_zoom(1/1.15)).pack(side="left")
            ttk.Button(middle,text="+",width=3,style="Reader.Button.TButton",command=lambda:self.change_zoom(1.15)).pack(side="left",padx=2)
            ttk.Button(middle,text="Tela cheia",style="Reader.Small.TButton",command=self.toggle_fullscreen).pack(side="left",padx=4)
        self.canvas=tk.Canvas(self.frame,bg=BG if not three_d else "#EDF1F6",highlightthickness=0,takefocus=True)
        self.canvas.pack(fill="both",expand=True)
        self.canvas.bind("<Configure>",self.resize)
        self.canvas.bind("<ButtonPress-1>",lambda e:self.grab(e,"orbit" if three_d else "pan"))
        self.canvas.bind("<B1-Motion>",self.move);self.canvas.bind("<ButtonRelease-1>",self.release)
        self.canvas.bind("<ButtonPress-3>",lambda e:self.grab(e,"pan"));self.canvas.bind("<B3-Motion>",self.move);self.canvas.bind("<ButtonRelease-3>",self.release)
        self.canvas.bind("<MouseWheel>",lambda e:self.change_zoom(1.12 if e.delta>0 else 1/1.12))
        self.canvas.bind("<Button-4>",lambda e:self.change_zoom(1.12));self.canvas.bind("<Button-5>",lambda e:self.change_zoom(1/1.12))
        self.canvas.bind("<Left>",lambda e:self.advance(-1));self.canvas.bind("<Right>",lambda e:self.advance(1))
        self.canvas.bind("<space>",lambda e:self.toggle_play() if self.three_d else None)
        self.canvas.bind("<Escape>",lambda e:self.exit_fullscreen())
        self.frame.bind("<Destroy>",self.cleanup,add="+")
        self._reel_visible=True
        self.w.remember_mode("Livro")
        self.refresh()
        self.schedule_draw()

    def row_image(self,index,layer=None):
        if index is None:return None,False
        if not 0<=index<len(self.w.rows):return None,False
        layer=layer or self.layer;row=self.w.rows[index];key=(layer,index)
        if key in self.pages_cache:
            self.pages_cache.move_to_end(key);return self.pages_cache[key]
        try:
            if layer=="Reconstruído":
                im,_=self.review.page_seal(row,True);ready=True
            else:
                _,im=self.w.r9_open_image(row);ready=True
            im=im.convert("RGB");im.thumbnail((1600,1600),Image.Resampling.LANCZOS)
            result=(im,ready)
        except (OSError,ValueError,KeyError,TypeError) as e:
            self.errors.append(str(e));result=(paper_placeholder("Reconstrução pendente" if layer=="Reconstruído" else "Origem indisponível"),False)
        self.pages_cache[key]=result
        while len(self.pages_cache)>MAX_CACHE:self.pages_cache.popitem(last=False)
        return result

    def indices(self):return spread_indices(self.w.book_index,len(self.w.rows),self.double)

    def page_range(self,indices):
        pages=[i+1 for i in indices if i is not None]
        if not pages:return "Sem páginas"
        return "Pág. "+("–".join(f"{x:02d}" for x in pages))

    def thumbnail(self,pages):
        key=tuple(pages)
        if key in self.thumb_cache:self.thumb_cache.move_to_end(key);return self.thumb_cache[key]
        imgs=[self.row_image(i,"Original")[0] for i in pages]
        im,_=compose_book(imgs,118,43,bg="#FFFFFF",thumbnail=True)
        self.thumb_cache[key]=im
        while len(self.thumb_cache)>80:self.thumb_cache.popitem(last=False)
        return im

    def refresh(self):
        if not self.frame.winfo_exists():return
        idx=self.indices();self.page_label.set(self.page_range(idx))
        self.prev_button.configure(state="normal" if advance_index(self.w.book_index,len(self.w.rows),-1,self.double)!=self.w.book_index-self.w.book_index%2*(1 if self.double else 0) else "disabled")
        self.next_button.configure(state="normal" if advance_index(self.w.book_index,len(self.w.rows),1,self.double)!=self.w.book_index-self.w.book_index%2*(1 if self.double else 0) else "disabled")
        self.refresh_mark()
        if self.reel:
            if not self.reel.groups:self.reel.rebuild()
            else:self.reel.ensure()

    def resize(self,event=None):
        if self.three_d:self.fit_pending=True
        self.schedule_draw()

    def schedule_draw(self):
        if self.turning:return
        if self.draw_id is not None:
            try:self.frame.after_cancel(self.draw_id)
            except tk.TclError:pass
        if self.frame.winfo_exists():self.draw_id=self.frame.after(60,self.draw)

    def _canvas_photo(self,image):
        cw=max(1,self.canvas.winfo_width());ch=max(1,self.canvas.winfo_height())
        if image.size!=(cw,ch):image=image.resize((cw,ch),Image.Resampling.LANCZOS)
        self.photo=ImageTk.PhotoImage(image,master=self.canvas);self.canvas.delete("all");self.canvas.create_image(0,0,anchor="nw",image=self.photo)

    def _scene_images(self,indices):
        ims=[];ready=[]
        for i in indices:
            im,ok=self.row_image(i);ims.append(im or Image.new("RGB",(420,620),"#F5F0E5"));ready.append(ok or i is None)
        while len(ims)<2:ims.append(Image.new("RGB",(420,620),"#F5F0E5"));ready.append(True)
        return ims,ready

    def draw(self):
        self.draw_id=None
        if not self.canvas.winfo_exists() or self.turning:return
        cw=self.canvas.winfo_width();ch=self.canvas.winfo_height()
        if min(cw,ch)<32:return
        indices=self.indices()
        if not indices:
            out,_=compose_book([paper_placeholder("Sem páginas indexadas")],cw,ch)
            self._canvas_photo(out);self.status.set("Sem páginas indexadas.");return
        try:
            if self.three_d:
                ims,ready=self._scene_images(indices)
                ratio=min(1.,1500/cw,900/ch);rw=max(300,round(cw*ratio));rh=max(240,round(ch*ratio))
                if self.fit_pending:
                    fit_book_scene(self.scene,rw,rh,margin=10);self.fit_pending=False
                self.render_size=(rw,rh)
                self.scene.turn=0.
                out=self.scene.render(rw,rh,ims[0],ims[1],antialias=True)
            else:
                pairs=[self.row_image(i) for i in indices];ims=[im for im,_ in pairs];ready=[ok or i is None for i,(_,ok) in zip(indices,pairs)]
                out,self.page_boxes=compose_book(ims,cw,ch,self.zoom,self.pan)
            self._canvas_photo(out)
            if all(ready):
                state="Reconstrução com selos válidos" if self.layer=="Reconstruído" else "Imagens originais • origem preservada"
            else:state=("Reconstrução pendente • sem substituição por foto" if self.layer=="Reconstruído" else "Uma ou mais origens indisponíveis")
            tail=" • Arraste para girar · roda para ampliar" if self.three_d else " • Arraste para mover · roda para ampliar"
            self.status.set("Índice de leitura • "+state+tail)
        except (OSError,ValueError,KeyError,TypeError,tk.TclError) as e:
            self.errors.append(str(e));self.status.set("Leitura indisponível: "+str(e))

    def set_layer(self,name):
        if name not in ("Original","Reconstruído"):return
        self.stop_play();self.layer=name;self.w.r21_reader_layer=name
        # Invalidate cached proof: a changed review seal must be rechecked.
        for k in list(self.pages_cache):
            if k[0]=="Reconstruído":self.pages_cache.pop(k,None)
        for key,b in self.layer_buttons.items():b.configure(style="Reader.Active.TButton" if key==name else "Reader.Button.TButton")
        self.schedule_draw()

    def set_double(self,value):
        if self.three_d:return
        self.double=bool(value);self.w.r21_reader_double=self.double
        for d,b in self.layout_buttons.items():b.configure(style="Reader.Active.TButton" if d==self.double else "Reader.Button.TButton")
        self.zoom=1.;self.pan=(0.,0.)
        if self.reel:self.reel.rebuild()
        self.refresh();self.schedule_draw()

    def toggle_reel(self):
        if not self.reel:return
        self._reel_visible=not self._reel_visible
        if self._reel_visible:
            self.reel.frame.pack(side="bottom",fill="x",pady=(0,3),before=self.nav);self.reel.ensure()
        else:self.reel.frame.pack_forget()
        self.reel_toggle_button.configure(text="Ocultar miniaturas" if self._reel_visible else "Mostrar miniaturas")

    def _actual_jump(self,index):
        if not self.w.rows:return
        self.w.book_index=max(0,min(len(self.w.rows)-1,int(index)))
        # Re-open seal evidence on each newly selected spread, not stale cache.
        for page in self.indices():
            self.pages_cache.pop(("Reconstruído",page),None)
        self.w.remember_mode("Livro")
        self.refresh();self.schedule_draw()

    def jump(self,index):
        self.stop_play();self._actual_jump(index)

    def jump_dialog(self):
        if not self.w.rows:return
        n=simpledialog.askinteger("Ir para página",f"Posição no índice (1–{len(self.w.rows)}):",parent=self.w.app,minvalue=1,maxvalue=len(self.w.rows),initialvalue=self.w.book_index+1)
        if n is not None:self.jump(n-1)

    def advance(self,delta):
        if self.turning or not self.w.rows:return
        target=advance_index(self.w.book_index,len(self.w.rows),delta,self.double)
        current=self.indices()[0]
        if target==current:return
        if self.three_d:self.animate(target,delta)
        else:self._actual_jump(target)

    def animate(self,target,delta):
        if not self.canvas.winfo_exists():return
        current=self.indices();nextidx=spread_indices(target,len(self.w.rows),True)
        ims,_=self._scene_images(current);future,_=self._scene_images(nextidx)
        if current==nextidx:return
        self.turning=True;self.w.book_animating=True
        if self.draw_id is not None:
            try:self.frame.after_cancel(self.draw_id)
            except tk.TclError:pass
            self.draw_id=None
        started=time.monotonic()
        def step():
            if not self.canvas.winfo_exists() or not self.turning:return
            frac=min(1.,(time.monotonic()-started)/.75)
            if frac>=1.:
                self.scene.turn=0.;self.turning=False;self.w.book_animating=False;self.w.book_anim_timer=None
                self._actual_jump(target);return
            self.scene.turn=frac if delta>0 else 1-frac
            base,other=(ims,future) if delta>0 else (future,ims)
            cw=max(1,self.canvas.winfo_width());ch=max(1,self.canvas.winfo_height())
            ratio=min(1.,720/cw,480/ch);rw=max(300,round(cw*ratio));rh=max(240,round(ch*ratio))
            oldpan=self.scene.pan
            try:
                oldsize=getattr(self,"render_size",(rw,rh));self.scene.pan=(oldpan[0]*rw/max(1,oldsize[0]),oldpan[1]*rh/max(1,oldsize[1]))
                image=self.scene.render(rw,rh,base[0],base[1],other[0],other[1],antialias=False)
                self._canvas_photo(image)
            except (OSError,ValueError,KeyError,TypeError,tk.TclError) as e:
                self.errors.append(str(e));self.scene.turn=0.;self.turning=False;self.w.book_animating=False;self._actual_jump(target);return
            finally:self.scene.pan=oldpan
            self.w.book_anim_timer=self.w.app.after(70,step)
        step()

    def toggle_play(self):
        if not self.three_d:return
        if self.play:self.stop_play();self.schedule_draw();return
        self.play=True;self.w.book_play=True;self.play_button.configure(text="Ⅱ Pausar")
        def tick():
            if not self.play or not self.canvas.winfo_exists():return
            if self.turning:
                self.w.book_timer=self.w.app.after(250,tick);return
            target=advance_index(self.w.book_index,len(self.w.rows),1,True)
            if not self.indices() or self.indices()[0]==target:self.stop_play();return
            self.advance(1);self.w.book_timer=self.w.app.after(1800,tick)
        tick()

    def stop_play(self):
        self.play=False;self.turning=False;self.scene.turn=0.
        self.w.book_stop()
        if getattr(self,"play_button",None) is not None and self.play_button.winfo_exists():self.play_button.configure(text="▶ Folhear auto")

    def camera_preset(self,code):
        if self.turning:return
        self.scene.preset(code)
        if code=="Obliqua":self.scene.yaw=-6.;self.scene.pitch=-68.;self.scene.roll=-2.
        for key,b in self.camera_buttons.items():b.configure(style="Reader.Active.TButton" if code==key else "Reader.Button.TButton")
        self.fit()

    def fit(self):
        if self.three_d:self.fit_pending=True
        else:self.zoom=1.;self.pan=(0.,0.)
        self.schedule_draw()

    def change_zoom(self,m):
        if self.turning:return
        if self.three_d:self.fit_pending=False;self.scene.zoom=max(.25,min(4.5,self.scene.zoom*m))
        else:self.zoom=max(.4,min(3.5,self.zoom*m))
        self.schedule_draw()

    def grab(self,event,mode):
        self.canvas.focus_set();self.drag=(event.x,event.y,mode)

    def move(self,event):
        if self.drag is None or self.turning:return
        x,y,mode=self.drag;dx,dy=event.x-x,event.y-y;self.drag=(event.x,event.y,mode)
        if self.three_d:
            self.fit_pending=False
            if mode=="orbit":
                self.scene.yaw=(self.scene.yaw+dx*.45)%360;self.scene.pitch=max(-80,min(80,self.scene.pitch+dy*.4))
            else:
                rw,rh=getattr(self,"render_size",(self.canvas.winfo_width(),self.canvas.winfo_height()))
                self.scene.pan=(self.scene.pan[0]+dx*rw/max(1,self.canvas.winfo_width()),self.scene.pan[1]+dy*rh/max(1,self.canvas.winfo_height()))
        else:
            self.pan=(self.pan[0]+dx,self.pan[1]+dy)
        self.schedule_draw()

    def release(self,event=None):self.drag=None

    def toggle_fullscreen(self):
        try:self.fullscreen=not self.fullscreen;self.w.app.attributes("-fullscreen",self.fullscreen);self.fit()
        except tk.TclError:self.fullscreen=False

    def exit_fullscreen(self):
        if self.fullscreen:
            try:self.w.app.attributes("-fullscreen",False)
            except tk.TclError:pass
            self.fullscreen=False

    def current_source(self):
        if not self.w.rows:return None,None
        row=self.w.rows[self.w.book_index];source=self.w.proj.page(row)
        from .projeto_revisao import digest
        if digest(source["path"])!=source["sha"]:raise ValueError("Origem alterada")
        return row,source

    def refresh_mark(self):
        try:
            row,source=self.current_source();marked=bool(row and self.bookmarks.marked(row["id"],source["sha"]))
            self.mark_button.configure(text="◆ Marcado" if marked else "◇ Marcar",style="Reader.Active.TButton" if marked else "Reader.Button.TButton")
        except (OSError,ValueError,KeyError,TypeError):self.mark_button.configure(text="◇ Marcar",style="Reader.Button.TButton")

    def toggle_mark(self):
        try:
            row,source=self.current_source()
            if not row:return
            marked=self.bookmarks.toggle(row["id"],source["sha"],row.get("name",row["id"]))
            self.w.remember_mode("Livro");self.refresh_mark();self.status.set("Marcador salvo" if marked else "Marcador removido")
        except (OSError,ValueError,KeyError,TypeError) as e:self.status.set(str(e))

    def show_marks(self):
        try:marks=self.bookmarks.load()
        except (OSError,ValueError,KeyError,TypeError) as e:self.status.set(str(e));return
        byid={str(row["id"]):i for i,row in enumerate(self.w.rows)}
        win=tk.Toplevel(self.w.app);win.title("Marcadores do livro");win.geometry("420x330");win.transient(self.w.app)
        box=tk.Listbox(win,exportselection=False);box.pack(fill="both",expand=True,padx=12,pady=8)
        valid=[]
        for page,m in marks.items():
            if page not in byid:continue
            i=byid[page];valid.append(i);box.insert("end",f"Pág. {i+1:02d} · {m.get('name',page)}")
        def go(e=None):
            if not box.curselection():return
            i=valid[box.curselection()[0]]
            try:
                src=self.w.proj.page(self.w.rows[i])
                from .projeto_revisao import digest
                if digest(src["path"])!=src["sha"] or not self.bookmarks.marked(self.w.rows[i]["id"],src["sha"]):
                    self.status.set("Marcador antigo: origem modificada.");win.destroy();return
                win.destroy();self.jump(i)
            except (ValueError,KeyError,OSError,TypeError) as e:self.status.set(str(e))
        box.bind("<Double-Button-1>",go);ttk.Button(win,text="Abrir marcador",command=go).pack(pady=6)

    def back(self):
        self.stop_play();self.exit_fullscreen();self.w.remember_mode("Livro");self.w.r21_library()

    def switch(self):
        self.stop_play();self.exit_fullscreen();self.w.remember_mode("Livro")
        (self.w.r21_paginated if self.three_d else self.w.r21_reader3d)()

    def cleanup(self,event=None):
        if event is not None and event.widget is not self.frame:return
        self.stop_play();self.exit_fullscreen()
        if self.draw_id is not None:
            try:self.frame.after_cancel(self.draw_id)
            except tk.TclError:pass
        self.draw_id=None


class R21ReadersArt:
    def _r21_art_reader(self,three_d=False):
        if not self.proj or not self.safe_leave():return
        self.book_stop();self.flow_mode="Livro";self.r21_next_code="reader3d" if three_d else "book"
        c=self.shell("Leitura do livro 3D" if three_d else "Leitura paginada","01")
        self.current_view="reader3d" if three_d else "reader_paginated"
        if self.rows:self.book_index=max(0,min(len(self.rows)-1,getattr(self,"book_index",0)))
        else:self.book_index=0
        self.r21_reader_art=ReaderArt(self,c,three_d)
        return self.r21_reader_art

    def r21_paginated(self):return self._r21_art_reader(False)
    def r21_reader3d(self):return self._r21_art_reader(True)
