'use strict';
const fs=require('node:fs'),crypto=require('node:crypto'),vm=require('node:vm'),{performance}=require('node:perf_hooks'),assert=require('node:assert/strict');
const G=require('./flap-geometry.js'),Old=require('./original/flap-geometry.js'),T=require('./flap-thickness.js');
const H=p=>crypto.createHash('sha256').update(fs.readFileSync(p)).digest('hex');
const lock=JSON.parse(fs.readFileSync('prereg-lock.json'));for(const [k,v] of Object.entries(lock))assert.equal(H(k),v);
const start=performance.now(),checks={},ck=(k,b)=>{checks[k]=!!b};
const dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0),add=(a,b)=>a.map((x,i)=>x+b[i]),sub=(a,b)=>a.map((x,i)=>x-b[i]),mul=(a,k)=>a.map(x=>x*k),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],len=a=>Math.hypot(...a);
// Independent oracle: intersection halfspaces, all feasible triple-plane vertices,
// affine rank 3 => nonzero volume, lower rank => contact, no feasible vertex => separated.
function planes(p,t){const c=add(add(p.O,mul(p.U,p.w/2)),mul(p.V,p.h/2));return [p.U,p.V,p.N].flatMap((u,i)=>[u,mul(u,-1)].map(n=>({n,b:dot(n,c)+[p.w/2,p.h/2,t/2][i]})))}
function oracle(a,ta,b,tb){
 const p=[...planes(a,ta),...planes(b,tb)],v=[];
 for(let i=0;i<p.length;i++)for(let j=i+1;j<p.length;j++)for(let k=j+1;k<p.length;k++){
  const X=p[i],Y=p[j],Z=p[k],den=dot(X.n,cross(Y.n,Z.n));
  if(Math.abs(den)<1e-10)continue;
  const q=mul(add(add(mul(cross(Y.n,Z.n),X.b),mul(cross(Z.n,X.n),Y.b)),mul(cross(X.n,Y.n),Z.b)),1/den);
  if(p.every(r=>dot(r.n,q)<=r.b+1e-8)&&v.every(r=>len(sub(r,q))>1e-7))v.push(q);
 }
 if(!v.length)return 'separate';
 const dirs=v.slice(1).map(q=>sub(q,v[0]));
 for(let i=0;i<dirs.length;i++)for(let j=i+1;j<dirs.length;j++){
  const n=cross(dirs[i],dirs[j]);if(len(n)<1e-7)continue;
  if(dirs.some(d=>Math.abs(dot(n,d))>1e-6))return 'volume-overlap';
 }
 return 'contact';
}
function seeded(s){let z=s>>>0;return()=>{z=(Math.imul(1664525,z)+1013904223)>>>0;return z/4294967296}}
function axes(r){const A=r()*6.283185307179586,B=r()*2.4-1.2,C=r()*6.283185307179586;const ca=Math.cos(A),sa=Math.sin(A),cb=Math.cos(B),sb=Math.sin(B),cc=Math.cos(C),sc=Math.sin(C);return [[ca*cb,sa*cb,-sb],[ca*sb*sc-sa*cc,sa*sb*sc+ca*cc,cb*sc]]}
function panel(id,c,u,v,w,h){return G.panel(id,sub(sub(c,mul(u,w/2)),mul(v,h/2)),u,v,w,h)}
function simple(id,c,w=10,h=10){return panel(id,c,[1,0,0],[0,1,0],w,h)}
const counts={n:0,truth:{},nativeR14:{},coarseAABB:{},sat:{},nativeMissedVolume:0,nativeFalseVolumeProxy:0,coarseFalseVolume:0,candidateMismatch:0,swapMismatch:0,mutation:0};
function inc(obj,k){obj[k]=(obj[k]||0)+1}
// Coarse world AABB from independently enumerated box corners.
function bounds(p,t){let pts=p.vertices.flatMap(v=>[add(v,mul(p.N,t/2)),sub(v,mul(p.N,t/2))]);return [0,1,2].map(i=>[Math.min(...pts.map(v=>v[i])),Math.max(...pts.map(v=>v[i]))])}
function coarse(a,ta,b,tb){let A=bounds(a,ta),B=bounds(b,tb),over=A.map((x,i)=>Math.min(x[1],B[i][1])-Math.max(x[0],B[i][0]));return Math.min(...over)<-1e-4?'separate':Math.min(...over)<=1e-4?'contact':'volume-overlap'}
for(let seed=850000;seed<850080;seed++){
 const r=seeded(seed),uv=axes(r),wv=axes(r),w=4+r()*8,h=4+r()*8,W=4+r()*8,Hh=4+r()*8,ta=.3+r()*3,tb=.3+r()*3;
 for(const family of ['common-center','far','relative']){
  const c=family==='common-center'?[0,0,0]:family==='far'?[50,0,0]:[20*(r()-.5),20*(r()-.5),12*(r()-.5)];
  const a=panel('a',[0,0,0],...uv,w,h),b=panel('b',c,...wv,W,Hh),before=JSON.stringify([a,b]);
  const expected=oracle(a,ta,b,tb),actual=T.classify(a,ta,b,tb).kind,old=Old.classify(a,b).kind,ab=coarse(a,ta,b,tb);
  counts.n++;inc(counts.truth,expected);inc(counts.nativeR14,old);inc(counts.sat,actual);inc(counts.coarseAABB,ab);
  const nativeProxy=['interior-crossing','coplanar-overlap'].includes(old);
  if(expected==='volume-overlap'&&!nativeProxy)counts.nativeMissedVolume++;
  if(expected!=='volume-overlap'&&nativeProxy)counts.nativeFalseVolumeProxy++;
  if(expected!=='volume-overlap'&&ab==='volume-overlap')counts.coarseFalseVolume++;
  if(actual!==expected)counts.candidateMismatch++;
  if(T.classify(b,tb,a,ta).kind!==actual)counts.swapMismatch++;
  if(before!==JSON.stringify([a,b]))counts.mutation++;
 }
}
ck('240_new_pairs_oracle',counts.n===240&&counts.candidateMismatch===0);
ck('swap_invariant',counts.swapMismatch===0);ck('no_mutation',counts.mutation===0);
const a=simple('a',[0,0,0]);
for(const [z,want] of [[0,'volume-overlap'],[1.9,'volume-overlap'],[2,'contact'],[2.00005,'contact'],[2.0002,'separate'],[2.1,'separate']]){
 const b=simple('b',[0,0,z]);ck('parallel_gap_'+z,T.classify(a,2,b,2).kind===want);
}
ck('old_misses_parallel_nonzero_solid',Old.classify(a,simple('b',[0,0,1.9])).kind==='separate'&&T.classify(a,2,simple('b',[0,0,1.9]),2).kind==='volume-overlap');
ck('edge_touch',T.classify(a,2,simple('b',[10,0,0]),2).kind==='contact');
ck('corner_touch',T.classify(a,2,simple('b',[10,10,2]),2).kind==='contact');
const u=[Math.SQRT1_2,Math.SQRT1_2,0],v=[-Math.SQRT1_2,Math.SQRT1_2,0];
const d1=panel('d1',[0,0,0],u,v,12,3),d2=panel('d2',mul(v,4),u,v,12,3);
ck('rotated_aabb_false_positive',coarse(d1,1,d2,1)==='volume-overlap'&&oracle(d1,1,d2,1)==='separate'&&T.classify(d1,1,d2,1).kind==='separate');
const f=(id,parent,hinge,angle,x,y,w,h)=>({id,parent,hinge,angle,x,y,w,h,front:{hash:'authored-'+id},back:null});
const nested=[f('a','page','right',0,10,10,60,60),f('b','a','bottom',0,20,20,40,40)];
const before=JSON.stringify(nested),pose=JSON.stringify(Old.pose(nested,122,142));let rr=T.auditThickness(nested,122,142,3,3);
ck('native_pose_same',JSON.stringify(G.pose(nested,122,142))===pose);
ck('nested_native_lift_exposes_overlap',Old.audit(nested,122,142).warnings.length===0&&rr.state==='checked'&&rr.warnings.some(x=>x.a==='b'&&x.b==='a')&&rr.warnings.some(x=>x.a==='a'&&x.b==='page'));
ck('nested_touch_two_px',T.auditThickness(nested,122,142,2,2).contacts.length===2&&T.auditThickness(nested,122,142,2,2).warnings.length===0);
ck('nested_gap_one_px',T.auditThickness(nested,122,142,1,1).warnings.length===0);
ck('nested_source_intact',JSON.stringify(nested)===before);
ck('invalid_axis_length',T.classify({...a,U:[2,0,0]},1,a,1).kind==='abstain');
ck('invalid_axis_parallel',T.classify({...a,V:[1,0,0]},1,a,1).kind==='abstain');
ck('invalid_axis_handedness',T.classify({...a,N:[0,0,-1]},1,a,1).kind==='abstain');
ck('invalid_axis_nan',T.classify({...a,N:[0,NaN,1]},1,a,1).kind==='abstain');
ck('invalid_t_zero',T.auditThickness(nested,122,142,0,1).state==='abstain');
ck('invalid_t_over20',T.auditThickness(nested,122,142,1,21).state==='abstain');
ck('invalid_t_nan',T.auditThickness(nested,122,142,1,NaN).state==='abstain');
ck('invalid_hierarchy',T.auditThickness([f('b','missing','left',0,10,10,20,20)],122,142,1,1).state==='abstain');
ck('disabled_describe_empty',T.describe(false,null,0,0,0,0)==='');
ck('describe_labels_virtual_not_physical',T.describe(true,nested,122,142,3,3).includes('sem escala física')&&T.describe(true,nested,122,142,3,3).includes('2 sobreposição'));
ck('describe_invalid_abstention',T.describe(true,nested,122,142,NaN,3).includes('abstenção'));
// Exact new handler statement and event registration used in existing renderModel.
// No DOM browser claimed: controlled mock executes actual source expression.
const js=fs.readFileSync('livro3d.js','utf8'),html=fs.readFileSync('livro3d.html','utf8'),old=fs.readFileSync('original/livro3d.js','utf8');
const begin=js.indexOf("if($('thick-enable').checked)"),end=js.indexOf("}}",begin)+1;
const hook=js.slice(begin,end),reg=js.match(/for\(const id of \['thick-enable','thick-page','thick-flap'\]\)\$\(id\)\.addEventListener\('change',\(\)=>renderModel\(\)\);/)[0];
let elements={'thick-enable':{checked:false},'thick-page':{valueAsNumber:3},'thick-flap':{valueAsNumber:3}};
let ctx={poseNote:'prior',activePage:{offsetWidth:122,offsetHeight:142},fs:nested,FlapThickness:T,$:id=>elements[id]};
vm.runInNewContext(hook,ctx);ck('actual_hook_default_disabled',ctx.poseNote==='prior');
elements['thick-enable'].checked=true;vm.runInNewContext(hook,ctx);ck('actual_hook_enabled',ctx.poseNote.includes('2 sobreposição'));
ctx.activePage=null;ctx.poseNote='prior';vm.runInNewContext(hook,ctx);ck('actual_hook_missing_page',ctx.poseNote.includes('abstenção'));
let callbacks=[],renders=0;vm.runInNewContext(reg,{$:()=>({addEventListener:(n,f)=>{if(n==='change')callbacks.push(f)}}),renderModel:()=>renders++});callbacks.forEach(f=>f());ck('native_three_handlers',callbacks.length===3&&renders===3);
ck('old_persistence_byte_identity',js.replace(';'+hook,'').replace('\n'+reg,'')===old);
ck('default_opt_in_native_checkbox',html.includes('id="thick-enable" type="checkbox">')&&!html.includes('id="thick-enable" type="checkbox" checked'));
ck('script_order',html.indexOf('src="flap-geometry.js"')<html.indexOf('src="flap-thickness.js"')&&html.indexOf('src="flap-thickness.js"')<html.indexOf('src="livro3d.js"'));
ck('r14_geometry_byte_identical',H('flap-geometry.js')===H('original/flap-geometry.js'));
const proof={schema:'escriba.flap-thickness-r15.qa/1',checks,passed:Object.values(checks).filter(Boolean).length,total:Object.keys(checks).length,counts,elapsed_seconds:(performance.now()-start)/1000,source_sha256:Object.fromEntries(['flap-geometry.js','flap-thickness.js','livro3d.js','livro3d.html','livro3d_local.py','prereg.json','prereg-lock.json'].map(p=>[p,H(p)])),scope:'authored synthetic static virtual rectangular solids, one face only, independent halfspace oracle, no physical/trajectory/browser/OCR/HTR or real drawings'};
fs.writeFileSync('proof-r15.json',JSON.stringify(proof,null,2)+'\n',{flag:'wx'});
console.log(JSON.stringify(proof));
