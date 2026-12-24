"""Private run - paths received as args; reports stripped public aggregates separately."""
import argparse, json, pathlib, hashlib, sys, os, itertools, collections
os.environ["PYTHONDONTWRITEBYTECODE"]="1"
sys.dont_write_bytecode=True
import cv2,numpy as np
cv2.setNumThreads(1)

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load_image(src,row):
    p=src/row["file"]
    if sha(p)!=row["sha"]:raise RuntimeError("source checksum mismatch")
    im=cv2.imdecode(np.frombuffer(p.read_bytes(),np.uint8),cv2.IMREAD_COLOR)
    if im is None: raise RuntimeError("image unreadable")
    x,y,X,Y=row["roi"]
    return im[y:Y,x:X]
def metrics(row,pred,review):
    refs=[]
    for typ in ("clear","uncertain"):
        for j,b in enumerate(row[typ]):
            refs.append({"ref_id":typ+str(j),"bbox_xyxy":b,"visual_status":typ,"note":"manual visual region; no identity"})
    if row.get("nontext"):
        refs.append({"ref_id":"control","bbox_xyxy":row["roi"],"visual_status":"nontext_control","note":"diagram"})
    scored,_=review(pred,refs,row["roi"])
    clear=[s for s in scored if s["status_visual"]=="clear"]
    counts=collections.Counter(r["decision"] for r in clear)
    return dict(clear=len(clear),passed=counts["recorte_geometrico_aprovado"],omissions=counts["omissao_visivel"],fusion=counts["possivel_fusao_entre_referencias"],fragmentation=counts["fragmentacao_ou_sobreposicao"],inadequate=counts["caixa_inadequada"],control=len(pred) if row.get("nontext") else 0,total_proposals=len(pred),review=scored)
def evaluate_candidate(row,im,params,propose,review):
    x,y,_,_=row["roi"]; result=propose(im,*params)
    predictions=[{"id":str(k),"source_bbox_xyxy":[a+x,b+y,c+x,d+y],"native_bbox":[a,b,c-a,d-b],"type":"candidate"} for k,q in enumerate(result["proposals"]) for a,b,c,d in [q["bbox"]]]
    return metrics(row,predictions,review),predictions
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=pathlib.Path,required=True);p.add_argument("--source",type=pathlib.Path,required=True);p.add_argument("--r1",type=pathlib.Path,required=True);p.add_argument("--r2",type=pathlib.Path,required=True);p.add_argument("--r3",type=pathlib.Path,required=True);p.add_argument("--r4",type=pathlib.Path,required=True);a=p.parse_args()
    # Load the exact R1 native scan and evaluation routines; its prefix imports the native preparar/recortar_pagina.
    scope={};exec((a.r1/"run_audit.py").read_text(encoding="utf8").split("rows=[];ocr=[]")[0],scope)
    review,scan=scope["review"],scope["scan"]
    sys.path.insert(0,str(a.r2));from adaptive_clusters import propose as r2
    sys.path.insert(0,str(a.r3));from row_geometry import propose_row as r3
    sys.path.insert(0,str(a.r4));from local_seam import propose_local as r4
    from continuity_graph import propose_graph
    f=a.root/"reference-frozen.json";ref=json.loads(f.read_text(encoding="utf-8-sig"))
    rows=ref["rows"]; dev=[r for r in rows if r["split"]=="dev"]; res=[r for r in rows if r["split"]=="reserve"]
    fit_images={r["id"]:load_image(a.source,r) for r in dev}
    configs=[]
    for pars in itertools.product([.18,.23],[.08,.15],[.10,.20]):
        vals=[evaluate_candidate(r,fit_images[r["id"]],pars,propose_graph,review)[0] for r in dev]
        score=(sum(m["passed"] for m in vals),-sum(m["fusion"]+m["fragmentation"] for m in vals),-sum(m["omissions"] for m in vals),-sum(m["inadequate"] for m in vals))
        configs.append({"params":pars,"score":score})
    selected=max(configs,key=lambda c:tuple(c["score"]))
    lock={"ref_sha256":sha(f),"selected":selected,"configs":configs,"reservation_not_scored":True}
    (a.root/"fit-lock.json").write_text(json.dumps(lock,indent=2),encoding="utf8")
    print("LOCK",selected,flush=True)
    receipts=[]
    for row in dev+res:
        im=fit_images.get(row["id"])
        if im is None:im=load_image(a.source,row)
        x,y,_,_=row["roi"]
        pred,_,_=scan(im,a.root/(row["id"]+"-NATIVE"),(x,y),"roi")
        native=metrics(row,pred,review)
        base,_=evaluate_candidate(row,im,[.23,.08,.15],r2,review)
        prev3,_=evaluate_candidate(row,im,[.23,2],r3,review)
        prev4,_=evaluate_candidate(row,im,[.18,2,.8,.05],r4,review)
        new,newboxes=evaluate_candidate(row,im,selected["params"],propose_graph,review)
        receipts.append({"id":row["id"],"split":row["split"],"native":native,"r2":base,"r3":prev3,"r4":prev4,"r5":new,"r5_boxes":newboxes,"source_sha256":row["sha"],"semantic_approved":False})
        print(row["id"],{k:{q:v for q,v in m.items() if q!="review"} for k,m in [("native",native),("r2",base),("r3",prev3),("r4",prev4),("r5",new)]},flush=True)
    keys=("clear","passed","omissions","fusion","fragmentation","inadequate","control","total_proposals")
    summary={part:{meth:{k:sum(r[meth][k] for r in receipts if r["split"]==part) for k in keys} for meth in ("native","r2","r3","r4","r5")} for part in ("dev","reserve")}
    held=summary["reserve"];new=held["r5"];prev=max((held["r2"],held["r3"],held["r4"]),key=lambda m:m["passed"])
    gate=new["clear"]>0 and new["passed"]/new["clear"]>=.8 and new["passed"]>prev["passed"] and new["control"]==0 and new["omissions"]<=prev["omissions"] and new["fusion"]+new["fragmentation"]<=prev["fusion"]+prev["fragmentation"]
    for row in rows:assert sha(a.source/row["file"])==row["sha"]
    report={"summary":summary,"gate_passed":gate,"gate":"reserve >=80% single matched IoU, beats best of R2/R3/R4, no extra omissions or fusion/fragmentation, no control proposals; no promotion if failed","selection":selected,"source_bytes_preserved":True,"semantic_approved":False,"no_translation":True,"coverage":"four new faces, six selected lines and one diagram; not full pages","reviewed_regions":sum(len(r["clear"])+len(r["uncertain"]) for r in rows),"new_clear_regions":sum(len(r["clear"]) for r in rows),"receipt_count":len(receipts)}
    (a.root/"private-receipts.json").write_text(json.dumps(receipts,indent=2),encoding="utf8")
    (a.root/"public-summary.json").write_text(json.dumps(report,indent=2),encoding="utf8")
    print(json.dumps(report),flush=True)
if __name__=="__main__":main()
