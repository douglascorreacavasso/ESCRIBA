
import tkinter as tk
from tkinter import ttk,filedialog,messagebox,simpledialog
from PIL import Image,ImageTk
import io,base64,json
from .evidencias import importar,anotar

def abrir(app):
    pasta=app.lab.base/app.b
    win=tk.Toplevel(app);win.title("Atlas de evidências");win.geometry("1000x650")
    barra=ttk.Frame(win);barra.pack(fill="x")
    from .frameless import install
    install(win,barra,compact=True)
    body=ttk.Panedwindow(win,orient="horizontal");body.pack(fill="both",expand=True)
    left=ttk.Frame(body);right=ttk.Frame(body);body.add(left,weight=1);body.add(right,weight=2)
    lista=tk.Listbox(left,exportselection=False,width=45);lista.pack(fill="both",expand=True)
    img=ttk.Label(right);img.pack();detalhe=tk.Text(right,wrap="word",height=13);detalhe.pack(fill="both",expand=True)
    st={"atlas":None,"r":None,"photo":None}
    def selecionar(e=None):
        if not lista.curselection():return
        r=st["atlas"]["regioes"][lista.curselection()[0]];st["r"]=r
        im=Image.open(io.BytesIO(base64.b64decode(r["miniatura"])));im.thumbnail((430,350));st["photo"]=ImageTk.PhotoImage(im);img.configure(image=st["photo"])
        rel=[h["observacao"] for h in st["atlas"].get("relacoes",[]) if r["id"] in h["regioes"]]
        notas=[]
        for p in pasta.glob("nota_evidencia_*.json"):
            n=json.loads(p.read_text(encoding="utf8"))
            if n.get("regiao")==r["id"]:notas.append(n["hipotese"])
        detalhe.delete("1.0","end");detalhe.insert("end",f"Página {r['pagina']} | {r['classe']}\n{r['observacao']}\nOrigem: {r['arquivo']}\nSHA-256: {r['sha256']}\nCaixa: {r['caixa']}\n\nSignificado e pronúncia: desconhecidos.\n\nRelações candidatas:\n"+"\n".join(rel)+"\n\nNotas locais:\n"+"\n".join(notas))
    def carregar(local=False):
        p=filedialog.askopenfilename(parent=win,initialdir=pasta if local else None,filetypes=[("Atlas JSON","*.json")])
        if not p:return
        try:
            _,d=importar(p,pasta);st.update(atlas=d,r=None,photo=None);img.configure(image="");detalhe.delete("1.0","end");lista.delete(0,"end")
            for r in d["regioes"]:lista.insert("end",f"{r['pagina']} • {r['classe']} • {r['observacao'][:40]}")
            if d["regioes"]:lista.selection_set(0);selecionar()
        except Exception as e:messagebox.showerror("Escriba",str(e),parent=win)
    def nota():
        if not st["r"]:return
        s=simpledialog.askstring("Hipótese","Anotação experimental (não é tradução)",parent=win)
        if s:
            try:anotar(pasta,st["atlas"],st["r"]["id"],s);selecionar()
            except Exception as e:messagebox.showerror("Escriba",str(e),parent=win)
    lista.bind("<<ListboxSelect>>",selecionar)
    for t,f in [("Importar atlas privado",carregar),("Reabrir atlas",lambda:carregar(True)),("Registrar hipótese",nota)]:ttk.Button(barra,text=t,command=f).pack(side="left")
