'use strict';
let htrImage=null,htrWords=null;
const htrProfile=()=>book.htr||HTR.empty();
function htrCount(){const n=htrProfile().lines.reduce((a,l)=>a+l.words.length,0);$('htrcount').textContent=htrProfile().lines.length+' linhas · '+n+' palavras confirmadas.'}
function resetHTR(){htrImage=null;htrWords=null;$('htrfile').value='';$('htrlabel').value='';$('htrpreview').replaceChildren();$('htrresult').textContent='';htrCount()}
$('htrfile').onchange=guard(async()=>{
 htrImage=null;htrWords=null;$('htrlabel').value='';$('htrresult').textContent='';$('htrpreview').replaceChildren();
 const im=await readImage($('htrfile').files[0]);const words=await HTR.prepare(im,decode);htrImage=im;htrWords=words;
 const i=await decode(im.data);i.alt='Recorte provisório original da linha';const panel=document.createElement('div');panel.className='htr-overlay';panel.append(i);
 words.forEach((w,n)=>{const [x,y,ww,hh]=w.box,box=document.createElement('span');box.style.cssText='left:'+x/i.width*100+'%;top:'+y/i.height*100+'%;width:'+ww/i.width*100+'%;height:'+hh/i.height*100+'%';box.textContent=String(n+1);panel.append(box)});
 $('htrpreview').append(panel);
 $('htrresult').textContent=words.length+' regiões detectadas. Compare a segmentação antes de ensinar. O recorte não é armazenado no modelo.';
 status('Linha local pronta para revisar.');
});
$('htrteach').onclick=guard(()=>{
 if(!htrImage||!htrWords)throw Error('Carregue primeiro uma linha válida.');
 const next=HTR.learn(htrProfile(),htrImage.hash,htrWords,$('htrlabel').value);
 const labels=$('htrlabel').value.trim().split(/\s+/);
 if(!confirm('Confira cada caixa numerada da imagem antes de ensinar:\n'+labels.map((word,i)=>(i+1)+': '+word).join('\n')+'\nConfirmar esta correspondência para aprendizagem local?'))return;
 book.htr=next;htrCount();$('htrresult').textContent='Correção confirmada. Salve o livro para persistir o perfil. Nenhum campo textual foi alterado.';status('Vocabulário HTR atualizado.');
});
$('htrpredict').onclick=guard(()=>{
 if(!htrImage||!htrWords)throw Error('Carregue uma linha inédita.');
 const s=HTR.suggest(htrProfile(),htrImage.hash,htrWords);
 $('htrresult').textContent='Sugestão experimental: '+s.map(x=>x.label).join(' ')+'\n'+s.map((x,i)=>(i+1)+': '+x.label+' · distância '+(x.distance??'—')+' · margem '+(x.margin??'—')).join('\n')+'\nNada aplicado à transcrição, revisão ou tradução.';
 status('Compare visualmente cada palavra; [?] indica abstenção.');
});
$('htrclear').onclick=()=>{if(confirm('Limpar somente o perfil local HTR? Imagens, abas e textos serão preservados. Faça um backup antes.')){book.htr=HTR.empty();resetHTR();status('Perfil HTR limpo em memória; salve para persistir.')}};
htrCount();
