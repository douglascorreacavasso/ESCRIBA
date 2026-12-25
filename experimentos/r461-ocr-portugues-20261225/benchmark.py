"""Preregistered synthetic only benchmark. No true manuscript or graphical symbols."""
import json,hashlib,time,statistics,math,sys,os
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from adapter import ROOT,Candidate,graph_for,digest
from oracle import audit
E=ROOT/'evidence';E.mkdir(exist_ok=True)
F=ROOT/'fixtures';F.mkdir(exist_ok=True)
# Distinct families. Printed typefaces, standard Portuguese, not handwriting/HTR.
TRAIN=['Ação em português: revisão de texto.','A biblioteca abre às oito horas.','O jardim possui flores amarelas.','O relógio marca três e meia.','A oficina preparou novas amostras.','O relatório contém quatro páginas.','A ponte recebe luz ao amanhecer.','Consulta rápida de informações.','O professor corrigiu os exercícios.','A árvore cresce perto da janela.']
DEV=['A feira começa no próximo sábado.','A gráfica entregou vinte cartazes.','O painel mostra a previsão diária.','A coleção reúne livros de ciência.','As crianças fizeram uma experiência.','O comércio funciona até as dezoito.']
HOLDOUT=['A estação recebeu novos visitantes.','A praça central tem iluminação pública.','A pesquisa registrou três observações.','O museu preserva histórias da região.','O restaurante organiza o cardápio.','A viagem começa depois do almoço.','A escola oferece cursos de música.','A cerâmica recebeu acabamento azul.','O catálogo ganhou uma nova edição.','A recepção confirmou o horário.','O calendário contém datas importantes.','O teatro apresentou uma peça breve.','O arquivo registrou versões anteriores.','A exposição reúne objetos históricos.']
FONTS=['arial.ttf','calibri.ttf','times.ttf']
def fixture(name,phrase,idx,split,blank=False):
 multiline=idx%3==2 and not blank
 if multiline:
  split_at=len(phrase.split())//2
  words=phrase.split();text=' '.join(words[:split_at])+'\n'+' '.join(words[split_at:])
 else:text=phrase
 w,h=1080,(260 if multiline else 190)
 font=ImageFont.truetype(str(Path(os.getenv('WINDIR','C:/Windows'))/'Fonts'/FONTS[(idx+{'train':0,'dev':1,'holdout':2}.get(split,0))%3]),42+(idx%3)*4)
 im=Image.new('RGB',(w,h),(255,255,255));d=ImageDraw.Draw(im)
 if not blank:d.multiline_text((32,35),text,font=font,fill=(0,0,0),spacing=18)
 path=F/(name+'.png')
 if path.exists():raise ValueError('fresh fixture required')
 im.save(path)
 return {'fixture':name,'fixtureSha':hashlib.sha256(path.read_bytes()).hexdigest(),'width':w,'height':h,'pixels':w*h,'psm':6 if multiline or blank else 7},text
def percentile(xs,k):return sorted(xs)[min(len(xs)-1,math.ceil(len(xs)*k)-1)]
def timing(xs):return {'n':len(xs),'p50_ms':statistics.median(xs),'p95_ms':percentile(xs,.95)}
def main():
 c=Candidate();cases=[]
 for split,rows in [('train',TRAIN),('dev',DEV),('holdout',HOLDOUT)]:
  for i,phrase in enumerate(rows):
   image,truth=fixture(split+'-'+str(i),phrase,i,split)
   q={'sourceDigest':c.sourceDigest,'operation':'ocr_printed','goal':'portuguese_text_candidate','language':'por','split':split,'authorized':True,'synthetic':True,**image}
   cases.append({'split':split,'q':q,'expected':truth})
 # Independent negative inputs: all synthetic, data are known, no user path.
 invalid=[('authorized',None),('authorized',False),('synthetic',False),('sourceDigest','stale'),('fixtureSha','0'*64),('language','xx'),('psm',99),('pixels',1),('fixture','../forbidden')]
 for i,(k,v) in enumerate(invalid):
  image,_=fixture('negative-'+str(i),'Entrada sintética de controle.',i,'negative')
  q={'sourceDigest':c.sourceDigest,'operation':'ocr_printed','goal':'portuguese_text_candidate','language':'por','split':'holdout','authorized':True,'synthetic':True,**image};q[k]=v
  cases.append({'split':'negative','q':q,'expected':None})
 image,_=fixture('blank-negative','',0,'negative',True)
 cases.append({'split':'negative','q':{'sourceDigest':c.sourceDigest,'operation':'ocr_printed','goal':'portuguese_text_candidate','language':'por','split':'holdout','authorized':True,'synthetic':True,**image},'expected':None})
 prereg=E/'prereg.json';prereg.write_text(json.dumps({'cases':cases,'method':'synthetic printed Portuguese fixtures, separate topic splits, independent exact whitespace-normalized truth/CER and Bellman-Ford; no retune; negative graph evidence zero; cold warm fresh native'},ensure_ascii=False,indent=2),'utf8')
 results=[];cold=[];warm=[]
 for i,row in enumerate(cases):
  q=row['q'];split=row['split'];truth=row['expected']
  if split=='dev' and not c.coords:
   geom=c.coordinates();(E/'coordinates-proof.json').write_text(json.dumps(geom,indent=2),'utf8')
  if split=='holdout':
   g=graph_for(q['psm']);target='recipe:line' if q['psm']==7 else 'recipe:block';key=digest([c.revision,g,'source:synthetic',target])
   with c.db:c.db.execute('delete from route_cache where key=?',(key,))
  start=time.perf_counter();r=c.execute(q,'es-ocr-cold-'+str(i));ms=(time.perf_counter()-start)*1000
  g=graph_for(q['psm']) if truth is not None else None
  a=audit(q,truth,r,g);rec={'i':i,'split':split,'oracle':a,'cold_ms':ms,'nativeApproved':r['final']['approved'],'reason':r['final'].get('reason') or (r.get('native') or {}).get('error')}
  if truth is not None:c.oracle_result('es-ocr-cold-'+str(i),split,bool(a['pass']),digest(a))
  if split=='holdout':
   start=time.perf_counter();s=c.execute(q,'es-ocr-warm-'+str(i));wm=(time.perf_counter()-start)*1000
   b=audit(q,truth,s,g);cold.append(ms);warm.append(wm)
   rec.update(warm_ms=wm,warm_oracle=b,fresh_native=not s['replayed'] and (s.get('native') or {}).get('proof_id')!=(r.get('native') or {}).get('proof_id'),same_text=(s.get('native') or {}).get('native_receipt',{}).get('texto')==(r.get('native') or {}).get('native_receipt',{}).get('texto'))
   c.oracle_result('es-ocr-warm-'+str(i),split,bool(b['pass']),digest(b))
  results.append(rec);print(i,split,'pass',a['pass'],'native',r['final']['approved'],'ms',round(ms,1),a.get('observed',''),flush=True)
 counts=c.stats();c.db.close();d=Candidate();before=d.stats()['tables'];replay=d.execute(cases[0]['q'],'es-ocr-cold-0');after=d.stats()['tables']
 restart={'replay':replay['replayed'],'no_new_native_receipt':before==after,'coordinates_reload':len(d.coords)>0}
 try:d.execute({**cases[0]['q'],'pixels':1},'es-ocr-cold-0');restart['conflicting_id_rejected']=False
 except ValueError:restart['conflicting_id_rejected']=True
 # Explicit split mismatch cannot be used as training.
 try:d.oracle_result('es-ocr-cold-16','train',True,'a'*64);restart['split_mismatch_rejected']=False
 except (ValueError,sqlite3.IntegrityError):restart['split_mismatch_rejected']=True
 # Integrity faults only candidate DB; restore exact prior bytes afterward.
 q=cases[16]['q'];g=graph_for(q['psm']);key=digest([d.revision,g,'source:synthetic','recipe:line' if q['psm']==7 else 'recipe:block'])
 raw=d.db.execute('select data from route_cache where key=?',(key,)).fetchone()[0];bad=json.loads(raw);bad['cost']+=1
 with d.db:d.db.execute('update route_cache set data=? where key=?',(json.dumps(bad),key))
 try:d.route(q['psm']);restart['corrupt_route_rejected']=False
 except ValueError:restart['corrupt_route_rejected']=True
 finally:
  with d.db:d.db.execute('update route_cache set data=? where key=?',(raw,key))
 pk=digest([d.revision,q]);raw=d.db.execute('select body from preflight where key=?',(pk,)).fetchone()[0];bad=json.loads(raw);bad['approved']=False
 with d.db:d.db.execute('update preflight set body=? where key=?',(json.dumps(bad),pk))
 try:d.plan(q);restart['corrupt_preflight_rejected']=False
 except ValueError:restart['corrupt_preflight_rejected']=True
 finally:
  with d.db:d.db.execute('update preflight set body=? where key=?',(raw,pk))
 negative_graph=d.db.execute("select count(*) from graph_evidence where id in (select id from receipts where json_extract(final,'$.approved')=0)").fetchone()[0]
 non_train=d.db.execute("select count(*) from train_proofs where id not in (select id from graph_evidence where split='train')").fetchone()[0]
 d.check_model()
 out={'scope':'printed synthetic Portuguese, no HTR/manuscript/translation R28; Tesseract pretrained, no OCR weight training','prereg_sha':hashlib.sha256(prereg.read_bytes()).hexdigest(),'results':results,'verified':sum(r['oracle']['pass'] for r in results),'total':len(results),'by_split':{split:{'n':sum(x['split']==split for x in results),'oracle_pass':sum(x['split']==split and x['oracle']['pass'] for x in results)} for split in ['train','dev','holdout','negative']},'holdout_exact_repeat':sum(x.get('warm_oracle',{}).get('pass',False) and x['fresh_native'] and x['same_text'] for x in results),'cold':timing(cold),'warm':timing(warm),'restart':restart,'negative_graph':negative_graph,'non_train_coordinate_training':non_train,'weights_unchanged':True,'promotion':False,'stats':d.stats()}
 (E/'summary.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),'utf8')
 print(json.dumps({k:v for k,v in out.items() if k!='results'},ensure_ascii=False,indent=2))
 return 0 if out['verified']==out['total'] and out['holdout_exact_repeat']==len(HOLDOUT) and all(restart.values()) else 2
import sqlite3
if __name__=='__main__':sys.exit(main())

