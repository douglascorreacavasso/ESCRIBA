"""Navegação entre telas principais, sem destruir a janela de origem."""
import tkinter as tk

def navegar(parent, abrir):
    # Preserva diálogos modais/auxiliares; somente chamadas explícitas navegam.
    atual=getattr(parent,'_tela_ativa',None)
    if atual is not None and atual.winfo_exists():
        atual.deiconify();atual.lift();atual.focus_set();return atual
    antes=set(parent.winfo_children())
    estado=parent.state()
    try:
        r=abrir()
        if isinstance(r,tk.Toplevel):filho=r
        else:
            novos=[x for x in parent.winfo_children() if x not in antes and isinstance(x,tk.Toplevel)]
            if len(novos)!=1:return r
            filho=novos[0]
        if not filho.winfo_exists():return r
        parent._tela_ativa=filho
        def restaurar(event):
            if event.widget is not filho:return
            try:
                if parent.winfo_exists():
                    parent._tela_ativa=None
                    parent.deiconify()
                    if estado=='zoomed':parent.state('zoomed')
                    parent.lift();parent.after_idle(parent.focus_set)
            except tk.TclError:pass
        filho.bind('<Destroy>',restaurar,add='+')
        # Algumas janelas já configuram a própria transição e fechamento seguro.
        parent.withdraw()
        filho.deiconify();filho.lift();filho.after_idle(filho.focus_set)
        return filho
    except Exception:
        if parent.winfo_exists():parent.deiconify()
        raise
