
"use strict";
const Graph=require("./planning/R17/motores/grafo_aprendizado.js");
let raw="";
process.stdin.setEncoding("utf8");
process.stdin.on("data",s=>{raw+=s;if(raw.length>2097152)process.exit(2)});
process.stdin.on("end",()=>{
 try{
  const q=JSON.parse(raw), project=q.project;
  if(!/^[a-f0-9]{64}$/.test(project))throw Error("project");
  if(q.state&&(q.state.projeto!==project||q.state.formato!=="grafo-aprendizado"))throw Error("cross-project");
  let state=q.state?JSON.stringify(q.state):null;
  const g=new Graph(project,{tarefa:"escriba-vision-recipes",armazenamento:{getItem:()=>state,setItem:(_k,v)=>{state=v;}}});
  if(q.event){const e=q.event;if(!/^[a-f0-9]{64}$/.test(e.id)||!Array.isArray(e.roles)||e.roles.length>16||typeof e.ok!=="boolean")throw Error("event");const role=e.roles.join(">");g.registrar("vision_recipe",role,"validated_crop",e.ok,1,null,e.id,e.at);}
  const scores={};for(const a of q.alternatives||[]){const sig=a.roles.join(">");scores[sig]=g.probabilidade("vision_recipe",sig)}
  console.log(JSON.stringify({ok:true,state:g.dados,scores,stats:g.estatisticas()}))
 }catch(e){console.log(JSON.stringify({ok:false,error:String(e.message)}));process.exitCode=1}
});

