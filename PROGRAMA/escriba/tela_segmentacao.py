import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
import cv2
from .segmentacao import analisar, visualizar
from .laboratorio import save

def abrir(app):
    if not app.b or not app.p: raise ValueError("Selecione uma página.")
    pasta=app.lab.base/app.b/app.p
    mask=cv2.imread(str(pasta/"tinta.png"),0)
    if mask is None: raise ValueError("Imagem de tinta indisponível.")
    mask=255-mask
    d=analisar(mask)
    save(pasta/"segmentacao_alternativa.json",d)
    im=visualizar(mask,d)
    cv2.imwrite(str(pasta/"segmentacao_alternativa.png"),im)
    win=tk.Toplevel(app);win.title("Segmentação alternativa — revisão")
    ttk.Label(win,text=f"{len(d['componentes'])} componentes catalogados; verde: texto candidato; rosa: estrutura; cinza: microtraços; laranja: cortes candidatos.").pack()
    ttk.Label(win,text="Não modifica o alfabeto ou os recortes existentes.").pack()
    canvas=tk.Canvas(win,width=900,height=650);canvas.pack(fill="both",expand=True)
    pil=Image.fromarray(cv2.cvtColor(im,cv2.COLOR_BGR2RGB));pil.thumbnail((900,650))
    canvas.photo=ImageTk.PhotoImage(pil);canvas.create_image(0,0,anchor="nw",image=canvas.photo)
