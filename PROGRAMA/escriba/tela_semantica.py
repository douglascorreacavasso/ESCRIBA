import tkinter as tk
from tkinter import ttk,messagebox
from .semantica import Semantica

def abrir(app):
    if not app.p:return messagebox.showinfo("Escriba","Selecione uma página.")
    m=Semantica(app.lab,app.b,app.p);w=tk.Toplevel(app);w.title("Composições experimentais");w.geometry("900x650")
    regs=m.q.estado()
    head=ttk.Frame(w,style='Mast.TFrame',padding=(8,4));head.pack(fill='x')
    heading=ttk.Label(head,text="Marque os quadros na tela Quadros antes de investigar.",style='MastSub.TLabel',wraplength=600);heading.pack(side='left',fill='x',expand=True)
    head.bind('<Configure>',lambda e:heading.configure(wraplength=max(240,e.width-240)),add='+')
    from .frameless import install
    install(w,head,(heading,),compact=True)
    bar=ttk.Frame(w);bar.pack(fill="x")
    e=ttk.Combobox(bar,values=[x["id"] for x in regs if x["tipo"]=="elemento"],state="readonly",width=8);e.pack(side="left")
    r=ttk.Combobox(bar,values=[x["id"] for x in regs if x["tipo"]=="receita"],state="readonly",width=8);r.pack(side="left")
    st=ttk.Combobox(bar,values=["favorável","contrária","confirmado","refutado"],state="readonly");st.set("favorável");st.pack(side="left")
    peso=tk.StringVar(value="0.6");ttk.Entry(bar,textvariable=peso,width=6).pack(side="left")
    out=tk.Text(w,wrap="word");out.pack(fill="both",expand=True)
    def safe(f):
        try:f()
        except Exception as ex:messagebox.showerror("Escriba",str(ex),parent=w)
    def pista():
        if st.get() in ("confirmado","refutado") and not messagebox.askyesno("Restrição","Aplicar restrição explícita do usuário?",parent=w):return
        m.pista(e.get(),r.get(),st.get(),float(peso.get()));out.insert("end","Pista registrada.\n")
    ttk.Button(bar,text="Registrar pista",command=lambda:safe(pista)).pack(side="left")
    ttk.Button(bar,text="Desfazer pista",command=lambda:safe(m.desfazer)).pack(side="left")
    controls=ttk.Frame(w);controls.pack(fill="x")
    minimo=tk.StringVar(value="2");ttk.Label(controls,text="Mínimo de elementos").pack(side="left");ttk.Entry(controls,textvariable=minimo,width=5).pack(side="left")
    def rodar(f):
        res=m.analisar(f,int(minimo.get()));out.delete("1.0","end")
        for rec,a in res["resultados"].items():
            out.insert("end",f"{rec}: {a['estado']} — {a['total']} combinações; {a.get('empates_no_topo',0)} empates no topo\n")
            for c in a["candidatos"]:out.insert("end",f"  {', '.join(c['elementos'])} | índice {c['score']:.4f}\n")
        out.insert("end","\nNão constitui tradução nem receita química utilizável.")
    for t,f in [("Comparar original",False),("Comparar fusão",True)]:ttk.Button(controls,text=t,command=lambda f=f:safe(lambda:rodar(f))).pack(side="left")
