'use strict';
const el=id=>document.getElementById(id), D=JSON.parse(el('data').textContent);
const now=()=>Math.floor(Date.now()/1000), gb=v=>Number.isFinite(v)?'£'+v.toFixed(2):'—';
const date=t=>t?new Date(t*1000).toLocaleString('en-GB',{timeZone:'Europe/London',day:'numeric',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit'}):'—';
const pretty=s=>(s||'unknown').replaceAll('_',' '), box=s=>'<div class="box">'+s+'</div>';
const names={baird:'Baird & Co',atkinsons:'Atkinsons',chards:'Chards',bleyer:'Bleyer',tavex:'Tavex','sharps-pixley':'Sharps Pixley','royal-mint':'Royal Mint',bullionbypost:'BullionByPost'};
const coins={g:'Full Sovereign',q:'¼ oz gold Britannia',s:'1 oz silver Britannia',m:'Margin silver'};
const mass=c=>c==='g'?7.3218:c==='q'?31.1034768/4:31.1034768;
const list=[];
// Public one-coin examples. The index check date is never a quote timestamp.
const research={
 "sharps-pixley0": [
  45.89,
  "29 Dec approx. | catalogue listing",
  "https://www.sharpspixley.com/buy-bullion?product_list_mode=grid"
 ],
 "sharps-pixley1": [
  698.2,
  "30 Dec approx. | separate catalogue also showed GBP 697.20",
  "https://www.sharpspixley.com/buy-bullion/buy-gold/buy-coins/gold-sovereign-coins?product_list_mode=list"
 ],
 "sharps-pixley2": [
  766.75,
  "30 Dec approx. | 2026 issue",
  "https://www.sharpspixley.com/buy-bullion/buy-gold/buy-coins?p=1&product_list_mode=list"
 ],
 "bullionbypost0": [
  721,
  "29 Dec approx. | VAT zero",
  "https://www.bullionbypost.co.uk/new-bullion-products/2027-sovereign-range/2027-gold-sovereign-coin/"
 ],
 "bullionbypost1": [
  816.9,
  "November | one coin",
  "https://www.bullionbypost.co.uk/gold-coins/2027-gold-coins/2027-14oz-gold-britannia-coin/"
 ],
 "bullionbypost2": [
  51.84,
  "28 Dec approx. | GBP 43.20 + 8.64 VAT",
  "https://www.bullionbypost.co.uk/britannia-silver-ounce/fractional-silver-britannias/2027-1oz-silver-britannia-coin/"
 ],
 "bleyer0": [
  714.69,
  "30 Dec approx. | preorder, exempt",
  "https://www.bleyerbullion.co.uk/product-category/gold/gold-coins/uk-gold-coins/page/2/"
 ]
};
const indexed=[
 [735.10,'around 11 Dec 2026','gold-coins/full-sovereign-gold-coin/2027-gold-sovereign-coin/'],
 [842.80,'November 2026','gold-coins/quarter-ounce-gold-coins/2027-14oz-gold-britannia-coin/'],
 [52.44,'around 12 Dec 2026','britannia-silver-ounce/fractional-silver-britannias/2027-1oz-silver-britannia-coin/']
];
// Independent price comparisons, one coin only. Never add to the dealer archive.
const references={
 'sharps-pixley0':[46.85,'13 Dec 2026 03:50','2027-silver-britannia-1oz-bullion-coin'],
 'bullionbypost0':[731.90,'14 Dec 2026 20:08','2027-sovereign-gold-bullion-coin'],
 'bullionbypost2':[52.44,'13 Dec 2026 03:50','2027-silver-britannia-1oz-bullion-coin']
};
for(const [d,items] of Object.entries(D.cat))items.forEach(([c,url],i)=>{
 if(c==='-')return;
 const label=names[d]+' · '+coins[c]+(c==='m'&&d==='bleyer'?[' · mixed',' · 1997–2012',' · 2013–24'][i-3]:'');
 list.push({d,i,c,url,label,seq:D.rows[d+i]});
 el('series').add(new Option(label));
});
for(const [c,name] of Object.entries(coins))el('product').add(new Option(name,c));
for(const t of D.reports.slice().reverse())el('day').add(new Option(date(t),t));
let feed,reason='';
function pair(a,t){
 const ticks=['XAUUSD','XAGUSD','GBPUSD'].map(s=>{
  const x=a[s],at=Date.parse(x.timestamp)/1000;
  if(x.symbol!==s||!['open','closed'].includes(x.marketState)||typeof x.stale!=='boolean'||!/(Z|[+-]\d\d:\d\d)$/.test(x.timestamp)||!Number.isFinite(at)||at>t||t-at>432000||
    (x.lastQuoteAt&&Date.parse(x.lastQuoteAt)/1000!==at)||x.marketState==='open'&&(x.stale||t-at>900||new Date(t*1000).getUTCDay()===6)||
    !Number.isFinite(x.bid)||!Number.isFinite(x.ask)||x.bid<=0||x.ask<x.bid||x.ask/x.bid>(s==='GBPUSD'?1.005:1.02))throw Error('Quote invalid');
  return [at,(x.ask+x.bid)/2,x.marketState];
 });
 const [g,s,f]=ticks, times=ticks.map(x=>x[0]);
 if(g[1]<=s[1]||f[1]<=.5||f[1]>=3||new Set(ticks.map(x=>x[2])).size!==1||Math.max(...times)-Math.min(...times)>600)throw Error('Unpaired');
 return {g:g[1]/f[1],s:s[1]/f[1],at:Math.min(...times),fx:f[0],live:g[2]==='open'};
}
function benchmark(t){
 if(feed&&t>=feed.at&&t-feed.at<=(feed.live?900:432000))return feed;
 const p=D.spots.findLast(p=>p[0]<=t);
 return p?{g:p[1],s:p[3],at:p[0],dated:p[5]}:{};
}
const pct=x=>Number.isFinite(x)?x.toFixed(2)+'%':'—';
function signal(c,x){
 if(c==='q'||!Number.isFinite(x))return 'Insufficient data';
 const v=Math.round(x*1e8)/1e8;
 return v<=(c==='g'?5:30)?'BUY':v<=(c==='g'?6:35)?'WAIT':'SKIP';
}
function quote(item,n,t,b){
 const {seq,d,i,c}=item, latest=seq.findLast(r=>r.at<=t);
 let r=seq.findLast(r=>r.at<=t&&(r.unit||r.offer||r.variants?.length))||latest||{};
 if(r.variants?.length){
  const eligible=r.variants.filter(([y,q])=>q>=n);
  r={...r,offer:Math.min(...(eligible.length?eligible:r.variants).map(x=>x[2]))};
 }
 const stale=!r.at||t-r.at>7200||latest!==r||r.status!=='ok'||(D.health[d]?.[2]>r.at&&D.health[d][2]<=t&&D.health[d][0]!=='ok');
 const covered=n===1||r.breaks?.some(([lo,hi])=>lo<=n&&n<=hi)||r.basis==='mint_breaks'&&r.tiers?.some(([q])=>q===n);
 const unit=covered?(r.tiers?.findLast(([q])=>q<=n)?.[1]??(n===1?r.unit:undefined)):undefined;
 const verified=!!(unit&&!stale&&r.gross===r.unit&&r.tiers?.[0]?.[0]===1&&
 ['paired','each','mint_breaks','basket_label','total_and_one','stock_label','chards_each'].includes(r.basis)&&
 (c==='m'?r.vat==='margin':c==='s'?r.vat==='inclusive':['exempt','inclusive'].includes(r.vat)));
 const stock=latest?.stock||'unknown', available=stock==='in_stock'&&(r.available??n)>=n;
 const total=Math.round(unit*100)*n/100;
 let fee=r.delivery;
 if(total>r.free_over)fee=0;
 if(r.parcel&&total<50000&&n<=200)fee=5*Math.ceil(total/10000);
 const delivered=verified&&available&&Number.isFinite(fee)?total+fee:undefined;
 const estimate=!stale&&unit&&available&&r.vat==='exclusive'&&r.net===r.unit?Math.round(total*120)/100:undefined;
 const melt=c==='g'?b.g*7.3218/31.1034768:c==='q'?b.g/4:b.s;
 const compare=!stale&&t-b.at<=(b.dated?1800:b.live?900:432000)&&verified;
 const premium=compare?(delivered/n/melt-1)*100:NaN, product=compare?(unit/melt-1)*100:NaN;
 const bidrow=(d==='atkinsons'?D.rows[d+(i+4)]:seq)?.findLast(x=>x.at<=t&&x.bid);
 const bid=bidrow?.bid, bidOld=t-bidrow?.at>7200;
 const spread=d!=='atkinsons'&&!bidOld&&verified&&n===1&&bidrow?.bid_min===1&&Math.abs(bidrow.at-r.at)<=600?unit-bid:undefined;
 const ref=t>=Date.parse('2026-12-14T22:21:00Z')/1000?references[d+i]:null;
 const past=t>=1798629420?research[d+i]:null;
 const history=!r.unit&&!r.offer?(past||ref||(d==='bullionbypost'&&t>=Date.parse('2026-12-14T21:58:00Z')/1000?indexed[i]:null)):null;
 const status=history?'Historical index':!r.unit&&!r.offer?'Unavailable':stale?'Last known':verified?'Verified':r.vat==='conflict'?'Conflicting prices':!unit&&r.offer?'Starting price':'Advertised';
 return {...item,r,latest,unit,fee,delivered,estimate,premium,product,stock,available,verified,stale,bid,bidrow,bidOld,spread,status,history,ref,past,
 action:signal(c,b.live?premium:NaN)};
}
function row(x,n){
 const {r,latest,d,label,url,status,unit,fee,delivered,stock,premium,product,bid,bidrow,bidOld,spread,action}=x;
 const tiers=a=>a?.map(([q,p])=>q+'+ '+gb(p)).join(' · ')||'—';
 const check='<a target="_blank" rel="noopener noreferrer" href="'+url+'">Check price on dealer website ↗</a>';
 return '<details><summary><div><b>'+label+'</b><small>'+(x.history?'Indexed '+x.history[1]+' · quote time unknown':pretty(stock)+' · '+date(r.at))+'</small></div>'+
 '<div><b>'+gb(unit??r.unit??r.offer??x.history?.[0])+'</b><small>'+status+(n>1&&!unit?' · reference only':' · each')+'</small></div>'+
 '<div><b>'+gb(delivered)+'</b><small>Delivered · '+pct(premium)+'</small></div>'+
 '<div><b>'+gb(bid)+'</b><small>'+(bidOld?'Last ':'' )+(d==='atkinsons'?'mixed-year ':'')+'buyback offer</small></div>'+
 '<div><em class="'+action+'">'+action+'</em><small>VAT '+pretty(r.vat)+'</small></div></summary>'+
 (x.past?'<p>Historical index only | '+gb(x.past[0])+' | '+x.past[1]+' 2026. Quote time unknown. <a href="'+x.past[2]+'">Dealer listing</a>. Excluded from signals.</p>':x.ref?'<p>Historical comparison · '+gb(x.ref[0])+' for one including delivery, as shown by <a href="https://bullioncompare.co.uk/products/'+x.ref[2]+'">BullionCompare</a> at '+x.ref[1]+' (source time). No dealer confirmation. Excluded from rankings and signals.</p>':
 x.history?'<p>Past single-coin example only. Index checked 14 December 2026. Excluded from comparisons, charts and signals. <a href="https://www.bullionbypost.co.uk/'+x.history[2]+'">Product source</a></p>':'')+
 '<p>Product premium '+pct(product)+' · Net per coin '+gb(r.vat==='exclusive'?unit:n===1?r.net:undefined)+' · Delivery '+(r.shipping_estimate&&n===1?'estimated '+gb(r.shipping_estimate):Number.isFinite(fee)?gb(fee):r.shipping_from?'from '+gb(r.shipping_from):'unknown')+
 (r.free_over?' · free over '+gb(r.free_over):'')+(r.parcel?' · £5 per £10,000 parcel within limits':'')+'</p>'+
 (d==='sharps-pixley'?'<p>UK policy advertises free standard below GBP 500 and free next day above GBP 500. Confirm exact threshold and order eligibility.</p>':'')+
 (x.verified?'<p>Fine metal per GBP | product '+(1000*mass(x.c)/unit).toFixed(2)+' mg'+(delivered?' | delivered '+(1000*mass(x.c)*n/delivered).toFixed(2)+' mg':'')+'</p>':'')+
 (r.vat==='conflict'?'<b>'+gb(r.net_candidate)+' advertised vs '+gb(r.gross_candidate)+' metadata. '+(Math.round(r.net_candidate*120)===Math.round(r.gross_candidate*100)?'Adding 20% matches to the penny.':'Possible VAT difference.')+' Confirm the payable amount.</b>':'')+
 (r.vat==='exclusive'&&unit?'<b>Before VAT · '+gb(unit*1.2)+' each estimated with 20% VAT. Confirm with dealer.</b>':'')+
 (x.estimate?'<p>Estimated for '+n+' including VAT · '+gb(x.estimate)+(Number.isFinite(fee)?' · estimated delivered '+gb(x.estimate+fee):' · delivery unknown')+'. Excluded from delivered rankings and signals.</p>':'')+
 '<p>Price breaks · '+tiers(r.tiers)+'<br>Published ranges · '+(r.breaks?.map(a=>a.join('–')).join(', ')||'—')+
 '<br>Fine metal '+(r.fine_g?r.fine_g+' g':r.fine_oz?r.fine_oz+' oz':'—')+' · Purity '+(r.purity||'—')+'‰ · Available '+(r.available??'unknown')+
 (r.variants?.map(([y,q,p])=>'<br>'+y+' · '+q+' available · '+gb(p)).join('')||'')+'</p>'+
 '<p>Buyback '+gb(bid)+' · '+date(bidrow?.at)+(bidOld?' · stale':'')+' · Minimum '+(bidrow?.bid_min??'—')+' · '+tiers(bidrow?.bid_tiers)+
 '<br>Product spread before fees '+gb(spread)+' · Selling fees unknown. Offers are subject to inspection.'+
 (d==='atkinsons'&&bid?' <a href="'+D.cat[d][x.i+4][1]+'">Mixed-year quote</a> · <a href="https://atkinsonsbullion.com/terms-and-conditions">Optional same-day payment costs £25 if accepted</a>':'')+
 (r.sell_candidate?' · Unconfirmed sale figure '+gb(r.sell_candidate):'')+'</p>'+
 '<p>Evidence · '+(r.local?'Windows public observation · ':'')+pretty(r.basis)+' · Latest attempt '+pretty(latest?.status)+' '+date(latest?.at)+'</p>'+check+'</details>';
}
function market(){
 const t=Date.now()/1000,b=benchmark(t),n=+el('qty').value;
 el('stamp').textContent='Archive built '+date(D.built)+' UK';
 el('tiles').innerHTML=box('Gold / oz<b>'+gb(b.g)+'</b>')+box('Silver / oz<b>'+gb(b.s)+'</b>')+
 box('<b>'+(b.live?'Market open':b.dated?'Dated FX':b.at?'Market closed':'No benchmark')+'</b><small>'+date(b.at)+' · '+(b.dated?'FX '+b.dated:b.fx?'GBP/USD '+date(b.fx):'')+(b.live?'':' · Signals paused')+(reason?' · '+reason:'')+'</small>');
 if(!el('qty').checkValidity()||!n){el('prices').innerHTML=el('best').innerHTML='';el('counts').textContent='Enter a whole quantity from 1 to 100,000';return}
 const all=list.map(x=>quote(x,n,t,b));
 el('best').innerHTML=Object.entries(coins).map(([c,name])=>{
 const rows=all.filter(x=>x.c===c&&x.verified&&x.available);
 function best(k){const x=rows.filter(x=>x[k]).sort((a,b)=>a[k]-b[k])[0];return x?gb(x[k])+' · '+names[x.d]:'—'}
 return box('<b>'+name+'</b><small>Product each</small>'+best('unit')+'<small>Delivered total</small>'+best('delivered'));
 }).join('');
 const mode=el('filter').selectedIndex,filtered=all.filter(x=>(!el('product').value||el('product').value===x.c)&&
 [true,x.verified,!x.verified&&!x.stale&&!!(x.unit||x.r.offer),!!x.delivered,x.status==='Last known'||x.history][mode]);
 const key=mode===3?'delivered':'unit';
 filtered.sort((a,b)=>a.stale-b.stale||(a[key]??Infinity)-(b[key]??Infinity));
 el('counts').textContent=filtered.length+' of '+all.length+' listings · '+all.filter(x=>x.verified).length+' verified · '+all.filter(x=>!x.verified&&!x.stale&&(x.unit||x.r.offer)).length+' indicative · '+all.filter(x=>x.status==='Last known').length+' last known · '+all.filter(x=>x.history).length+' historical index · '+all.filter(x=>x.status==='Unavailable').length+' missing. Signals require live GBP, stock and confirmed delivery. Expand for evidence.';
 const opened=[...el('prices').querySelectorAll('details[open] a:last-child')].map(a=>a.href);
 el('prices').innerHTML=filtered.map(x=>row(x,n)).join('')||'No matching observations';
 for(const node of el('prices').children)if(opened.includes(node.querySelector('a:last-child')?.href))node.open=true;
}
function inspectPlot(svg){
 if(!svg||svg.dataset.bound)return;
 const nodes=Array.from(svg.querySelectorAll('circle'));
 if(!nodes.length)return;
 svg.dataset.bound='1';
 svg.tabIndex=0;
 const tip=document.createElement('output');
 tip.className='pointInfo';
 tip.hidden=true;
 svg.after(tip);
 const ns='http://www.w3.org/2000/svg',line=document.createElementNS(ns,'line');
 line.setAttribute('stroke','#95630a');
 line.setAttribute('stroke-dasharray','4 3');
 line.setAttribute('y1','5');
 line.setAttribute('y2',svg.viewBox.baseVal.height-10);
 line.style.visibility='hidden';
 line.style.pointerEvents='none';
 svg.append(line);
 let index=-1;
 function hide(){
  if(index>=0)nodes[index].classList.remove('chosen');
  tip.hidden=true;line.style.visibility='hidden';
 }
 function show(i){
  hide();index=i;
  const dot=nodes[i],x=dot.cx.baseVal.value;
  dot.classList.add('chosen');
  line.setAttribute('x1',x);line.setAttribute('x2',x);line.style.visibility='visible';
  tip.textContent=dot.querySelector('title').textContent;
  tip.hidden=false;
 }
 function pick(e){
  const matrix=svg.getScreenCTM();if(!matrix)return;
  const p=new DOMPoint(e.clientX,e.clientY).matrixTransform(matrix.inverse());
  let nearest=-1,min=Infinity;
  nodes.forEach((dot,i)=>{
   const dx=dot.cx.baseVal.value-p.x,dy=dot.cy.baseVal.value-p.y;
   const distance=dx*dx+dy*dy;
   if(distance<min){nearest=i;min=distance}
  });
  if(Math.sqrt(min)*matrix.a<=(e.pointerType==='touch'?26:15))show(nearest);else hide();
 }
 svg.addEventListener('pointermove',e=>{if(e.pointerType!=='touch')pick(e)});
 svg.addEventListener('pointerdown',pick);
 svg.addEventListener('pointerleave',e=>{if(e.pointerType==='mouse')hide()});
 svg.addEventListener('keydown',e=>{
  if(e.key==='Escape')hide();
  if(e.key==='ArrowRight'||e.key==='ArrowLeft'){
   e.preventDefault();show(Math.min(nodes.length-1,Math.max(0,index+(e.key==='ArrowRight'?1:-1))));
  }
 });
}
const uk=t=>new Date(t*1000).toLocaleString('en-GB',{timeZone:'Europe/London',day:'2-digit',month:'short',year:'numeric',hour:'2-digit',minute:'2-digit',second:'2-digit',timeZoneName:'short'}).replace('GMT+1','BST').replace('GMT+0','GMT');
function chart(){
 const i=el('series').selectedIndex, days=[Infinity,1,7,30][el('period').selectedIndex];
 el('metric').disabled=i<2;
 const mode=i<2?0:el('metric').selectedIndex,item=list[i-2];
 const fmt=v=>[1,3].includes(mode)?pct(v):mode===4?v.toFixed(3)+' mg/GBP':gb(v);
 const metal=item?.c==='s'||item?.c==='m'?1:0;

 const points=i<2?D.spots.map(p=>[p[2+i*2],p[1+i*2],'Independent archive / troy oz | FX dated '+p[5]]):
 (mode===2&&item.d==='atkinsons'?D.rows[item.d+(item.i+4)]:item.seq).map(r=>{
  if(mode===2)return [r.at,r.bid,'Buyback offer'+(item.d==='atkinsons'?' | mixed year':'')];
  if(mode===0)return [r.at,r.unit,'Product only | '+pretty(r.basis)+' | VAT '+pretty(r.vat)+' | '+pretty(r.status)];
  if(!r.gross||r.gross!==r.unit||r.status!=='ok'||!['inclusive','exempt','margin'].includes(r.vat))return [r.at,null];
  if(mode===4)return [r.at,1000*mass(item.c)/r.gross,'Fine metal | '+gb(r.gross)+' | delivery excluded'];
  const k=2+2*metal,p=D.spots.findLast(p=>p[0]<=r.at&&p[k]<=r.at&&r.at-p[k]<=900);
  if(!p)return [r.at,null];
  let fee=r.delivery;
  if(r.unit>r.free_over)fee=0;
  if(r.parcel&&r.unit<50000)fee=5*Math.ceil(r.unit/10000);
  if(mode===3&&(!Number.isFinite(fee)||r.stock!=='in_stock'))return [r.at,null];
  const cost=r.gross+(mode===3?fee:0);
  return [r.at,100*(cost/(p[k-1]*mass(item.c)/31.1034768)-1),
   'Indicative | product '+gb(r.gross)+(mode===3?' + delivery '+gb(fee)+' included':' | delivery excluded')+
   '\nIndependent archive '+gb(p[k-1])+' / troy oz ('+p[k-1]+' GBP) | '+uk(p[k])+' | FX dated '+p[5]];
 });
 points.sort((a,b)=>a[0]-b[0]).forEach((p,j)=>p[3]=j);
 const a=points.filter(([t,v])=>Number.isFinite(v)&&t>=now()-days*86400).sort((a,b)=>a[0]-b[0]);
 const out=el('plot');
 if(!a.length){out.textContent='No observations for this period';return}
 const lo=Math.min(...a.map(p=>p[1])),hi=Math.max(...a.map(p=>p[1])),start=a[0][0],end=a.at(-1)[0];
 let path='',dots='';
 a.forEach(([t,v,note,idx],j)=>{
 const x=14+872*(t-start)/(end-start||1),y=214-195*(v-lo)/(hi-lo||1);
 path+=(!j||idx!==a[j-1][3]+1||t-a[j-1][0]>(i<2?990:3900)?'M':'L')+x+' '+y;
 dots+='<circle r="4" cx="'+x+'" cy="'+y+'"><title></title></circle>';
 });
 const sorted=a.map(p=>p[1]).sort((x,y)=>x-y),mid=Math.floor(a.length/2);
 const median=(sorted[mid]+sorted[Math.floor((a.length-1)/2)])/2;
 out.innerHTML='<b>'+fmt(a.at(-1)[1])+' · '+date(end)+'</b> · Range '+fmt(lo)+' – '+fmt(hi)+' · '+a.length+' samples | Median '+fmt(median)+' | Low '+uk(a.find(p=>p[1]===lo)[0])+(mode===2&&item.d==='atkinsons'?' · mixed-year offers':'')+'<svg viewBox="0 0 900 230" role="img" aria-label="Price history" fill="#146554"><path stroke="#146554" fill="none" stroke-width="2" d="'+path+'"/>'+dots+'</svg><small>'+date(start)+' → '+date(end)+'</small>';
 out.querySelectorAll('circle title').forEach((title,j)=>{
  const [t,v,note]=a[j];
  title.textContent=(item?.label||['Gold','Silver'][i])+' | '+uk(t)+' | '+fmt(v)+(i<2?' ('+v+' GBP)':'')+'\n'+note;
 });
 inspectPlot(out.querySelector('svg'));
}
function report(){
 const t=+el('day').value,p=D.spots.findLast(p=>p[0]<=t&&p[2]<=t&&p[4]<=t);
 el('report').innerHTML='<p>Reconstructed from public observations available by 15:00 UK. Earlier prices retain their timestamps. No historical signals.</p>'+
 (p?box('Gold '+gb(p[1])+' · Silver '+gb(p[3])+' · '+date(p[0])+' · FX dated '+p[5]):'No earlier benchmark')+
 list.map(x=>row(quote(x,1,t,{}),1)).join('');
}
function cadence(name,a,goal){
 const mins=a.slice(1).map((t,i)=>(t-a[i])/60).sort((a,b)=>a-b);
 return box('<b>'+name+'</b> · '+a.length+' batches · target '+goal+' min · median '+(mins[Math.floor(mins.length/2)]?.toFixed(1)||'—')+' min · longest '+(mins.at(-1)?.toFixed(1)||'—')+' min · '+mins.filter(m=>m>goal*1.5).length+' gaps over '+goal*1.5+' min · Latest '+date(a.at(-1)));
}
el('health').innerHTML=cadence('Spot',D.spots.map(p=>p[0]),15)+cadence('Dealer archive',D.runs,60)+'<h2>Cloud checks</h2>'+Object.keys(names).map(d=>{
 const [s,next,t]=D.health[d]||[];
 return box('<b>'+names[d]+'</b> · '+pretty(s)+' · '+date(t)+' · Next eligible '+date(next)+'<br>'+D.cat[d].map(([c,url],i)=>c==='-'?'<a href="'+url+'">Reference '+(i+1)+'</a> ':'').join(''));
}).join('');
document.querySelectorAll('button').forEach((btn,i)=>btn.onclick=()=>{
 document.querySelectorAll('button').forEach(b=>b.classList.toggle('on',b===btn));
 document.querySelectorAll('section').forEach((s,j)=>s.hidden=i!==j);
 el('title').textContent=['Market overview','Price history','Daily reports','Collection health'][i];
 if(i===1)chart();
 if(i===2)report();
});
document.querySelector('button').click();
for(const id of ['filter','product','qty'])el(id).oninput=market;
el('series').onchange=el('period').onchange=el('metric').onchange=chart;
el('day').onchange=report;
async function refresh(){
 if(document.hidden)return;
 reason='';
 try{
 const res=await fetch('https://biquote.io/api/latest?symbols=XAUUSD&symbols=XAGUSD&symbols=GBPUSD',{credentials:'omit',redirect:'error',cache:'no-store',signal:AbortSignal.timeout(10000)});
 if(!res.ok)throw Error();
 const data=await res.json();
 reason=data.XAUUSD?.marketState==='closed'&&data.XAGUSD?.marketState==='closed'&&data.GBPUSD?.marketState==='open'?'Metals closed, currency market open':'';
 const lead=Math.max(...['XAUUSD','XAGUSD','GBPUSD'].map(key=>Date.parse(data[key].timestamp)))-Date.now();
 if(lead>0&&lead<=30000)await new Promise(resolve=>setTimeout(resolve,lead+60));
 feed=pair(data,Date.now()/1000);
 reason='';
 }catch{feed=undefined;reason=reason||'No valid simultaneous quotes'}
 market();
}
market();refresh();setInterval(refresh,900000);setInterval(market,15000);
document.addEventListener('visibilitychange',market);
if(location.protocol==='https:')setInterval(()=>{if(!document.hidden)location.reload()},3600000);
