import tkinter as tk, tempfile,shutil
from pathlib import Path
import cv2,numpy as np
from escriba.tela_zoom import abrir
from tkinter import ttk
with tempfile.TemporaryDirectory() as d:
    p=Path(d)/"livro"/"p_1"/"original.bin";p.parent.mkdir(parents=True)
    a=np.full((200,200,3),240,np.uint8)
    cv2.circle(a,(100,100),32,(20,20,20),4);p.write_bytes(cv2.imencode(".png",a)[1].tobytes())
    root=tk.Tk();root.withdraw()
    w=abrir(root,p,[.2,.2,.8,.8]);root.update()
    btn=next(x for x in w.winfo_children() if isinstance(x,ttk.Button) and "Biblioteca de exemplares" in x.cget("text"))
    btn.invoke();root.update()
    win=next(x for x in w.winfo_children() if isinstance(x,tk.Toplevel))
    frame=next(x for x in win.winfo_children() if isinstance(x,ttk.Frame))
    entries=[x for x in frame.winfo_children() if isinstance(x,ttk.Entry) and not isinstance(x,ttk.Combobox)]
    entries[0].insert(0,"1");entries[1].insert(0,"controle")
    bars=[x for x in win.winfo_children() if isinstance(x,ttk.Frame)]
    next(x for x in bars[-1].winfo_children() if "Registrar" in x.cget("text")).invoke()
    root.update()
    txt=next(x for x in win.winfo_children() if isinstance(x,tk.Text))
    assert '"decisao": "incerto"' in txt.get("1.0","end")
    next(x for x in bars[-1].winfo_children() if "Buscar" in x.cget("text")).invoke();root.update()
    assert '"resultados": []' in txt.get("1.0","end")
    root.destroy()
print("UI Linux: abrir zoom, biblioteca, cadastrar incerto e consultar aprovados")
