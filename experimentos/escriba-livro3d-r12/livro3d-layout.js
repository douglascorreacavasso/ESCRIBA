'use strict';
/* Presentation only; does not mutate book or HTR data. */
(() => {
 const key='escriba.layout.r12.';
 for(const group of document.querySelectorAll('[data-tabs]')){
  const tabs=[...group.querySelectorAll(':scope > [role="tab"]')], relevant=tabs.map(t=>document.getElementById(t.getAttribute('aria-controls')));
  if(!tabs.length||relevant.some(p=>!p))continue;
  const list=group.dataset.tabs, viewport=group.parentElement.querySelector(':scope > .tabpages'), scrolls=new Map();
  let current=-1,stored=null;
  try{stored=sessionStorage.getItem(key+list)}catch{}
  function select(i,focus=false){
   if(current===i){if(focus)tabs[i].focus();return}
   if(viewport&&current>=0)scrolls.set(current,viewport.scrollTop);
   tabs.forEach((tab,j)=>{tab.setAttribute('aria-selected',String(i===j));tab.tabIndex=i===j?0:-1;relevant[j].hidden=i!==j});
   current=i;if(viewport)viewport.scrollTop=scrolls.get(i)||0;
   try{sessionStorage.setItem(key+list,tabs[i].id)}catch{}
   if(focus)tabs[i].focus({preventScroll:true});
  }
  tabs.forEach((t,i)=>{
   t.addEventListener('click',()=>select(i));
   t.addEventListener('keydown',ev=>{let next;if(ev.key==='ArrowRight')next=(i+1)%tabs.length;else if(ev.key==='ArrowLeft')next=(i+tabs.length-1)%tabs.length;else if(ev.key==='Home')next=0;else if(ev.key==='End')next=tabs.length-1;else return;ev.preventDefault();select(next,true)});
  });
  let initial=tabs.findIndex(t=>t.id===stored);if(initial<0)initial=tabs.findIndex(t=>t.getAttribute('aria-selected')==='true');
  select(initial<0?0:initial);
 }
 const photo=document.querySelector('#photo'),expand=document.querySelector('#expandphoto'),dialog=document.querySelector('#photodialog'),im=document.querySelector('#photodetail'),scale=document.querySelector('#photozoom');
 function setAvailable(){expand.disabled=!photo.querySelector('img')}
 function enlarge(){const source=photo.querySelector('img');if(!source)return;im.src=source.src;scale.value='100';im.style.width='100%';dialog.showModal()}
 expand.addEventListener('click',enlarge);
 document.querySelector('#photoclose').addEventListener('click',()=>dialog.close());
 scale.addEventListener('input',()=>{im.style.width=scale.value+'%'});
 dialog.addEventListener('close',()=>{im.removeAttribute('src');expand.focus({preventScroll:true})});
 new MutationObserver(setAvailable).observe(photo,{childList:true});setAvailable();document.body.dataset.layoutReady="true";
})();
