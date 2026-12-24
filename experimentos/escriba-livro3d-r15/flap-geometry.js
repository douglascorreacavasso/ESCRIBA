/* Ideal zero-thickness static geometry for one active ESCRIBA page face.
   CSS-compatible local hinge directions; no animated/physical collision certification. */
(function(root){
'use strict';
const EPS=1e-6,CONTACT=1e-4,BORDER=1,LIFT=2,MAX=40;
const add=(a,b)=>a.map((v,i)=>v+b[i]),sub=(a,b)=>a.map((v,i)=>v-b[i]),mul=(a,s)=>a.map(v=>v*s),dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],norm=a=>Math.hypot(...a),unit=a=>mul(a,1/norm(a));
const finite=(n,a,b)=>typeof n==='number'&&Number.isFinite(n)&&n>=a&&n<=b;
function panel(id,O,U,V,w,h,parent=null){
 if(!finite(w,2.001,100000)||!finite(h,2.001,100000)||!O.every(Number.isFinite)||!U.every(Number.isFinite)||!V.every(Number.isFinite))throw Error('Painel degenerado ou fora do limite');
 const N=unit(cross(U,V)),vertices=[O,add(O,mul(U,w)),add(add(O,mul(U,w)),mul(V,h)),add(O,mul(V,h))];
 return {id,parent,O,U,V,N,w,h,vertices};
}
function transform(p,q){return add(add(mul(p.U,q[0]),mul(p.V,q[1])),mul(p.N,q[2]))}
function local(p,q){return add(p.O,transform(p,q))}
function pose(flaps,width,height){
 if(!Array.isArray(flaps)||flaps.length>MAX||!finite(width,16,4000)||!finite(height,16,4000))throw Error('Dimensões/quantidade inválidas');
 const page=panel('page',[0,0,0],[1,0,0],[0,1,0],width,height),map=new Map([['page',page]]);
 for(const f of flaps){
  if(!f||typeof f.id!=='string'||!f.id||f.id.length>80||map.has(f.id)||!map.has(f.parent)||!['left','right','top','bottom'].includes(f.hinge)||!finite(f.x,-80,180)||!finite(f.y,-80,180)||!finite(f.w,5,150)||!finite(f.h,5,150)||!finite(f.angle,0,180))throw Error('Aba inválida, ordem/ciclo ou limites');
  const p=map.get(f.parent),pw=p.w-2*BORDER,ph=p.h-2*BORDER,x=BORDER+pw*f.x/100,y=BORDER+ph*f.y/100,w=pw*f.w/100,h=ph*f.h/100;
  // CSS absolute coordinates in padding box; 1px border idealization.
  const hinge=f.hinge,ox=hinge==='left'?0:hinge==='right'?w:w/2,oy=hinge==='top'?0:hinge==='bottom'?h:h/2;
  const angle=f.angle*(hinge==='left'||hinge==='bottom'?-1:1)*Math.PI/180,c=Math.cos(angle),s=Math.sin(angle);
  // CSS rotation signs: Y maps local x to (cos,0,-sin); X maps y to (0,cos,sin).
  const ru=hinge==='left'||hinge==='right'?[c,0,-s]:[1,0,0],rv=hinge==='left'||hinge==='right'?[0,1,0]:[0,c,s];
  const U=transform(p,ru),V=transform(p,rv),O=sub(sub(local(p,[x+ox,y+oy,LIFT]),mul(U,ox)),mul(V,oy));
  map.set(f.id,panel(f.id,O,U,V,w,h,f.parent));
 }
 return [...map.values()];
}
function xy(p,q){const d=sub(q,p.O);return[dot(d,p.U),dot(d,p.V)]}
function strictlyInside(p,q){const [x,y]=xy(p,q);return x>CONTACT&&y>CONTACT&&x<p.w-CONTACT&&y<p.h-CONTACT}
function slice(p,other){
 let points=[];const ds=p.vertices.map(v=>dot(sub(v,other.O),other.N));
 for(let i=0;i<4;i++){
  const j=(i+1)%4,a=ds[i],b=ds[j];
  if(Math.abs(a)<=EPS)points.push(p.vertices[i]);
  if(a*b<0&&Math.abs(a)>EPS&&Math.abs(b)>EPS)points.push(add(p.vertices[i],mul(sub(p.vertices[j],p.vertices[i]),a/(a-b))));
 }
 return points;
}
function clip(poly,axis,bound,direction){
 const out=[];if(!poly.length)return out;
 const inside=p=>direction*(p[axis]-bound)>=-EPS;
 for(let i=0;i<poly.length;i++){
  const a=poly[i],b=poly[(i+1)%poly.length],ia=inside(a),ib=inside(b);
  if(ia)out.push(a);
  if(ia!==ib&&Math.abs(b[axis]-a[axis])>EPS){
   const t=(bound-a[axis])/(b[axis]-a[axis]);
   out.push([a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1])]);
  }
 }
 return out;
}
function polygonArea(p){return Math.abs(p.reduce((s,v,i)=>{const q=p[(i+1)%p.length];return s+v[0]*q[1]-v[1]*q[0]},0))/2}
function classify(a,b){
 const d=cross(a.N,b.N),len=norm(d);
 if(len<EPS){
  if(Math.abs(dot(sub(b.O,a.O),a.N))>CONTACT)return{kind:'separate'};
  let p=b.vertices.map(v=>xy(a,v));
  for(const [axis,bound,direction] of [[0,0,1],[0,a.w,-1],[1,0,1],[1,a.h,-1]])p=clip(p,axis,bound,direction);
  const ar=polygonArea(p);
  return ar>CONTACT?{kind:'coplanar-overlap',area:ar}:p.length?{kind:'contact'}:{kind:'separate'};
 }
 const direction=unit(d),p=slice(a,b),q=slice(b,a);
 if(!p.length||!q.length)return{kind:'separate'};
 const values=x=>x.map(v=>dot(v,direction)),ap=values(p),bq=values(q),lo=Math.max(Math.min(...ap),Math.min(...bq)),hi=Math.min(Math.max(...ap),Math.max(...bq));
 if(hi<lo-CONTACT)return{kind:'separate'};
 if(hi-lo<=CONTACT)return{kind:'contact'};
 const mid=add(p[0],mul(direction,(lo+hi)/2-dot(p[0],direction)));
 if(strictlyInside(a,mid)&&strictlyInside(b,mid))return{kind:'interior-crossing',length:hi-lo};
 return{kind:'contact'};
}
function audit(flaps,width,height){
 try{
  const panels=pose(flaps,width,height),warnings=[],contacts=[];
  for(let i=1;i<panels.length;i++)for(let j=0;j<i;j++){
   const a=panels[i],b=panels[j],r=classify(a,b);
   if(r.kind==='interior-crossing'||r.kind==='coplanar-overlap')warnings.push({a:a.id,b:b.id,...r});
   else if(r.kind==='contact')contacts.push({a:a.id,b:b.id});
  }
  return {schema:'escriba.flap.pose-audit/1',state:'checked',panels:panels.length,warnings,contacts,pairs:panels.length*(panels.length-1)/2,scope:'single-active-face, ideal static zero-thickness'};
 }catch(e){return{schema:'escriba.flap.pose-audit/1',state:'abstain',reason:String(e.message),warnings:[],contacts:[]}}
}
const api={pose,audit,classify,panel};
if(typeof module==='object'&&module.exports)module.exports=api;else root.FlapGeometry=api;
})(globalThis);
