'use strict';
/* Closed-vocabulary local manuscript-line reader. No external services or language correction. */
const HTR=(()=>{
 const W=80,H=28, MAX=160, labelOK=s=>typeof s==='string'&&s.length>0&&s.length<=28&&/^[\p{L}\p{M}]+(?:[-'’][\p{L}\p{M}]+)*$/u.test(s)&&s===s.normalize('NFC');
 const schema='escriba.htr-linhas-r11.v1', empty=()=>({schema,lines:[]});
 function validate(v){
  if(v===undefined)return;
  if(!v||v.schema!==schema||!Array.isArray(v.lines)||v.lines.length>50)throw Error('Perfil HTR inválido.');
  const hashes=new Set();let n=0;
  for(const l of v.lines){
   if(!l||typeof l.hash!=='string'||!/^[0-9a-f]{64}$/.test(l.hash)||hashes.has(l.hash)||!Array.isArray(l.words)||l.words.length<1||l.words.length>12)throw Error('Linha HTR inválida.');
   hashes.add(l.hash);n+=l.words.length;
   for(const w of l.words){
    if(!w||!labelOK(w.label)||typeof w.aspect!=='number'||!Number.isFinite(w.aspect)||w.aspect<.15||w.aspect>20||typeof w.vec!=='string'||!/^[01]+$/.test(w.vec)||w.vec.length!==W*H||!w.vec.includes('1')||!Array.isArray(w.marks)||w.marks.length<1||w.marks.length>48||w.marks.some(m=>!Array.isArray(m)||m.length!==5||m.some(z=>typeof z!=='number'||!Number.isFinite(z)||z<0||z>1)))throw Error('Amostra HTR inválida.');
   }
  }
  if(n>MAX)throw Error('Limite HTR excedido.');
 }
 async function prepare(image,decode){
  const im=await decode(image.data);
  if(im.width>2400||im.height>500||im.height<16)throw Error('Recorte uma única linha: até 2400 × 500 px.');
  const c=document.createElement('canvas');c.width=im.width;c.height=im.height;
  const ctx=c.getContext('2d',{willReadFrequently:true});ctx.fillStyle='white';ctx.fillRect(0,0,c.width,c.height);ctx.drawImage(im,0,0);
  const d=ctx.getImageData(0,0,c.width,c.height).data,w=c.width,h=c.height,grey=new Uint8Array(w*h),hist=new Uint32Array(256);
  for(let i=0;i<grey.length;i++){grey[i]=Math.round(.299*d[i*4]+.587*d[i*4+1]+.114*d[i*4+2]);hist[grey[i]]++}
  let n=0,bg=255;for(let i=0;i<256;i++){n+=hist[i];if(n>=grey.length*.72){bg=i;break}}
  if(bg<160)throw Error('Fundo escuro ou contraste insuficiente; recorte uma linha clara.');
  let mask=Uint8Array.from(grey,g=>g<bg-65?1:0),cols=new Uint32Array(w),rows=new Uint32Array(h),y0=h,y1=-1;
  for(let y=0;y<h;y++)for(let x=0;x<w;x++)if(mask[y*w+x]){cols[x]++;rows[y]++;y0=Math.min(y0,y);y1=Math.max(y1,y)}
  let ink=cols.reduce((a,b)=>a+b,0);
  if(ink<20||ink>mask.length*.38||y1-y0<9)throw Error('Sem tinta suficiente ou desenho denso; nenhuma leitura.');
  let hh=y1-y0+1, gap=0;
  for(let y=y0;y<=y1;y++){gap=rows[y]?0:gap+1;if(gap>Math.max(6,hh*.20))throw Error('Mais de uma faixa de tinta; selecione somente uma linha.')}
  const groups=[];let lo=-1,last=-1,gapLimit=Math.max(4,Math.round(hh*.19));
  for(let x=0;x<w;x++)if(cols[x]){if(lo<0)lo=x;else if(x-last-1>=gapLimit){groups.push([lo,last]);lo=x}last=x}
  if(lo>=0)groups.push([lo,last]);if(groups.length<1||groups.length>12)throw Error('Separação em palavras ambígua.');
  let words=[];
  for(const [a,b] of groups){let top=h,bottom=-1,ni=0;
   for(let y=y0;y<=y1;y++)for(let x=a;x<=b;x++)if(mask[y*w+x]){top=Math.min(top,y);bottom=Math.max(bottom,y);ni++}
   const ww=b-a+1,wh=bottom-top+1,aspect=ww/wh;if(ni<8||aspect<.15||aspect>20)throw Error('Elemento incompatível com palavra; ajuste o recorte.');
   const count=new Uint16Array(W*H);
   for(let y=top;y<=bottom;y++)for(let x=a;x<=b;x++)if(mask[y*w+x]){
    let xx=Math.min(W-1,Math.floor((x-a)*W/ww)),yy=Math.min(H-1,Math.floor((y-top)*H/wh));count[yy*W+xx]++;
   }
   // Dilation of normalized samples by one pixel softens small font/scale variations.
   const vec=Array.from(count,(v,i)=>v?'1':'0').join('');
   // Connected ink components preserve detached accents rather than allowing shape tolerance to erase them.
   const seen=new Uint8Array(ww*wh),marks=[];
   for(let yy=0;yy<wh;yy++)for(let xx=0;xx<ww;xx++){
    let start=yy*ww+xx;if(seen[start]||!mask[(top+yy)*w+a+xx])continue;
    let q=[start],size=0,xmin=ww,xmax=-1,ymin=wh,ymax=-1;seen[start]=1;
    while(q.length){let k=q.pop(),u=k%ww,v=Math.floor(k/ww);size++;xmin=Math.min(xmin,u);xmax=Math.max(xmax,u);ymin=Math.min(ymin,v);ymax=Math.max(ymax,v);
      for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){let nx=u+dx,ny=v+dy,j=ny*ww+nx;if(nx>=0&&nx<ww&&ny>=0&&ny<wh&&!seen[j]&&mask[(top+ny)*w+a+nx]){seen[j]=1;q.push(j)}}
    }
    if(size>=Math.max(4,ni*.002))marks.push([(xmin+xmax)/2/ww,(ymin+ymax)/2/wh,(xmax-xmin+1)/ww,(ymax-ymin+1)/wh,size/ni]);
   }
   if(!marks.length||marks.length>48)throw Error('Componentes de tinta ambíguos; recorte melhor.');
   words.push({aspect,vec,marks,box:[a,top,ww,wh]});
  }
  return words;
 }
 function dist(a,b){
  // Symmetric chamfer: mismatch when nearest ink falls outside a one-pixel radius.
  function miss(x,y){let misses=0,total=0;for(let i=0;i<x.length;i++)if(x[i]==='1'){total++;let xx=i%W,yy=Math.floor(i/W),ok=false;
   for(let dy=-1;dy<=1&&!ok;dy++)for(let dx=-1;dx<=1&&!ok;dx++){let u=xx+dx,v=yy+dy;if(u>=0&&u<W&&v>=0&&v<H&&y[v*W+u]==='1')ok=true}
   if(!ok)misses++;
  }return total?misses/total:1}
  let aspect=Math.min(1,Math.abs(Math.log(a.aspect/b.aspect)));
  return .72*(miss(a.vec,b.vec)+miss(b.vec,a.vec))/2+.28*aspect;
 }
 function sameMarks(a,b){
  if(a.length!==b.length)return false;
  let remaining=b.slice();
  for(const m of a){
   const p=remaining.map((v,i)=>({i,d:Math.abs(v[0]-m[0])+Math.abs(v[1]-m[1]),ok:Math.abs(v[0]-m[0])<=.075&&Math.abs(v[1]-m[1])<=.10&&Math.abs(v[2]-m[2])<=.15&&Math.abs(v[3]-m[3])<=.17&&Math.abs(v[4]-m[4])<=.11&&((Math.min(v[4],m[4])>=.12)|| (Math.abs(Math.log(Math.max(v[2],.01)/Math.max(m[2],.01)))<=.25&&Math.abs(Math.log(Math.max(v[3],.01)/Math.max(m[3],.01)))<=.25&&Math.abs(Math.log(Math.max(v[4],.001)/Math.max(m[4],.001)))<=.40))})).filter(z=>z.ok).sort((x,y)=>x.d-y.d)[0];
   if(!p)return false;remaining.splice(p.i,1);
  }
  return true;
 }
 function learn(v,hash,words,transcript){
  validate(v);if(v.lines.some(l=>l.hash===hash))throw Error('Linha já confirmada; escolha outra imagem.');
  const labels=transcript.trim().normalize('NFC').split(/\s+/u);
  if(labels.length!==words.length||!labels.every(labelOK))throw Error('Rótulos devem corresponder às palavras separadas, sem pontuação ou dúvida. Nenhum exemplo foi gravado.');
  const next={schema,lines:[...v.lines,{hash,words:words.map((w,i)=>({label:labels[i],aspect:w.aspect,vec:w.vec,marks:w.marks}))}]};
  validate(next);return next;
 }
 function suggest(v,hash,words){
  validate(v);if(v.lines.some(l=>l.hash===hash))throw Error('Use linha inédita para testar, nunca uma linha ensinada.');
  const samples=v.lines.flatMap(l=>l.words),labels=new Set(samples.map(w=>w.label));
  // A label needs more than one selected example. A rival must exist for margin.
  return words.map(word=>{
   const best=[...labels].map(label=>{const s=samples.filter(w=>w.label===label);return {label,n:s.length,d:Math.min(...s.map(w=>dist(word,w))),marks:s.some(w=>sameMarks(word.marks,w.marks)&&dist(word,w)<=.17)}}).sort((a,b)=>a.d-b.d);
   const a=best[0],r=best[1],accepted=!!(a&&r&&a.n>=2&&a.marks&&a.d<=.17&&r.d-a.d>=.07);
   return {label:accepted?a.label:'[?]',distance:a?+a.d.toFixed(3):null,margin:r?+(r.d-a.d).toFixed(3):null,box:word.box};
  })
 }
 return {empty,validate,prepare,learn,suggest};
})();
