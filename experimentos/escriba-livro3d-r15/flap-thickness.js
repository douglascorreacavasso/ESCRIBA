/* Advisory static virtual-pixel rectangular solids. Not material/physical physics. */
(function(root){
'use strict';
const G=typeof module==='object'&&module.exports?require('./flap-geometry.js'):root.FlapGeometry;
const EPS=1e-7,TOL=1e-4,MAX_COORD=100000;
const add=(a,b)=>a.map((v,i)=>v+b[i]),sub=(a,b)=>a.map((v,i)=>v-b[i]),mul=(a,s)=>a.map(v=>v*s),dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],norm=a=>Math.hypot(...a);
const valid=(v,min,max)=>typeof v==='number'&&Number.isFinite(v)&&v>=min&&v<=max;
const vector=v=>Array.isArray(v)&&v.length===3&&v.every(x=>valid(x,-MAX_COORD,MAX_COORD));
function box(p,t){
 if(!p||!vector(p.O)||![p.U,p.V,p.N].every(vector)||!valid(p.w,2.001,MAX_COORD)||!valid(p.h,2.001,MAX_COORD)||!valid(t,.1,20))throw Error('Dimensões ou espessura virtual inválidas');
 const axes=[p.U,p.V,p.N];
 if(axes.some(v=>Math.abs(norm(v)-1)>EPS)||Math.abs(dot(axes[0],axes[1]))>EPS||Math.abs(dot(axes[0],axes[2]))>EPS||Math.abs(dot(axes[1],axes[2]))>EPS||norm(sub(cross(axes[0],axes[1]),axes[2]))>EPS)throw Error('Eixos do painel inválidos');
 return {center:add(add(p.O,mul(p.U,p.w/2)),mul(p.V,p.h/2)),axes,half:[p.w/2,p.h/2,t/2]};
}
function classify(a,ta,b,tb){
 try{
  const A=box(a,ta),B=box(b,tb),d=sub(B.center,A.center),dirs=[...A.axes,...B.axes];
  for(const u of A.axes)for(const v of B.axes){const c=cross(u,v),l=norm(c);if(l>EPS)dirs.push(mul(c,1/l))}
  let gap=-Infinity;
  const radius=(p,v)=>p.half.reduce((s,h,i)=>s+h*Math.abs(dot(p.axes[i],v)),0);
  for(const v of dirs)gap=Math.max(gap,Math.abs(dot(d,v))-radius(A,v)-radius(B,v));
  return {kind:gap>TOL?'separate':gap>=-TOL?'contact':'volume-overlap',scope:'virtual solids static'};
 }catch(e){return {kind:'abstain',reason:String(e.message)}}
}
function auditThickness(flaps,width,height,pagePx,flapPx){
 const schema='escriba.flap.thickness-advisory/1';
 try{
  if(!valid(pagePx,.1,20)||!valid(flapPx,.1,20))throw Error('Espessura virtual deve ser 0,1–20 px');
  const panels=G.pose(flaps,width,height),warnings=[],contacts=[];
  for(let i=1;i<panels.length;i++)for(let j=0;j<i;j++){
   const a=panels[i],b=panels[j],r=classify(a,flapPx,b,j===0?pagePx:flapPx);
   if(r.kind==='abstain')throw Error(r.reason);
   if(r.kind==='volume-overlap')warnings.push({a:a.id,b:b.id,kind:r.kind});
   if(r.kind==='contact')contacts.push({a:a.id,b:b.id,kind:r.kind});
  }
  return {schema,state:'checked',panels:panels.length,pairs:panels.length*(panels.length-1)/2,warnings,contacts,pagePx,flapPx,scope:'one face, virtual px, static rigid boxes, tolerance 0.0001 px'};
 }catch(e){return {schema,state:'abstain',reason:String(e.message),warnings:[],contacts:[]}}
}
function describe(enabled,flaps,width,height,pagePx,flapPx){
 if(!enabled)return '';
 const r=auditThickness(flaps,width,height,pagePx,flapPx);
 if(r.state!=='checked')return ' Espessura virtual: abstenção — '+r.reason+'.';
 const names=r.warnings.slice(0,3).map(x=>x.a.slice(0,8)+' / '+x.b.slice(0,8)).join('; ');
 return ' Espessura virtual ('+pagePx+' px folha, '+flapPx+' px abas; sem escala física): '+r.warnings.length+' sobreposição(ões) volumétrica(s), '+r.contacts.length+' contato(s) na pose estática desta face.'+(names?' '+names+'.':'');
}
const api={classify,auditThickness,describe};
if(typeof module==='object'&&module.exports)module.exports=api;else root.FlapThickness=api;
})(globalThis);
