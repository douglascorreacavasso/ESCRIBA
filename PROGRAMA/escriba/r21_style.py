"""Consistent R21 native UI visual tokens; rounded controls, no mockup bitmaps."""
from tkinter import ttk
from PIL import Image,ImageDraw,ImageTk

def _surface(root,fill,stroke,r=5):
    scale=3;size=18
    im=Image.new('RGBA',(size*scale,size*scale),(0,0,0,0))
    d=ImageDraw.Draw(im);d.rounded_rectangle((1*scale,1*scale,(size-2)*scale,(size-2)*scale),radius=r*scale,fill=fill,outline=stroke,width=scale)
    return ImageTk.PhotoImage(im.resize((size,size),Image.Resampling.LANCZOS),master=root)

def apply_r21(root):
    s=ttk.Style(root)
    bg='#f5f7fa';card='#ffffff';ink='#10243c';border='#d5dee9';blue='#1659df'
    if not getattr(root,'_r21_rounded_assets',None):
        specs=[
         ('WButton',card,border,'#edf4ff','#d5e4fc','#edf0f4','#a8b5c5',ink),
         ('WPrimary',blue,blue,'#2368eb','#124abf','#c8d0de','#c8d0de','#ffffff'),
         ('WActive','#e6efff','#9abdf4','#d8e8ff','#bed7fc','#eef1f6','#d5dee9','#0f49af'),
         ('R21Global','#eaf0f7','#eaf0f7','#dce9fc','#cbdef7','#edf0f5','#e0e7ef',ink),
         ('R21GlobalActive',blue,blue,'#2469e9','#104bc6','#c8d0de','#c8d0de','#ffffff'),
         ('R20Tool','#f6f8fc','#dce4ee','#e5eefc','#ccddf7','#e8edf4','#dce4ee',ink)]
        assets={}
        for prefix,base,line,hover,pressed,disabled,dl,fg in specs:
            pics=[_surface(root,x,y) for x,y in [(base,line),(hover,line),(pressed,line),(disabled,dl)]]
            element='R21.'+prefix+'.border'
            try:s.element_create(element,'image',pics[0],('disabled',pics[3]),('pressed',pics[2]),('active',pics[1]),border=6,sticky='nsew')
            except Exception:pass
            s.layout(prefix+'.TButton',[(element,{'sticky':'nsew','children':[('Button.padding',{'sticky':'nsew','children':[('Button.label',{'sticky':'nsew'})]})]})])
            assets[prefix]=pics
        # Native ttk Scale retains the keyboard / mouse mechanics; only its theme
        # trough and slider art are replaced with the approved pale-blue rail/blue ring.
        track=Image.new('RGBA',(20,8),(0,0,0,0));td=ImageDraw.Draw(track);td.rounded_rectangle((0,2,19,5),2,fill='#d9e5f5',outline='#a9bfdc')
        knob=Image.new('RGBA',(18,18),(0,0,0,0));kd=ImageDraw.Draw(knob);kd.ellipse((1,1,16,16),fill='#ffffff',outline='#1659df',width=3)
        tp=ImageTk.PhotoImage(track,master=root);kp=ImageTk.PhotoImage(knob,master=root)
        try:
            s.element_create('R21.Horizontal.Scale.trough','image',tp,border=3,sticky='ew')
            s.element_create('R21.Horizontal.Scale.slider','image',kp,sticky='')
            s.layout('Horizontal.TScale',[('R21.Horizontal.Scale.trough',{'sticky':'ew','children':[('R21.Horizontal.Scale.slider',{'side':'left','sticky':''})]})])
        except Exception:pass
        assets['scale']=[tp,kp]
        root._r21_rounded_assets=assets
    for name,color in [('W.TFrame',bg),('WCard.TFrame',card),('WInner.TFrame',card),('WNav.TFrame',card),('Mast.TFrame',card)]:
        s.configure(name,background=color)
    s.configure('WCard.TFrame',background=card,relief='solid',borderwidth=1,bordercolor=border)
    s.configure('WSelected.TFrame',background='#e8f1ff',borderwidth=2,bordercolor=blue,relief='solid')
    for style,c,fg,font in [('WTitle.TLabel',bg,ink,('Segoe UI Semibold',15)),('WHead.TLabel',card,ink,('Segoe UI Semibold',11)),('WCard.TLabel',card,ink,('Segoe UI',10)),('WMuted.TLabel',card,'#5d6c81',('Segoe UI',9)),('W.TLabel',bg,ink,('Segoe UI',10))]:
        s.configure(style,background=c,foreground=fg,font=font)
    for name,color,fg,pad,font in [
      ('WPrimary',blue,'#ffffff',(9,4),('Segoe UI Semibold',10)),('WButton',card,ink,(7,3),('Segoe UI',10)),
      ('WActive','#e6efff','#0f49af',(7,3),('Segoe UI Semibold',10)),
      ('R21Global','#eaf0f7',ink,(6,8),('Segoe UI Semibold',9)),('R21GlobalActive',blue,'#ffffff',(6,8),('Segoe UI Semibold',9)),
      ('R20Tool','#f6f8fc',ink,(5,2),('Segoe UI',9))]:
        s.configure(name+'.TButton',background=color,foreground=fg,padding=pad,font=font,relief='flat')
        s.map(name+'.TButton',foreground=[('disabled','#8b98aa'),('active',fg)])
    s.configure('TCombobox',fieldbackground=card,background=card,foreground=ink,bordercolor=border,arrowcolor='#60728a',padding=(5,3))
    s.map('TCombobox',fieldbackground=[('readonly',card),('disabled','#edf0f4')],selectbackground=[('readonly',card)],selectforeground=[('readonly',ink)])
    s.configure('TCheckbutton',background=card,foreground=ink,font=('Segoe UI',10))
    s.configure('TRadiobutton',background=card,foreground=ink,font=('Segoe UI',10))
    s.configure('TEntry',fieldbackground=card,foreground=ink,bordercolor=border,padding=3)
    s.configure('TMenubutton',background='#eaf0f7',foreground=ink,padding=(8,5))

