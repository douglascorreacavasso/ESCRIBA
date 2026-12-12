"""Identidade visual editorial: tinta, pergaminho e ouro antigo."""
from tkinter import ttk
INK='#182e35'
PAPER='#f6f0e3'
PANEL='#fffaf0'
GOLD='#bd9754'
MUTED='#596568'
TEAL='#275b59'

def aplicar(root):
    root.configure(bg=PAPER)
    root.option_add('*Font','{Segoe UI} 10')
    root.option_add('*Listbox.background',PANEL)
    root.option_add('*Listbox.foreground',INK)
    root.option_add('*Listbox.selectBackground',TEAL)
    root.option_add('*Listbox.selectForeground','#ffffff')
    root.option_add('*Listbox.relief','flat')
    root.option_add('*Text.background',PANEL)
    root.option_add('*Text.foreground',INK)
    root.option_add('*Text.insertBackground',INK)
    root.option_add('*Text.relief','flat')
    s=ttk.Style(root);s.theme_use('clam')
    s.configure('.',font=('Segoe UI',10),background=PAPER,foreground=INK)
    s.configure('TFrame',background=PAPER)
    s.configure('TLabel',background=PAPER,foreground=INK)
    s.configure('TButton',padding=(10,7),background=PANEL,foreground=INK,bordercolor='#d6c8ad',relief='flat')
    s.map('TButton',background=[('active','#e9ddc4'),('disabled','#ede8dd')],foreground=[('disabled','#90928b')])
    s.configure('Continuar.TButton',font=('Segoe UI',11,'bold'),background=TEAL,foreground='#fffaf0',padding=(17,12),bordercolor=TEAL)
    s.map('Continuar.TButton',background=[('active','#36736d'),('disabled','#829b95')],foreground=[('disabled','#eeeeee')])
    s.configure('Mast.TFrame',background=INK)
    s.configure('Mast.TLabel',background=INK,foreground='#f4e7c9',font=('Georgia',26,'bold'))
    s.configure('MastSub.TLabel',background=INK,foreground='#d4c3a0',font=('Segoe UI',10))
    s.configure('Section.TLabel',font=('Georgia',13,'bold'),foreground=TEAL)
    s.configure('Muted.TLabel',foreground=MUTED,font=('Segoe UI',9))
    s.configure('Metric.TLabel',font=('Georgia',22,'bold'),foreground=TEAL,background=PANEL)
    s.configure('Card.TFrame',background=PANEL,relief='solid',borderwidth=1)
    s.configure('Card.TLabel',background=PANEL,foreground=MUTED,font=('Segoe UI',9))
    s.configure('TNotebook',background=PAPER,borderwidth=0)
    s.configure('TNotebook.Tab',padding=(14,8),background='#e6dcc9')
    s.map('TNotebook.Tab',background=[('selected',PANEL)],foreground=[('selected',TEAL)])
    s.configure('Horizontal.TProgressbar',background=TEAL,troughcolor='#e5d9c2',bordercolor='#e5d9c2')
    s.configure('TLabelframe',background=PAPER,bordercolor='#d6c8ad')
    s.configure('TLabelframe.Label',background=PAPER,foreground=TEAL,font=('Georgia',11,'bold'))
    return s
