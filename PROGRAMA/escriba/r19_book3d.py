"""R19: book geometry, explicit page/book review seals and reconstructed-only PDF."""
import json,math,hashlib,datetime,time,io,struct
from pathlib import Path
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
import numpy as np
import cv2
from PIL import Image,ImageDraw,ImageTk,ImageFilter
from .projeto_revisao import digest,validbox
from .r17_group_crops import group_crop
from .r18_digitization import GroupStore,stable,atomic,jsonbytes,occurrences,intervals
from .r18_reconstruction import reconstruct_page,export_book,paper_palette
BG='#eef2f8';MUTED='#68758b';BLUE='#2960db';TEXT='#182336'

class BookReview:
    """Seals are explicit actions and expire on any relevant source/inventory/revision change."""
    def __init__(self,workspace):
        self.w=workspace;self.project=workspace.proj.namespace;self.base=workspace.app.lab.base.parent/'DIGITALIZACAO_GRUPOS';self.root=workspace.app.lab.base.parent/'LIVRO3D_REVISAO'/stable(self.project)
    def rows(self):
        return list(self.w.rows)
    def inventory(self):
        rows=self.rows();items=[{'page':r['id'],'sha':self.w.proj.page(r)['sha']} for r in rows]
        if not items or len(set(x['page'] for x in items))!=len(items):raise ValueError('Inventario vazio ou duplicado')
        if any(not isinstance(x['sha'],str) or len(x['sha'])!=64 for x in items):raise ValueError('Origem ainda nao indexada')
        return items
    def groups(self,row,source):
        groups=[];book=getattr(self.w.proj,'book',None)
        if book and 'index' in row:
            face=book.faces[row['index']]
            for line in book.linhas.get(face['id'],[]):
                if line.get('captura','').split(':')[1:2]==[source['sha']] and validbox(line.get('faixa')):groups.append({'id':line['id'],'box':line['faixa'],'type':'Texto'})
        from .r19_trace import resolve_regions
        groups=resolve_regions(groups,self.w.ledger.list(self.project,row['id'],source['sha']))
        if not groups or len({g['id'] for g in groups})!=len(groups):raise ValueError('Inventario de grupos vazio ou duplicado')
        return groups
    def page_material(self,row):
        source,raw=self.w.r9_open_image(row)
        if digest(source['path'])!=source['sha']:raise ValueError('Fotografia de origem alterada')
        states={};stores={};groups=self.groups(row,source)
        for nr,region in enumerate(groups,1):
            crop,origin=group_crop(raw,region);st=GroupStore(self.base,self.project,row['id'],source,region,raw.size,origin,nr);data=st.load()
            rev=st.root/'revisions'/f"{data['revision']:06d}-{hashlib.sha256(jsonbytes(data)).hexdigest()[:12]}.json"
            if not rev.is_file() or rev.read_bytes()!=jsonbytes(data):raise ValueError('Revisao de grupo sem historico imutavel')
            if not data.get('group_confirmed') or not data.get('lines_confirmed') or set(data.get('confirmed_line_partitions',[]))!=set(range(len(intervals(data['line_cuts'])))):raise ValueError('Ha grupos ou particoes pendentes')
            expected=occurrences(crop,origin,raw.size,data);ids={o['id'] for o in expected}
            if not ids or set(data['symbols'])!=ids:raise ValueError('Inventario de simbolos divergente')
            for o in expected:
                rec=data['symbols'][o['id']]
                if rec.get('confirmed') is not True or any(rec.get(k)!=o[k] for k in ('line','ordinal','local_box','page_box')) or not st.mask(rec).getbbox():raise ValueError('Mascara ou correspondencia nao conferida')
            states[st.key]=data;stores[st.key]=st
        orders=[s['group_order'] for s in states.values()]
        if len(orders)!=len(set(orders)):raise ValueError('Ordem de grupos duplicada; confira as etiquetas')
        manifest={'project':self.project,'page':row['id'],'source_sha':source['sha'],'groups':{k:stable(v) for k,v in sorted(states.items())}}
        from .r21_paper import R21Store
        chosen=R21Store(self.w.app.lab.base.parent,self.project).latest_texture(row['id'],source['sha'])
        if chosen is not None:
            manifest['texture_sha']=chosen[2]['files']['texture']['sha256']
        return raw,states,stores,manifest
    def texture_for(self,row,manifest):
        if 'texture_sha' not in manifest:return None
        from .r21_paper import R21Store
        chosen=R21Store(self.w.app.lab.base.parent,self.project).latest_texture(row['id'],manifest['source_sha'])
        if not chosen or chosen[2]['files']['texture']['sha256']!=manifest['texture_sha']:raise ValueError('Textura alterada')
        with Image.open(chosen[1]) as im:return im.convert('RGB')
    def seal_page(self,row,explicit=False):
        if explicit is not True:raise ValueError('Confirmacao humana obrigatoria')
        raw,states,stores,manifest=self.page_material(row)
        # Reconstruction itself is part of the gate: verify source / positions / mask dimensions.
        reconstruct_page(raw,states,stores,list(states),True,texture=self.texture_for(row,manifest))
        seal={'explicit_review':True,'manifest':manifest,'at':datetime.datetime.now(datetime.timezone.utc).isoformat()};data=jsonbytes(seal)
        folder=self.root/'pages'/stable(row['id']);path=folder/(stable(seal)+'.json');atomic(path,data);atomic(folder/'current.json',data)
        return manifest
    def page_seal(self,row,reconstruct=False):
        raw,states,stores,manifest=self.page_material(row);path=self.root/'pages'/stable(row['id'])/'current.json'
        saved=json.loads(path.read_text(encoding='utf8')) if path.is_file() else {}
        historical=path.parent/(stable(saved)+'.json')
        if not historical.is_file() or historical.read_bytes()!=path.read_bytes() or saved.get('explicit_review') is not True or saved.get('manifest')!=manifest:raise ValueError('Pagina sem selo ou revisao alterada')
        return (reconstruct_page(raw,states,stores,list(states),True,texture=self.texture_for(row,manifest)) if reconstruct else None),manifest
    def seal_inventory(self,explicit=False):
        if explicit is not True:raise ValueError('Confirmacao humana obrigatoria')
        items=self.inventory();seal={'explicit_review':True,'project':self.project,'ordered_pages':items,'at':datetime.datetime.now(datetime.timezone.utc).isoformat()};folder=self.root/'inventory';data=jsonbytes(seal);atomic(folder/(stable(seal)+'.json'),data);atomic(folder/'current.json',data);return seal
    def inventory_valid(self):
        try:
            p=self.root/'inventory'/'current.json';s=json.loads(p.read_text(encoding='utf8'))
            historical=p.parent/(stable(s)+'.json')
            return historical.is_file() and historical.read_bytes()==p.read_bytes() and s.get('explicit_review') is True and s.get('project')==self.project and s.get('ordered_pages')==self.inventory()
        except (OSError,ValueError,KeyError):return False
    def check(self,reconstruct=False):
        rows=self.rows();pages={};errors={}
        for row in rows:
            try:
                # Cheap initial check avoids reading an entire unreviewed photographic corpus.
                if not (self.root/'pages'/stable(row['id'])/'current.json').is_file():raise ValueError('Sem selo de pagina')
                im,receipt=self.page_seal(row,reconstruct);pages[row['id']]={'reviewed':True,'reconstructed':im,'manifest':receipt}
            except (OSError,ValueError,KeyError,TypeError) as e:errors[row['id']]=str(e)
        return pages,errors,self.inventory_valid()
    def export(self,path):
        # Re-read each seal immediately before export. Never trust a UI count.
        pages,errors,inventory=self.check(reconstruct=True)
        if errors or not inventory:raise ValueError('Livro incompleto ou inventario alterado: PDF bloqueado')
        ids=[row['id'] for row in self.rows()];receipt=export_book(pages,ids,True,path)
        return receipt|{'page_manifests':[pages[k]['manifest'] for k in ids],'physical_inventory_explicit':True}
    def export_glb(self,path,index,binding,curvature,gloss):
        pages,errors,inventory=self.check(reconstruct=True);rows=self.rows()
        if errors or not inventory:raise ValueError('Livro incompleto ou inventario alterado: GLB bloqueado')
        if not 0<=index<=len(rows) or not 0<=curvature<=.22 or not 0<=gloss<=1:raise ValueError('Cena invalida')
        blank=Image.new('RGB',(360,520),'#f4f2e8');chosen=[];ids=[]
        for i in (index-1,index):
            if 0<=i<len(rows):ident=rows[i]['id'];chosen.append(pages[ident]['reconstructed']);ids.append(ident)
            else:chosen.append(blank);ids.append(None)
        data=glb_scene(chosen[0],chosen[1],binding,curvature,gloss,ids);atomic(Path(path),data);return {'sha256':hashlib.sha256(data).hexdigest(),'scene_page_ids':ids,'scope':'selected static spread','whole_book_reviewed':True,'photo_export':False}


class BookScene:
    """Lightweight real 3D geometry with perspective and textured surface strips. No static reference image."""
    def __init__(self):self.yaw=-17.;self.pitch=-48.;self.roll=-12.;self.zoom=1.;self.pan=(0.,0.);self.binding='Espiral';self.mesh=False;self.turn=0.;self.curvature=.045;self.light=1.;self.shadow=.45;self.gloss=.16;self.last_stats={}
    def camera(self,xyz,width,height):
        xyz=np.array(xyz,float);a,b=np.radians([self.yaw,self.pitch]);ca,sa,cb,sb=np.cos(a),np.sin(a),np.cos(b),np.sin(b)
        x=xyz[...,0]*ca+xyz[...,2]*sa;z=-xyz[...,0]*sa+xyz[...,2]*ca;y=xyz[...,1]*cb-z*sb;z=xyz[...,1]*sb+z*cb
        rr=math.radians(self.roll);x,y=x*math.cos(rr)-y*math.sin(rr),x*math.sin(rr)+y*math.cos(rr)
        scale=min(width/3.1,height/2.4)*self.zoom;factor=5./np.maximum(.65,5.-z)
        return np.stack([width/2+self.pan[0]+x*scale*factor,height/2+8+self.pan[1]-y*scale*factor,z],axis=-1)
    def reset(self):self.yaw=-17.;self.pitch=-48.;self.roll=-12.;self.zoom=1.;self.pan=(0.,0.)
    def preset(self,name):
        self.pan=(0.,0.);self.zoom=1.;self.yaw,self.pitch,self.roll={'Frente':(0.,-65.,0.),'Topo':(0.,0.,0.),'Lado':(82.,12.,0.),'Obliqua':(-17.,-48.,-12.)}[name]
    def fit(self,width,height):
        width=max(300,int(width));height=max(240,int(height));self.pan=(0.,0.);self.zoom=1.
        # Conservative bounding box includes covers, loose leaves and maximal static page bow.
        world=np.array([[x,y,z] for x in (-1.29,1.29) for y in (-.90,.90) for z in (-.16,max(.03,self.curvature))]);bounds=self.camera(world,width,height);span=bounds[:,:2].max(axis=0)-bounds[:,:2].min(axis=0)
        self.zoom=max(.5,min(2.8,(width-46)/max(1,span[0]),(height-42)/max(1,span[1])));bounds=self.camera(world,width,height);center=(bounds[:,:2].max(axis=0)+bounds[:,:2].min(axis=0))/2;self.pan=(float(width/2-center[0]),float(height/2-center[1]));return self.zoom
    def render(self,width,height,left,right,turn_back=None,next_right=None,antialias=True):
        width=max(300,int(width));height=max(240,int(height));factor=1.35 if antialias and not self.turn and width*height<=1_600_000 else 1.
        oldpan=self.pan
        try:
            if factor>1:self.pan=(oldpan[0]*factor,oldpan[1]*factor)
            im=self._render_native(round(width*factor),round(height*factor),left,right,turn_back,next_right)
        finally:self.pan=oldpan
        if factor>1:im=im.resize((width,height),Image.Resampling.LANCZOS)
        self.last_stats['camera']=[self.yaw,self.pitch,self.roll,self.zoom,*self.pan];self.last_stats['antialias_scale']=factor
        return im
    def _render_native(self,width,height,left,right,turn_back=None,next_right=None):
        width=max(300,int(width));height=max(240,int(height));polys=[];lines=[];pw=1.14;ph=1.67;gap={'Espiral':.035,'Livro encadernado':.012,'Fólios soltos':.095}.get(self.binding,.012)
        def quad(x0,x1,y0,y1,z):return [(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)]
        def add(verts,color,texture=None):
            p=self.camera(verts,width,height);xyz=np.asarray(verts);normal=np.cross(xyz[1]-xyz[0],xyz[2]-xyz[0]);normal=normal/max(1e-8,float(np.linalg.norm(normal)));normal=normal if normal[2]>=0 else -normal;sun=np.array([-.35,.4,.847]);sun/=np.linalg.norm(sun);diff=max(0.,float(normal@sun));view=np.array([-.15,-.35,.924]);view/=np.linalg.norm(view);half=sun+view;half/=np.linalg.norm(half);spec=(max(0.,float(normal@half))**14)*self.gloss*.26 if texture is not None else 0.;shade=max(.35,.66+self.light*.40*diff);polys.append((float(p[:,2].mean()),p,color,texture,shade,spec))
        def edge(verts,color,line_width=1):
            p=self.camera(verts,width,height);lines.append((float(p[:,2].mean()),p,color,line_width))
        def box(x0,x1,y0,y1,z0,z1,color):
            for verts in [quad(x0,x1,y0,y1,z1),quad(x0,x1,y0,y1,z0),[(x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1)],[(x0,y1,z0),(x1,y1,z0),(x1,y1,z1),(x0,y1,z1)],[(x0,y0,z0),(x0,y1,z0),(x0,y1,z1),(x0,y0,z1)],[(x1,y0,z0),(x1,y1,z0),(x1,y1,z1),(x1,y0,z1)]]:add(verts,color)
        # Distinct binding solids and a real third format, disconnected sheets (no spine or covers).
        for sign in (-1,1):
            x0,x1=sorted((sign*gap,sign*(pw+gap)))
            if self.binding=='Fólios soltos':
                for i,z in enumerate((-.032,-.022,-.012)):
                    off=.007*(2-i)*sign;box(x0+off,x1+off,-ph/2+.006*(2-i),ph/2+.006*(2-i),z,z+.005,'#e1e1d7')
            else:
                box(x0-.035,x1+.035,-ph/2-.045,ph/2+.045,-.145,-.115,'#42647d');box(x0,x1,-ph/2,ph/2,-.115,-.014,'#e1e1d7')
                for zz in (-.095,-.075,-.055,-.035):edge([(x0,-ph/2,zz),(x1,-ph/2,zz)],'#aeb9bd');edge([(x0,ph/2,zz),(x1,ph/2,zz)],'#aeb9bd')
        def surf(im,side,angle=0.,turn=False,back=None):
            im=im.convert('RGB');N=20
            if not turn:
                sign=1 if side=='right' else -1
                for k in range(N):
                    u,v=k/N,(k+1)/N;xx=lambda t:sign*(gap+pw*(t if sign>0 else 1-t));z=lambda t:self.curvature*math.sin(t*math.pi)
                    verts=[(xx(u),ph/2,z(u)),(xx(v),ph/2,z(v)),(xx(v),-ph/2,z(v)),(xx(u),-ph/2,z(u))];p=self.camera(verts,width,height);front=np.cross(np.asarray(verts[1])-verts[0],np.asarray(verts[2])-verts[0]);tex=im.crop((round(im.width*u),0,round(im.width*v),im.height));add(verts,'#eeeade',tex if math.cos(math.radians(self.yaw))*math.cos(math.radians(self.pitch))>0 else None)
            else:
                # Fold animation: strips of a curved sheet rotate around the actual spine.
                def point(t,y):
                    aa=angle+(.1+1.4*self.curvature)*math.sin(math.pi*t)*math.sin(angle);return (gap+pw*t*math.cos(aa),y,.022+pw*t*math.sin(aa))
                texim=im if math.cos(angle)>=0 or back is None else back.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                for k in range(N):
                    u,v=k/N,(k+1)/N;verts=[point(u,ph/2),point(v,ph/2),point(v,-ph/2),point(u,-ph/2)];tex=texim.crop((round(texim.width*u),0,round(texim.width*v),texim.height));add(verts,'#f7f5ec',tex)
        surf(left,'left');surf(next_right if self.turn and next_right is not None else right,'right')
        if self.turn:surf(right,'right',angle=math.pi*self.turn,turn=True,back=turn_back)
        if self.binding=='Espiral':
            for y in np.linspace(-.72,.72,12):
                verts=[(.06*math.cos(t),y+.016*math.sin(t),-.025+.066*math.sin(t)) for t in np.linspace(0,2*math.pi,25)];edge(verts,'#4a5667',3)
        elif self.binding=='Livro encadernado':
            box(-.045,.045,-ph/2-.03,ph/2+.03,-.14,-.045,'#324c66');edge([(0,-ph/2,.012),(0,ph/2,.012)],'#a5b2b8',2)
        # Rasterize projective quads into per-pixel reciprocal-depth buffer. Painter sorting
        # whole boxes would incorrectly obscure parts of pages at oblique angles.
        base=Image.new('RGB',(width,height),'#edf1f6');shadowmask=Image.new('L',(width,height),0);ImageDraw.Draw(shadowmask).ellipse((width*.18,height*.76,width*.83,height*.9),fill=round(95*self.shadow));shadowmask=shadowmask.filter(ImageFilter.GaussianBlur(max(4,height/45)));base.paste('#607080',(0,0,width,height),shadowmask);canvas=np.array(base);depth=np.full((height,width),-np.inf,np.float32)
        def rgb(c):return tuple(int(c[i:i+2],16) for i in (1,3,5))
        def roi(p,pad=1):
            x0=max(0,math.floor(p[:,0].min())-pad);y0=max(0,math.floor(p[:,1].min())-pad);x1=min(width,math.ceil(p[:,0].max())+pad+1);y1=min(height,math.ceil(p[:,1].max())+pad+1);return x0,y0,x1,y1
        def update(x0,y0,x1,y1,mask,rd,col):
            z=depth[y0:y1,x0:x1];hits=(mask>0)&(rd>=z-1e-7);z[hits]=rd[hits];dst=canvas[y0:y1,x0:x1];dst[hits]=col[hits] if isinstance(col,np.ndarray) and col.ndim==3 else col
        for _,p,color,tex,shade,spec in polys:
            x0,y0,x1,y1=roi(p)
            if x1<=x0 or y1<=y0:continue
            points=np.float32(p[:,:2]-[x0,y0]);hh,ww=y1-y0,x1-x0
            if abs(cv2.contourArea(points))<.5:continue
            # Reciprocal distance from camera is affine in screen coordinates for a plane.
            A=np.c_[points,np.ones(4)];coef=np.linalg.lstsq(A,1./(5.-p[:,2]),rcond=None)[0];xx,yy=np.meshgrid(np.arange(ww,dtype=np.float32),np.arange(hh,dtype=np.float32));rd=(coef[0]*xx+coef[1]*yy+coef[2]).astype(np.float32)
            mask=np.zeros((hh,ww),np.uint8);cv2.fillConvexPoly(mask,np.round(points).astype(np.int32),255)
            col=rgb(color)
            if tex is not None and tex.width>1 and tex.height>1:
                src=np.float32([(0,0),(tex.width-1,0),(tex.width-1,tex.height-1),(0,tex.height-1)]);mat=cv2.getPerspectiveTransform(src,points);col=cv2.warpPerspective(np.array(tex),mat,(ww,hh),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
            col=np.clip(np.asarray(col,dtype=np.float32)*shade + (255*spec if tex is not None else 0),0,255).astype(np.uint8)
            update(x0,y0,x1,y1,mask,rd,col)
            if self.mesh and tex is not None:lines.append((float(p[:,2].mean()),np.vstack((p,p[:1])),'#2960db',1))
        for _,p,color,linew in lines:
            for v,w in zip(p,p[1:]):
                pp=np.array([v,w]);x0,y0,x1,y1=roi(pp,linew)
                if x1<=x0 or y1<=y0:continue
                points=pp[:,:2]-[x0,y0];vec=points[1]-points[0];hh,ww=y1-y0,x1-x0;xx,yy=np.meshgrid(np.arange(ww,dtype=np.float32),np.arange(hh,dtype=np.float32));t=np.clip(((xx-points[0,0])*vec[0]+(yy-points[0,1])*vec[1])/max(1e-8,float(vec@vec)),0,1);rd=(1./(5.-v[2])*(1-t)+1./(5.-w[2])*t+1e-5).astype(np.float32);mask=np.zeros((hh,ww),np.uint8);cv2.line(mask,tuple(np.round(points[0]).astype(int)),tuple(np.round(points[1]).astype(int)),255,linew);update(x0,y0,x1,y1,mask,rd,rgb(color))
        canvas=Image.fromarray(canvas)
        self.last_stats={'surface_quads':len(polys),'geometry_edges':len(lines),'mesh':self.mesh,'binding':self.binding,'camera':[self.yaw,self.pitch,self.roll,self.zoom,*self.pan],'turn':self.turn,'curvature':self.curvature,'light':self.light,'shadow':self.shadow,'gloss':self.gloss};return canvas

def sampled_paper(raw=None):
    if raw is None:return Image.new('RGB',(360,520),'#e9e7dc'),[]
    # Smoothed low-resolution samples only; original ink/photos are never composited in preview.
    palette=paper_palette(raw);paper=palette.resize((360,520),Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(6));colors=np.asarray(palette).reshape(-1,3);means=[]
    # Verify measured palette rather than fabricating a blue/yellow hue.
    for label,subset in [('Papel',colors),('Azul',colors[(colors[:,2].astype(int)-colors[:,0].astype(int)>8)]),('Amarelo',colors[(colors[:,0].astype(int)-colors[:,2].astype(int)>12)&(colors[:,1].astype(int)-colors[:,2].astype(int)>5)])]:
        if len(subset):rgb=np.median(subset,axis=0).astype(int);means.append((label,'#'+''.join(f'{x:02x}' for x in rgb)))
    return paper,means

def glb_scene(left,right,binding,curvature,gloss,ids):
    """Export static selected spread in Y-up coordinates. No photo is input here."""
    if binding not in ('Espiral','Livro encadernado','F\u00f3lios soltos'):raise ValueError('Encadernacao invalida')
    blob=bytearray(); views=[];accessors=[];meshes=[];nodes=[];materials=[];images=[];textures=[]
    def view(data,target=None):
        while len(blob)%4:blob.append(0)
        off=len(blob);blob.extend(data);v={'buffer':0,'byteOffset':off,'byteLength':len(data)}
        if target:v['target']=target
        views.append(v);return len(views)-1
    def accessor(arr,typ,component,target=None):
        arr=np.ascontiguousarray(arr);v=view(arr.tobytes(),target);a={'bufferView':v,'componentType':component,'count':len(arr),'type':typ}
        if typ=='VEC3' and target==34962:a['min']=arr.min(axis=0).tolist();a['max']=arr.max(axis=0).tolist()
        accessors.append(a);return len(accessors)-1
    def material(name,color,im=None,metal=0.):
        pbr={'baseColorFactor':[float(x) for x in color]+[1.],'metallicFactor':metal,'roughnessFactor':max(.25,1.-gloss*.6)}
        if im is not None:
            b=io.BytesIO();im.convert('RGB').save(b,format='PNG');images.append({'name':name,'bufferView':view(b.getvalue()),'mimeType':'image/png'});textures.append({'source':len(images)-1});pbr['baseColorTexture']={'index':len(textures)-1};pbr['baseColorFactor']=[1.,1.,1.,1.]
        materials.append({'name':name,'pbrMetallicRoughness':pbr,'doubleSided':True});return len(materials)-1
    def mesh(name,faces,mat,uvs=None):
        pos=[];normal=[];uv=[];idx=[]
        for i,face in enumerate(faces):
            # renderer coordinates X-Y with Z height -> glTF X-Z with Y height.
            xyz=np.array([[x,z,-y] for x,y,z in face],dtype=np.float32);n=np.cross(xyz[1]-xyz[0],xyz[2]-xyz[0]);n=n/max(1e-8,np.linalg.norm(n));base=len(pos);pos.extend(xyz);normal.extend([n]*4);uv.extend(uvs[i] if uvs else [(0,0),(1,0),(1,1),(0,1)]);idx.extend([base,base+1,base+2,base,base+2,base+3])
        attributes={'POSITION':accessor(np.array(pos,dtype='<f4'),'VEC3',5126,34962),'NORMAL':accessor(np.array(normal,dtype='<f4'),'VEC3',5126,34962),'TEXCOORD_0':accessor(np.array(uv,dtype='<f4'),'VEC2',5126,34962)};a=accessor(np.array(idx,dtype='<u4'),'SCALAR',5125,34963);meshes.append({'name':name,'primitives':[{'attributes':attributes,'indices':a,'material':mat,'mode':4}]});nodes.append({'name':name,'mesh':len(meshes)-1})
    def quad(x0,x1,y0,y1,z):return [(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)]
    def box(x0,x1,y0,y1,z0,z1):return [quad(x0,x1,y0,y1,z1),quad(x0,x1,y0,y1,z0)[::-1],[(x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1)],[(x0,y1,z0),(x1,y1,z0),(x1,y1,z1),(x0,y1,z1)],[(x0,y0,z0),(x0,y1,z0),(x0,y1,z1),(x0,y0,z1)],[(x1,y0,z0),(x1,y1,z0),(x1,y1,z1),(x1,y0,z1)]]
    pw,ph=1.14,1.67;gap={'Espiral':.035,'Livro encadernado':.012,'F\u00f3lios soltos':.095}[binding];paper=material('Paper block',(.88,.88,.84));cover=material('Cover',(.26,.39,.49));spine=material('Binding',(.25,.32,.4),metal=.45)
    for sign,im,name in [(-1,left,'Left'),(1,right,'Right')]:
        x0,x1=sorted((sign*gap,sign*(pw+gap)))
        if binding=='F\u00f3lios soltos':
            for i,z in enumerate((-.032,-.022,-.012)):
                off=.007*(2-i)*sign;mesh(f'{name} loose leaf {i}',box(x0+off,x1+off,-ph/2+.006*(2-i),ph/2+.006*(2-i),z,z+.005),paper)
        else:mesh(name+' cover',box(x0-.035,x1+.035,-ph/2-.045,ph/2+.045,-.145,-.115),cover);mesh(name+' page block',box(x0,x1,-ph/2,ph/2,-.115,-.014),paper)
        mat=material(name+' reconstructed page',(1,1,1),im);faces=[];uv=[]
        for k in range(20):
            u,v=k/20,(k+1)/20;xx=lambda t:sign*(gap+pw*(t if sign>0 else 1-t));z=lambda t:curvature*math.sin(t*math.pi);faces.append([(xx(u),ph/2,z(u)),(xx(v),ph/2,z(v)),(xx(v),-ph/2,z(v)),(xx(u),-ph/2,z(u))]);uv.append([(u,0),(v,0),(v,1),(u,1)])
        mesh(name+' page',faces,mat,uv)
    if binding=='Livro encadernado':mesh('Bound spine',box(-.045,.045,-ph/2-.03,ph/2+.03,-.14,-.045),spine)
    if binding=='Espiral':
        faces=[]
        for yy in np.linspace(-.72,.72,12):
            # Closed tubes as actual solid quad meshes; not display-only lines.
            def pt(t,a):return ((.06+.008*math.cos(a))*math.cos(t),yy+.016*math.sin(t)+.008*math.sin(a),-.025+(.066+.008*math.cos(a))*math.sin(t))
            for i in range(24):
                t,u=i*2*math.pi/24,(i+1)*2*math.pi/24
                for j in range(6):a,b=j*2*math.pi/6,(j+1)*2*math.pi/6;faces.append([pt(t,a),pt(u,a),pt(u,b),pt(t,b)])
        mesh('Spiral rings',faces,spine)
    while len(blob)%4:blob.append(0)
    model={'asset':{'version':'2.0','generator':'ESCRIBA R19 - reconstructed spread'},'scene':0,'scenes':[{'nodes':list(range(len(nodes)))}],'nodes':nodes,'meshes':meshes,'materials':materials,'images':images,'textures':textures,'buffers':[{'byteLength':len(blob)}],'bufferViews':views,'accessors':accessors,'extras':{'scope':'selected static spread','reconstructed_page_ids':ids,'binding':binding,'curvature':curvature,'no_original_photo':True}}
    js=json.dumps(model,separators=(',',':')).encode('utf8');js+=b' '*((-len(js))%4);total=12+8+len(js)+8+len(blob);return struct.pack('<4sII',b'glTF',2,total)+struct.pack('<I4s',len(js),b'JSON')+js+struct.pack('<I4s',len(blob),b'BIN\0')+blob

class R19Book3D:
    def r19_book(self):
        if not self.proj or not self.safe_leave():return
        if getattr(self,'b19_auto_timer',None) is not None:
            self.app.after_cancel(self.b19_auto_timer);self.b19_auto_timer=None
        self.book_stop();self.flow_mode='Livro 3D';self.current_view='r19_book3d';self.b19_review=BookReview(self);self.b19_scene=BookScene();self.b19_index=0;self.b19_selected=0;self.b19_frames={};self.b19_turning=False;self.b19_auto=False;self.b19_auto_timer=None;self.b19_preview=False;self.b19_initial_fit=False;self.b19_status=tk.StringVar(value='Verificando inventario...');self.b19_palette=tk.StringVar(value='Aguardando amostra');self.b19_pages,self.b19_errors,self.b19_inventory=self.b19_review.check();c=self.shell('LIVRO 3D / RECONSTRUCAO','16');self.current_view='r19_book3d'
        body=ttk.Frame(c,style='W.TFrame');body.pack(fill='both',expand=True)
        outer=ttk.Frame(body,style='WCard.TFrame',padding=(9,8),width=344);outer.pack(side='right',fill='y',padx=(10,0));outer.pack_propagate(False);self.b19_right=outer
        footer=ttk.Frame(outer,style='WInner.TFrame');footer.pack(side='bottom',fill='x',pady=(6,0));ttk.Separator(footer).pack(fill='x',pady=(0,5));export=ttk.Frame(footer,style='WInner.TFrame');export.pack(fill='x');export.columnconfigure((0,1),weight=1,uniform='export');self.b19_pdf=ttk.Button(export,text='Exportar PDF',style='WPrimary.TButton',command=self.b19_export);self.b19_pdf.grid(row=0,column=0,sticky='ew',padx=(0,3));self.b19_glb=ttk.Button(export,text='Exportar GLB',style='WButton.TButton',command=self.b19_export_glb);self.b19_glb.grid(row=0,column=1,sticky='ew',padx=(3,0));ttk.Label(footer,text='Conferência integral • GLB: abertura atual',style='WMuted.TLabel',wraplength=315).pack(anchor='w',pady=(4,0))
        right=ttk.Frame(outer,style='WInner.TFrame');right.pack(fill='both',expand=True)
        left=ttk.Frame(body,style='WCard.TFrame',padding=(8,8));left.pack(side='left',fill='both',expand=True);self.b19_left=left
        # Three formats are immediately selectable, with schematic thumbnails and selected state.
        formats=ttk.Frame(left,style='WInner.TFrame');formats.pack(fill='x',pady=(0,5));self.b19_formatbar=formats;ttk.Label(formats,text='FORMATO',style='WHead.TLabel').pack(side='left',padx=(2,8));self.b19_binding=tk.StringVar(value='Espiral');self.b19_format_buttons={};self.b19_format_images=[];cards=ttk.Frame(formats,style='WInner.TFrame');cards.pack(side='left');cards.columnconfigure((0,1,2),weight=1,uniform='format',minsize=138)
        for col,(kind,name) in enumerate( [('Espiral','Espiral'),('Livro encadernado','Encadernado'),('Fólios soltos','Fólios soltos')]):
            im=self.b19_binding_icon(kind);self.b19_format_images.append(im);button=ttk.Button(cards,text=name,image=im,compound='left',width=13,style='WActive.TButton' if kind==self.b19_binding.get() else 'WButton.TButton',command=lambda k=kind:self.b19_choose_binding(k));button.grid(row=0,column=col,sticky='ew',padx=2,ipady=2);self.b19_format_buttons[kind]=button
        ttk.Label(formats,text='Geometria 3D',style='WMuted.TLabel').pack(side='right',padx=3)
        # Camera and display tools are pinned directly above the model.
        ctl=ttk.Frame(left,style='WInner.TFrame');ctl.pack(fill='x',pady=(0,4));self.b19_camerabar=ctl;ttk.Label(ctl,text='VISTA',style='WHead.TLabel').pack(side='left',padx=(2,6));self.b19_camera_buttons={}
        for name,label in [('Frente','Frente'),('Lado','Lado'),('Topo','Topo'),('Obliqua','Oblíqua')]:
            btn=ttk.Button(ctl,text=label,width=7,style='WActive.TButton' if name=='Obliqua' else 'WButton.TButton',command=lambda n=name:self.b19_preset(n));btn.pack(side='left',padx=1);self.b19_camera_buttons[name]=btn
        self.b19_mesh=tk.BooleanVar(value=False);self.b19_mesh_button=ttk.Checkbutton(ctl,text='Malha 3D',variable=self.b19_mesh,command=self.b19_toggle_mesh);self.b19_mesh_button.pack(side='right',padx=(4,0))
        ttk.Button(ctl,text='+',width=3,style='WButton.TButton',command=lambda:self.b19_zoom(1.15)).pack(side='right',padx=1);ttk.Button(ctl,text='−',width=3,style='WButton.TButton',command=lambda:self.b19_zoom(1/1.15)).pack(side='right',padx=1);ttk.Button(ctl,text='Enquadrar',style='WButton.TButton',command=self.b19_fit).pack(side='right',padx=(2,3))
        self.b19_caption=ttk.Label(left,text='',style='WMuted.TLabel');self.b19_caption.pack(anchor='w',pady=(1,0));self.b19_canvas=tk.Canvas(left,bg=BG,highlightthickness=0);self.b19_canvas.pack(fill='both',expand=True,pady=(4,5));self.b19_canvas.bind('<Configure>',lambda e:self.b19_draw());self.b19_canvas.bind('<ButtonPress-1>',lambda e:self.b19_grab(e,'rotate'));self.b19_canvas.bind('<B1-Motion>',self.b19_drag);self.b19_canvas.bind('<ButtonRelease-1>',lambda e:self.b19_draw());self.b19_canvas.bind('<ButtonPress-3>',lambda e:self.b19_grab(e,'pan'));self.b19_canvas.bind('<B3-Motion>',self.b19_drag);self.b19_canvas.bind('<ButtonRelease-3>',lambda e:self.b19_draw());self.b19_canvas.bind('<MouseWheel>',lambda e:self.b19_zoom(1.1 if e.delta>0 else 1/1.1))
        # Navigation and curvature belong beside the page, not the inspector.
        foot=ttk.Frame(left,style='WInner.TFrame');foot.pack(fill='x');self.b19_pagebar=foot;self.b19_prev=ttk.Button(foot,text='‹ Anterior',style='WButton.TButton',command=lambda:self.b19_flip(-1));self.b19_prev.pack(side='left');self.b19_label=ttk.Label(foot,text='',style='WMuted.TLabel');self.b19_label.pack(side='left',padx=5);self.b19_next=ttk.Button(foot,text='Próxima ›',style='WPrimary.TButton',command=lambda:self.b19_flip(1));self.b19_next.pack(side='left');self.b19_auto_button=ttk.Button(foot,text='Auto-folhear',style='WButton.TButton',command=self.b19_auto_toggle);self.b19_auto_button.pack(side='left',padx=3)
        ttk.Label(left,text='Arraste para girar • botão direito para mover • roda para zoom',style='WMuted.TLabel').pack(anchor='center',pady=(2,0))
        self.b19_effects={};self.b19_effectvals={};self.b19_effect_widgets={}
        cur=ttk.Frame(foot,style='WInner.TFrame');cur.pack(side='right',fill='x',expand=True,padx=(7,0));ttk.Label(cur,text='Curvatura',style='WMuted.TLabel').pack(side='left');self.b19_make_effect(cur,'curvature',.22,width=100)
        # Compact inspector of visible light, material, sampled palette and physical review controls.
        ttk.Label(right,text='LUZ E MATERIAL',style='WHead.TLabel').pack(anchor='w',pady=(0,1));self.b19_materialpanel=ttk.Frame(right,style='WInner.TFrame');self.b19_materialpanel.pack(fill='x',pady=(2,3))
        for attr,label,maxv in [('light','Iluminação',1.6),('shadow','Sombra',1.),('gloss','Brilho do papel',1.)]:
            line=ttk.Frame(self.b19_materialpanel,style='WInner.TFrame');line.pack(fill='x',pady=1);ttk.Label(line,text=label,style='WMuted.TLabel',width=14).pack(side='left');self.b19_make_effect(line,attr,maxv,width=110)
        ttk.Separator(right).pack(fill='x',pady=4);ttk.Label(right,text='PALETA DO PAPEL',style='WHead.TLabel').pack(anchor='w');self.b19_colorbox=ttk.Frame(right,style='WInner.TFrame');self.b19_colorbox.pack(fill='x',pady=(3,2))
        ttk.Separator(right).pack(fill='x',pady=4);ttk.Label(right,text='CONFERÊNCIA DO LIVRO',style='WHead.TLabel').pack(anchor='w');self.b19_status_label=ttk.Label(right,textvariable=self.b19_status,style='WMuted.TLabel',wraplength=315);self.b19_status_label.pack(fill='x',pady=(3,4));self.b19_select=ttk.Combobox(right,state='readonly',values=[f"{i+1:03d} | {r['id']}" for i,r in enumerate(self.b19_review.rows())]);self.b19_select.pack(fill='x',pady=(0,4))
        if self.b19_review.rows():self.b19_select.current(0)
        self.b19_select.bind('<<ComboboxSelected>>',self.b19_select_page);reviews=ttk.Frame(right,style='WInner.TFrame');reviews.pack(fill='x');reviews.columnconfigure((0,1),weight=1,uniform='review');self.b19_seal_page_button=ttk.Button(reviews,text='Conferir página',style='WButton.TButton',command=self.b19_seal_page);self.b19_seal_page_button.grid(row=0,column=0,sticky='ew',padx=(0,3));self.b19_seal_inventory_button=ttk.Button(reviews,text='Conferir inventário',style='WButton.TButton',command=self.b19_seal_inventory);self.b19_seal_inventory_button.grid(row=0,column=1,sticky='ew',padx=(3,0));self.b19_check_button=ttk.Button(right,text='Reverificar cobertura',style='WButton.TButton',command=self.b19_check);self.b19_check_button.pack(fill='x',pady=(3,1));ttk.Label(right,text='Todos os grupos e símbolos devem estar conferidos.',style='WMuted.TLabel',wraplength=315).pack(anchor='w',pady=(2,0))
        self.b19_refresh_status();self.b19_draw()
    def b19_binding_icon(self,kind):
        im=Image.new('RGBA',(44,28),(0,0,0,0));d=ImageDraw.Draw(im);fill='#e5ecf6';edge='#42647d';gap=4 if kind=='Fólios soltos' else 1
        d.rounded_rectangle((2,4,20-gap,24),radius=2,fill=fill,outline=edge,width=1);d.rounded_rectangle((23+gap,4,42,24),radius=2,fill=fill,outline=edge,width=1)
        if kind=='Espiral':
            for y in range(7,23,4):d.arc((18,y-2,26,y+2),0,360,fill=edge,width=1)
        elif kind=='Livro encadernado':d.line((22,4,22,24),fill=edge,width=2)
        else:d.line((3,26,16,26),fill=edge,width=1);d.line((28,26,41,26),fill=edge,width=1)
        return ImageTk.PhotoImage(im)
    def b19_make_effect(self,parent,attr,maxv,width=100):
        v=tk.DoubleVar(value=getattr(self.b19_scene,attr));self.b19_effects[attr]=v;lab=ttk.Label(parent,text=f'{v.get():.2f}',style='WMuted.TLabel',width=5);lab.pack(side='right');self.b19_effectvals[attr]=lab;scale=ttk.Scale(parent,variable=v,from_=0.,to=maxv,length=width,command=lambda val,a=attr:self.b19_effect(a,float(val)));scale.pack(side='right',fill='x',expand=True,padx=(3,2));self.b19_effect_widgets[attr]=scale
    def b19_choose_binding(self,kind):
        self.b19_binding.set(kind);self.b19_change_binding()
    def b19_fit(self):
        self.b19_scene.fit(self.b19_canvas.winfo_width(),self.b19_canvas.winfo_height());self.b19_draw()
    def b19_refresh_status(self):
        rows=self.b19_review.rows();complete=len(self.b19_pages)==len(rows)>0 and self.b19_inventory;self.b19_pdf.configure(state='normal' if complete else 'disabled');self.b19_glb.configure(state='normal' if complete else 'disabled');self.b19_status.set(f'{len(self.b19_pages)} de {len(rows)} páginas com selo válido.\nInventário: '+('conferido' if self.b19_inventory else 'pendente')+' • '+('exportação liberada' if complete else 'exportação bloqueada'))
    def b19_frame(self,index):
        if index in self.b19_frames:return self.b19_frames[index]
        rows=self.b19_review.rows();blank=Image.new('RGB',(360,520),'#f4f2e8')
        if not 0<=index<len(rows):return blank,[],False
        row=rows[index]
        try:
            source,raw=self.r9_open_image(row)
            if digest(source['path'])!=source['sha']:raise ValueError('Origem alterada')
            paper,colors=sampled_paper(raw);ready=False
            if row['id'] in self.b19_pages:
                im,_=self.b19_review.page_seal(row,True);im.thumbnail((504,730));paper=im;ready=True
            self.b19_frames[index]=(paper,colors,ready);return self.b19_frames[index]
        except (OSError,ValueError,KeyError):return blank,[],False
    def b19_draw(self,quick=False):
        if not getattr(self,'b19_canvas',None) or not self.b19_canvas.winfo_exists():return
        c=self.b19_canvas
        if not self.b19_initial_fit and c.winfo_width()>300 and c.winfo_height()>240:self.b19_initial_fit=True;self.b19_scene.fit(c.winfo_width(),c.winfo_height())
        left,leftcolors,lr=self.b19_frame(self.b19_index-1);right,colors,rr=self.b19_frame(self.b19_index);colors=leftcolors if self.b19_selected==self.b19_index-1 else colors;back,_,_=self.b19_frame(self.b19_index+1);next_right,_,_=self.b19_frame(self.b19_index+2)
        im=self.b19_scene.render(c.winfo_width(),c.winfo_height(),left,right,back,next_right,antialias=not quick and not self.b19_turning);self.b19_photo=ImageTk.PhotoImage(im);c.delete('all');c.create_image(0,0,image=self.b19_photo,anchor='nw');label='PÁGINAS COM SELO VÁLIDO' if (lr and rr or rr and self.b19_index==0 or lr and self.b19_index==len(self.b19_review.rows())) else 'DEMONSTRAÇÃO PARCIAL | PÁGINAS PENDENTES SEM SÍMBOLOS';self.b19_caption.configure(text=label)
        rows=self.b19_review.rows();self.b19_label.configure(text=f'Pág. {max(1,self.b19_index)}–{min(self.b19_index+1,len(rows))} / {len(rows)}')
        for child in self.b19_colorbox.winfo_children():child.destroy()
        if not colors:ttk.Label(self.b19_colorbox,text='Sem amostra verificada',style='WMuted.TLabel').pack(anchor='w')
        for name,hexcolor in colors:
            f=ttk.Frame(self.b19_colorbox,style='WInner.TFrame');f.pack(fill='x',pady=1);tk.Label(f,bg=hexcolor,width=3,height=1).pack(side='left',padx=(0,6));ttk.Label(f,text=name+'  '+hexcolor,style='WMuted.TLabel').pack(side='left')
    def b19_grab(self,e,mode):self.b19_drag_start=(e.x,e.y,mode)
    def b19_drag(self,e):
        x,y,mode=self.b19_drag_start;dx,dy=e.x-x,e.y-y;self.b19_drag_start=(e.x,e.y,mode)
        if mode=='rotate':self.b19_scene.yaw=(self.b19_scene.yaw+dx*.5)%360;self.b19_scene.pitch=max(-82,min(82,self.b19_scene.pitch+dy*.45))
        else:self.b19_scene.pan=(self.b19_scene.pan[0]+dx,self.b19_scene.pan[1]+dy)
        for b in self.b19_camera_buttons.values():b.configure(style='WButton.TButton')
        self.b19_draw(quick=True)
    def b19_zoom(self,m):self.b19_scene.zoom=max(.5,min(2.8,self.b19_scene.zoom*m));self.b19_draw()
    def b19_preset(self,name):
        self.b19_scene.preset(name);self.b19_scene.fit(self.b19_canvas.winfo_width(),self.b19_canvas.winfo_height())
        for n,b in self.b19_camera_buttons.items():b.configure(style='WActive.TButton' if n==name else 'WButton.TButton')
        self.b19_draw()
    def b19_change_binding(self):
        self.b19_scene.binding=self.b19_binding.get()
        for k,b in self.b19_format_buttons.items():b.configure(style='WActive.TButton' if k==self.b19_binding.get() else 'WButton.TButton')
        self.b19_draw()
    def b19_toggle_mesh(self):self.b19_scene.mesh=self.b19_mesh.get();self.b19_draw()
    def b19_effect(self,attr,value):
        if attr not in ('curvature','light','shadow','gloss'):return
        setattr(self.b19_scene,attr,value);self.b19_effectvals[attr].configure(text=f'{value:.2f}')
        if getattr(self,'b19_colorbox',None) and self.b19_colorbox.winfo_exists():self.b19_draw()
    def b19_auto_toggle(self):
        self.b19_auto=not self.b19_auto;self.b19_auto_button.configure(text='Pausar auto' if self.b19_auto else 'Auto-folhear')
        if not self.b19_auto:
            if self.b19_auto_timer is not None:self.app.after_cancel(self.b19_auto_timer);self.b19_auto_timer=None
            return
        self.b19_auto_tick()
    def b19_auto_tick(self):
        self.b19_auto_timer=None
        if not self.b19_auto or self.current_view!='r19_book3d' or not self.b19_canvas.winfo_exists():self.b19_auto=False;return
        if self.b19_index+2>len(self.b19_review.rows()):self.b19_auto=False;self.b19_auto_button.configure(text='Auto-folhear');return
        if not self.b19_turning:self.b19_flip(1)
        scene=self.b19_scene;self.b19_auto_timer=self.app.after(1900,lambda: self.b19_auto_tick() if self.b19_scene is scene else None)
    def b19_flip(self,direction):
        rows=self.b19_review.rows();goal=self.b19_index+direction*2
        if self.b19_turning or not 0<=goal<=len(rows):return
        if direction<0:self.b19_index=goal;self.b19_selected=min(goal,len(rows)-1);self.b19_select.current(self.b19_selected);self.b19_draw();return
        self.b19_turning=True;start=time.perf_counter();scene=self.b19_scene
        def tick():
            if self.b19_scene is not scene:return
            if not self.b19_canvas.winfo_exists() or self.current_view!='r19_book3d':self.b19_turning=False;return
            t=min(1.,(time.perf_counter()-start)/.62);self.b19_scene.turn=t;self.b19_draw()
            if t<1:self.app.after(32,tick)
            else:self.b19_scene.turn=0.;self.b19_index=goal;self.b19_selected=min(goal,len(rows)-1);self.b19_select.current(self.b19_selected);self.b19_turning=False;self.b19_draw()
        tick()
    def b19_select_page(self,e=None):
        i=self.b19_select.current()
        if i<0 or self.b19_turning:return
        self.b19_selected=i;self.b19_index=i if i%2==0 else i+1;self.b19_draw()
    def b19_check(self):self.b19_pages,self.b19_errors,self.b19_inventory=self.b19_review.check();self.b19_frames={};self.b19_refresh_status();self.b19_draw()
    def b19_seal_page(self):
        rows=self.b19_review.rows()
        if not rows:return
        row=rows[self.b19_selected]
        if not messagebox.askyesno('Revisao de pagina','Voce conferiu a pagina inteira, inclusive todos os grupos, linhas e simbolos? O selo sera recusado se houver pendencias.',parent=self.app):return
        try:self.b19_review.seal_page(row,True);self.b19_check()
        except (ValueError,OSError,KeyError) as e:messagebox.showinfo('Pagina pendente',str(e),parent=self.app)
    def b19_seal_inventory(self):
        rows=self.b19_review.rows()
        if not rows:return
        win=tk.Toplevel(self.app);win.title('Conferencia do inventario fisico');win.transient(self.app);box=ttk.Frame(win,padding=14);box.pack(fill='both',expand=True);ttk.Label(box,text='Confira TODAS as paginas fisicas na ordem abaixo.').pack(anchor='w');lst=tk.Listbox(box,width=65,height=min(15,max(4,len(rows))));lst.pack(fill='both',expand=True,pady=8)
        for i,r in enumerate(rows,1):lst.insert('end',f"{i:03d} | {r['id']} | {r.get('name','')}")
        v=tk.BooleanVar(value=False);ttk.Checkbutton(box,text='Esta lista representa o livro fisico completo, sem omissoes.',variable=v).pack(anchor='w',pady=5)
        def save():
            if not v.get():return
            try:self.b19_review.seal_inventory(True);self.b19_check();win.destroy()
            except (OSError,ValueError,KeyError) as e:messagebox.showinfo('Inventario pendente',str(e),parent=win)
        ttk.Button(box,text='Selar inventario',style='WPrimary.TButton',command=save).pack(anchor='e',pady=3)
    def b19_export(self):
        if str(self.b19_pdf.cget('state'))=='disabled':return
        out=filedialog.asksaveasfilename(parent=self.app,defaultextension='.pdf',filetypes=[('PDF','*.pdf')],initialfile='Livro-reconstruido.pdf')
        if not out:return
        try:r=self.b19_review.export(out);self.b19_status.set(f"PDF validado: {r['pages']} paginas reconstruidas.");messagebox.showinfo('PDF exportado',f"{r['pages']} paginas reconstruidas a partir de mascaras confirmadas.",parent=self.app)
        except (OSError,ValueError,KeyError) as e:self.b19_check();messagebox.showerror('Exportacao bloqueada',str(e),parent=self.app)

    def b19_export_glb(self):
        if str(self.b19_glb.cget('state'))=='disabled':return
        out=filedialog.asksaveasfilename(parent=self.app,defaultextension='.glb',filetypes=[('glTF binario','*.glb')],initialfile='Abertura-reconstruida.glb')
        if not out:return
        try:
            r=self.b19_review.export_glb(out,self.b19_index,self.b19_scene.binding,self.b19_scene.curvature,self.b19_scene.gloss);messagebox.showinfo('GLB exportado','Cena estatica da abertura atual, com paginas reconstruidas e texturas incorporadas.',parent=self.app)
        except (OSError,ValueError,KeyError) as e:self.b19_check();messagebox.showerror('Exportacao bloqueada',str(e),parent=self.app)
