"""M4B: ranking de composições, sem transformar escores em probabilidades."""
import itertools, math, json, hashlib, time
from .laboratorio import save
from .quadros import Quadros

def classificar(elementos, evidencias, pistas=(), minimo=2, maximo=None, limite=10):
    els=sorted(set(elementos)); n=len(els); maximo=n if maximo is None else maximo
    if not 1<=minimo<=maximo<=n<=16 or not 1<=limite<=100: raise ValueError("Limites inválidos (máximo 16 elementos).")
    scores={}; disponiveis=0
    for e in els:
        v=evidencias.get(e)
        if v is not None:
            v=float(v)
            if not math.isfinite(v) or not -1<=v<=1: raise ValueError("Evidência inválida")
            disponiveis+=1
        scores[e]=0. if v is None else v
    obrig=set(); proib=set()
    for p in pistas:
        e=p["elemento"]; peso=float(p["peso"]); estado=p["estado"]
        if e not in scores or not math.isfinite(peso) or not 0<=peso<=1: raise ValueError("Pista inválida")
        if estado=="confirmado": obrig.add(e)
        elif estado=="refutado": proib.add(e)
        elif estado=="favorável": scores[e]+=peso
        elif estado=="contrária": scores[e]-=peso
        else: raise ValueError("Estado inválido")
    if obrig & proib: return {"estado":"contradição explícita","candidatos":[],"total":0}
    candidatos=[]
    for k in range(minimo,maximo+1):
        for c in itertools.combinations(els,k):
            s=set(c)
            if not obrig<=s or s&proib: continue
            candidatos.append({"elementos":list(c),"score":round(sum(scores[e] for e in c),8)})
    candidatos.sort(key=lambda c:(-c["score"],c["elementos"]))
    total=len(candidatos)
    if not total: estado="restrições incompatíveis"
    elif max(c["score"] for c in candidatos)-min(c["score"] for c in candidatos)<1e-8: estado="sem discriminação"
    else: estado="experimental"
    return {"estado":estado,"total":total,"candidatos":candidatos[:limite],"empates_no_topo":sum(c["score"]==candidatos[0]["score"] for c in candidatos) if total else 0,"evidencias_visuais":disponiveis,"nota":"Ranking heurístico; não comprova composição, ordem, quantidade ou tradução."}

class Semantica:
    def __init__(self,lab,livro,pagina):
        self.q=Quadros(lab,livro,pagina)
        self.path=self.q.folder/"semantica.json"
    def estado(self):
        return json.loads(self.path.read_text(encoding="utf8")) if self.path.exists() else {"pistas":[],"historico":[]}
    def assinatura(self):
        return hashlib.sha256(json.dumps(self.q.estado(),sort_keys=True).encode()).hexdigest()
    def pista(self,e,r,estado,peso):
        regs={x["id"]:x["tipo"] for x in self.q.estado()}
        if regs.get(e)!="elemento" or regs.get(r)!="receita": raise ValueError("Quadro inexistente")
        classificar([e],{},[dict(elemento=e,estado=estado,peso=peso)],1)
        s=self.estado();s["pistas"].append(dict(elemento=e,receita=r,estado=estado,peso=float(peso),assinatura=self.assinatura(),hora=time.time()))
        save(self.path,s)
    def desfazer(self):
        s=self.estado()
        if s["pistas"]: s["pistas"].pop();save(self.path,s)
    def analisar(self,fusao=False,minimo=2,maximo=None):
        regs=self.q.estado();els=[x["id"] for x in regs if x["tipo"]=="elemento"]; recs=[x["id"] for x in regs if x["tipo"]=="receita"]
        if not els or not recs: raise ValueError("Marque elementos e receitas primeiro.")
        rows=self.q.matriz(fusao); s=self.estado(); assinatura=self.assinatura(); out={}
        for r in recs:
            vals={x["elemento"]:x["resultado"]["score"] for x in rows if x["receita"]==r and x["resultado"] is not None}
            # Centrar por receita: correspondências fracas não viram evidência positiva absoluta.
            centro=sum(vals.values())/len(vals) if vals else 0
            ev={e:(v-centro)/2 for e,v in vals.items()}
            ps=[p for p in s["pistas"] if p["receita"]==r and p["assinatura"]==assinatura]
            out[r]=classificar(els,ev,ps,minimo,maximo)
        registro={"hora":time.time(),"assinatura":assinatura,"fonte":"fusao" if fusao else "original","minimo":minimo,"maximo":maximo,"resultados":out}
        s["historico"].append(registro);save(self.path,s);return registro
