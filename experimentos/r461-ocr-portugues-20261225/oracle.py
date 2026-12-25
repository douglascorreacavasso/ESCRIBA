"""Independent synthetic truth oracle. No adapter or native function imported."""
def norm(t):return ' '.join(t.split())
def edit(a,b):
 row=list(range(len(b)+1))
 for i,x in enumerate(a,1):
  n=[i]
  for j,y in enumerate(b,1):n.append(min(row[j]+1,n[-1]+1,row[j-1]+(x!=y)))
  row=n
 return row[-1]
def bf(graph,origin,target):
 nodes=graph['nodes'];best={origin:(0,(origin,))}
 for _ in range(len(nodes)-1):
  changed=False
  for a,b,w in graph['edges']:
   if a not in best:continue
   v=(best[a][0]+w,best[a][1]+(b,))
   if b not in best or v<best[b]:best[b]=v;changed=True
  if not changed:break
 return best.get(target)
def audit(q,expected,r,graph=None):
 if expected is None:return {'pass':not r['final']['approved'],'exact':False,'cer':None,'routeExact':None}
 n=r.get('native') or {};v=n.get('native_receipt',{});text=v.get('texto','')
 truth=norm(expected);observed=norm(text);exact=truth==observed
 cer=edit(observed,truth)/max(1,len(truth))
 route=n.get('route');target='recipe:line' if q['psm']==7 else 'recipe:block'
 reference=bf(graph,'source:synthetic',target)
 route_ok=bool(route and reference and route['cost']==reference[0] and tuple(route['path'])==reference[1])
 boxes=all(w['caixa'][0]>=0 and w['caixa'][1]>=0 and w['caixa'][0]+w['caixa'][2]<=q['width'] and w['caixa'][1]+w['caixa'][3]<=q['height'] for w in v.get('palavras',[]))
 return {'pass':bool(r['final']['approved'] and exact and route_ok and boxes and norm(n.get('explicit_lstm_text',''))==truth),'exact':exact,'cer':cer,'routeExact':route_ok,'boxes':boxes,'observed':text,'nativeApproved':r['final']['approved']}

