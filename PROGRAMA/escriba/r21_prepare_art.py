"""ESCRIBA R21 preparation layout. Extends native R9 preparation; no source mutation."""
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk

def matching_indices(rows, query):
    q=str(query).strip().casefold()
    return [i for i,r in enumerate(rows) if not q or q in ' '.join(str(r.get(k,'')) for k in ('name','id','custom_title','description')).casefold()]

def window_indices(indices, selected, offset=None, size=3):
    n=len(indices)
    if offset is None:offset=max(0,(indices.index(selected) if selected in indices else 0)-1)
    offset=max(0,min(offset,max(0,n-size)))
    return offset,indices[offset:offset+size]

def zoom_image(im, width, height, zoom=1.0):
    """Fit at 100%; center viewport crop above fit, without changing source."""
    w,h=im.size; width=max(1,width);height=max(1,height)
    scale=min(width/w,height/h)*max(.5,min(3.,float(zoom)))
    dw,dh=max(1,round(w*scale)),max(1,round(h*scale))
    # Crop in source space first, limiting pixel allocation to viewport.
    vw,vh=min(dw,width),min(dh,height)
    cw,ch=min(w,max(1,round(vw/scale))),min(h,max(1,round(vh/scale)))
    sx,sy=(w-cw)//2,(h-ch)//2
    return im.crop((sx,sy,sx+cw,sy+ch)).resize((vw,vh),Image.Resampling.LANCZOS)

class R21PrepareArt:
    def improve(self):
        if not self.safe_leave():return
        # Call original R9 implementation, including native button commands and save receipt.
        super().improve()
        if getattr(self,'current_view',None)!='improve' or not getattr(self,'improve_left',None):return
        if not self.improve_left.winfo_exists():return
        pair=self.improve_left.master.master;main=pair.master;body=main.master;host=body.master
        self.prepare_zoom=1.;self.prepare_offset=None
        self.prepare_thumbs={};self.prepare_cards=[]
        bar=ttk.Frame(host,style='WInner.TFrame',padding=(4,3));bar.pack(fill='x',before=body,pady=(0,5))
        actions=[('Importar imagens',self.prepare_import),
                 ('Importar vídeo',lambda:self.r21_action('miningvideo')),
                 ('Extrair quadros',lambda:self.r21_action('miningvideo')),
                 ('Ordenar páginas',self.prepare_order),
                 ('Melhorar imagem',self.improve_update)]
        for label,cmd in actions:
            ttk.Button(bar,text=label,style='WButton.TButton',command=cmd).pack(side='left',fill='x',expand=True,padx=2)
        # Original combobox retained and driven by the rail; native bindings remain.
        for child in main.winfo_children():
            if child is self.improve_page:child.pack_forget()
            elif isinstance(child,ttk.Label):child.pack_forget()
        rail=ttk.Frame(body,style='WCard.TFrame',padding=7,width=205);rail.pack(side='left',fill='y',before=main,padx=(0,7));rail.pack_propagate(False)
        ttk.Label(rail,text='PÁGINAS DO ACERVO',style='WHead.TLabel').pack(anchor='w')
        self.prepare_search=tk.StringVar()
        entry=ttk.Entry(rail,textvariable=self.prepare_search);entry.pack(fill='x',pady=(5,1))
        ttk.Label(rail,text='Buscar página / título',style='WMuted.TLabel').pack(anchor='w',pady=(0,4))
        footnav=ttk.Frame(rail,style='WInner.TFrame');footnav.pack(side='bottom',fill='x')
        ttk.Button(footnav,text='‹',width=3,command=lambda:self.prepare_shift(-3)).pack(side='left')
        ttk.Button(footnav,text='›',width=3,command=lambda:self.prepare_shift(3)).pack(side='right')
        self.prepare_count=ttk.Label(footnav,text='',style='WMuted.TLabel');self.prepare_count.pack(expand=True)
        self.prepare_grid=ttk.Frame(rail,style='WInner.TFrame');self.prepare_grid.pack(fill='both',expand=True)
        entry.bind('<KeyRelease>',lambda e:self.prepare_refresh(True))
        # Give both central panes the same width; preserve the native canvas bindings.
        try:
            right=self.inspector_canvas.master
            def arrange(event):
                if event.widget is body:
                    rail.configure(width=max(150,min(265,int(event.width*.18))))
                    right.configure(width=max(230,min(320,int(event.width*.20))))
            body.bind('<Configure>',arrange,add='+')
        except (AttributeError,tk.TclError):pass
        footer=ttk.Frame(host,style='WInner.TFrame',padding=(4,3));footer.pack(side='bottom',fill='x',before=body,pady=(5,0))
        ttk.Label(footer,text='✓ Original preservado',style='WMuted.TLabel').pack(side='left',padx=4)
        self.prepare_page_label=ttk.Label(footer,text='',style='WHead.TLabel');self.prepare_page_label.pack(side='left',padx=5)
        ttk.Button(footer,text='‹ Anterior',style='WButton.TButton',command=lambda:self.prepare_step(-1)).pack(side='left',padx=2)
        ttk.Button(footer,text='Próxima ›',style='WButton.TButton',command=lambda:self.prepare_step(1)).pack(side='left',padx=2)
        ttk.Button(footer,text='−',width=3,command=lambda:self.prepare_set_zoom(self.prepare_zoom/1.25)).pack(side='left',padx=(6,1))
        self.prepare_zoom_label=ttk.Label(footer,text='100%',style='WMuted.TLabel');self.prepare_zoom_label.pack(side='left')
        ttk.Button(footer,text='+',width=3,command=lambda:self.prepare_set_zoom(self.prepare_zoom*1.25)).pack(side='left',padx=1)
        ttk.Button(footer,text='Enquadrar',style='WButton.TButton',command=lambda:self.prepare_set_zoom(1.)).pack(side='left',padx=3)
        ttk.Button(footer,text='Abrir grupos e linhas ›',style='WPrimary.TButton',command=self.prepare_groups).pack(side='right',padx=2)
        r=self.improve_status.master
        ttk.Button(r,text='Restaurar ajustes',style='WButton.TButton',command=self.prepare_reset).pack(fill='x',before=self.improve_status,pady=3)
        # Explicitly expose the actual grayscale behavior, rather than imply color preservation.
        ttk.Label(r,text='Tratamento em escala de cinza. A fotografia em cores fica preservada.',style='WMuted.TLabel',wraplength=205).pack(anchor='w',pady=3)
        for canvas in (self.improve_left,self.improve_right):
            canvas.bind('<MouseWheel>',lambda e:self.prepare_set_zoom(self.prepare_zoom*(1.15 if e.delta>0 else 1/1.15)))
        self.prepare_widgets={'rail':rail,'cards':self.prepare_grid,'ribbon':bar,'footer':footer,'search':entry}
        self.prepare_refresh(True)
        self.improve_draw()

    def prepare_import(self):
        if getattr(self.proj,'ident',None)=='@acervo':self.r21_action('miningvideo')
        else:self.native('importar',True)

    def prepare_order(self):
        if not self.safe_leave():return
        self.mode_mining()
        if getattr(self,'current_view',None)=='mining':
            for label,tab in self.mining_tabs.items():
                if 'Organização' in label:
                    tab.master.select(tab);break

    def prepare_step(self,d):
        self.prepare_select(self.improve_page.current()+d)

    def prepare_select(self,i):
        if i<0 or i>=len(self.rows) or not self.safe_leave():return
        self.improve_page.current(i);self.improve_load()
        
    def prepare_shift(self,d):
        self.prepare_offset=max(0,(self.prepare_offset or 0)+d);self.prepare_refresh(False)
    def prepare_refresh(self,recenter=False):
        if not getattr(self,'prepare_grid',None) or not self.prepare_grid.winfo_exists():return
        q=self.prepare_search.get();active=self.improve_page.current()
        indices=matching_indices(self.rows,q)
        self.prepare_offset,shown=window_indices(indices,active,None if recenter else self.prepare_offset)
        for w in self.prepare_grid.winfo_children():w.destroy()
        self.prepare_cards=[];self.prepare_thumbs={}
        for i in shown:
            row=self.rows[i];frame=ttk.Frame(self.prepare_grid,style='WSelected.TFrame' if i==active else 'WCard.TFrame',padding=3)
            frame.pack(fill='both',expand=True,pady=2)
            thumb=tk.Label(frame,bg='#dce8fd' if i==active else '#eef2f7',width=74,height=80)
            # Pixel labels require actual image; use text label for unavailable source.
            try:
                _,im=self.r9_open_image(row);im.thumbnail((72,82));photo=ImageTk.PhotoImage(im)
                self.prepare_thumbs[i]=photo;thumb.configure(image=photo,width=74,height=84)
            except (OSError,ValueError,KeyError,TypeError):
                thumb.configure(text='Sem imagem',width=9,height=4)
            thumb.pack(side='left',padx=(0,4))
            lab=ttk.Label(frame,text=row['name'],style='WHead.TLabel' if i==active else 'WCard.TLabel',wraplength=90)
            lab.pack(side='left',fill='x',expand=True)
            for w in (frame,thumb,lab):w.bind('<Button-1>',lambda e,k=i:self.prepare_select(k))
            self.prepare_cards.append(frame)
        self.prepare_count.configure(text=f'{len(indices)} / {len(self.rows)}')
        self.prepare_page_label.configure(text=self.rows[active]['name'][:28] if 0<=active<len(self.rows) else 'Sem página')

    def improve_load(self):
        # A failed source load must never leave previous source or preview saveable.
        self.improve_source=None;self.improve_raw=None;self.improve_result=None
        for w in (self.improve_left,self.improve_right):w.delete('all')
        super().improve_load()
        if self.improve_source and self.improve_raw is not None:
            self.row=self.improve_row
        if getattr(self,'prepare_grid',None) and self.prepare_grid.winfo_exists():self.prepare_refresh(True)

    def prepare_reset(self):
        self.var_shadow.set(False);self.var_binary.set(False);self.var_invert.set(False)
        self.var_contrast.set(1.);self.var_sharp.set(1.);self.var_k.set(.2);self.var_noise.current(0)
        self.improve_update()
    def prepare_set_zoom(self,value):
        self.prepare_zoom=max(.5,min(3.,float(value)))
        self.prepare_zoom_label.configure(text=f'{round(self.prepare_zoom*100)}%');self.improve_draw()
    def improve_draw(self):
        if not hasattr(self,'prepare_zoom') or not getattr(self,'prepare_grid',None) or not self.prepare_grid.winfo_exists():
            return super().improve_draw()
        for canvas,im in ((self.improve_left,self.improve_raw),(self.improve_right,self.improve_result)):
            if im is None:continue
            w,h=max(20,canvas.winfo_width()),max(20,canvas.winfo_height())
            photo=ImageTk.PhotoImage(zoom_image(im,w-8,h-8,self.prepare_zoom));canvas.delete('all');canvas.create_image(w//2,h//2,image=photo);canvas._photo=photo
    def prepare_groups(self):
        if not self.improve_source or self.improve_raw is None:return
        self.row=self.improve_row
        self.r21_action('03')
