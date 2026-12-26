"""R21 — abas 3D articuladas.

Geometria editável, hierárquica e com espessura aproximada. As dimensões
são relativas à página; não constituem uma digitalização física calibrada.
Não substitui os selos de revisão do BookReview. Exporta a abertura selecionada
com animação dos eixos das abas e um PDF plano acompanhado da ficha de montagem.
"""
from __future__ import annotations

import copy
import hashlib
import io
import json
import math
import os
from pathlib import Path
import re
import struct
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Iterable

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageColor, ImageOps, ImageFilter

PW, PH = 1.14, 1.67
GAP = .035
PAGE_Z = .012
SCHEMA = 1
MAX_FLAPS = 80
BINDINGS = ("Livro encadernado","Espiral","Livro com abas 3D")
HINGES = ("Topo", "Base", "Esquerda", "Direita", "Diagonal", "Personalizado")
COLOR = re.compile(r"#[0-9a-fA-F]{6}\Z")


def _hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _json(data) -> bytes:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False,
                      indent=2).encode("utf-8") + b"\n"


def _atomic(path: Path, payload: bytes) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name+"."+uuid.uuid4().hex+".tmp")
    try:
        with tmp.open("xb") as out:
            out.write(payload)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()


def _num(v, lo, hi, name):
    try:
        q = float(v)
    except (TypeError, ValueError):
        raise ValueError(f"{name}: número inválido") from None
    if not math.isfinite(q) or not lo <= q <= hi:
        raise ValueError(f"{name}: valor deve estar entre {lo} e {hi}")
    return q


def _color(c):
    if not isinstance(c, str) or not COLOR.fullmatch(c):
        raise ValueError("Cor deve estar no formato #RRGGBB")
    return c.upper()


@dataclass
class Flap:
    """Coordinates are relative to immediate parent; local y increases up."""
    ident: str
    name: str
    parent: str = ""
    x: float = .12
    y: float = .25
    w: float = .70
    h: float = .28
    hinge: str = "Topo"
    shape: str = "Retangular"
    axis_deg: float = 45.
    pivot_x: float = .50
    pivot_y: float = .50
    angle: float = 45.
    max_angle: float = 180.
    direction: float = 1.
    text_angle: float = 0.
    thickness: float = .005
    color: str = "#F6E9CF"
    ink: str = "#173B72"
    text: str = ""
    material: str = "Papel texturizado"
    visible: bool = True
    neon: bool = False
    asset: str = ""  # hash of normalized PNG, not an arbitrary local path
    back_asset: str = ""
    back_text: str = ""
    back_ink: str = "#173B72"
    back_text_angle: float = 0.

    def validate(self):
        if not isinstance(self.ident, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}",self.ident):
            raise ValueError("Identificador de aba inválido")
        if not isinstance(self.name,str) or not self.name.strip() or len(self.name)>100:
            raise ValueError("Nome de aba inválido")
        if not isinstance(self.parent,str):
            raise ValueError("Aba pai inválida")
        for k,lo,hi in [("x",-1.,2.),("y",-1.,2.),("w",.025,1.5),("h",.025,1.5),
                        ("axis_deg",-180,180),("pivot_x",0,1),("pivot_y",0,1),
                        ("angle",0,180),("max_angle",0,180),("direction",-1,1),
                        ("text_angle",-180,180),("back_text_angle",-180,180),("thickness",.0005,.035)]:
            setattr(self,k,_num(getattr(self,k),lo,hi,k))
        if self.direction not in (-1.,1.):
            raise ValueError("Direção da abertura deve ser +1 ou -1")
        if self.angle>self.max_angle:
            raise ValueError("Abertura excede o ângulo máximo")
        if self.hinge not in HINGES:
            raise ValueError("Eixo de dobra inválido")
        if self.shape not in ("Retangular","Triangular","Circular"):
            raise ValueError("Forma de aba inválida")
        self.color=_color(self.color); self.ink=_color(self.ink); self.back_ink=_color(self.back_ink)
        if not isinstance(self.text,str) or not isinstance(self.back_text,str) or max(len(self.text),len(self.back_text))>4000:
            raise ValueError("Texto de aba muito longo")
        if not isinstance(self.visible,bool) or not isinstance(self.neon,bool):
            raise ValueError("Visibilidade inválida")
        if self.material not in ("Papel texturizado","Papel liso","Cartolina"):
            raise ValueError("Material inválido")
        if any(a and not re.fullmatch(r"[a-f0-9]{64}", a) for a in (self.asset,self.back_asset)):
            raise ValueError("Referência gráfica inválida")
        return self


def validate(flaps: Iterable[Flap]):
    items=[copy.deepcopy(f).validate() for f in flaps]
    if len(items)>MAX_FLAPS:
        raise ValueError(f"Limite operacional de {MAX_FLAPS} abas por face")
    idx={f.ident:f for f in items}
    if len(idx)!=len(items):
        raise ValueError("IDs duplicados")
    order=[]; visiting=set(); done=set()
    def visit(f):
        if f.ident in visiting:
            raise ValueError("Ciclo de dependência entre abas")
        if f.ident in done:
            return
        visiting.add(f.ident)
        if f.parent:
            if f.parent not in idx:
                raise ValueError("Aba pai inexistente")
            visit(idx[f.parent])
        visiting.remove(f.ident);done.add(f.ident);order.append(f)
    for f in items:
        visit(f)
    return order


def trans(xyz):
    m=np.eye(4,dtype=float);m[:3,3]=xyz;return m


def rotation(axis, angle):
    u=np.asarray(axis,dtype=float);u/=np.linalg.norm(u)
    x,y,z=u
    k=np.array([[0,-z,y],[z,0,-x],[-y,x,0]])
    a=math.radians(angle);r=np.eye(3)*math.cos(a)+(1-math.cos(a))*np.outer(u,u)+math.sin(a)*k
    m=np.eye(4);m[:3,:3]=r;return m


def quat(axis, angle):
    u=np.asarray(axis,float);u/=np.linalg.norm(u);a=math.radians(angle)/2
    return [*(u*math.sin(a)).tolist(),math.cos(a)]


def pivot_axis(f,w,h):
    # Positive angle opens away from a page for the two usual directional hinges.
    if f.hinge=="Topo":return np.array([w/2,h,0.]),np.array([-1.,0.,0.])
    if f.hinge=="Base":return np.array([w/2,0.,0.]),np.array([1.,0.,0.])
    if f.hinge=="Esquerda":return np.array([0.,h/2,0.]),np.array([0.,-1.,0.])
    if f.hinge=="Direita":return np.array([w,h/2,0.]),np.array([0.,1.,0.])
    angle=45. if f.hinge=="Diagonal" else f.axis_deg
    a=math.radians(angle)
    return np.array([f.pivot_x*w,f.pivot_y*h,0.]),np.array([math.cos(a),math.sin(a),0.])


def points(m, pts):
    a=np.asarray(pts,dtype=float)
    return a@m[:3,:3].T+m[:3,3]


def build_layout(flaps, side="right", root_angle_scale=1.):
    """Hierarchical rigid-panel transforms; rotation preserves hinge and area."""
    root_angle_scale=_num(root_angle_scale,0,1,"Abertura global")
    if side not in ("right","left"):
        raise ValueError("Face da abertura inválida")
    base=trans((GAP if side=="right" else -GAP-PW,-PH/2,PAGE_Z))
    poses={}
    for f in validate(flaps):
        parent=poses.get(f.parent)
        pwidth,pheight=(parent["width"],parent["height"]) if parent else (PW,PH)
        parent_matrix=parent["matrix"] if parent else base
        w,h=f.w*pwidth,f.h*pheight
        # At least a single layer of virtual thickness between parent and child.
        offset=np.array([f.x*pwidth,f.y*pheight,(parent["flap"].thickness if parent else .003)+.002])
        pivot,axis=pivot_axis(f,w,h)
        theta=f.angle*root_angle_scale*f.direction
        hinge=offset+pivot
        matrix=parent_matrix@trans(hinge)@rotation(axis,theta)@trans(-pivot)
        poses[f.ident]={"flap":f,"width":w,"height":h,"matrix":matrix,"parent_matrix":parent_matrix,
                        "hinge":hinge,"pivot":pivot,"axis":axis,"theta":theta,
                        "world_hinge":points(parent_matrix,[hinge])[0],
                        "visible":f.visible and (parent["visible"] if parent else True)}
    return poses


def corners(p, z=0.):
    w,h=p["width"],p["height"]
    return points(p["matrix"],[(0,0,z),(w,0,z),(w,h,z),(0,h,z)])


def obb(p):
    m=p["matrix"];f=p["flap"];half=np.array([p["width"]/2,p["height"]/2,f.thickness/2])
    center=points(m,[half])[0]
    return center,m[:3,:3],half


def boxes_intersect(a,b,tol=1e-5):
    """15-axis SAT for virtual rectangular solids. Touching isn't penetration."""
    c1,u,h1=obb(a);c2,v,h2=obb(b)
    delta=c2-c1
    axes=[u[:,i] for i in range(3)]+[v[:,i] for i in range(3)]
    axes += [np.cross(u[:,i],v[:,j]) for i in range(3) for j in range(3)]
    for axis in axes:
        norm=np.linalg.norm(axis)
        if norm<1e-10:continue
        axis=axis/norm
        extent=np.abs(axis@u)@h1+np.abs(axis@v)@h2
        if abs(axis@delta)>=extent-tol:
            return False
    return True


def overlap_pairs(poses):
    p=[v for v in poses.values() if v["visible"]]
    return [(a["flap"].ident,b["flap"].ident) for i,a in enumerate(p) for b in p[i+1:] if boxes_intersect(a,b)]


class TabStore:
    """Source-keyed, revisioned data and content-addressed asset store."""
    def __init__(self, root, namespace, page, source_sha):
        if not re.fullmatch(r"[a-fA-F0-9]{64}", str(source_sha)):
            raise ValueError("Hash de página inválido")
        self.root=Path(root)/"ABAS_R21"/_hash(str(namespace).encode())[:24]/_hash(str(page).encode())[:24]
        self.namespace=str(namespace);self.page=str(page);self.source_sha=source_sha.lower()
        self.folder=self.root/self.source_sha
        self.binding="Livro com abas 3D"

    def _data(self,flaps):
        return {"schema":SCHEMA,"namespace":self.namespace,"page":self.page,
                "source_sha":self.source_sha,"binding":self.binding,"flaps":[asdict(f) for f in validate(flaps)]}

    def load(self):
        p=self.folder/"current.json"
        if not p.is_file():return []
        data=json.loads(p.read_text(encoding="utf8"))
        if data.get("schema")!=SCHEMA or data.get("source_sha")!=self.source_sha or data.get("page")!=self.page or data.get("namespace")!=self.namespace:
            raise ValueError("Documento de abas pertence a outra origem")
        digest=_hash(_json(data))
        hist=self.folder/"revisions"/(digest+".json")
        if not hist.is_file() or hist.read_bytes()!=_json(data):
            raise ValueError("Histórico de abas ausente ou alterado")
        self.binding=data.get("binding","Livro com abas 3D")
        if self.binding not in BINDINGS:raise ValueError("Formato do livro inválido")
        flaps=validate(Flap(**x) for x in data["flaps"])
        for f in flaps:
            for a in (f.asset,f.back_asset):
                if a:self.asset_path(a)
        return flaps

    def save(self,flaps,binding=None):
        if binding is not None:
            if binding not in BINDINGS:raise ValueError("Formato inválido")
            self.binding=binding
        data=self._data(flaps)
        for f in data["flaps"]:
            for a in (f["asset"],f["back_asset"]):
                if a:self.asset_path(a)
        payload=_json(data);digest=_hash(payload)
        hist=self.folder/"revisions"/(digest+".json")
        if hist.is_file() and hist.read_bytes()!=payload:
            raise ValueError("Histórico divergente")
        if not hist.exists():_atomic(hist,payload)
        _atomic(self.folder/"current.json",payload)
        return {"sha256":digest,"page":self.page,"flaps":len(data["flaps"]),"source_sha":self.source_sha}

    def add_asset(self, image):
        im=ImageOps.exif_transpose(image).convert("RGBA")
        if im.width*im.height>25_000_000:raise ValueError("Imagem gráfica excede limite de 25 MP")
        im.thumbnail((2048,2048))
        buf=io.BytesIO();im.save(buf,format="PNG");data=buf.getvalue();digest=_hash(data)
        p=self.folder/"assets"/(digest+".png")
        if p.exists() and _hash(p.read_bytes())!=digest:raise ValueError("Asset corrompido")
        if not p.exists():_atomic(p,data)
        return digest

    def asset_path(self,digest):
        if not re.fullmatch(r"[a-f0-9]{64}",digest):raise ValueError("Hash gráfico inválido")
        p=self.folder/"assets"/(digest+".png")
        if not p.is_file() or _hash(p.read_bytes())!=digest:
            raise ValueError("Referência gráfica ausente ou modificada")
        return p

    def image(self,digest):
        with Image.open(self.asset_path(digest)) as im:return im.convert("RGBA")


def _font(size):
    for name in ("segoeui.ttf","DejaVuSans.ttf","arial.ttf"):
        try:return ImageFont.truetype(name,size)
        except OSError:pass
    return ImageFont.load_default()


def sample_palette(image,n=5):
    im=image.convert("RGB");im.thumbnail((384,384))
    q=im.quantize(colors=max(1,min(12,n)),method=Image.Quantize.MEDIANCUT)
    palette=q.getpalette();counts=sorted(q.getcolors() or [],reverse=True)
    return [("#%02X%02X%02X"%tuple(palette[3*i:3*i+3]),round(count/(q.width*q.height),4)) for count,i in counts]


def flap_texture(p,asset_loader=None,side="front"):
    f=p["flap"];asset_id=f.asset if side=="front" else f.back_asset;ink=f.ink if side=="front" else f.back_ink;text=f.text if side=="front" else f.back_text;text_angle=f.text_angle if side=="front" else f.back_text_angle
    aspect=p["width"]/max(.0001,p["height"])
    w=max(120,min(1024,round(650*min(1.6,aspect))))
    h=max(120,min(1024,round(w/aspect)))
    im=Image.new("RGBA",(w,h),f.color);d=ImageDraw.Draw(im)
    # A texture explicitly authored here, never represented as measured paper.
    if f.material=="Papel texturizado":
        rng=np.random.default_rng(271)
        noise=rng.integers(-4,5,(h,w,1),dtype=np.int16)
        a=np.array(im,dtype=np.int16);a[:,:,:3]=np.clip(a[:,:,:3]+noise,0,255);im=Image.fromarray(a.astype(np.uint8),"RGBA");d=ImageDraw.Draw(im)
        for y in range(24,h,24):d.line((0,y,w,y),fill=(108,144,184,45),width=1)
    if asset_id and asset_loader:
        asset=asset_loader(asset_id);asset=ImageOps.contain(asset.convert("RGBA"),(w-12,h-12),Image.Resampling.LANCZOS)
        im.alpha_composite(asset,((w-asset.width)//2,(h-asset.height)//2))
    if text:
        layer=Image.new("RGBA",(w,h),(0,0,0,0));d=ImageDraw.Draw(layer)
        size=max(12,min(34,int(min(w,h)/9)));font=_font(size);lines=[];line=""
        for word in text.split():
            test=line+" "+word if line else word
            if d.textlength(test,font=font)>w-20 and line:lines.append(line);line=word
            else:line=test
        if line:lines.append(line)
        yy=8
        for line in lines:
            if yy+size>h:break
            d.text((10,yy),line,font=font,fill=ink);yy+=size+5
        if text_angle:layer=layer.rotate(text_angle,Image.Resampling.BICUBIC,expand=False)
        if f.neon:
            glow=Image.new("RGBA",layer.size,ink);glow.putalpha(layer.getchannel("A").filter(ImageFilter.GaussianBlur(5)).point(lambda v:min(160,v*2)))
            im.alpha_composite(glow)
        im.alpha_composite(layer)
    return im.convert("RGB")


def _box_faces(w,h,t,shape="Retangular"):
    # Counterclockwise polygon and outward-oriented caps.
    if shape=="Triangular":poly=[(w/2,0),(w,h),(0,h)]
    elif shape=="Circular":poly=[(w/2+w/2*math.cos(i*2*math.pi/24),h/2+h/2*math.sin(i*2*math.pi/24)) for i in range(24)]
    else:poly=[(0,0),(w,0),(w,h),(0,h)]
    bottom=[(*p,0) for p in poly];top=[(*p,t) for p in poly]
    return [top,list(reversed(bottom))]+[[bottom[i],bottom[(i+1)%len(poly)],top[(i+1)%len(poly)],top[i]] for i in range(len(poly))]


def _uv(face,w,h,i):
    if i==0:return np.array([(p[0]/w,1-p[1]/h) for p in face],float)
    if i==1:return np.array([(1-p[0]/w,1-p[1]/h) for p in face],float)
    return np.array([[0,1],[1,1],[1,0],[0,0]],float)


def _faces(mesh,matrix,w,h,t,tex,color,back_tex=None,shape="Retangular"):
    for i,face in enumerate(_box_faces(w,h,t,shape)):
        texture=tex if i==0 else back_tex if i==1 else None
        c="#FFFFFF" if texture is not None else color
        yield {"verts":points(matrix,face),"texture":texture,"color":c,"id":mesh,"uv":_uv(face,w,h,i)}

def spiral_faces():
    """Small faceted torus rings; closed meshes, not decorative raster lines."""
    for y in np.linspace(-PH/2+.12,PH/2-.12,10):
        def pt(t,a):
            return ((.060+.007*math.cos(a))*math.cos(t),y+.007*math.sin(a),-.018+(.078+.007*math.cos(a))*math.sin(t))
        for i in range(16):
            t=2*math.pi*i/16;u=2*math.pi*(i+1)/16
            for j in range(4):
                a=2*math.pi*j/4;b=2*math.pi*(j+1)/4
                yield np.asarray([pt(t,a),pt(u,a),pt(u,b),pt(t,b)],float)


def scene_faces(poses,left,right,asset_loader=None,left_poses=None,left_loader=None,binding="Livro com abas 3D",shadows=True):
    # Same page proportions and cameras as R19 BookScene; explicit base is planar.
    faces=[]
    # Cast virtual directional shadows on detached page previews. The source
    # texture remains untouched and is not replaced by this shaded copy.
    all_poses=list((left_poses or {}).values())+list(poses.values())
    def shadowed(image,origin):
        im=image.convert("RGB").copy();w,h=im.size
        m=Image.new("L",im.size,0);d=ImageDraw.Draw(m);light=np.array([-.33,.30,.86])
        for pp in all_poses:
            if not pp["visible"]:continue
            poly=points(pp["matrix"],_box_faces(pp["width"],pp["height"],pp["flap"].thickness,pp["flap"].shape)[0])
            shadow=poly-((poly[:,2]-PAGE_Z)/light[2])[:,None]*light
            xy=[((q[0]-origin)/PW*w,(.5-q[1]/PH)*h) for q in shadow]
            d.polygon(xy,fill=76)
        m=m.filter(ImageFilter.GaussianBlur(max(1,min(w,h)/140)))
        im.paste(Image.new("RGB",im.size,"#45566B"),(0,0),m);return im
    for side,im in (("left",left),("right",right)):
        origin=-GAP-PW if side=="left" else GAP
        im=shadowed(im,origin) if shadows else im
        cover=trans((origin-.035,-PH/2-.045,-.145))
        faces.extend(_faces("capa_"+side,cover,PW+.07,PH+.09,.028,None,"#41647D"))
        # Visible paper-edge strata; virtual layer count is not the physical
        # inventory count.
        for i in range(7):
            stack=trans((origin,-PH/2,-.113+i*.115/7))
            faces.extend(_faces("bloco_"+side,stack,PW,PH,.114/7,None,"#D9D4CA" if i%2 else "#E6E0D6"))
        faces.extend(_faces("pagina_"+side,trans((origin,-PH/2,.005)),PW,PH,.006,im,"#F4F1E9"))
    if binding=="Livro encadernado":
        faces.extend(_faces("lombada",trans((-GAP-.01,-PH/2-.04,-.145)),2*GAP+.02,PH+.08,.045,None,"#315675"))
    elif binding=="Espiral":
        for ring in spiral_faces():
            faces.append({"verts":ring,"texture":None,"color":"#778B9B","id":"espiral","uv":np.array([[0,1],[1,1],[1,0],[0,0]])})
    for group,loader,prefix in ((left_poses or {},left_loader,"left:"),(poses,asset_loader,"")):
        for ident,p in group.items():
            if p["visible"]:
                f=p["flap"];faces.extend(_faces(prefix+ident,p["matrix"],p["width"],p["height"],f.thickness,flap_texture(p,loader),f.color,flap_texture(p,loader,"back"),f.shape))
    return faces


class TabCamera:
    """Portable camera compatible with BookScene's camera projection."""
    def __init__(self):
        self.yaw=-17.;self.pitch=-48.;self.roll=-12.;self.zoom=1.;self.pan=(0.,0.)

    def preset(self,name):
        self.yaw,self.pitch,self.roll={"Frente":(0.,-65.,0.),"Topo":(0.,0.,0.),"Lado":(82.,12.,0.),"Obliqua":(-17.,-48.,-12.)}[name]
        self.zoom=1.;self.pan=(0.,0.)

    def reset(self):self.preset("Obliqua")

    def camera(self,xyz,width,height):
        xyz=np.asarray(xyz,dtype=float);a,b=math.radians(self.yaw),math.radians(self.pitch)
        ca,sa,cb,sb=math.cos(a),math.sin(a),math.cos(b),math.sin(b)
        x=xyz[...,0]*ca+xyz[...,2]*sa;z=-xyz[...,0]*sa+xyz[...,2]*ca
        y=xyz[...,1]*cb-z*sb;z=xyz[...,1]*sb+z*cb
        rr=math.radians(self.roll);x,y=x*math.cos(rr)-y*math.sin(rr),x*math.sin(rr)+y*math.cos(rr)
        scale=min(width/3.1,height/2.4)*self.zoom;factor=5./np.maximum(.65,5.-z)
        return np.stack([width/2+self.pan[0]+x*scale*factor,height/2+8+self.pan[1]-y*scale*factor,z],axis=-1)


def fit_camera(camera,width,height,flaps,left_flaps=None,scale=1.):
    """Fit the entire virtual spread, including detached flap extents."""
    camera.pan=(0.,0.);camera.zoom=1.
    vertices=[(-GAP-PW-.035,-PH/2-.045,-.145),(-GAP-PW-.035,PH/2+.045,.015),
              (GAP+PW+.035,-PH/2-.045,.015),(GAP+PW+.035,PH/2+.045,-.145),
              (-GAP-PW-.035,-PH/2-.045,.015),(-GAP-PW-.035,PH/2+.045,-.145),
              (GAP+PW+.035,-PH/2-.045,-.145),(GAP+PW+.035,PH/2+.045,.015)]
    for poses in (build_layout(flaps,root_angle_scale=scale),build_layout(left_flaps or [],"left",scale)):
        for p in poses.values():
            if p["visible"]:vertices.extend(corners(p));vertices.extend(corners(p,p["flap"].thickness))
    q=camera.camera(vertices,width,height)
    span=q[:,:2].max(axis=0)-q[:,:2].min(axis=0)
    camera.zoom=max(.2,min(2.8,(width-42)/max(1,span[0]),(height-42)/max(1,span[1])))
    q=camera.camera(vertices,width,height);center=(q[:,:2].max(axis=0)+q[:,:2].min(axis=0))/2
    camera.pan=(float(width/2-center[0]),float(height/2-center[1]))
    return camera.zoom


def render_scene(camera,width,height,flaps,left,right,asset_loader=None,selected="",side="right",scale=1.,labels=True,left_flaps=None,left_loader=None,binding="Livro com abas 3D",shadows=True):
    """Depth-buffered, orthogonal planar solids plus perspective-correct texture interpolation."""
    width=max(300,min(1800,int(width)));height=max(240,min(1300,int(height)))
    poses=build_layout(flaps,side,scale);left_poses=build_layout(left_flaps or [],"left",scale);faces=scene_faces(poses,left,right,asset_loader,left_poses,left_loader,binding,shadows)
    all_poses={"left:"+ident:p for ident,p in left_poses.items()}|poses
    pixels=np.full((height,width,3),[232,239,245],dtype=np.uint8)
    depth=np.full((height,width),-np.inf,dtype=np.float32);identmap=np.full((height,width),-1,dtype=np.int16)
    ids=list(all_poses)
    for f in faces:
        world=f["verts"];p=camera.camera(world,width,height)
        normal=np.cross(world[1]-world[0],world[2]-world[0]);normal/=max(1e-10,np.linalg.norm(normal))
        light=np.array([-.22,.35,.91]);light/=np.linalg.norm(light)
        shade=.67+.36*max(0.,float(normal@light))
        rgb=np.array(ImageColor.getrgb(f["color"]),dtype=float)
        tex=np.asarray(f["texture"].convert("RGB").resize((512,512),Image.Resampling.LANCZOS)) if f["texture"] is not None else None
        for tri in ((0,i,i+1) for i in range(1,len(world)-1)):
            xy=p[list(tri)];u=f["uv"][list(tri)]
            x0=max(0,int(np.floor(xy[:,0].min())));x1=min(width,int(np.ceil(xy[:,0].max()))+1)
            y0=max(0,int(np.floor(xy[:,1].min())));y1=min(height,int(np.ceil(xy[:,1].max()))+1)
            if x1<=x0 or y1<=y0:continue
            xx,yy=np.meshgrid(np.arange(x0,x1)+.5,np.arange(y0,y1)+.5)
            ax,ay=xy[0,:2];bx,by=xy[1,:2];cx,cy=xy[2,:2]
            den=(by-cy)*(ax-cx)+(cx-bx)*(ay-cy)
            if abs(den)<1e-8:continue
            weights=np.stack([((by-cy)*(xx-cx)+(cx-bx)*(yy-cy))/den,
                              ((cy-ay)*(xx-cx)+(ax-cx)*(yy-cy))/den],axis=-1)
            weights=np.concatenate([weights,1-weights.sum(axis=-1,keepdims=True)],axis=-1)
            mask=np.min(weights,axis=-1)>=-1e-6
            perspective=weights/np.maximum(.65,5.-xy[:,2]);perspective/=perspective.sum(axis=-1,keepdims=True)
            zz=perspective@xy[:,2];sub=depth[y0:y1,x0:x1];hit=mask&(zz>sub+1e-6)
            if not hit.any():continue
            sub[hit]=zz[hit]
            dest=pixels[y0:y1,x0:x1]
            if tex is None:dest[hit]=np.clip(rgb*shade,0,255).astype(np.uint8)
            else:
                coords=np.clip((perspective[hit]@u)*511,0,511)
                lo=np.floor(coords).astype(int);hi=np.minimum(511,lo+1);alpha=coords-lo
                ax,ay=alpha[:,0,None],alpha[:,1,None];x,y=lo[:,0],lo[:,1];hx,hy=hi[:,0],hi[:,1]
                sample=tex[y,x]*(1-ax)*(1-ay)+tex[y,hx]*ax*(1-ay)+tex[hy,x]*(1-ax)*ay+tex[hy,hx]*ax*ay
                dest[hit]=np.clip(sample*shade,0,255).astype(np.uint8)
            identmap[y0:y1,x0:x1][hit]=ids.index(f["id"]) if f["id"] in all_poses else -1
    im=Image.fromarray(pixels,"RGB")
    if labels:
        d=ImageDraw.Draw(im);font=_font(12)
        for i,(ident,p) in enumerate(all_poses.items(),1):
            if not p["visible"]:continue
            q=camera.camera(points(p["matrix"],_box_faces(p["width"],p["height"],p["flap"].thickness,p["flap"].shape)[0]),width,height);color="#2563EB" if ident==selected else "#6C839F"
            # Only annotate an actually visible facet.
            ys,xs=np.nonzero(identmap==ids.index(ident))
            if not len(xs):continue
            if ident==selected:d.line([tuple(t) for t in q[:,:2]]+[tuple(q[0,:2])],fill=color,width=2)
            x=int(np.median(xs));y=int(np.median(ys));label=f"{i:02d} · {p['flap'].name[:20]}"
            box=d.textbbox((x,y),label,font=font);d.rounded_rectangle((box[0]-4,box[1]-3,box[2]+4,box[3]+3),radius=4,fill="#FFFFFF",outline=color);d.text((x,y),label,fill=color,font=font)
    return im,identmap,ids,all_poses

class _Glb:
    def __init__(self):
        self.blob=bytearray();self.views=[];self.accessors=[];self.images=[];self.textures=[];self.materials=[];self.nodes=[];self.meshes=[]
    def view(self,data,target=None):
        self.blob.extend(b"\x00"*((-len(self.blob))%4));i=len(self.views);d={"buffer":0,"byteOffset":len(self.blob),"byteLength":len(data)}
        if target:d["target"]=target
        self.views.append(d);self.blob.extend(data);return i
    def acc(self,arr,kind,short=False,target=None):
        a=np.ascontiguousarray(arr,dtype="<u2" if short else "<f4")
        i=len(self.accessors);d={"bufferView":self.view(a.tobytes(),target),"componentType":5123 if short else 5126,"count":len(a),"type":kind}
        if kind in ("SCALAR","VEC3"):d.update(min=np.atleast_1d(a.min(axis=0)).astype(float).tolist(),max=np.atleast_1d(a.max(axis=0)).astype(float).tolist())
        self.accessors.append(d);return i
    def material(self,color,texture=None):
        m={"pbrMetallicRoughness":{"baseColorFactor":[*(np.array(ImageColor.getrgb(color))/255.).tolist(),1],"metallicFactor":0.,"roughnessFactor":.84}}
        if texture is not None:
            im=texture.convert("RGB");im.thumbnail((1024,1024));b=io.BytesIO();im.save(b,format="PNG")
            self.images.append({"bufferView":self.view(b.getvalue()),"mimeType":"image/png"});self.textures.append({"source":len(self.images)-1,"sampler":0})
            m["pbrMetallicRoughness"]["baseColorTexture"]={"index":len(self.textures)-1}
        self.materials.append(m);return len(self.materials)-1
    def mesh(self,name,w,h,t,texture,color,back_texture=None,shape="Retangular"):
        prims=[];front=self.material("#FFFFFF" if texture is not None else color,texture);back=self.material("#FFFFFF" if back_texture is not None else color,back_texture);edge=self.material(color)
        for i,f in enumerate(_box_faces(w,h,t,shape)):
            v=np.array(f,dtype=float);n=np.cross(v[1]-v[0],v[2]-v[0]);n=n/max(1e-10,np.linalg.norm(n));norm=np.tile(n,(len(v),1))
            prims.append({"attributes":{"POSITION":self.acc(v,"VEC3",target=34962),"NORMAL":self.acc(norm,"VEC3",target=34962),
                         "TEXCOORD_0":self.acc(_uv(f,w,h,i),"VEC2",target=34962)},
                         "indices":self.acc([k for j in range(1,len(v)-1) for k in (0,j,j+1)],"SCALAR",short=True,target=34963),
                         "material":front if i==0 else back if i==1 else edge})
        self.meshes.append({"name":name,"primitives":prims});return len(self.meshes)-1
    def polygon_mesh(self,name,faces,color):
        positions=[];normals=[];indices=[]
        for f in faces:
            v=np.asarray(f,float);n=np.cross(v[1]-v[0],v[2]-v[0]);n=n/max(1e-10,np.linalg.norm(n));base=len(positions)
            positions.extend(v.tolist());normals.extend([n.tolist()]*len(v))
            indices.extend(base+k for j in range(1,len(v)-1) for k in (0,j,j+1))
        m=self.material(color)
        prim={"attributes":{"POSITION":self.acc(positions,"VEC3",target=34962),"NORMAL":self.acc(normals,"VEC3",target=34962)},"indices":self.acc(indices,"SCALAR",short=True,target=34963),"material":m}
        self.meshes.append({"name":name,"primitives":[prim]});return len(self.meshes)-1
    def node(self,name,translation=None,rotation_q=None,mesh=None,parent=None,extras=None):
        i=len(self.nodes);d={"name":name}
        if translation is not None:d["translation"]=np.asarray(translation,dtype=float).tolist()
        if rotation_q is not None:d["rotation"]=rotation_q
        if mesh is not None:d["mesh"]=mesh
        if extras is not None:d["extras"]=extras
        self.nodes.append(d)
        if parent is not None:self.nodes[parent].setdefault("children",[]).append(i)
        return i
    def serialize(self,root,channels,samplers,extras):
        self.blob.extend(b"\x00"*((-len(self.blob))%4))
        model={"asset":{"version":"2.0","generator":"ESCRIBA R21 Abas 3D"},"scene":0,
               "scenes":[{"nodes":[root]}],"nodes":self.nodes,"meshes":self.meshes,"materials":self.materials,
               "images":self.images,"textures":self.textures,"samplers":[{"magFilter":9729,"minFilter":9729}],
               "bufferViews":self.views,"accessors":self.accessors,"buffers":[{"byteLength":len(self.blob)}],"extras":extras}
        if channels:model["animations"]=[{"name":"Abrir abas","channels":channels,"samplers":samplers}]
        js=json.dumps(model,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode("utf-8");js+=b" "*((-len(js))%4)
        return struct.pack("<4sII",b"glTF",2,12+8+len(js)+8+len(self.blob))+struct.pack("<I4s",len(js),b"JSON")+js+struct.pack("<I4s",len(self.blob),b"BIN\0")+self.blob


def export_glb(path,flaps,left,right,asset_loader=None,source_sha="",page="",reconstructed=False,left_flaps=None,left_loader=None,left_source_sha="",left_page="",binding="Livro com abas 3D"):
    # This is a spread export, not a whole-book or all-pages reconstruction.
    poses=build_layout(flaps);left_poses=build_layout(left_flaps or [],"left");g=_Glb();root=g.node("Livro — abertura selecionada")
    base={}
    for side,im in (("left",left),("right",right)):
        x=-GAP-PW if side=="left" else GAP
        for name,xyz,w,h,t,c,tex in [
            ("Capa",(x-.035,-PH/2-.045,-.145),PW+.07,PH+.09,.028,"#41647D",None),
            ("Bloco de páginas",(x,-PH/2,-.113),PW,PH,.115,"#E6E0D6",None),
            ("Página",(x,-PH/2,.005),PW,PH,.006,"#F4F1E9",im)]:
            node=g.node(name+" "+side,xyz,mesh=g.mesh(name+" "+side,w,h,t,tex,c),parent=root)
        base[side]=g.node("Plano de fixação "+side,(x,-PH/2,PAGE_Z),parent=root)
    if binding=="Livro encadernado":
        g.node("Lombada encadernada",(-GAP-.01,-PH/2-.04,-.145),mesh=g.mesh("Lombada",2*GAP+.02,PH+.08,.045,None,"#315675"),parent=root)
    elif binding=="Espiral":
        g.node("Anéis espirais",mesh=g.polygon_mesh("Anéis espirais",spiral_faces(),"#778B9B"),parent=root)
    holders={};channels=[];samplers=[];times=g.acc([0.,1.5],"SCALAR")
    for side,group,loader,sha in (("left",left_poses,left_loader,left_source_sha),("right",poses,asset_loader,source_sha)):
        holders={}
        for ident,p in group.items():
            f=p["flap"]
            if not p["visible"]:continue
            parent=holders[f.parent] if f.parent else base[side]
            hinge=g.node(f.name+" — eixo",p["hinge"],quat(p["axis"],p["theta"]),parent=parent,
                         extras={"flap_id":f.ident,"side":side,"hinge":f.hinge,"max_angle":f.max_angle,"source_sha":sha})
            holders[ident]=g.node(f.name,-p["pivot"],mesh=g.mesh(f.name,p["width"],p["height"],f.thickness,flap_texture(p,loader),f.color,flap_texture(p,loader,"back"),f.shape),parent=hinge)
            # Animation respects child transforms because hinge nodes are nested.
            out=g.acc([quat(p["axis"],0),quat(p["axis"],p["theta"])],"VEC4")
            samplers.append({"input":times,"output":out,"interpolation":"LINEAR"})
            channels.append({"sampler":len(samplers)-1,"target":{"node":hinge,"path":"rotation"}})
    extras={"scope":"selected spread, authored tab geometry","page":page,"source_sha":source_sha,
            "reconstructed_textures":bool(reconstructed),"whole_book_reviewed":False,
            "physical_units_calibrated":False,"original_photo_preview":not reconstructed,"left_page":left_page,"left_source_sha":left_source_sha,"binding":binding,
            "overlap_pairs":overlap_pairs(poses)}
    data=g.serialize(root,channels,samplers,extras);_atomic(Path(path),data)
    return {"sha256":_hash(data),"bytes":len(data),"mesh_count":len(g.meshes),"hinge_channels":len(channels),"scope":extras["scope"]}


def export_pdf(path,flaps,left,right,asset_loader=None,source_sha="",page="",reconstructed=False,left_flaps=None,left_loader=None,left_source_sha="",left_page="",binding="Livro com abas 3D"):
    # PDF remains planar and includes explicit assembly/hinge documentation.
    poses=build_layout(flaps);left_poses=build_layout(left_flaps or [],"left");camera=TabCamera()
    fit_camera(camera,1500,1000,flaps,left_flaps)
    first,_,_,_=render_scene(camera,1500,1000,flaps,left,right,asset_loader,left_flaps=left_flaps,left_loader=left_loader,binding=binding)
    p=Image.new("RGB",(1240,1754),"white");d=ImageDraw.Draw(p);title=_font(34);sub=_font(20)
    d.text((62,48),"ESCRIBA — Abas da abertura selecionada",font=title,fill="#173B72")
    d.text((62,102),("Texturas reconstruídas verificadas" if reconstructed else "PRÉVIA DE REVISÃO — fotografias de origem"),font=sub,fill="#A05C20")
    d.text((62,140),"Face: "+str(page)[:45]+" | "+binding,font=sub,fill="#263F56")
    im=ImageOps.contain(first,(1100,910));p.paste(im,((1240-im.width)//2,190))
    d.text((62,1040),"Documento plano: não é PDF 3D nem simulação física certificada.",font=sub,fill="#263F56")
    left=ImageOps.contain(left.convert("RGB"),(525,570));right=ImageOps.contain(right.convert("RGB"),(525,570))
    p.paste(left,(62,1120));p.paste(right,(650,1120));pages=[p]
    records=[(ident,v,asset_loader,source_sha,"Direita") for ident,v in poses.items()]+[(ident,v,left_loader,left_source_sha,"Esquerda") for ident,v in left_poses.items()]
    for ident,v,loader,sha,side in records:
        f=v["flap"];p=Image.new("RGB",(1240,1754),"white");d=ImageDraw.Draw(p)
        d.text((62,56),"Ficha de aba — "+f.name[:50],font=title,fill="#173B72")
        fields=[("Identificador",ident+" | "+side),("Pai",f.parent or "Face do livro"),("Posição relativa (x,y)",f"{100*f.x:.1f}%, {100*f.y:.1f}%"),
                ("Dimensões relativas (larg., alt.)",f"{100*f.w:.1f}%, {100*f.h:.1f}%"),("Forma / eixo",f"{f.shape} / {f.hinge} / dir. {f.direction:+.0f}"),
                ("Abertura / máxima",f"{f.angle:.1f}° / {f.max_angle:.1f}°"),("Rotação do texto",f"{f.text_angle:.1f}°"),
                ("Material / cores",f"{f.material} | {f.color} | {f.ink}"),("Espessura virtual",str(f.thickness)),
                ("Visibilidade","Sim" if f.visible else "Não"),("Fonte SHA-256",sha)]
        y=140
        for label,value in fields:
            d.text((62,y),label,font=sub,fill="#53677D");value=str(value);vf=_font(17) if d.textlength(value,font=sub)>730 else sub;d.text((445,y),value,font=vf,fill="#22394D");y+=44
        for side,label in (("front","Frente"),("back","Verso")):
            tex=ImageOps.contain(flap_texture(v,loader,side),(530,780));x=62 if side=="front" else 650
            d.text((x,y+22),label,font=sub,fill="#173B72");p.paste(tex,(x,y+66))
        pages.append(p)
    buf=io.BytesIO();pages[0].save(buf,format="PDF",save_all=True,append_images=pages[1:],resolution=150)
    data=buf.getvalue();_atomic(Path(path),data);return {"sha256":_hash(data),"bytes":len(data),"pages":len(pages),"scope":"flat spread and tab assembly sheets"}

class TabStudio:
    """Independent Tk editor. All edits are on an authored revision, never a source image."""
    def __init__(self,parent,store,left,right,title="Livro com abas 3D",reconstructed=False,
                 on_return=None,on_navigate=None,page_label="",camera=None,left_store=None,
                 palette_source=None,source_check=None,page_choices=None,page_index=0,on_select_page=None):
        import tkinter as tk
        from tkinter import ttk,colorchooser
        from PIL import ImageTk
        self.tk=tk;self.ttk=ttk;self.parent=parent;self.store=store
        self.left=left.convert("RGB");self.right=right.convert("RGB")
        self.reconstructed=bool(reconstructed);self.on_return=on_return;self.on_navigate=on_navigate
        self.left_store=left_store;self.left_flaps=left_store.load() if left_store else [];self.source_check=source_check
        self.flaps=store.load();self.binding=store.binding
        self.selected=self.flaps[0].ident if self.flaps else "";self.dirty=False
        self.camera=camera or TabCamera();self.auto_fit=True;self.form_dirty=False;self.current_face="Frente";self.queue=None;self.anim=None;self.last_ids=[];self.hitmap=None
        self.drag=None;self.global_scale=1.;self.display_size=(0,0);self._loading=False;self.history=[];self.future=[];self.errors=[]
        self.pair_vars={};self.sliders_sync=False;self.shadow=tk.BooleanVar(value=True);self.interactivity=tk.StringVar(value="Selecionar")
        self.mouse_mode=tk.StringVar(value="orbit")
        st=ttk.Style(parent)
        st.configure("TabsCard.TFrame",background="#FFFFFF",relief="solid",borderwidth=1,bordercolor="#D9E2EF")
        st.configure("TabsInner.TFrame",background="#FFFFFF")
        st.configure("TabsTitle.TLabel",background="#FFFFFF",foreground="#18304E",font=("Segoe UI Semibold",12))
        st.configure("TabsSub.TLabel",background="#FFFFFF",foreground="#61738B",font=("Segoe UI",9))
        st.configure("TabsField.TLabel",background="#FFFFFF",foreground="#27384E",font=("Segoe UI",9))
        st.configure("TabsSmall.TButton",font=("Segoe UI",9),padding=(4,3),background="#F7FAFE",foreground="#263E58",borderwidth=1)
        st.map("TabsSmall.TButton",background=[("active","#E8F0FF")])
        st.configure("TabsFormat.TButton",font=("Segoe UI",9),padding=(5,3),background="#FFFFFF",foreground="#263E58",borderwidth=1,bordercolor="#D7E2F0")
        st.configure("TabsFormatActive.TButton",font=("Segoe UI Semibold",9),padding=(5,3),background="#E4EEFF",foreground="#1450B7",borderwidth=1,bordercolor="#2E6BE7")
        st.map("TabsFormatActive.TButton",background=[("active","#D6E5FF")])
        st.configure("TabsChoice.TRadiobutton",font=("Segoe UI",9),background="#FFFFFF")
        st.configure("TabsCheck.TCheckbutton",font=("Segoe UI",9),background="#FFFFFF")
        st.configure("TabsCombo.TCombobox",font=("Segoe UI",9),padding=(2,1))
        st.configure("TabsEntry.TEntry",font=("Segoe UI",9),padding=(2,1))
        self.widget=ttk.Frame(parent,padding=(6,4));self.widget.pack(fill="both",expand=True)
        host=self.widget
        # A fixed footer across BOTH panels, exactly as the approved composition.
        footer=ttk.Frame(host,padding=(5,4),style="TabsCard.TFrame");footer.pack(side="bottom",fill="x",pady=(5,0))
        toolbar=ttk.Frame(footer,style="TabsInner.TFrame");toolbar.pack(fill="x")
        left_actions=ttk.Frame(toolbar,style="TabsInner.TFrame");left_actions.pack(side="left",fill="x",expand=True)
        right_actions=ttk.Frame(toolbar,style="TabsInner.TFrame");right_actions.pack(side="right")
        if on_navigate:
            ttk.Button(left_actions,text="‹ Anterior",style="TabsSmall.TButton",command=lambda:self.navigate(-1)).pack(side="left")
            ttk.Label(left_actions,text=(page_label.split("·")[0].strip() if page_label else str(store.page)[:28]),style="TabsField.TLabel").pack(side="left",padx=4)
            ttk.Button(left_actions,text="Próxima ›",style="TabsSmall.TButton",command=lambda:self.navigate(1)).pack(side="left",padx=(0,5))
        ttk.Button(left_actions,text="Abrir todas",style="TabsSmall.TButton",command=lambda:self.animate(1.)).pack(side="left",padx=2)
        ttk.Button(left_actions,text="Fechar todas",style="TabsSmall.TButton",command=lambda:self.animate(0.)).pack(side="left",padx=2)
        self.scale=tk.DoubleVar(value=1)
        ttk.Scale(left_actions,from_=0,to=1,variable=self.scale,command=self.set_scale,length=68).pack(side="left",fill="x",expand=True,padx=(4,0))
        self.scale_label=ttk.Label(left_actions,text="100%",width=5,style="TabsField.TLabel");self.scale_label.pack(side="left",padx=2)
        self.export_pdf_button=ttk.Button(right_actions,text="PDF + fichas",style="TabsSmall.TButton",command=self.export_pdf_dialog);self.export_pdf_button.pack(side="left",padx=2)
        self.export_glb_button=ttk.Button(right_actions,text="GLB" if reconstructed else "GLB prévia",style="TabsSmall.TButton",command=self.export_glb_dialog);self.export_glb_button.pack(side="left",padx=2)
        self.export_usdz_button=ttk.Button(right_actions,text="USDZ",style="TabsSmall.TButton",state="disabled");self.export_usdz_button.pack(side="left",padx=2)
        self.save_button=ttk.Button(right_actions,text="Salvar abas" if not on_return else "Salvar / próxima ›",style="WPrimary.TButton",command=self.next_stage if on_return else self.save);self.save_button.pack(side="left",padx=(3,0))
        self.status=tk.StringVar(value="Edição separada da fonte • PDF plano • USDZ sem exportador homologado")
        ttk.Label(footer,textvariable=self.status,style="TabsSub.TLabel").pack(fill="x",pady=(3,0))
        body=ttk.Frame(host);body.pack(fill="both",expand=True)
        outer=ttk.Frame(body,padding=(8,6),width=446,style="TabsCard.TFrame");outer.pack(side="right",fill="y",padx=(7,0));outer.pack_propagate(False)
        self.inspector=outer
        # Main viewport is broad; its controls and inspector scroll independently.
        leftbox=ttk.Frame(body,style="TabsCard.TFrame",padding=(9,6));leftbox.pack(side="left",fill="both",expand=True)
        titlebar=ttk.Frame(leftbox,style="TabsInner.TFrame");titlebar.pack(fill="x")
        ttk.Label(titlebar,text="ESTÚDIO DE VISUALIZAÇÃO 3D",style="TabsTitle.TLabel").pack(side="left")
        ttk.Label(titlebar,text=page_label or str(store.page),style="TabsSub.TLabel").pack(side="right")
        self.caption=tk.StringVar(value="Texturas reconstruídas verificadas" if reconstructed else "PRÉVIA • fotografias de origem / abas autorais")
        ttk.Label(leftbox,textvariable=self.caption,style="TabsSub.TLabel").pack(anchor="w",pady=(0,4))
        ttk.Separator(leftbox).pack(fill="x",pady=(0,4))
        tools=ttk.Frame(leftbox,style="TabsInner.TFrame");tools.pack(fill="x")
        for name,code in (("Frente","Frente"),("Lado/Lombada","Lado"),("Topo","Topo"),("Perspectiva 3D","Obliqua")):
            ttk.Button(tools,text=name,style="TabsSmall.TButton",command=lambda n=code:self.preset(n)).pack(side="left",padx=1)
        ttk.Button(tools,text="−",style="TabsSmall.TButton",width=3,command=lambda:self.zoom(.9)).pack(side="right",padx=1)
        ttk.Button(tools,text="+",style="TabsSmall.TButton",width=3,command=lambda:self.zoom(1.1)).pack(side="right",padx=1)
        ttk.Button(tools,text="Enquadrar",style="TabsSmall.TButton",command=self.fit).pack(side="right",padx=1)
        modes=ttk.Frame(leftbox,style="TabsInner.TFrame");modes.pack(fill="x",pady=(3,0))
        for text,mode in (("Órbita","orbit"),("Pan","pan")):
            ttk.Radiobutton(modes,text=text,value=mode,variable=self.mouse_mode,style="TabsChoice.TRadiobutton").pack(side="left",padx=3)
        ttk.Label(modes,text="Zoom pela roda • clique para interagir com a aba",style="TabsSub.TLabel").pack(side="left",padx=4)
        if on_return:ttk.Button(modes,text="Voltar à reconstrução",style="TabsSmall.TButton",command=self.return_view).pack(side="right")
        self.canvas=tk.Canvas(leftbox,bg="#E8EFF5",highlightthickness=0);self.canvas.pack(fill="both",expand=True,pady=(4,0))
        self.canvas.bind("<Configure>",lambda _:self.draw_later())
        self.canvas.bind("<ButtonPress-1>",lambda e:self.grab(e,self.mouse_mode.get()))
        self.canvas.bind("<B1-Motion>",self.motion);self.canvas.bind("<ButtonRelease-1>",self.release)
        self.canvas.bind("<ButtonPress-3>",lambda e:self.grab(e,"pan"));self.canvas.bind("<B3-Motion>",self.motion);self.canvas.bind("<ButtonRelease-3>",self.release)
        self.canvas.bind("<MouseWheel>",lambda e:self.zoom(1.1 if e.delta>0 else .9))
        self.canvas.bind("<Button-4>",lambda e:self.zoom(1.1));self.canvas.bind("<Button-5>",lambda e:self.zoom(.9))
        # Right panel: real format cards, selected-page row, compact properties.
        # Pin the heading and edit actions; all remaining properties are
        # reachable at reduced window height using the local scrollbar.
        ttk.Label(outer,text="ESTÚDIO 3D CRIATIVO",style="TabsTitle.TLabel").pack(anchor="w")
        ttk.Label(outer,text="Configuração de pop-ups, encadernação e arte",style="TabsSub.TLabel").pack(anchor="w",pady=(0,3))
        ttk.Separator(outer).pack(fill="x",pady=(0,3))
        pinned=ttk.Frame(outer,style="TabsInner.TFrame");pinned.pack(side="bottom",fill="x",pady=(4,0))
        ttk.Button(pinned,text="Texto / arte / eixo…",style="TabsSmall.TButton",command=self.show_advanced).pack(side="left",fill="x",expand=True)
        self.apply_button=ttk.Button(pinned,text="Aplicar",style="WPrimary.TButton",command=self.apply);self.apply_button.pack(side="right",padx=(4,0))
        scroller=ttk.Frame(outer,style="TabsInner.TFrame");scroller.pack(fill="both",expand=True)
        self.inspector_canvas=tk.Canvas(scroller,bg="#FFFFFF",highlightthickness=0,width=1,height=1,yscrollincrement=24)
        self.inspector_scroll=ttk.Scrollbar(scroller,orient="vertical",command=self.inspector_canvas.yview)
        self.inspector_scroll.pack(side="right",fill="y")
        self.inspector_canvas.pack(side="left",fill="both",expand=True)
        self.inspector_canvas.configure(yscrollcommand=self.inspector_scroll.set)
        ins=ttk.Frame(self.inspector_canvas,style="TabsInner.TFrame")
        ins_window=self.inspector_canvas.create_window((0,0),window=ins,anchor="nw")
        ins.bind("<Configure>",lambda e:self.inspector_canvas.configure(scrollregion=self.inspector_canvas.bbox("all")))
        self.inspector_canvas.bind("<Configure>",lambda e:self.inspector_canvas.itemconfigure(ins_window,width=e.width))
        ttk.Label(ins,text="Formato tridimensional",style="TabsTitle.TLabel").pack(anchor="w")
        formats=ttk.Frame(ins,style="TabsInner.TFrame");formats.pack(fill="x",pady=(1,3));formats.columnconfigure((0,1,2),weight=1,uniform="bookformat")
        self.format_buttons={};self.format_icons=[]
        for i,(binding,label) in enumerate(zip(BINDINGS,("Encadernado","Espiral","Livro com abas 3D"))):
            icon=self.binding_icon(binding);self.format_icons.append(icon)
            b=ttk.Button(formats,text=label,image=icon,compound="top",style="TabsFormatActive.TButton" if self.binding==binding else "TabsFormat.TButton",command=lambda k=binding:self.choose_binding(k))
            b.grid(row=0,column=i,sticky="nsew",padx=2,ipady=1);self.format_buttons[binding]=b
        pg=ttk.Frame(ins,style="TabsInner.TFrame");pg.pack(fill="x",pady=(0,3))
        ttk.Label(pg,text="Fólio (páginas)",style="TabsField.TLabel").pack(side="left")
        self.page_combo=ttk.Combobox(pg,state="readonly",style="TabsCombo.TCombobox",values=page_choices or [page_label or str(store.page)])
        self.page_combo.pack(side="left",fill="x",expand=True,padx=5);self.page_combo.current(page_index if page_choices else 0)
        if on_select_page:
            def select_page(e=None):
                selected=self.page_combo.current()
                if self.can_leave():on_select_page(selected)
                else:self.page_combo.current(page_index)
            self.page_combo.bind("<<ComboboxSelected>>",select_page)
        if on_navigate:
            ttk.Button(pg,text="‹",width=3,style="TabsSmall.TButton",command=lambda:self.navigate(-1)).pack(side="left")
            ttk.Button(pg,text="›",width=3,style="TabsSmall.TButton",command=lambda:self.navigate(1)).pack(side="left",padx=(3,0))
        ttk.Separator(ins).pack(fill="x",pady=2)
        ttk.Label(ins,text="Propriedades da aba selecionada",style="TabsTitle.TLabel").pack(anchor="w",pady=(0,2))
        self.vars={k:tk.StringVar() for k in ("name","parent","pos","dim","shape","hinge","axis_deg","pivot","direction","opening","text_angle","thickness","material","color","ink")}
        self.widgets={}
        def label(parent,text):return ttk.Label(parent,text=text,style="TabsField.TLabel")
        def row():
            f=ttk.Frame(ins,style="TabsInner.TFrame");f.pack(fill="x",pady=1);return f
        def combo(parent,key,values,width=12):
            w=ttk.Combobox(parent,textvariable=self.vars[key],values=values,state="readonly",width=width,style="TabsCombo.TCombobox")
            self.widgets[key]=w;return w
        def entry(parent,key,width=10):
            w=ttk.Entry(parent,textvariable=self.vars[key],width=width,style="TabsEntry.TEntry");self.widgets[key]=w;return w
        r=row();label(r,"Aba selecionada").pack(side="left")
        self.chooser=ttk.Combobox(r,state="readonly",width=13,style="TabsCombo.TCombobox",values=[]);self.chooser.pack(side="left",fill="x",expand=True,padx=4);self.chooser.bind("<<ComboboxSelected>>",self.select_combo)
        ttk.Button(r,text="+ Adicionar",style="TabsSmall.TButton",command=self.add).pack(side="right")
        r=row();label(r,"Aba pai").pack(side="left")
        self.parent_combo=combo(r,"parent",[],13);self.parent_combo.pack(side="left",fill="x",expand=True,padx=4)
        ttk.Button(r,text="Duplicar",style="TabsSmall.TButton",command=self.duplicate).pack(side="right")
        def pair(r,key,title):
            label(r,title).pack(side="left",padx=(0,2))
            pair=[tk.StringVar(),tk.StringVar()];self.pair_vars[key]=pair
            for i,v in enumerate(pair):
                w=ttk.Entry(r,textvariable=v,width=5,style="TabsEntry.TEntry");w.pack(side="left",fill="x",expand=True,padx=(0,2))
                def change(*_,key=key):
                    if not self._loading:self.vars[key].set(", ".join(p.get() for p in self.pair_vars[key]))
                v.trace_add("write",change)
        r=row();pair(r,"pos","X / Y (%)");pair(r,"dim","L / A (%)")
        r=row();label(r,"Eixo").pack(side="left");combo(r,"hinge",HINGES,9).pack(side="left",fill="x",expand=True,padx=(3,5))
        label(r,"Direção").pack(side="left");combo(r,"direction",["1","-1"],3).pack(side="left",padx=3)
        label(r,"Forma").pack(side="left");combo(r,"shape",["Retangular","Triangular","Circular"],9).pack(side="left",fill="x",expand=True,padx=(3,0))
        self.angle_slider=tk.DoubleVar(value=0.);self.text_slider=tk.DoubleVar(value=0.)
        r=row();label(r,"Ângulo de abertura").pack(side="left")
        a=ttk.Scale(r,from_=0,to=180,variable=self.angle_slider,command=lambda val:self.adjust_slider("opening",val),length=90);a.pack(side="left",fill="x",expand=True,padx=4);a.bind("<ButtonRelease-1>",lambda e:self.apply())
        entry(r,"opening",9).pack(side="right");label(r,"° / máx.").pack(side="right",padx=3)
        r=row();label(r,"Rotação do texto").pack(side="left")
        rot=ttk.Scale(r,from_=-180,to=180,variable=self.text_slider,command=lambda val:self.adjust_slider("text_angle",val),length=90);rot.pack(side="left",fill="x",expand=True,padx=3);rot.bind("<ButtonRelease-1>",lambda e:self.apply())
        entry(r,"text_angle",6).pack(side="right");label(r,"°").pack(side="right")
        r=row();label(r,"Material").pack(side="left");combo(r,"material",["Papel texturizado","Papel liso","Cartolina"],14).pack(side="left",fill="x",expand=True,padx=3)
        label(r,"Cor").pack(side="left");entry(r,"color",8).pack(side="left",padx=(3,1))
        ttk.Button(r,text="...",width=3,style="TabsSmall.TButton",command=lambda:self.pick(colorchooser.askcolor(parent=ins)[1] or "")).pack(side="right")
        # Two distinct swatch groups. Physical palette is sampled; highlight
        # colors only change the authored ink, never the original image.
        r=row();palette_left=ttk.Frame(r,style="TabsInner.TFrame");palette_left.pack(side="left",fill="x",expand=True)
        palette_right=ttk.Frame(r,style="TabsInner.TFrame");palette_right.pack(side="right",fill="x",expand=True,padx=(8,0))
        label(palette_left,"Paleta extraída").pack(anchor="w")
        label(palette_right,"Cores de destaque").pack(anchor="w")
        pl=ttk.Frame(palette_left,style="TabsInner.TFrame");pl.pack(fill="x")
        pr=ttk.Frame(palette_right,style="TabsInner.TFrame");pr.pack(fill="x")
        self.palette=sample_palette(palette_source if palette_source is not None else self.right,5)
        self.palette_target=tk.StringVar(value="Papel")
        self.palette_buttons=[]
        for color,share in self.palette:
            b=tk.Button(pl,bg=color,activebackground=color,relief="flat",width=2,height=1,command=lambda c=color:self.pick(c))
            b.pack(side="left",fill="x",expand=True,padx=2,pady=1);self.palette_buttons.append(b)
        self.highlight_buttons=[]
        for color in ("#FF3CA5","#2AD94C","#F8D12A","#2DD6E2"):
            b=tk.Button(pr,bg=color,activebackground=color,relief="flat",width=2,height=1,command=lambda c=color:self.highlight(c))
            b.pack(side="left",fill="x",expand=True,padx=2,pady=1);self.highlight_buttons.append(b)
        self.visible=tk.BooleanVar(value=True);self.neon=tk.BooleanVar(value=False)
        r=row()
        ttk.Checkbutton(r,text="Neon",variable=self.neon,style="TabsCheck.TCheckbutton",command=self.apply).pack(side="left")
        ttk.Checkbutton(r,text="Sombras",variable=self.shadow,style="TabsCheck.TCheckbutton",command=self.draw_later).pack(side="left",padx=3)
        label(r,"Esp. virtual").pack(side="left");entry(r,"thickness",7).pack(side="left",padx=3)
        ttk.Checkbutton(r,text="Visível",variable=self.visible,style="TabsCheck.TCheckbutton",command=self.apply).pack(side="right")
        r=row()
        self.collision=tk.StringVar(value="Encaixe não verificado")
        self.collision_button=ttk.Button(r,text="Verificar encaixe",style="TabsSmall.TButton",command=self.check_overlap);self.collision_button.pack(side="left")
        self.collision_chip=ttk.Label(r,text="—",style="TabsSub.TLabel",width=10);self.collision_chip.pack(side="left",padx=3)
        ttk.Combobox(r,textvariable=self.interactivity,values=["Selecionar","Abrir / fechar"],state="readonly",width=13,style="TabsCombo.TCombobox").pack(side="right")
        ttk.Label(ins,text="Envoltórias virtuais • não certifica folgas físicas",style="TabsSub.TLabel").pack(anchor="w",pady=(0,2))
        # Wheel over the inspector only, without intercepting viewport orbit
        # or popup controls. Keyboard focus also brings clipped fields to view.
        def inspect_wheel(e):
            if getattr(e,"num",None) in (4,5):steps=-1 if e.num==4 else 1
            else:
                delta=getattr(e,"delta",0);steps=-int(delta/120) if abs(delta)>=120 else (-1 if delta>0 else 1 if delta<0 else 0)
            self.inspector_canvas.yview_scroll(steps,"units");return "break"
        def inspect_focus(e):
            self.inspector_canvas.update_idletasks()
            offset=e.widget.winfo_rooty()-ins.winfo_rooty()
            view_top=self.inspector_canvas.canvasy(0);view_h=self.inspector_canvas.winfo_height()
            full=max(1,ins.winfo_height());bottom=offset+e.widget.winfo_height()
            if offset<view_top:self.inspector_canvas.yview_moveto(max(0,offset-4)/full)
            elif bottom>view_top+view_h:self.inspector_canvas.yview_moveto(max(0,bottom-view_h+4)/full)
        def bind_scroll(w):
            for sequence in ("<MouseWheel>","<Button-4>","<Button-5>"):w.bind(sequence,inspect_wheel,add="+")
            w.bind("<FocusIn>",inspect_focus,add="+")
            for child in w.winfo_children():bind_scroll(child)
        bind_scroll(ins);self.inspector_canvas.bind("<MouseWheel>",inspect_wheel,add="+")
        self.inspector_canvas.bind("<Button-4>",inspect_wheel,add="+");self.inspector_canvas.bind("<Button-5>",inspect_wheel,add="+")
        top=parent.winfo_toplevel();adv=tk.Toplevel(top);adv.withdraw();adv.title("Edição detalhada da aba");adv.transient(top);adv.geometry("520x580")
        adv.protocol("WM_DELETE_WINDOW",adv.withdraw);self.advanced=adv
        af=ttk.Frame(adv,padding=10);af.pack(fill="both",expand=True)
        ttk.Label(af,text="Texto, arte e eixo personalizado",style="WHead.TLabel").pack(anchor="w")
        for title,key in (("Nome da aba","name"),("Eixo personalizado (°)","axis_deg"),("Pivô X / Y (%)","pivot"),("Cor do texto","ink")):
            rr=ttk.Frame(af);rr.pack(fill="x",pady=3);ttk.Label(rr,text=title).pack(side="left");entry(rr,key,18).pack(side="right",fill="x",expand=True,padx=5)
        facebar=ttk.Frame(af);facebar.pack(fill="x",pady=3);self.face=tk.StringVar(value="Frente")
        for txt in ("Frente","Verso"):ttk.Radiobutton(facebar,text=txt,variable=self.face,value=txt,command=self.switch_face).pack(side="left")
        self.text=tk.Text(af,height=7,wrap="word",font=("Segoe UI",10));self.text.pack(fill="both",expand=True)
        ar=ttk.Frame(af);ar.pack(fill="x",pady=3)
        ttk.Button(ar,text="Importar desenho",command=self.import_asset).pack(side="left",fill="x",expand=True)
        ttk.Button(ar,text="Recorte da face",command=self.crop_asset).pack(side="left",fill="x",expand=True,padx=2)
        ttk.Button(ar,text="Remover arte",command=self.clear_asset).pack(side="left",fill="x",expand=True)
        rr=ttk.Frame(af);rr.pack(fill="x",pady=3)
        ttk.Button(rr,text="Desfazer",command=lambda:self.undo(False)).pack(side="left");ttk.Button(rr,text="Refazer",command=lambda:self.undo(True)).pack(side="left",padx=3)
        ttk.Button(rr,text="Remover aba",command=self.remove).pack(side="right")
        rr=ttk.Frame(af);rr.pack(fill="x",pady=3);ttk.Label(rr,text="Aplicar paleta a:").pack(side="left")
        ttk.Combobox(rr,textvariable=self.palette_target,values=["Papel","Texto"],state="readonly",width=12).pack(side="left",padx=4)
        ttk.Button(af,text="Aplicar propriedades",style="WPrimary.TButton",command=self.apply).pack(fill="x",pady=3)
        ttk.Label(af,textvariable=self.collision,wraplength=470,style="WMuted.TLabel").pack(fill="x",pady=3)
        ttk.Button(af,text="Fechar",command=adv.withdraw).pack(fill="x")
        def close_adv(event=None):
            if event is not None and event.widget is not self.widget:return
            try:
                if adv.winfo_exists():adv.destroy()
            except tk.TclError:pass
        self.widget.bind("<Destroy>",close_adv,add="+")
        def responsive(event=None):
            # Similar panel proportion at 1200px and 1672px.
            width=max(1,body.winfo_width());wanted=max(405,min(500,int(width*.31)))
            if abs(int(outer.cget("width"))-wanted)>2:outer.configure(width=wanted)
        body.bind("<Configure>",responsive,add="+")
        for v in list(self.vars.values())+[self.neon,self.visible]:v.trace_add("write",self.form_changed)
        self.text.bind("<<Modified>>",self.text_changed)
        self.refresh();self.draw_later()

    def binding_icon(self,binding):
        from PIL import ImageTk
        im=Image.new("RGBA",(48,28),(0,0,0,0));d=ImageDraw.Draw(im)
        edge="#2B5796";fill="#EFF5FD";blue="#3D77CC"
        d.polygon([(5,4),(17,4),(23,8),(23,24),(5,20)],fill=fill,outline=edge,width=2)
        d.polygon([(25,8),(31,4),(43,4),(43,20),(25,24)],fill=fill,outline=edge,width=2)
        if binding=="Espiral":
            for y in range(7,25,5):d.arc((20,y-3,28,y+3),0,320,fill=blue,width=2)
        elif binding=="Livro com abas 3D":
            d.polygon([(15,12),(28,1),(36,5),(25,19)],fill="#D6E8FD",outline=blue,width=2)
        else:d.line((24,7,24,24),fill=edge,width=2)
        return ImageTk.PhotoImage(im,master=self.widget)

    def choose_binding(self,binding):
        if binding not in BINDINGS:return
        if self.form_dirty and not self.apply():return
        if self.binding!=binding:
            self.snapshot();self.binding=binding;self.changed()
        self.refresh_binding()

    def refresh_binding(self):
        for name,b in self.format_buttons.items():b.configure(style="TabsFormatActive.TButton" if name==self.binding else "TabsFormat.TButton")

    def adjust_slider(self,key,val):
        if self._loading or self.sliders_sync or not self.byid():return
        value=float(val)
        if key=="opening":
            try:maxangle=float(self.vars["opening"].get().split(",")[1].strip())
            except (ValueError,IndexError):maxangle=self.byid().max_angle
            value=min(value,maxangle);self.vars["opening"].set(f"{value:.1f}, {maxangle:g}")
        else:self.vars[key].set(f"{value:.1f}")

    def highlight(self,color):
        if not self.byid():return
        self.vars["ink"].set(color);self.apply()

    def show_advanced(self):
        self.advanced.deiconify();self.advanced.lift()

    def next_stage(self):
        if self.save() and self.on_return:self.on_return()

    def form_changed(self,*_):
        if not self._loading and self.byid():
            self.form_dirty=True;self.status.set("Propriedades em edição • aplicar ou salvar")
    def text_changed(self,e=None):
        if self.text.edit_modified():
            self.text.edit_modified(False);self.form_changed()
    def switch_face(self):
        target=self.face.get();self.face.set(self.current_face)
        if self.form_dirty and not self.apply():return
        self.current_face=target;self.face.set(target);self.refresh()

    def error(self,exc):
        self.errors.append(str(exc))
        self.status.set(str(exc))

    def snapshot(self):
        self.history.append((copy.deepcopy(self.flaps),self.selected,self.dirty,self.binding));self.history=self.history[-40:];self.future=[]

    def undo(self,redo=False):
        if self.form_dirty and not self.apply():return
        source,target=(self.future,self.history) if redo else (self.history,self.future)
        if not source:return
        target.append((copy.deepcopy(self.flaps),self.selected,self.dirty,self.binding))
        self.flaps,self.selected,_,self.binding=source.pop();self.dirty=True;self.refresh();self.refresh_binding();self.draw_later()

    def changed(self):
        self.dirty=True;self.status.set("Rascunho de abas • salve para preservar a revisão");self.refresh();self.draw_later()

    def byid(self):
        return next((f for f in self.flaps if f.ident==self.selected),None)

    def select_combo(self,e=None):
        i=self.chooser.current()
        if 0<=i<len(self.flaps):
            ident=self.flaps[i].ident
            if self.form_dirty and not self.apply():return
            self.selected=ident;self.refresh();self.draw_later()

    def refresh(self):
        self._loading=True
        try:
            self.chooser.configure(values=[f"{i+1:02d} · {f.name}" for i,f in enumerate(self.flaps)])
            f=self.byid()
            if not f:
                self.chooser.set("");self.parent_combo.configure(values=["Face do livro"]);self.parent_combo.set("Face do livro")
                for v in self.vars.values():v.set("")
                for vv in self.pair_vars.values():
                    for v in vv:v.set("")
                self.angle_slider.set(0.);self.text_slider.set(0.)
                self.text.delete("1.0","end");return
            self.chooser.current(self.flaps.index(f))
            self.parent_choices={"Face do livro":""}
            for x in self.flaps:
                if x.ident!=f.ident:self.parent_choices[f"{x.name} [{x.ident[:8]}]"]=x.ident
            self.parent_combo.configure(values=list(self.parent_choices))
            self.vars["parent"].set(next((k for k,v in self.parent_choices.items() if v==f.parent),"Face do livro"))
            for k in ("name","hinge","shape","axis_deg","thickness","material","color"):
                self.vars[k].set(getattr(f,k))
            self.vars["text_angle"].set(f.text_angle if self.face.get()=="Frente" else f.back_text_angle);self.vars["ink"].set(f.ink if self.face.get()=="Frente" else f.back_ink)
            self.vars["direction"].set(str(int(f.direction)))
            self.vars["pos"].set(f"{f.x*100:g}, {f.y*100:g}");self.vars["dim"].set(f"{f.w*100:g}, {f.h*100:g}")
            for k,values in (("pos",(f.x*100,f.y*100)),("dim",(f.w*100,f.h*100))):
                for v,value in zip(self.pair_vars[k],values):v.set(f"{value:g}")
            self.angle_slider.set(f.angle);self.text_slider.set(f.text_angle if self.face.get()=="Frente" else f.back_text_angle)
            self.vars["pivot"].set(f"{f.pivot_x*100:g}, {f.pivot_y*100:g}");self.vars["opening"].set(f"{f.angle:g}, {f.max_angle:g}")
            self.visible.set(f.visible);self.neon.set(f.neon);self.text.delete("1.0","end");self.text.insert("1.0",f.text if self.face.get()=="Frente" else f.back_text)
        finally:self.text.edit_modified(False);self.form_dirty=False;self._loading=False

    def add(self):
        if self.form_dirty and not self.apply():return
        try:
            self.snapshot();parent=self.selected if self.byid() else ""
            f=Flap(uuid.uuid4().hex,"Aba "+str(len(self.flaps)+1),parent=parent,hinge="Topo",
                   x=.10,y=.16,w=.65,h=.34,angle=50)
            result=self.flaps+[f];validate(result);self.flaps=result;self.selected=f.ident;self.changed()
        except ValueError as e:self.error(e)

    def duplicate(self):
        if self.form_dirty and not self.apply():return
        f=self.byid()
        if not f:return
        try:
            self.snapshot();x=copy.deepcopy(f);x.ident=uuid.uuid4().hex;x.name=f.name+" cópia";x.x=min(2.,x.x+.06);x.y=min(2.,x.y+.04)
            result=self.flaps+[x];validate(result);self.flaps=result;self.selected=x.ident;self.changed()
        except ValueError as e:self.error(e)

    def remove(self):
        if self.form_dirty and not self.apply():return
        f=self.byid()
        if not f:return
        if any(x.parent==f.ident for x in self.flaps):
            self.error(ValueError("Mova ou remova as abas filhas antes de excluir a aba pai."));return
        self.snapshot();self.flaps=[x for x in self.flaps if x.ident!=f.ident];self.selected=self.flaps[0].ident if self.flaps else "";self.changed()

    def _pair(self,key,div=1.):
        values=[float(x.strip())/div for x in self.vars[key].get().split(",")]
        if len(values)!=2:raise ValueError("Informe dois valores separados por vírgula")
        return values

    def apply(self):
        f=self.byid()
        if not f:return True
        try:
            x=copy.deepcopy(f)
            for k in ("name","hinge","shape","material","color"):setattr(x,k,self.vars[k].get())
            x.parent=self.parent_choices.get(self.vars["parent"].get(),"")
            x.x,x.y=self._pair("pos",100);x.w,x.h=self._pair("dim",100)
            x.pivot_x,x.pivot_y=self._pair("pivot",100);x.angle,x.max_angle=self._pair("opening")
            for k in ("axis_deg","direction","thickness"):setattr(x,k,float(self.vars[k].get()))
            prefix="" if self.face.get()=="Frente" else "back_"
            setattr(x,prefix+"ink",self.vars["ink"].get());setattr(x,prefix+"text",self.text.get("1.0","end-1c"));setattr(x,prefix+"text_angle",float(self.vars["text_angle"].get()))
            x.visible=self.visible.get();x.neon=self.neon.get()
            x.validate()
            result=[x if q.ident==x.ident else q for q in self.flaps];validate(result)
            self.snapshot();self.flaps=result;self.changed();return True
        except (ValueError,TypeError) as e:self.error(e);return False

    def pick(self,color):
        if not color:return
        if not self.byid():return
        key="color" if self.palette_target.get()=="Papel" else "ink"
        self.vars[key].set(color)
        self.apply()

    def import_asset(self):
        from tkinter import filedialog
        if self.form_dirty and not self.apply():return
        f=self.byid()
        if not f:return
        path=filedialog.askopenfilename(parent=self.parent,title="Escolher desenho da aba",filetypes=[("Imagens","*.png *.jpg *.jpeg *.webp"),("Todos","*.*")])
        if not path:return
        try:
            with Image.open(path) as im:digest=self.store.add_asset(im)
            self.snapshot();setattr(f,"asset" if self.face.get()=="Frente" else "back_asset",digest);self.changed()
        except (OSError,ValueError) as e:self.error(e)

    def crop_asset(self):
        if self.form_dirty and not self.apply():return
        f=self.byid()
        if not f:return
        if f.parent:
            self.error(ValueError("Para recorte direto, selecione uma aba ligada à face; abas filhas aceitam arte importada."));return
        try:
            w,h=self.right.size
            x0=max(0,round(f.x*w));x1=min(w,round((f.x+f.w)*w));y0=max(0,round((1-f.y-f.h)*h));y1=min(h,round((1-f.y)*h))
            if x1<=x0 or y1<=y0:raise ValueError("A área não intersecta a face original")
            digest=self.store.add_asset(self.right.crop((x0,y0,x1,y1)));self.snapshot();setattr(f,"asset" if self.face.get()=="Frente" else "back_asset",digest);self.changed()
        except (ValueError,OSError) as e:self.error(e)

    def clear_asset(self):
        if self.form_dirty and not self.apply():return
        if self.byid():self.snapshot();setattr(self.byid(),"asset" if self.face.get()=="Frente" else "back_asset","");self.changed()

    def set_scale(self,v):
        self.global_scale=float(v);self.scale_label.configure(text=f"{self.global_scale*100:.0f}%");self.draw_later()

    def animate(self,target):
        import time
        if self.anim is not None:
            try:self.widget.after_cancel(self.anim)
            except self.tk.TclError:pass
        begin=self.global_scale;started=time.monotonic()
        def step():
            if not self.widget.winfo_exists():return
            fraction=min(1.,(time.monotonic()-started)/.75)
            val=begin+(target-begin)*fraction;self.scale.set(val);self.set_scale(val)
            self.anim=self.widget.after(80,step) if fraction<1. else None
        step()

    def preset(self,name):self.camera.preset(name);self.auto_fit=True;self.draw_later()
    def fit(self):
        self.auto_fit=True;self.draw_later()

    def zoom(self,scale):
        self.auto_fit=False;self.camera.zoom=max(.2,min(2.8,self.camera.zoom*scale));self.draw_later()

    def grab(self,e,mode):self.drag=(e.x,e.y,e.x,e.y,mode)
    def motion(self,e):
        if not self.drag:return
        self.auto_fit=False
        x,y,x0,y0,mode=self.drag;self.drag=(e.x,e.y,x0,y0,mode)
        dx,dy=e.x-x,e.y-y
        if mode=="orbit":
            self.camera.yaw=(self.camera.yaw+dx*.50)%360;self.camera.pitch=max(-82,min(82,self.camera.pitch+dy*.44))
        else:
            cw=max(1,self.canvas.winfo_width());ch=max(1,self.canvas.winfo_height())
            rx,ry=self.display_size;px,py=self.camera.pan
            self.camera.pan=(px+dx*rx/cw,py+dy*ry/ch)
        self.draw_later()

    def release(self,e):
        if not self.drag:return
        _,_,x0,y0,mode=self.drag;self.drag=None
        if abs(e.x-x0)+abs(e.y-y0)<4 and self.hitmap is not None:
            h,w=self.hitmap.shape;cw=max(1,self.canvas.winfo_width());ch=max(1,self.canvas.winfo_height())
            x=min(w-1,max(0,int(e.x*w/cw)));y=min(h-1,max(0,int(e.y*h/ch)));i=int(self.hitmap[y,x])
            if 0<=i<len(self.last_ids):
                ident=self.last_ids[i]
                if ident.startswith("left:"):
                    self.status.set("Aba da face anterior: clique Anterior para editá-la.")
                else:
                    if self.form_dirty and not self.apply():return
                    self.selected=ident;self.refresh()
                    if self.interactivity.get()=="Abrir / fechar" and self.byid():
                        f=self.byid();self.snapshot();f.angle=0. if f.angle>1 else f.max_angle;self.changed()
                    else:self.draw_later()

    def draw_later(self):
        if self.queue is not None:
            try:self.widget.after_cancel(self.queue)
            except self.tk.TclError:pass
        self.queue=self.widget.after(80,self.draw)

    def draw(self):
        self.queue=None
        if not self.canvas.winfo_exists():return
        from PIL import ImageTk
        try:
            cw=max(1,self.canvas.winfo_width());ch=max(1,self.canvas.winfo_height())
            if min(cw,ch)<30:return
            ratio=min(1.,(660 if self.anim is not None else 1100)/cw,(460 if self.anim is not None else 780)/ch);w=max(300,int(cw*ratio));h=max(240,int(ch*ratio));self.display_size=(w,h)
            if self.auto_fit:
                fit_camera(self.camera,w,h,self.flaps,self.left_flaps,self.global_scale);self.auto_fit=False
            im,ids,labels,_=render_scene(self.camera,w,h,self.flaps,self.left,self.right,self.store.image,self.selected,scale=self.global_scale,left_flaps=self.left_flaps,left_loader=self.left_store.image if self.left_store else None,binding=self.binding,shadows=self.shadow.get())
            self.hitmap=ids;self.last_ids=labels
            self.photo=ImageTk.PhotoImage(im.resize((cw,ch),Image.Resampling.LANCZOS),master=self.canvas)
            self.canvas.delete("all");self.canvas.create_image(0,0,anchor="nw",image=self.photo)
        except (ValueError,OSError,self.tk.TclError) as e:self.error(e)

    def check_overlap(self):
        try:
            poses=build_layout(self.flaps,root_angle_scale=self.global_scale);left=build_layout(self.left_flaps,"left",self.global_scale);all_poses=poses|{"left:"+k:v for k,v in left.items()};pairs=overlap_pairs(all_poses);names={f.ident:f.name for f in self.flaps+self.left_flaps}
            detail="; ".join(names[a]+" × "+names[b] for a,b in pairs[:5])
            self.collision.set(f"{len(pairs)} sobreposição(ões) entre envoltórias retangulares virtuais."+(" "+detail if detail else "")+" Não certifica dobradiças do papel, folgas físicas ou dinâmica.")
            self.collision_chip.configure(text=f"{len(pairs)} conflitos" if pairs else "Sem conflito")
            self.status.set(f"Encaixe virtual: {len(pairs)} sobreposição(ões). Não certifica a física.")
            return pairs
        except ValueError as e:self.error(e)

    def verify_source(self):
        if self.source_check is not None and not self.source_check():raise ValueError("Fonte da abertura alterada; reabra o projeto antes de salvar ou exportar.")
    def save(self):
        if self.form_dirty and not self.apply():return False
        try:
            self.verify_source();result=self.store.save(self.flaps,self.binding);self.dirty=False
            self.status.set(f"{result['flaps']} abas • revisão {result['sha256'][:10]}")
            return True
        except (ValueError,OSError) as e:self.error(e);return False

    def can_leave(self):
        if not self.dirty and not self.form_dirty:return True
        from tkinter import messagebox
        choice=messagebox.askyesnocancel("Abas","Salvar a revisão de abas antes de sair?",parent=self.parent)
        if choice is None:return False
        if choice:return self.save()
        self.dirty=False;self.form_dirty=False;return True

    def navigate(self,delta):
        if self.can_leave() and self.on_navigate:self.on_navigate(delta)
    def return_view(self):
        if self.can_leave() and self.on_return:self.on_return()

    def export_glb_dialog(self):
        if self.form_dirty and not self.apply():return
        from tkinter import filedialog
        path=filedialog.asksaveasfilename(parent=self.parent,title="Exportar abertura selecionada (GLB)",defaultextension=".glb",filetypes=[("GLB","*.glb")])
        if not path:return
        try:
            self.verify_source();result=export_glb(path,self.flaps,self.left,self.right,self.store.image,self.store.source_sha,self.store.page,self.reconstructed,left_flaps=self.left_flaps,left_loader=self.left_store.image if self.left_store else None,left_source_sha=self.left_store.source_sha if self.left_store else "",left_page=self.left_store.page if self.left_store else "",binding=self.binding)
            self.status.set(f"GLB • {result['hinge_channels']} articulações animadas • {result['sha256'][:10]}")
        except (OSError,ValueError) as e:self.error(e)

    def export_pdf_dialog(self):
        if self.form_dirty and not self.apply():return
        from tkinter import filedialog
        path=filedialog.asksaveasfilename(parent=self.parent,title="Exportar PDF plano + fichas de abas",defaultextension=".pdf",filetypes=[("PDF","*.pdf")])
        if not path:return
        try:
            self.verify_source();result=export_pdf(path,self.flaps,self.left,self.right,self.store.image,self.store.source_sha,self.store.page,self.reconstructed,left_flaps=self.left_flaps,left_loader=self.left_store.image if self.left_store else None,left_source_sha=self.left_store.source_sha if self.left_store else "",left_page=self.left_store.page if self.left_store else "",binding=self.binding)
            self.status.set(f"PDF plano • {result['pages']} páginas • {result['sha256'][:10]}")
        except (OSError,ValueError) as e:self.error(e)


def open_tabs_popup(parent,store,left,right,title="Livro com abas 3D"):
    """Independent entry point for authored book pages."""
    import tkinter as tk
    win=tk.Toplevel(parent);win.title(title);win.geometry("1280x770");win.minsize(1000,660)
    panel=TabStudio(win,store,left,right,title=title)
    def close():
        if panel.can_leave():win.destroy()
    win.protocol("WM_DELETE_WINDOW",close)
    return panel


class R21Tabs:
    """Workspace integration: route code 'tabs3d' -> r21_tabs_studio."""
    def r21_tabs_studio(self,index=None):
        if not self.proj or not self.rows:
            return
        if not self.safe_leave():return
        from .r19_book3d import BookScene,BookReview
        from .projeto_revisao import digest
        if index is None:index=getattr(self,"book_index",0)
        index=max(0,min(len(self.rows)-1,int(index)))
        row=self.rows[index];source,raw=self.r9_open_image(row)
        if digest(source["path"])!=source["sha"]:raise ValueError("Origem alterada")
        store=TabStore(self.app.lab.base.parent,self.proj.namespace,row["id"],source["sha"])
        review=BookReview(self)
        reconstructed=True
        try:right,_=review.page_seal(row,True)
        except (OSError,ValueError,KeyError,TypeError):right=raw;reconstructed=False
        left_store=None;left_source=None
        if index>0:
            left_row=self.rows[index-1];left_source,left_raw=self.r9_open_image(left_row)
            if digest(left_source["path"])!=left_source["sha"]:raise ValueError("Face anterior alterada")
            left_store=TabStore(self.app.lab.base.parent,self.proj.namespace,left_row["id"],left_source["sha"])
            try:left,_=review.page_seal(left_row,True)
            except (OSError,ValueError,KeyError,TypeError):left=left_raw;reconstructed=False
        else:left=Image.new("RGB",right.size,"#F5EEDB")
        self.book_stop();self.book_index=index
        self.r21_next_code="tabs3d"
        content=self.shell("Livro 3D & Cursiva — Estúdio de abas",getattr(self,"active","01"))
        self.current_view="tabs3d";self.tabs21_panel=TabStudio(content,store,left,right,reconstructed=reconstructed,
            title="Livro com abas 3D",on_return=lambda:self.r21_action("book3d"),
            on_navigate=lambda d:self.r21_tabs_studio(index+d),page_label=f"Face {index+1}/{len(self.rows)} · {row.get('name',row['id'])}",
            camera=BookScene(),left_store=left_store,palette_source=raw,source_check=lambda:digest(source["path"])==source["sha"] and (left_source is None or digest(left_source["path"])==left_source["sha"]),page_choices=[f"{i+1:03d} · {r.get('name',r['id'])}" for i,r in enumerate(self.rows)],page_index=index,on_select_page=lambda n:self.r21_tabs_studio(n))

    def r21_tabs_can_leave(self):
        panel=getattr(self,"tabs21_panel",None)
        return panel is None or not panel.widget.winfo_exists() or panel.can_leave()
