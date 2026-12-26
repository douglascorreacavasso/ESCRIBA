"""R23 vertical, source-bound carousel. Each card has independent review controls."""
import tkinter as tk
from tkinter import ttk
from PIL import Image,ImageTk
class VerticalCarousel(ttk.Frame):
    def __init__(self,parent,select,quality,identify,mark,change_page):
        super().__init__(parent);self.select=select;self.quality=quality;self.identify=identify;self.mark=mark;self.change_page=change_page
        self.title=tk.StringVar(value='Recortes deste vídeo')
        head=ttk.Frame(self);head.pack(fill='x',pady=(2,4));ttk.Label(head,textvariable=self.title,font=('Segoe UI Semibold',9)).pack(side='left',fill='x',expand=True)
        ttk.Button(head,text='‹',width=2,command=lambda:change_page(-1)).pack(side='left');ttk.Button(head,text='›',width=2,command=lambda:change_page(1)).pack(side='left')
        self.cv=tk.Canvas(self,bg='#edf2f8',width=252,height=1,highlightthickness=0);self.cv.pack(side='left',fill='both',expand=True)
        bar=ttk.Scrollbar(self,orient='vertical',command=self.cv.yview);bar.pack(side='right',fill='y');self.cv.configure(yscrollcommand=bar.set)
        self.inner=tk.Frame(self.cv,bg='#edf2f8');self.window=self.cv.create_window((0,0),window=self.inner,anchor='nw')
        self.inner.bind('<Configure>',lambda e:self.cv.configure(scrollregion=self.cv.bbox('all')))
        self.cv.bind('<Configure>',lambda e:self.cv.itemconfigure(self.window,width=e.width));self.cv.bind('<MouseWheel>',self.wheel)
        self.cards={};self.drafts={};self.signature=None;self.photos=[]
    def wheel(self,e):
        self.cv.yview_scroll(-max(1,abs(e.delta)//120) if e.delta>0 else max(1,abs(e.delta)//120),'units');return 'break'
    def render(self,rows,root,folio,page,maxpage,total,selected,formatter):
        sig=(page,folio,tuple((r['id'],r.get('number'),r.get('status'),r.get('capture_quality'),r.get('identity_needs_review'),len(r.get('annotations',[]))) for r in rows))
        self.title.set(f'{total} recortes • {page+1}/{maxpage+1}')
        if sig==self.signature:self.highlight(selected);return
        self.signature=sig;old_y=self.cv.yview()[0] if self.cards else 0
        for child in self.inner.winfo_children():child.destroy()
        self.photos=[];self.cards={}
        for r in rows:
            cid=r['id'];card=tk.Frame(self.inner,bg='#ffffff',highlightbackground='#d5e0ee',highlightthickness=1,padx=4,pady=3);card.pack(fill='x',padx=3,pady=3);self.cards[cid]=card
            card.columnconfigure(1,weight=1)
            try:
                with Image.open(root/r['image']) as f:im=f.convert('RGB');im.thumbnail((76,102),Image.Resampling.LANCZOS)
                pic=ImageTk.PhotoImage(im);self.photos.append(pic);thumb=tk.Label(card,image=pic,bg='#e8eef6',cursor='hand2');thumb.grid(row=0,column=0,rowspan=4,sticky='nsew',padx=(0,4));thumb.bind('<Button-1>',lambda e,k=cid:self.select(k))
            except OSError:tk.Label(card,text='Sem imagem',bg='#e8eef6').grid(row=0,column=0,rowspan=4)
            txt=formatter(r);quality={'nitida':'✓ Nítida','recapturar':'Recapturar','incerta':'Incerta'}.get(r.get('capture_quality'),'A conferir')
            title=tk.Label(card,text=f"{r['seconds']:.1f}s • {txt}",font=('Segoe UI Semibold',8),anchor='w',bg='white',fg='#172945',wraplength=158,justify='left');title.grid(row=0,column=1,sticky='ew')
            title.bind('<Button-1>',lambda e,k=cid:self.select(k))
            qr=tk.Frame(card,bg='white');qr.grid(row=1,column=1,sticky='ew',pady=2)
            for j,(text,ok,color) in enumerate([('✓ Aprovar',True,'#087d57'),('✗ Negar',False,'#c83a4a')]):
                tk.Button(qr,text=text,bg=color,fg='white',activebackground=color,activeforeground='white',font=('Segoe UI Semibold',8),bd=0,padx=3,pady=2,cursor='hand2',command=lambda k=cid,v=ok:self.quality(k,v)).grid(row=0,column=j,sticky='ew',padx=1);qr.columnconfigure(j,weight=1)
            n0=str(r.get('leaf') if folio else r.get('number')) if r.get('number') and not r.get('identity_needs_review') else ''
            side0=r.get('side','') if r.get('number') and not r.get('identity_needs_review') else ''
            if cid not in self.drafts:self.drafts[cid]=(n0,side0 or '')
            n,side=self.drafts[cid];nv=tk.StringVar(value=n);sv=tk.StringVar(value=side)
            line=tk.Frame(card,bg='white');line.grid(row=2,column=1,sticky='ew')
            tk.Label(line,text='Nº',bg='white',font=('Segoe UI',8)).pack(side='left')
            entr=ttk.Entry(line,textvariable=nv,width=4);entr.pack(side='left',padx=2)
            if folio:ttk.Combobox(line,textvariable=sv,values=['frente','verso'],state='readonly',width=6).pack(side='left')
            def update(*_,k=cid,nv=nv,sv=sv):self.drafts[k]=(nv.get(),sv.get())
            nv.trace_add('write',update);sv.trace_add('write',update)
            def save(k=cid,nv=nv,sv=sv):self.identify(k,nv.get(),sv.get())
            entr.bind('<Return>',lambda e,fn=save:fn())
            bottom=tk.Frame(card,bg='white');bottom.grid(row=3,column=1,sticky='ew',pady=1)
            ttk.Button(bottom,text='Salvar',width=5,command=save).pack(side='left');ttk.Button(bottom,text='Marcar nº',command=lambda k=cid:self.mark(k)).pack(side='right')
            tk.Label(card,text=quality,bg='white',fg='#52647c',font=('Segoe UI',7)).grid(row=4,column=1,sticky='w')
            for child in (card,title,qr,line,bottom):child.bind('<MouseWheel>',self.wheel)
        self.inner.update_idletasks();self.cv.configure(scrollregion=self.cv.bbox('all'));self.cv.yview_moveto(old_y);self.highlight(selected)
    def highlight(self,cid,scroll=False):
        for k,card in self.cards.items():
            card.configure(highlightbackground='#2360d9' if k==cid else '#d5e0ee',highlightthickness=2 if k==cid else 1)
        if scroll and cid in self.cards:
            card=self.cards[cid];self.inner.update_idletasks();h=max(1,self.inner.winfo_height());y=card.winfo_y();vh=self.cv.winfo_height();lo,hi=self.cv.yview()
            if y/h<lo or (y+card.winfo_height())/h>hi:self.cv.yview_moveto(max(0,(y-vh/3)/h))
