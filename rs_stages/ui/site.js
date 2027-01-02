// Draws every page of the site from the data that site.py prepares.
//
// Two components share the work: one brings this file and the day's data (sent once), the other shows the pages and
// receives only the route and the open stock. A click draws the new page at once, then tells Python, which changes the address.
// Python answers with the route of the address, so the Back button and saved links end up here too.
const esc=t=>String(t??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const rnd=(v,n=1)=>{const m=10**n;return Math.sign(v)*Math.round(Math.abs(v)*m+1e-9)/m};
const pc=(v,n=1)=>{if(v==null)return'–';const r=rnd(v,n);return(r>0?'+':r<0?'−':'')+Math.abs(r).toFixed(n)+'%'};
const pp=(v,n=1)=>pc(v,n).replace('%','');
const tone=(v,n=1)=>v==null?'':rnd(v,n)>0?'up':rnd(v,n)<0?'dn':'';
const P=(v,n=1)=>`<span class="num ${tone(v,n)}">${pc(v,n)}</span>`;
const rs=v=>v==null?'–':'₹'+Number(v).toLocaleString('en-IN',{minimumFractionDigits:v<1000?2:0,maximumFractionDigits:v<1000?2:0});
const big=v=>Math.round(v).toLocaleString('en-IN');
const local=d=>new Date(d+'T00:00');
const dfull=d=>local(d).toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'});
const url=o=>'?'+Object.entries(o).map(([k,v])=>k+'='+encodeURIComponent(v)).join('&');
const STN=['Too new','Stage 1, basing','Stage 2, advancing','Stage 3, topping','Stage 4, declining'],STX=['','was falling, now steady','rising','was rising, now stalling','falling'];
const ACT=['BUY★','BUY','HOLD','WAIT','WATCH★','WATCH','REDUCE','SELL','AVOID'],ac=a=>a[0]=='B'?'up':/SELL|REDUCE|AVOID/.test(a)?'dn':'';
const LABELS=[['BUY',['BUY★','BUY'],'s2'],['HOLD',['HOLD'],'s1'],['WAIT, WATCH',['WAIT','WATCH★','WATCH'],'s0'],['REDUCE',['REDUCE'],'s3'],['SELL, AVOID',['SELL','AVOID'],'s4']];
const stockUrl=s=>url({view:'Stock',symbol:s});
const link=x=>`<a href="${stockUrl(x.s)}">${esc(x.n)}</a>`,own=x=>x.sg?'<i class="ins" title="In Surge"></i>':'';
const brief=n=>{const w=n.split(' ');return w.slice(0,w[0]=='The'||['&','and','of'].includes(w[1])?3:2).join(' ')};
const spark=s=>{if(!s)return'';const v=[...s].map(c=>parseInt(c,36)),X=i=>3+i*100/(v.length-1),Y=u=>25-u/35*20,p=v.map((u,i)=>X(i).toFixed(1)+','+Y(u).toFixed(1)).join(' ');return`<svg class="mi" viewBox="0 0 108 30" aria-hidden="true"><polygon points="3,30 ${p} 103,30"/><polyline points="${p}"/><circle cx="103" cy="${Y(v.at(-1)).toFixed(1)}" r="3"/></svg>`};
const CUT={ext:10,d:1,m3:10},shade=(k,v)=>!v?3:v>0?(v<CUT[k]?4:5):(v>-CUT[k]?2:1),tint=v=>'x'+shade('ext',v);
const seg=(name,opts,cur)=>`<div class="tb" role="group" aria-label="${name}">${opts.map(([v,t])=>`<button type="button" data-v2="${v}" aria-pressed="${v==cur}">${t}</button>`).join('')}</div>`;
const LOGO='<svg width="36" height="36" viewBox="0 0 26 26" aria-hidden="true"><rect width="26" height="26" rx="6" fill="#14181f"/><path d="M5 19h4v-4h4v-4h4V7h4" fill="none" stroke="#fff" stroke-width="2.4"/></svg>';
const NAV=[['today','Today'],['stocks','Stocks'],['market','Market'],['portfolios','Portfolios'],['guide','Guide']];

// A line chart drawn at the size it is shown, with a pointer that reads out the values.
const RO=new ResizeObserver(es=>es.forEach(e=>e.target._draw?.()));
function chart(box,{d,panels,fmt=v=>v,h=300,lab}){
  box.innerHTML=`<svg class="cv" role="img" aria-label="${esc(lab)}"></svg><p class="rd" aria-hidden="true"></p>`;
  const svg=box.firstChild,rd=box.lastChild,n=d.length;
  const say=i=>{rd.innerHTML=`<b>${dfull(d[i])}</b> `+panels.flatMap(p=>p.s).map(s=>`<i style="background:${s.c}"></i>${esc(s.n)} <b>${s.v[i]==null?'–':(s.f||fmt)(s.v[i])}</b>`).join('')};
  const draw=()=>{
    const W=svg.clientWidth,ph=W<500;if(!W)return;
    const H=(ph?.8:1)*h,tot=panels.reduce((a,p)=>a+(p.w||1),0),R=ph?46:58,X=i=>i/Math.max(1,n-1)*(W-R);
    svg.setAttribute('height',H+24);svg.setAttribute('viewBox',`0 0 ${W} ${H+24}`);
    let y0=0,o='';
    panels.forEach((p,pi)=>{
      const ht=H*(p.w||1)/tot-(pi?26:8),top=y0+(pi?26:8);y0+=H*(p.w||1)/tot;
      const al=p.s.flatMap(s=>s.v.filter(v=>v!=null));let lo=p.lo??Math.min(...al),hi=p.hi??Math.max(...al);
      const step=p.step||[.05,.1,.2,.5,1,2,5,10,20,25,50,100,200,500,1000,2000,5000,10000,20000,50000].find(s=>(hi-lo)/s<=5)||1e5,Y=v=>top+ht-(v-lo)/((hi-lo)||1)*ht;
      if(p.t)o+=`<text x="0" y="${top-9}" class="k">${esc(p.t)}</text>`;
      for(let v=Math.ceil(lo/step)*step;v<=hi+1e-9;v+=step)o+=`<line class="gr" x1="0" x2="${W-R}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${W}" y="${Y(v)+4}" text-anchor="end">${(p.f||fmt)(v,1)}</text>`;
      p.s.forEach(s=>{let run=[];const out=()=>{if(run.length>1)o+=(s.area?`<polygon points="${X(run[0][0])},${Y(s.area[1]??lo)} ${run.map(q=>X(q[0]).toFixed(1)+','+Y(q[1]).toFixed(1)).join(' ')} ${X(run.at(-1)[0])},${Y(s.area[1]??lo)}" fill="${s.area[0]}"/>`:'')+`<polyline stroke="${s.c}" ${s.b?'style="stroke-width:2.6"':''} points="${run.map(q=>X(q[0]).toFixed(1)+','+Y(q[1]).toFixed(1)).join(' ')}"/>`;run=[]};s.v.forEach((v,i)=>v==null?out():run.push([i,v]));out()})});
    let last=-99;const span=local(d.at(-1))-local(d[0]),yr=span>7e10;
    d.forEach((t,i)=>{if(!i)return;const a=yr?t.slice(0,4):t.slice(0,7),b=yr?d[i-1].slice(0,4):d[i-1].slice(0,7);if(a!=b&&X(i)-last>62&&X(i)<W-R-16){last=X(i);o+=`<text x="${X(i)}" y="${H+20}" text-anchor="middle">${yr?a:local(t).toLocaleDateString('en-GB',{month:'short'})}</text>`}});
    svg.innerHTML=o+`<line class="xh" y1="0" y2="${H}" stroke="#14181f" visibility="hidden"/>`;
    const x=svg.lastChild;
    svg.onpointermove=e=>{const i=Math.max(0,Math.min(n-1,Math.round((e.clientX-svg.getBoundingClientRect().left)/(W-R)*(n-1))));x.setAttribute('x1',X(i));x.setAttribute('x2',X(i));x.setAttribute('visibility','visible');say(i)};
    svg.onpointerleave=()=>{x.setAttribute('visibility','hidden');say(n-1)}};
  box._draw=draw;RO.observe(box);draw();say(n-1)}

function build(host,D,tell){
const $=(s,r=host)=>r.querySelector(s),$$=(s,r=host)=>[...r.querySelectorAll(s)];
const S=D.S.map((r,k)=>({...Object.fromEntries(D.columns.map((n,i)=>[n,r[i]])),k})),by=Object.fromEntries(S.map(x=>[x.s,x])),W=D.w,day=W.weekday,held=S.filter(x=>x.sg),Su=D.P.Surge;
const details=new Map(),scrolls=new Map();
let now=null,pending=null,V;
const press=(box,fn)=>box.addEventListener('click',e=>{const b=e.target.closest('button[data-v2]');if(!b)return;$$('button[data-v2]',box).forEach(c=>c.setAttribute('aria-pressed',c==b));fn(b.dataset.v2)});
const scroller=()=>document.querySelector('[data-testid=stMain]')||document.scrollingElement;
const LISTS=[['all','All',()=>1,'Every stock in the Nifty Total Market index.'],['BUY','BUY',x=>x.a[0]=='B','In Stage 2, with RS of 80 or more, above the average of the last 50 days. A list to study, not advice: these have risen a lot and can fall.'],['surge','Held by Surge',x=>x.sg,'The stocks in the Surge paper portfolio.'],['scores','Top 50 surge scores',x=>x.pl&&x.pl<=50,D.surgeis+(W.scoreweek?` Scores are from the week to ${W.scoreweek}. In backtests the score did little better than picking the biggest 1-year gains, so read a high one as “strong stock”, not as a safer one.`:'')],['high','Near 52-week high',x=>x.hi!=null&&x.hi>=-3,'Within 3% of the highest price of the last 52 weeks.'],
  ...[['T','Trend template'],['V','VCP'],['R','RS line new high before price'],['O','Stage 1 ready'],['N','Next in line'],['M','Multiple setups (2+)'],['A','All three authors']].map(([c,n])=>[n,n,x=>x.set.includes(c),D.setups[n][0],D.setups[n]])];

// ---------- Today
let mode='a',whole=false;
function today(){
  const ok=S.filter(x=>x.ext!=null),fair=new Set(D.I.filter(r=>r[1]>=5).map(r=>r[0])),G={};ok.forEach(x=>(G[fair.has(x.i)?x.i:'Other']??=[]).push(x));
  const share=(L,k)=>L.filter(x=>(x[k]||0)>0).length/L.length,names=Object.keys(G).filter(g=>g!='Other').sort((a,b)=>share(G[b],'ext')-share(G[a],'ext')||(a<b?-1:1)).concat(G.Other?['Other']:[]),C=W.counts;
  const block=(g,gi)=>{const L=G[g],o={};for(const k in CUT){o[k]={};[...L].sort((a,b)=>(b[k]??-999)-(a[k]??-999)).forEach((x,i)=>o[k][x.s]=i)}
    const u=k=>Math.round(100*share(L,k))+'%';
    return`<div class="bl"><p><button type="button" data-g="${esc(g)}">${esc(g)}</button>${gi?'':'<em class="va">strong </em><em class="vb">rose </em><em class="vc">rose </em>'}<b class="va">${u('ext')}</b><b class="vb">${u('d')}</b><b class="vc">${u('m3')}</b></p><div class="tl">${[...L].sort((a,b)=>b.ext-a.ext).map(x=>`<i data-s="${esc(x.s)}" class="a${shade('ext',x.ext)} b${shade('d',x.d)} c${shade('m3',x.m3)}${x.sg?' s':''}" style="--a:${o.ext[x.s]};--b:${o.d[x.s]};--c:${o.m3[x.s]}"></i>`).join('')}</div></div>`};
  const ct=(c,[a,z],al,zl)=>`<div class="cn ${c}"><p><b class="g">${a}</b> ${al}</p><p><b class="w">${z}</b> ${zl}</p><div class="sp2"><i style="width:${(100*a/Math.max(1,a+z)).toFixed(1)}%"></i><i></i></div></div>`;
  const H=Su.hold.map(h=>({x:by[h[0]],s:h[0],r:h[2]})).sort((a,b)=>b.r-a.r),hu=H.filter(h=>rnd(h.r)>0).length,hd=H.filter(h=>rnd(h.r)<0).length,mh=Math.max(.01,...H.map(h=>Math.abs(h.r)));
  const wall=H.map((h,i)=>`<a href="${h.x?stockUrl(h.s):'?view=Portfolios'}" class="ho${i>2&&i<H.length-3?' mid':''}"><span>${esc(h.x?brief(h.x.n):h.s)}</span><u><i class="${tone(h.r)||'ze'}" style="${h.r>0?'left':'right'}:50%;width:${Math.max(Math.abs(h.r)/mh*50,.6).toFixed(1)}%"></i></u><b class="${tone(h.r)}">${pc(h.r)}</b></a>`).join('');
  const L=Su.live,bars=L?[['Surge',L.r,'me'],['Nifty 500 <small>without dividends</small>',L.n,''],['Average stock <small>equal-weight universe</small>',L.eq,'']]:[],mx=Math.max(.01,...bars.map(b=>Math.abs(b[1])));
  const other=S.filter(x=>x.a[0]=='B'&&!x.sg),back=Su.past,B=D.B,ch=D.CH.length;
  V.innerHTML=`<section class="top"><div><p class="dt">${W.date}</p><h1 class="va" tabindex="-1">${esc(W.h[0])}</h1><h1 class="vb" tabindex="-1">${esc(W.h[1])}</h1><h1 class="vc" tabindex="-1">${esc(W.h[2])}</h1></div>
    <div class="ct">${ct('va',C[0],'strong','weak')}${ct('vb',C[1],'rose','fell')}${ct('vc',C[2],'rose','fell')}<p class="ac"><b>${W.due[0]}</b> ${W.due[1]}</p></div></section>
  <section class="mp"><div class="mh">${seg('Colour the map by',[['a','Trend'],['b','Last day'],['c','3 months']],mode)}
    <p class="ex"><span class="va"><span class="kk"><u class="x5"></u>Above its 30-week MA</span> <span class="kk"><u class="x1"></u>Below it</span> </span><span class="vb"><span class="kk"><u class="x5"></u>Rose on ${day}</span> <span class="kk"><u class="x1"></u>Fell</span> <span class="kk"><u class="x3"></u>No change</span> </span><span class="vc"><span class="kk"><u class="x5"></u>Rose in 3 months</span> <span class="kk"><u class="x1"></u>Fell</span> </span>${held.length?`<span class="kk"><u class="xs"></u>In Surge<span class="vb">: ${W.rose}</span></span> `:''}<span class="ln"><span class="va">The 30-week MA is the average price over 30 weeks. </span>Darker means further. Tap a tile or an industry.</span></p></div>
    <div class="map" role="group" aria-label="Map of ${ok.length} stocks by industry. ${C[0][0]} are above their 30-week MA and ${C[0][1]} below.">${names.map(block).join('')}</div><div id="out" aria-live="polite"></div></section>
  ${L?`<section class="sgs"><div class="l"><h2>${W.surge[0]}</h2><p class="nt">${W.surge[1]}</p><table class="bar"><tbody>${bars.map(([n,v,c])=>`<tr class="${c}"><th scope="row">${n}</th><td class="br"><i style="${v>0?'left:50%':'right:50%'};width:${(Math.abs(v)/mx*46).toFixed(1)}%"></i></td><td class="${tone(v)}">${pc(v)}</td></tr>`).join('')}</tbody></table><p class="nt">${esc(W.sales)} <a href="?view=Portfolios">Portfolios</a></p></div>
    <div><h2>${hu} of its ${H.length} stocks are up, ${hd} ${hd==1?'is':'are'} down</h2><p class="nt sl b3"${whole?' hidden':''}>The three best and the three worst.</p><div class="wl${whole?' full':''}" style="--r:${Math.ceil(H.length/2)}">${wall}</div><button type="button" class="bt sl" id="all" aria-expanded="${whole}">${whole?'Show fewer':`Show all ${H.length}`}</button></div></section>`:`<section><h2>${W.surge[0]}</h2><p class="nt">${W.surge[1]}</p></section>`}
  <section class="two"><div><h2>${W.breadth.h}</h2><p class="nt">Share of stocks above their 30-week MA. <a href="?view=Market">Market</a></p>${B?`<div class="sl">${area(358,190)}</div><div class="wd">${area(560,230)}</div>`:'<p class="nt">Market history is not published yet.</p>'}</div>
    <div><h2>What changed on ${day}</h2>${D.hasprev?`<table class="cg"><tbody><tr><th scope="row">Stage 2, rising</th><td><b>${D.stage2[0]}</b> joined</td><td><b>${D.stage2[1]}</b> dropped out</td></tr><tr><th scope="row">52-week high</th><td><b>${D.high[0]}</b> came near</td><td><b>${D.high[1]}</b> moved away</td></tr></tbody></table><p class="nt">${held.length?`<i class="d"></i><b>In Surge:</b> ${esc(W.changes)} `:''}${ch?'<a href="?view=Movers">Every change</a>':''}</p>`:'<p class="nt">The previous day’s data is not available, so nothing can be set against it.</p>'}</div></section>
  <section class="two"><div><h2>Top BUY stocks Surge does not hold</h2>${other.length?`<p class="nt">Highest RS with our BUY label. A list to study, not advice: they have risen a lot and can fall.</p><table class="ot"><thead><tr><th>Stock</th><th class="sp" colspan="2">3 months</th><th>RS</th></tr></thead><tbody>${other.slice(0,5).map((x,i)=>`<tr${i>2?' class="more"':''}><th scope="row"><a href="${stockUrl(x.s)}">${esc(x.n)}</a><small>${esc(x.i)}</small></th><td class="sp">${spark(x.sp)}</td><td class="${tone(x.m3,0)}">${pc(x.m3,0)}</td><td><b>${x.rs}</b></td></tr>`).join('')}</tbody></table>`:'<p class="nt">No such stock today. A BUY needs Stage 2, RS of 80 or more and a price above its 50-day average.</p>'}<p class="nt">RS is relative strength: 99 is the strongest. <a href="?view=Stocks&list=BUY">All ${S.filter(x=>x.a[0]=='B').length} BUY stocks</a></p></div>
    ${back?`<div><h2>On past prices, ₹100 became ₹${big(back.end)}</h2><p class="nt"><b>Backtest, not the live record.</b> ${dfull(back.line.d[0])} to ${dfull(back.line.d.at(-1))}.</p><div class="sl">${growth(358,210)}</div><div class="wd">${growth(560,250)}</div><p class="ky"><span class="sg">Surge</span><span class="ew">Equal-weight universe</span><span class="n5">Nifty 500, without dividends</span></p><p class="nt">${esc(back.how)} Surge fell ${Math.abs(Math.round(back.dd))}% at worst in these years, and 61% in 1999 to 2009.</p></div>`:''}</section>`;
  V.parentElement.dataset.m=mode;
  const out=$('#out'),map=$('.map'),key={a:'ext',b:'d',c:'m3'},f=v=>(rnd(v)>0?'up ':rnd(v)<0?'down ':'')+(rnd(v)?Math.abs(rnd(v)).toFixed(1)+'%':'flat');
  const clear=()=>{$('.on',map)?.classList.remove('on');out.replaceChildren()},X='<button type="button" class="cx" aria-label="Close">×</button>';
  const show=s=>{clear();$(`[data-s="${CSS.escape(s)}"]`,map).classList.add('on');const x=by[s];out.innerHTML=`<p><b>${esc(x.n)}</b> · ${esc(x.i)}. ${Math.abs(x.ext).toFixed(1)}% ${x.ext>=0?'above':'below'} its 30-week MA, ${f(x.d||0)} on ${day}, ${f(x.m3||0)} in 3 months. RS ${x.rs??'–'}.${x.sg?' In Surge.':''} <a href="${stockUrl(s)}">Open stock page</a></p>${X}`};
  const list=g=>{clear();const k=key[mode];out.innerHTML=`<p>${esc(g)}, ${{a:'from the 30-week MA',b:'on '+day,c:'in 3 months'}[mode]}</p>${X}<div class="ls">${[...G[g]].sort((a,b)=>(b[k]??-999)-(a[k]??-999)).map(x=>`<button type="button" data-o="${esc(x.s)}"><span>${esc(x.n)}${x.sg?' · in Surge':''}</span><b class="${tone(x[k])}">${pc(x[k]||0)}</b></button>`).join('')}</div>`};
  V.onclick=e=>{const t=e.target.closest('[data-s]'),g=e.target.closest('[data-g]'),o=e.target.closest('[data-o]'),all=e.target.closest('#all');
    if(t)show(t.dataset.s);else if(g)list(g.dataset.g);else if(o)show(o.dataset.o);else if(e.target.closest('.cx'))clear();
    else if(all){whole=!whole;$('.wl').classList.toggle('full',whole);$('.b3').hidden=whole;all.setAttribute('aria-expanded',whole);all.textContent=whole?'Show fewer':`Show all ${H.length}`}};
  press($('.tb',V),v=>{mode=v;V.parentElement.dataset.m=v;if($('.ls',out))clear()})}
function area(w,h){const B=D.B,v=B[1],n=v.length-1,X=i=>i/Math.max(1,n)*(w-44),top=Math.max(80,...v)+4,Y=u=>h-26-u/top*(h-48),[pi,pv]=W.breadth.peak,near=X(n)-X(pi)<90;let o='',last=-99;
  for(const u of[25,50,75])o+=`<line class="gr" x1="0" x2="${w-44}" y1="${Y(u)}" y2="${Y(u)}"/>`+(Math.abs(u-v[n])>8?`<text x="${w}" y="${Y(u)+4}" text-anchor="end">${u}%</text>`:'');
  B[0].forEach((d,i)=>{if(i&&d.slice(0,7)!=B[0][i-1].slice(0,7)&&X(i)-last>(w<400?70:80)&&X(i)<w-60){last=X(i);o+=`<text x="${X(i).toFixed(1)}" y="${h-5}">${local(d).toLocaleDateString('en-GB',{month:'short'})}</text>`}});
  const p=v.map((u,i)=>X(i).toFixed(1)+','+Y(u).toFixed(1)).join(' ');
  return`<svg class="ch" viewBox="0 0 ${w} ${h}" role="img" aria-label="Share of stocks above their 30-week MA, ${dfull(B[0][0])} to ${dfull(B[0][n])}. ${pv}% on ${dfull(B[0][pi])}, now ${Math.round(v[n])}%.">${o}<polygon class="ar" points="0,${Y(0)} ${p} ${X(n)},${Y(0)}"/><line class="bs" x1="0" x2="${w-44}" y1="${Y(0)}" y2="${Y(0)}"/><polyline class="li" points="${p}"/>${near?'':`<circle class="pt" cx="${X(pi)}" cy="${Y(v[pi])}" r="4"/><text class="k" x="${Math.max(50,X(pi))}" y="${Y(v[pi])+(v[pi]>v[n]?-11:22)}" text-anchor="middle">${pv}% on ${local(B[0][pi]).toLocaleDateString('en-GB',{day:'numeric',month:'short'})}</text>`}<circle class="pt" cx="${X(n)}" cy="${Y(v[n])}" r="5"/><text class="k" x="${w}" y="${Y(v[n])+5}" text-anchor="end">${Math.round(v[n])}%</text></svg>`}
function growth(w,h){const T=Su.past.line,n=T.d.length-1,top=Math.max(...T.v,...T.eq,...T.n)*1.08,step=top>900?500:top>500?200:100,X=i=>i/n*(w-58),Y=v=>h-24-v/top*(h-34);let o='';
  for(let v=step;v<top;v+=step)o+=`<line class="gr" x1="0" x2="${w-58}" y1="${Y(v)}" y2="${Y(v)}"/><text x="0" y="${Y(v)+(v==100?19:-6)}">₹${v}</text>`;
  T.d.forEach((d,i)=>{if(i&&d.slice(0,4)!=T.d[i-1].slice(0,4)&&X(i)<w-90)o+=`<text x="${X(i).toFixed(1)}" y="${h-5}">${d.slice(0,4)}</text>`});
  const ends=[['n','n5'],['eq','ew'],['v','sg']].map(([k,c])=>({k,c,v:T[k].at(-1)})).sort((a,b)=>a.v-b.v);let low=1e9;
  ends.forEach(e=>{const y=Math.min(Y(e.v)+5,low-17);low=y;o+=`<polyline class="${e.c}" points="${T[e.k].map((v,i)=>X(i).toFixed(1)+','+Y(v).toFixed(1)).join(' ')}"/><text class="k ${e.c}" x="${w}" y="${y}" text-anchor="end">₹${big(e.v)}</text>`});
  return`<svg class="ch" viewBox="0 0 ${w} ${h}" role="img" aria-label="Backtest: ₹100 became ₹${big(T.v.at(-1))} in Surge, ₹${big(T.eq.at(-1))} in the equal-weight universe and ₹${big(T.n.at(-1))} in the Nifty 500.">${o}</svg>`}

// ---------- Stocks
const COLS=[['n','Stock',x=>x.n],['p','Price',x=>x.p,'dk'],['d','1 day',x=>x.d,'dk'],['m3','3 months',x=>x.m3],['y','1 year',x=>x.y,'dk'],['ext','From 30-week MA',x=>x.ext,'dk md'],['hi','From 52-week high',x=>x.hi,'dk md'],['rs','RS',x=>-x.k],['a','Action',x=>-ACT.indexOf(x.a)]];
const fs={list:'all',q:'',i:'',st:'',a:'',liq:false,sort:'rs',dir:-1,n:25};
const reset=o=>Object.assign(fs,{list:'all',q:'',i:'',st:'',a:'',liq:false,sort:o.list=='scores'?'pl':'rs',dir:o.list=='scores'?1:-1,n:25},o);
let applied='';
function stocks(r){
  const asked=JSON.stringify([r.list,r.industry,r.stage]);
  if(asked!=applied&&(r.list||r.industry||r.stage||applied))reset({list:r.list=='SELL'?'all':r.list||'all',a:r.list=='SELL'?'SELL, AVOID':'',i:r.industry||'',st:r.stage||''});applied=asked;
  const G=LABELS.map(g=>[...g,S.filter(x=>g[1].includes(x.a)).length]);
  V.innerHTML=`<div class="hd"><h1 tabindex="-1">${G[0][3]} of ${S.length} stocks have a BUY label. ${G[4][3]} say SELL or AVOID.</h1><p class="nt">A label is a fixed rule applied to the price, not our opinion. Tap one to see its stocks.</p></div>
  <section><div class="lb" role="group" aria-label="Filter by label">${G.map(g=>`<button type="button" data-g2="${g[0]}" aria-pressed="false" style="--f:${Math.max(g[3],48)};--h:${g[3]}"><i class="${g[2]}"></i><b>${g[3]}</b>${g[0]}</button>`).join('')}</div></section>
  <section style="margin-top:38px"><h2 class="vh">List of stocks</h2><div class="ch2" role="group" aria-label="Lists">${LISTS.slice(0,5).map(l=>`<button type="button" data-l="${l[0]}" aria-pressed="false">${l[1]}<small>${S.filter(l[2]).length}</small></button>`).join('')}<select id="lp" aria-label="Chart patterns"><option value="">Chart patterns…</option>${LISTS.slice(5).map(l=>`<option value="${l[0]}">${l[1]} (${S.filter(l[2]).length})</option>`).join('')}</select></div>
  <div class="fl"><label class="wide">Filter by name<input id="sq" placeholder="Company or symbol" autocomplete="off" value="${esc(fs.q)}"></label><label>Industry<select id="si"><option value="">All</option>${[...new Set(S.map(x=>x.i))].sort().map(i=>`<option${i==fs.i?' selected':''}>${esc(i)}</option>`).join('')}</select></label><label>Stage<select id="ss"><option value="">All</option>${[1,2,3,4].map(k=>`<option value="${k}"${k==fs.st?' selected':''}>${STN[k]}</option>`).join('')}</select></label></div>
  <label class="ck"><input type="checkbox" id="sl"${fs.liq?' checked':''}>Avg daily turnover above ₹5 crore only</label><p class="nt" id="sd" role="status"></p><div id="sx"></div>
  <table class="tt" id="st"><thead><tr>${COLS.map(c=>`<th scope="col" class="${c[3]||''}"><button type="button" data-c="${c[0]}">${c[1]}</button></th>`).join('')}</tr></thead><tbody></tbody></table><button type="button" class="bt" id="sm">Show more</button><p class="nt"><a href="#" id="csv">Download this list (CSV)</a></p></section>`;
  let rows=[];
  const draw=()=>{
    const L=LISTS.find(l=>l[0]==fs.list)||LISTS[0],g=G.find(g=>g[0]==fs.a),q=fs.q.trim().toLowerCase(),get=fs.sort=='pl'?x=>x.pl:COLS.find(c=>c[0]==fs.sort)[2];
    rows=S.filter(x=>L[2](x)&&(!g||g[1].includes(x.a))&&(!fs.i||x.i==fs.i)&&(!fs.st||x.st==fs.st)&&(!fs.liq||x.liq)&&(!q||(x.n+' '+x.s).toLowerCase().includes(q))).sort((a,b)=>{const u=get(a),v=get(b);if(u==null||v==null)return(u==null)-(v==null)||a.k-b.k;return(u>v?1:u<v?-1:0)*fs.dir||a.k-b.k});
    const ex=[g&&'labelled '+g[1].join(' or '),fs.i&&'in '+fs.i,fs.st&&'in Stage '+fs.st,fs.liq&&'with enough turnover',q&&`matching “${fs.q.trim()}”`].filter(Boolean).join(', ');
    $('#sd').innerHTML=`<b>${rows.length} ${rows.length==1?'stock':'stocks'}${ex?' '+esc(ex):''}${ex&&L[0]!='all'?', on the list '+esc(L[1]):''}.</b> ${ex&&L[0]=='all'?'':esc(L[3])} ${held.length?'<span class="bkey"><i class="ins"></i> means in Surge.</span> ':''}RS covers a year, so a strong stock can still be falling now.`;
    const lp=$('#lp');lp.value=LISTS.slice(5).some(l=>l[0]==fs.list)?fs.list:'';lp.classList.toggle('on2',!!lp.value);
    $('#sx').innerHTML=L[4]?`<div class="pn"><b>What such stocks did next: ${esc(L[4][1].toLowerCase())}.</b> ${esc(L[4][2])} ${esc(D.average)} None of these patterns changes a stock’s label.</div>`:'';
    $$('[data-l]',V).forEach(b=>b.setAttribute('aria-pressed',b.dataset.l==L[0]&&!(L[0]=='all'&&(fs.a||fs.i||fs.st||q))));$$('[data-g2]',V).forEach(b=>b.setAttribute('aria-pressed',b.dataset.g2==fs.a));
    $$('#st thead th').forEach(h=>{const c=$('button',h).dataset.c;c==fs.sort?h.setAttribute('aria-sort',fs.dir<0?'descending':'ascending'):h.removeAttribute('aria-sort')});
    $('#st tbody').innerHTML=rows.slice(0,fs.n).map(x=>`<tr><th scope="row">${link(x)}${own(x)}<small>${esc(x.i)}${fs.sort=='pl'&&x.pl?` · score rank ${x.pl}, score ${x.sc.toFixed(2)}${x.sch==null?'':` (${x.sch<0?'−':'+'}${Math.abs(x.sch).toFixed(2)} in a week)`}`:''}</small></th><td class="num dk">${rs(x.p)}</td><td class="dk">${P(x.d)}</td><td>${spark(x.sp)} ${P(x.m3,0)}</td><td class="dk">${P(x.y,0)}</td><td class="dk md">${P(x.ext,0)}</td><td class="num dk md">${pc(x.hi,0)}</td><td class="num"><b>${x.rs??'–'}</b></td><td class="ac2 ${ac(x.a)}">${x.a}</td></tr>`).join('')||`<tr><td colspan="9">No stock matches. Clear a filter to see more.</td></tr>`;
    $('#sm').hidden=rows.length<=fs.n;$('#sm').textContent=`Show 25 more of ${rows.length}`};
  const pick=l=>{fs.list=l;fs.n=25;if(l=='scores'){fs.sort='pl';fs.dir=1}else if(fs.sort=='pl'){fs.sort='rs';fs.dir=-1}};
  V.onclick=e=>{
    if(e.target.id=='csv'){e.preventDefault();const q=v=>v==null?'':/[",\n]/.test(v)?`"${String(v).replace(/"/g,'""')}"`:v,head=['Symbol','Company','Industry','Stage','Action','RS','Close','1 day %','3 months %','1 year %','From 30-week MA %','From 52-week high %','Surge score rank','In Surge','In BUY portfolio'],keys=['s','n','i','st','a','rs','p','d','m3','y','ext','hi','pl','sg','buy'];
      const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff'+[head,...rows.map(x=>keys.map(k=>x[k]))].map(r=>r.map(q).join(',')).join('\n')],{type:'text/csv'}));a.download=`surge-stocks-${D.day}.csv`;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1e4);return}
    const b=e.target.closest('button');if(!b)return;
    if(b.dataset.l){pick(b.dataset.l);if(fs.list=='all'){fs.a=fs.i=fs.st=fs.q='';$('#sq').value=$('#si').value=$('#ss').value=''}}
    else if(b.dataset.g2){fs.a=fs.a==b.dataset.g2?'':b.dataset.g2;fs.n=25}
    else if(b.dataset.c){const c=b.dataset.c;fs.dir=fs.sort==c?-fs.dir:c=='n'?1:-1;fs.sort=c}
    else if(b.id=='sm')fs.n+=25;else return;
    draw();if(b.dataset.g2)$('.ch2').scrollIntoView({block:'start'})};
  $('#lp').onchange=e=>{pick(e.target.value||'all');draw()};
  $('#sq').oninput=e=>{fs.q=e.target.value;fs.n=25;draw()};$('#si').onchange=e=>{fs.i=e.target.value;fs.n=25;draw()};$('#ss').onchange=e=>{fs.st=e.target.value;fs.n=25;draw()};$('#sl').onchange=e=>{fs.liq=e.target.checked;draw()};
  draw()}

// ---------- One stock
let months=12;
function stock(r){
  const t=details.get(r.symbol),x=by[r.symbol];
  if(!x){V.innerHTML=t?.missing?`<div class="hd"><h1 tabindex="-1">${esc(t.missing[0])}</h1><p class="nt">${esc(t.missing[1])}</p></div><p class="nt"><a href="?view=Stocks">All stocks</a></p>`:'<p class="g0">Loading…</p>';return}
  const peers=S.filter(y=>y.i==x.i),pos=peers.indexOf(x)+1,mine=['Surge','BUY list'].map(b=>[b,D.P[b].hold.find(h=>h[0]==x.s)]).filter(h=>h[1]);
  const fact=(a,b)=>`<div><dt>${a}</dt><dd>${b}</dd></div>`,late=v=>t?v:'…';
  V.innerHTML=`<div class="sh"><div><p class="dt">${esc(x.s)} · <a class="an" href="${url({view:'Stocks',industry:x.i})}">${esc(x.i)}</a>${t?.date?` · close on ${t.date}`:''}</p><h1 tabindex="-1">${esc(x.n)}</h1></div><p class="pr num">${rs(x.p)}<small class="${tone(x.d)}"> ${x.d==null?'':pc(x.d)+' in 1 day'}</small></p></div>
  <div class="vd"><b class="${ac(x.a)}">${x.a}</b><p>${esc(t?.reason||'')}${mine.length?`<br>Held by ${mine.map(h=>`${h[0]=='Surge'?'Surge':'the BUY portfolio'} (${pc(h[1][2])} since ${h[1][3]})`).join(' and ')}, on paper.`:''}</p></div>
  ${t?.fall[0]?`<div class="wn"><b>${esc(t.fall[0])}</b> ${esc(t.fall[1])}</div>`:x.ext>20?`<div class="wn"><b>${pc(x.ext,0).slice(1)} above its 30-week MA.</b> More than 20% is called extended: a drop back to that average would be a large fall.</div>`:''}
  <section style="margin-top:34px"><div class="hd2" style="margin-bottom:8px"><h2>${x.ext==null?'Price':`${pc(Math.abs(x.ext)).replace('+','')} ${x.ext>=0?'above':'below'} its 30-week MA`}</h2>${t?.chart?seg('Period',[['3','3 months'],['6','6 months'],['12','1 year']],months):''}</div><div id="pc">${t?(t.chart?'':'<p class="nt">No chart: this stock has traded for fewer than 40 sessions, or the price history is not published yet.</p>'):'<p class="g0" style="min-height:360px">Loading prices…</p>'}</div></section>
  <section><dl class="ft">${fact('Relative strength (1–99)',x.rs??'–')+fact('Stage',STN[x.st].split(',')[0])+fact('3-month return',P(x.m3))+fact('6-month return',late(P(t?.m6)))+fact('9-month return',late(P(t?.m9)))+fact('1-year return',P(x.y))+fact('From 52-week high',pc(x.hi))+fact('52-week high',late(rs(t?.high)))+fact('52-week low',late(rs(t?.low)))+fact('Up/down volume',late(t?.ud??'–'))+fact('Usual daily move (ATR)',late(t?.atr==null?'–':t.atr+'%'))+fact('Avg daily turnover',late(t?.turnover==null?'–':'₹'+Number(t.turnover).toLocaleString('en-IN')+' Cr'))}</dl></section>
  <section><h2>${pos==1?'The strongest':`Number ${pos}`} of ${peers.length} in ${esc(x.i)}</h2><p class="nt">Strongest first, by RS. Green is above the 30-week MA, red below. Each tile opens a stock.</p><div class="it">${peers.map(y=>`<a href="${stockUrl(y.s)}" class="${tint(y.ext)}${y==x?' me':''}" aria-label="${esc(y.n)}, RS ${y.rs??'none'}"></a>`).join('')}</div><table class="tt nb"><thead><tr><th scope="col">Nearest in strength</th><th scope="col">3 months</th><th scope="col">RS</th><th scope="col">Action</th></tr></thead><tbody>${peers.slice(Math.max(0,Math.min(pos-3,peers.length-5))).slice(0,5).map(y=>`<tr><th scope="row">${y==x?`<b>${esc(y.n)}</b>`:link(y)}</th><td>${P(y.m3,0)}</td><td class="num"><b>${y.rs??'–'}</b></td><td class="ac2 ${ac(y.a)}">${y.a}</td></tr>`).join('')}</tbody></table></section>
  ${t?`<section><h2>Three ways to read it</h2><p class="nt">Each column is one author’s own test. The label comes from Weinstein’s stage and O’Neil’s strength. Minervini’s reading is context, not a vote, and three of his eight limits are provisional: they are untested on NSE history.</p><div class="au">${t.authors.map(([n,q,score,c,line])=>`<details${innerWidth>999?' open':''}><summary><h3>${esc(n)}<span>${esc(score)}</span></h3><p class="nt" style="margin:0">${esc(q)}</p><div class="pp" aria-hidden="true">${c.map(k=>`<i class="${k[1]===1?'y':''}"></i>`).join('')}</div></summary><ul>${c.map(k=>`<li><b class="${k[1]===1?'up':k[1]===0?'dn':''}"><span aria-hidden="true">${k[1]===1?'✓':k[1]===0?'✕':'–'}</span><span class="vh">${k[1]===1?'Yes':k[1]===0?'No':'Too early to tell'}</span></b><span>${esc(k[0])}</span></li>`).join('')}</ul>${line?`<p class="nt">${esc(line)}</p>`:''}</details>`).join('')}</div>${t.notes.length?`<div class="pn" style="margin-top:28px"><b>Worth knowing.</b> ${t.notes.map(esc).join(' ')}</div>`:''}</section>
  <section><details class="more2"><summary>All numbers for this stock</summary><div class="nm">${t.numbers.map(([h,q])=>`<div><h3>${esc(h)}</h3><dl>${q.map(([a,b,c])=>`<div><dt>${esc(a)}</dt><dd>${esc(b)}</dd>${c?`<p>${esc(c)}</p>`:''}</div>`).join('')}</dl></div>`).join('')}</div></details></section>`:''}`;
  V.onclick=null;
  if(!t?.chart)return;
  const q=t.chart,show=m=>{months=m;const k=Math.max(0,q.d.length-(m==12?260:21*m));
    chart($('#pc'),{d:q.d.slice(k),h:340,lab:`Price of ${x.n} with its 10-week and 30-week MA`,fmt:(v,ax)=>ax?'₹'+big(v):rs(v),panels:[{s:[{n:'Price',v:q.c.slice(k),c:'#14181f',b:1},{n:'10-week MA',v:q.a.slice(k),c:'#9097a1'},{n:'30-week MA',v:q.b.slice(k),c:'#0d7f74',b:1}]}]})};
  press($('.tb',V),v=>show(+v));show(months)}

// ---------- Market
let chg=0,isort='rs';
function market(r){
  const st=[1,2,3,4].map(k=>S.filter(x=>x.st==k)),tot=st.flat().length,path=['M0 52 C30 54 60 50 100 44','M0 44 C35 38 60 10 100 7','M0 7 C30 0 70 0 100 9','M0 9 C35 20 60 50 100 54'],B=D.B,MAIN=['Entered Stage 2','Left Stage 2','Breakout','Near 52-week high','Action label changed'],ck=D.CH.map((c,k)=>[c[0],c[2].length,k]);
  if(chg>=ck.length)chg=0;
  V.innerHTML=`<div class="hd"><h1 tabindex="-1">${W.stages}</h1><p class="nt">A stock moves through four stages. ${st[1].length} of ${tot} are in Stage 2, the rising one${held.length?`, and so are ${held.filter(x=>x.st==2).length} of Surge’s ${held.length}`:''}.</p></div>
  <section><div class="cy">${[0,1,2,3].map(k=>`<button type="button" data-st="${k+1}"><svg viewBox="0 0 100 60" preserveAspectRatio="none" aria-hidden="true"><path d="${path[k]}"/></svg><b>${st[k].length}</b><em>${STN[k+1]}</em><span>${STX[k+1]}</span><span class="tg" aria-hidden="true">${[...st[k]].sort((a,b)=>b.sg-a.sg).map(x=>`<i class="${x.sg?'sgt':'s'+(k+1)}"></i>`).join('')}</span></button>`).join('')}</div><p class="nt">Each tile is a stock${held.length?', and the blue ones are in Surge':''}. Tap a stage to list its stocks. ${W.gap}</p></section>
  <section><h2>${W.breadth.h}</h2><p class="nt">${W.breadth.since}Top: share of stocks above their 30-week and 10-week MA. Bottom: the Nifty 500. This describes the market up to the last close. It does not predict.</p>${B?'<div id="bc"></div>':'<p class="nt">Market history is not published yet.</p>'}</section>
  <section><div class="hd2"><div><h2>${esc(W.industries)}</h2><p class="nt">Median RS is the middle stock’s strength, 1 to 99. </p><p class="ky2">${[2,1,3,4].map(k=>`<span><i class="s${k}"></i>Stage ${k}</span>`).join('')}</p></div>${seg('Sort industries by',[['rs','RS'],['ab','Above 30-week MA'],['m3','3 months']],isort)}</div><div id="ix"></div></section>
  <section id="chg"><h2>What changed on ${day}</h2>${ck.length?`<p class="nt">${W.between}</p><div class="ch2" role="group" aria-label="Kind of change" style="margin-top:12px">${ck.filter(c=>MAIN.includes(c[0])).map(c=>`<button type="button" data-k="${c[2]}" aria-pressed="${c[2]==chg}">${esc(c[0])}<small>${c[1]}</small></button>`).join('')}<select id="cp" aria-label="More changes"><option value="">More changes…</option>${ck.filter(c=>!MAIN.includes(c[0])).map(c=>`<option value="${c[2]}">${esc(c[0])} (${c[1]})</option>`).join('')}</select></div><div id="cx"></div>`:`<p class="nt">${D.hasprev?'No stock changed stage, label or position between the two closes.':'The previous day’s data is not available.'}</p>`}</section>`;
  if(B){const whole=v=>v.toFixed(0)+'%';chart($('#bc'),{d:B[0],h:420,lab:'Share of stocks above their 30-week and 10-week MA, and the Nifty 500 below',panels:[{w:1.7,lo:0,hi:Math.max(90,...B[1],...B[2]),step:25,f:whole,s:[{n:'Above 30-week MA',v:B[1],c:'#0d7f74',b:1,area:['#e0f4f1'],f:whole},...(B[2].length?[{n:'Above 10-week MA',v:B[2],c:'#9097a1',f:whole}]:[])]},...(B[3].some(v=>v!=null)?[{t:'Nifty 500',f:big,s:[{n:'Nifty 500',v:B[3],c:'#14181f',f:big}]}]:[])]})}
  const ind=()=>{const c={rs:2,ab:3,m3:4}[isort],few=D.I.filter(r=>r[1]<5);$('#ix').innerHTML=`<table class="tt ix"><thead><tr><th scope="col">Industry</th><th scope="col" class="st4" style="text-align:left">By stage</th><th scope="col">Median RS</th><th scope="col" class="dk">Above 30-week MA</th><th scope="col" class="dk">Median 3 months</th><th scope="col" class="po">${isort=='m3'?'3 months':'Above MA'}</th></tr></thead><tbody>${D.I.filter(r=>r[1]>=5).sort((a,b)=>b[c]-a[c]).map(r=>{const m=S.filter(x=>x.i==r[0]),n=k=>m.filter(x=>x.st==k).length;return`<tr><th scope="row"><a href="${url({view:'Stocks',industry:r[0]})}">${esc(r[0])}</a><small>${r[1]} stocks</small></th><td class="st4"><div class="sp4" role="img" aria-label="${[2,1,3,4].map(k=>n(k)+' in Stage '+k).join(', ')}">${[2,1,3,4].map(k=>n(k)?`<i class="s${k}" style="flex:${n(k)}"></i>`:'').join('')}</div></td><td class="num"><b>${Math.round(r[2])}</b></td><td class="num dk">${Math.round(r[3])}%</td><td class="dk">${P(r[4])}</td><td class="po num">${isort=='m3'?P(r[4]):Math.round(r[3])+'%'}</td></tr>`}).join('')}</tbody></table>${few.length?`<p class="nt">Left out, with fewer than 5 stocks each, too few for a fair ranking: ${few.map(r=>`<a href="${url({view:'Stocks',industry:r[0]})}">${esc(r[0])}</a>`).join(', ')}.</p>`:''}`};ind();
  const ch=()=>{const cp=$('#cp');cp.value=[...cp.options].some(o=>o.value===String(chg))?chg:'';cp.classList.toggle('on2',cp.value!=='');$$('[data-k]',V).forEach(b=>b.setAttribute('aria-pressed',b.dataset.k==chg));
    const c=D.CH[chg],rows=c[2].map(r=>({x:by[r[0]],a:r[1],b:r[2]})).filter(r=>r.x),two=rows[0]?.a!=null,line=({x,a,b})=>`<tr><th scope="row">${link(x)}${own(x)}<small>${esc(x.i)}</small></th>${two?`<td>${esc(a??'–')}</td><td><b>${esc(b??'–')}</b></td>`:`<td>${x.st||'–'}</td>`}<td>${P(x.d)}</td><td class="dk">${P(x.m3)}</td><td class="num"><b>${x.rs??'–'}</b></td></tr>`;
    $('#cx').innerHTML=`<p class="nt">${esc(c[1])}</p><table class="tt"><thead><tr><th scope="col">Stock</th>${two?'<th scope="col">Before</th><th scope="col">Now</th>':'<th scope="col">Stage</th>'}<th scope="col">1 day</th><th scope="col" class="dk">3 months</th><th scope="col">RS</th></tr></thead><tbody>${rows.slice(0,20).map(line).join('')}</tbody></table>${rows.length>20?`<button type="button" class="bt" id="ca">Show all ${rows.length}</button>`:''}`;
    if($('#ca'))$('#ca').onclick=e=>{$('#cx tbody').innerHTML=rows.map(line).join('');e.target.remove()}};
  if(ck.length){ch();$('#cp').onchange=e=>{chg=+(e.target.value||0);ch()}}
  press($('.hd2 .tb',V),v=>{isort=v;ind()});
  V.onclick=e=>{const b=e.target.closest('button');if(!b)return;if(b.dataset.st)go(url({view:'Stocks',stage:'Stage '+b.dataset.st}));else if(b.dataset.k){chg=+b.dataset.k;ch()}};
  if(r.at=='changes')requestAnimationFrame(()=>$('#chg')?.scrollIntoView())}

// ---------- Portfolios
let kind='live',book='Surge',xp=false;
function portfolios(r){
  if(r.kind)kind=r.kind;if(r.book)book=r.book;if(book!='Surge')xp=true;
  const keys=Object.keys(D.P),live=kind=='live',s=Su,ready=live?s.live:s.past,name=k=>D.P[k].t;
  const head=`<div class="hd"><h1 tabindex="-1">${live?W.live:W.past}</h1><p class="nt">${live?W.livesub:ready?`The rules tried on past prices, ${dfull(s.past.line.d[0])} to ${dfull(s.past.line.d.at(-1))}. Every rule was chosen after seeing these years, so expect less from all of them. This is not the live record, and the two are never joined.`:''}</p><div style="margin-top:18px;display:inline-block">${seg('Record',[['live','Live record'],['past','Backtest']],kind)}</div></div>`;
  const wire=()=>press($('.hd .tb',V),v=>{kind=v;portfolios({});$('h1',V).focus({preventScroll:true})});
  if(!ready){V.innerHTML=head;V.onclick=null;wire();return}
  const has=keys.filter(k=>D.P[k][live?'live':'past']),val=k=>live?D.P[k].live.r:D.P[k].past.cagr.r,eq=k=>live?D.P[k].live.eq:D.P[k].past.cagr.eq,one6=D.P.S1[live?'live':'past'];
  const B=(live?[['Equal-weight universe, Nifty Total Market',s.live.eq,s.live.deq],one6&&['Equal-weight universe, 1,042 stocks (S1 to S6)',one6.eq,one6.deq],['Nifty 500, without dividends',s.live.n,s.live.dn]]:[['Equal-weight universe, Nifty Total Market',s.past.cagr.eq,s.past.ddeq],one6&&['Equal-weight universe, wider list (S1 to S6)',one6.cagr.eq,one6.ddeq],['Nifty 500 TRI, with dividends',s.past.cagr.t,s.past.ddt]]);
  const mx=Math.max(.01,...has.map(k=>Math.abs(val(k))),...B.filter(Boolean).map(b=>Math.abs(b[1])));
  const bar=(v,c)=>live?`<div class="lbar"><i style="${v>0?'left':'right'}:50%;width:${Math.abs(v)/mx*50}%;background:${c}"></i></div>`:`<div class="lbar" style="--z:0"><i style="left:0;width:${Math.max(0,v)/mx*100}%;background:${c}"></i></div>`;
  const row=k=>`<tr class="${k==book?'sel':''}"><th scope="row"><a href="${url({view:'Portfolios',list:k,record:kind})}" data-b="${k}">${esc(name(k))}</a>${k=='Surge'?'<span class="tag">Main</span>':''}</th><td class="lb2">${bar(val(k),k=='Surge'?'var(--sg)':'#868d97')}</td><td>${P(val(k))}</td><td class="dk num">${pp(val(k)-eq(k))}</td><td class="num">${live?P(D.P[k].live.dr):pc(D.P[k].past.dd,0)}</td></tr>`;
  const rest=has.filter(k=>k!='Surge');
  V.innerHTML=head+`<section><h2>${live?'Surge and its benchmarks, since 31 December 2026':'Surge and its benchmarks, by CAGR'}</h2><p class="nt">${live?'After costs.':'CAGR is the steady yearly return that gives the same result.'+(xp?' S1 to S5 are flattered most: they are the best of 3,886 rules tried.':'')}</p>
  <table class="tt pf"><thead><tr><th scope="col">Portfolio</th><th class="lb2"><span class="vh">Bar</span></th><th scope="col">${live?'Since 31 Dec':'CAGR'}</th><th scope="col" class="dk">Excess ${live?'return':'CAGR'} (pp)</th><th scope="col">${live?'1 day':'Max drawdown'}</th></tr></thead><tbody>${row('Surge')}${B.filter((b,k)=>b&&(k!=1||xp)).map(b=>`<tr><th scope="row">${b[0]}</th><td class="lb2">${bar(b[1],'#14181f')}</td><td>${P(b[1])}</td><td class="dk"></td><td class="num">${live?P(b[2]):pc(b[2],0)}</td></tr>`).join('')}${xp?`<tr class="grp"><td colspan="5">Experiments beside Surge</td></tr>${rest.map(row).join('')}`:''}</tbody></table><button type="button" class="bt" id="xp" aria-expanded="${xp}">${xp?'Hide':'Show'} the ${rest.length} experiments</button><p class="nt">${live&&xp?'S1 to S6 and their universe paid for both buying and selling on the first day, so both started lower. ':''}<span class="dk">Excess ${live?'return is the portfolio’s return':'CAGR is the portfolio’s CAGR'} minus that of every stock it could have picked, in percentage points (pp).</span></p></section><section id="one"></section>`;
  const fact=(a,b)=>`<div><dt>${a}</dt><dd>${b}</dd></div>`;
  const one=()=>{
    const p=D.P[book],o=$('#one'),full=`<p class="nt"><a href="${url({view:'Track record',list:book,record:kind})}">Full record of this portfolio</a>: every month, risk, costs and downloads.</p>`;
    if(live&&p.live){const L=p.live,H=p.hold,T=L.line;
      o.innerHTML=`<h2>${esc(name(book))}: ₹100 is worth ₹${(100+L.r).toFixed(1)}</h2>${p.how.map(t=>`<p class="nt">${esc(t)}</p>`).join('')}${L.days>1?'<div id="lc" style="margin-top:20px"></div>':''}<dl class="ft" style="margin-top:20px">${fact('Since 31 December',P(L.r))+fact('Equal-weight universe',P(L.eq))+fact('Nifty 500',P(L.n))+fact('Max drawdown',L.dd==null?'–':pc(L.dd))}${L.rank!=null?fact('Beats random portfolios',L.rank+' of 100'):''}${p.band?fact(`Usual after ${L.days} ${L.days==1?'day':'days'}, in the backtest`,pc(p.band[0])+' to '+pc(p.band[2])):''}</dl>${full}
      ${H.length?`<h2 style="margin-top:44px">Its ${H.length} stocks</h2><p class="nt">Return since each was bought, before costs.${H.length>20?' The 10 best and the 10 worst are shown.':''}</p><table class="tt"><thead><tr><th scope="col">Stock</th><th class="lb2"><span class="vh">Bar</span></th><th scope="col">Return</th><th scope="col">Weight</th><th scope="col" class="dk">Bought</th><th scope="col" class="dk">RS</th><th scope="col" class="dk">Score rank</th></tr></thead><tbody>${(()=>{const R=[...H].sort((a,b)=>b[2]-a[2]),m=Math.max(.01,...R.map(h=>Math.abs(h[2])));return R.map((h,i)=>{const x=by[h[0]];return`<tr${R.length>20&&i>=10&&i<R.length-10?' hidden':''}><th scope="row">${x?link(x):esc(h[0])}<small>${x?esc(x.i):'not in the Nifty Total Market, so no page here'}</small></th><td class="lb2"><div class="lbar"><i style="${h[2]>0?'left':'right'}:50%;width:${Math.abs(h[2])/m*50}%;background:${h[2]>0?'var(--c5)':'var(--c1)'}"></i></div></td><td>${P(h[2])}</td><td class="num">${h[1].toFixed(1)}%</td><td class="num dk">${h[3]}</td><td class="num dk">${x?.rs??'–'}</td><td class="num dk">${x?.pl??'–'}</td></tr>`}).join('')})()}</tbody></table>${H.length>20?`<button type="button" class="bt" id="pm">Show all ${H.length}</button>`:''}`:'<p class="nt">Its stocks are Surge’s. Choose Surge to see them.</p>'}
      ${p.done.length?`<h2 style="margin-top:44px">Closed trades: ${p.done.length}, win rate ${Math.round(100*p.done.filter(d=>d[3]>0).length/p.done.length)}%</h2><p class="nt">Newest first, after costs.${p.done.length>50?' The last 50 are shown; the full record has them all.':''}</p><table class="tt"><thead><tr><th scope="col">Stock</th><th scope="col" class="dk">Bought</th><th scope="col">Sold</th><th scope="col">Return</th></tr></thead><tbody>${p.done.slice(0,50).map(d=>`<tr><th scope="row">${by[d[0]]?link(by[d[0]]):esc(d[0])}</th><td class="num dk">${d[1]}</td><td class="num">${d[2]}</td><td>${P(d[3])}</td></tr>`).join('')}</tbody></table>`:''}`;
      if(L.days>1)chart($('#lc'),{d:T.d,h:300,lab:`Growth of ₹100 since 31 December 2026, ${name(book)} against its benchmarks`,fmt:v=>'₹'+v.toFixed(1),panels:[{s:[{n:'Nifty 500',v:T.n,c:'#9097a1'},{n:'Equal-weight universe',v:T.eq,c:'#14181f'},{n:name(book),v:T.v,c:'#2440e0',b:1}]}]})}
    else if(!live&&p.past){const q=p.past,T=q.line,cls=v=>v==null||v==0?'':v>=5?'ct4':v>0?'ct3':v>-5?'ct2':v>-10?'ct1':'ct0',year=q.cols.length-1,r0=v=>'₹'+big(v);
      o.innerHTML=`<h2>${esc(name(book))}: ₹100 became ₹${big(q.end)}</h2><p class="nt"><b>Backtest, not the live record.</b> ${esc(q.how)}</p><div id="gc"></div>
      <dl class="ft" style="margin-top:20px">${fact('CAGR',P(q.cagr.r))+fact('Nifty 500 TRI, CAGR',P(q.cagr.t))+fact('Max drawdown',pc(q.dd))+fact('Months beating the TRI',`${q.beat[0]} of ${q.beat[1]}`)+fact('Volatility',q.vol+'%')+fact('Beta',q.beta==null?'–':q.beta.toFixed(2))+fact('Tracking error',q.te+'%')+fact('Worst day',pc(q.wd))}</dl>
      <p class="nt">${esc(q.fell)}</p>${full}
      <h2 style="margin-top:44px">Month by month</h2><p class="nt">Return in %. Dark green is 5% or more, dark red a loss of 10% or more. <span class="po">Swipe sideways for more months.</span></p><div class="tw" tabindex="0" role="region" aria-label="Monthly returns"><table class="cal"><thead><tr><th scope="col"><span class="vh">Year</span></th>${['Year',...q.cols.slice(0,year)].map(c=>`<th scope="col">${c}</th>`).join('')}</tr></thead><tbody>${q.cal.map(r=>`<tr><th scope="row">${r[0]}</th><td class="num x">${pp(r[year+1],0)}</td>${r.slice(1,year+1).map(v=>`<td class="num ${cls(v)}">${v==null?'':pp(v,1)}</td>`).join('')}</tr>`).join('')}</tbody></table></div>
      <h2 style="margin-top:44px">Skill or luck?</h2><p class="nt" style="max-width:46em">${esc(q.luck)}</p>`;
      chart($('#gc'),{d:T.d,h:430,lab:`Growth of ₹100 in the backtest, ${name(book)} against the equal-weight universe and the Nifty 500 TRI, with drawdown below`,panels:[{w:2.2,f:r0,s:[{n:'Nifty 500 TRI',v:T.tr,c:'#9097a1',f:r0},{n:'Equal-weight universe',v:T.eq,c:'#14181f',f:r0},{n:name(book),v:T.v,c:'#2440e0',b:1,f:r0}]},{t:'Drawdown',hi:0,f:v=>pc(v,0),s:[{n:'Drawdown',v:T.fall,c:'#d9512f',area:['#fdeee8',0],f:v=>pc(v)}]}]})}
    else o.innerHTML=''};one();wire();
  V.onclick=e=>{const a=e.target.closest('[data-b]');
    if(a&&!(e.metaKey||e.ctrlKey||e.shiftKey)){e.preventDefault();e.stopPropagation();book=a.dataset.b;$$('.pf tr',V).forEach(r=>r.classList.toggle('sel',r.contains(a)));one();$('#one').scrollIntoView({block:'start'})}
    if(e.target.id=='xp'){xp=!xp;if(!xp)book='Surge';portfolios({});$('#xp').focus({preventScroll:true})}
    if(e.target.id=='pm'){$$('#one tr[hidden]').forEach(r=>r.hidden=false);e.target.remove()}}}

// ---------- Guide
function guide(){
  const n=k=>S.filter(x=>x.a==k).length,path='M0 52 C30 54 60 50 100 44 C135 38 160 10 200 7 C230 0 270 0 300 9 C335 20 360 50 400 54',sec=[['How to read the map','map'],['The four stages','stages'],['Relative strength','rs'],['Action labels','labels'],['What Surge is','surge'],['How far to trust BUY','trust'],['Glossary','words'],['Exact rules','rules']];
  V.innerHTML=`<div class="hd"><h1 tabindex="-1">Most of this site starts from one question: is the price above its own average?</h1><p class="nt">This page explains the words, the labels and how far to trust them. Five minutes is enough.</p></div>
  <div class="bk"><aside>${sec.map(s=>`<a href="#" data-j="${s[1]}">${s[0]}</a>`).join('')}</aside><div>
  <section data-s2="map"><h2>How to read the map</h2><p class="nt">On the Today page every stock is one tile. The colour says where its price is against its 30-week moving average (MA), the average close of the last 30 weeks.</p><div class="rsb">${[['x1','Far below'],['x2','Below'],['x4','Above'],['x5','Far above']].map(c=>`<i class="${c[0]}" style="flex:1;${/1|5/.test(c[0])?'color:#fff':''}">${c[1]}</i>`).join('')}<i class="xs" style="flex:1;color:#fff">In Surge</i></div><p class="nt">Far means 10% or more. When the market is strong most tiles are green. ${W.mapsay}</p></section>
  <section data-s2="stages"><h2>The four stages</h2><p class="nt">Most stocks go round this cycle, described by Stan Weinstein. A rising average with the price above it is the part worth looking at.</p><svg viewBox="0 0 400 78" style="width:100%;margin-top:18px;overflow:visible" role="img" aria-label="A price curve: flat in Stage 1, rising in Stage 2, flat at the top in Stage 3, falling in Stage 4"><path d="${path}" fill="none" stroke="#14181f" stroke-width="2.4"/>${[1,2,3,4].map(k=>`<line x1="${k*100-100}" x2="${k*100-4}" y1="66" y2="66" stroke="${['','#9be3dc','#0d7f74','#ffab85','#d9512f'][k]}" stroke-width="6"/>`).join('')}</svg><div class="cy" style="margin-top:2px">${[1,2,3,4].map(k=>`<div><strong>Stage ${k}</strong><small>${STX[k]}</small></div>`).join('')}</div><p class="nt">Stage 3 is often just a pullback that lasts days, not a top.</p></section>
  <section data-s2="rs"><h2>Relative strength, or RS</h2><p class="nt">A rank from 1 to 99 of the last year’s return, with the latest three months counting double. RS 90 means the stock did better than about 90% of the others. It says how strong a stock has been, not how strong it will be.</p><div class="rsb"><i class="s4" style="flex:49;color:#fff">1 to 49, lagging</i><i class="s1" style="flex:30">50 to 79</i><i class="s2" style="flex:20;color:#fff">80 to 99</i></div></section>
  <section data-s2="labels"><h2>Action labels</h2><p class="nt">Fixed rules, the same for every stock. A label is not advice.</p><table class="tt"><thead><tr><th scope="col">Label</th><th scope="col" style="text-align:left">When a stock gets it</th><th scope="col">Today</th></tr></thead><tbody>${D.rules.map(r=>`<tr><th scope="row" class="ac2 ${ac(r[0])}">${r[0]}</th><td>${esc(r[1])}</td><td class="num" style="text-align:right">${n(r[0])}</td></tr>`).join('')}</tbody></table></section>
  <section data-s2="surge"><h2>What Surge is</h2><p class="nt">${esc(D.surgeis)}</p><p class="nt">The Surge portfolio follows the strongest of these stocks on paper, 20 at a time, and trades once a month. The exact calculation is our own and is not published.</p></section>
  <section data-s2="trust"><h2>How far to trust the BUY label</h2><p class="nt">In a backtest on the Nifty 500 from 2018 to 2026, holding the 20 BUY stocks with the highest RS, rebalanced weekly, had a CAGR of 21.7% before tax against 9.9% for the equal-weight universe. Its max drawdown was 43%. The BUY portfolio on the Portfolios page shows other figures because it was tested on more stocks, from October 2021, with a different selling rule.</p><p class="nt">That is close to plain momentum, so it adds little to a momentum portfolio you already have. Backtests look better than what follows. The <a href="?view=Portfolios">paper portfolios</a> are there to check.</p></section>
  <section data-s2="words"><h2>Glossary</h2><div class="fl" style="grid-template-columns:1fr"><label>Find a word<input id="gq" autocomplete="off" placeholder="For example CAGR"></label></div><dl id="gl"></dl><button type="button" class="bt" id="gb">Show all ${D.terms.length} words</button></section>
  <section data-s2="rules"><h2>Exact rules</h2><p class="nt">For readers who want to check the work.</p><div style="margin-top:14px">${D.sections.map(s=>`<details><summary>${esc(s[0])}</summary><p class="nt">${esc(s[1])}</p></details>`).join('')}</div></section></div></div>`;
  let all=false;const gl=()=>{const q=$('#gq').value.toLowerCase(),r=D.terms.filter(t=>(t[0]+' '+t[1]).toLowerCase().includes(q));$('#gb').hidden=q||all;$('#gl').innerHTML=(q||all?r:r.slice(0,8)).map(t=>`<div class="gw"><dt>${esc(t[0])}</dt><dd>${esc(t[1])}</dd></div>`).join('')||'<div class="gw"><dt>No such word here</dt></div>'};
  gl();$('#gq').oninput=gl;$('#gb').onclick=()=>{all=true;gl()};
  V.onclick=e=>{const a=e.target.closest('[data-j]');if(a){e.preventDefault();$(`[data-s2=${a.dataset.j}]`).scrollIntoView()}}}

// ---------- The frame: header, search, footer, and moving between pages
const where=r=>[r.page,r.symbol,r.industry,r.list,r.stage].join('|');
const PAGES={today,stocks,stock,market,portfolios,guide,record:()=>{V.innerHTML='';V.onclick=null}};
const parse=u=>{const q=new URLSearchParams(u),v=q.get('view'),page={Today:'today',Stocks:'stocks',Market:'market',Movers:'market',Portfolios:'portfolios',Guide:'guide',Stock:'stock','Track record':'record'}[v]||'today',o={page},put=(k,w)=>{if(w)o[k]=w};
  if(page=='stock')o.symbol=q.get('symbol');if(page=='stocks'){put('list',q.get('list'));put('industry',q.get('industry'));put('stage',+(q.get('stage')||'').slice(-1))}if(v=='Movers')o.at='changes';if(page=='portfolios'||page=='record'){o.book=q.get('list')||(page=='record'?'Surge':book);o.kind=q.get('record')=='past'?'past':q.get('record')?'live':kind}return o};
host.innerHTML=`<div class="pg" data-m="a"><header><a class="lg" href="?view=Today">${LOGO}<span><b>Surge</b><small>By Paresh Patel</small></span></a><div class="sb"><label for="q" class="vh">Find a stock</label><input id="q" list="L" placeholder="Find a stock" autocomplete="off"></div><nav aria-label="Sections">${NAV.map(([p,t])=>`<a href="?view=${t}" data-p="${p}">${t}</a>`).join('')}</nav></header><div id="nn" role="status"></div><main id="v"></main><footer><b>Research only, not investment advice.</b> Everything here describes past prices. It does not predict future returns. ${W.foot}</footer><datalist id="L">${S.map(x=>`<option value="${esc(x.n)}">${esc(x.s)}</option>`).join('')}</datalist></div>`;
V=$('#v');
function render(r,how){
  const same=now&&where(now)==where(r),sc=scroller();
  if(now&&!same)scrolls.set(where(now),sc.scrollTop);
  now=r;const part=r.page=='stock'?'stocks':r.page=='record'?'portfolios':r.page;
  document.documentElement.dataset.surge=r.page;
  $$('nav a').forEach(a=>a.dataset.p==part?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));
  $('footer').hidden=$('#nn').hidden=r.page=='record';V.onclick=null;
  document.title=(r.page=='stock'&&by[r.symbol]?.n||{today:'Today',stocks:'Stocks',market:'Market',portfolios:'Portfolios',guide:'Guide',record:'Track record'}[r.page]||'Stocks')+' · Surge';
  PAGES[r.page](r);
  if(!same)sc.scrollTop=how=='back'?scrolls.get(where(r))||0:0;
  if(how=='click')$$('h1',V).find(h=>h.offsetParent)?.focus({preventScroll:true})}
function go(u){const id=Math.random().toString(36).slice(2);pending=id;setTimeout(()=>{if(pending==id)pending=null},15000);render(parse(u),'click');tell({id,url:u})}
host.addEventListener('click',e=>{const a=e.target.closest('a[href^="?view="]');if(!a||e.defaultPrevented||e.metaKey||e.ctrlKey||e.shiftKey||e.button)return;e.preventDefault();go(a.getAttribute('href'))});
const q=$('#q'),find=()=>{const t=q.value.trim().toLowerCase();return t.length<2?null:S.find(x=>x.s.toLowerCase()==t||x.n.toLowerCase()==t)},open=x=>{q.value='';q.blur();go(stockUrl(x.s))};
q.addEventListener('input',e=>{const x=find();if(x&&(!(e instanceof InputEvent)||e.inputType=='insertReplacementText'))open(x)});
q.onkeydown=e=>{if(e.key!='Enter')return;const t=q.value.trim().toLowerCase(),x=find()||t.length>1&&(S.find(x=>x.n.toLowerCase().startsWith(t)||x.s.toLowerCase().startsWith(t))||S.find(x=>x.n.toLowerCase().includes(t)));if(x)open(x)};
return{update(d){
  $('#nn').innerHTML=(d.notes||[]).map(n=>`<div class="nn"><b>${esc(n[0])}</b>${esc(n[1])}</div>`).join('');
  const fresh=d.detail&&!details.has(d.detail.s);if(d.detail)details.set(d.detail.s,d.detail);
  if(pending&&d.echo!=pending){return}                       // an answer to an earlier click
  const own=pending&&d.echo==pending;pending=null;
  const key=JSON.stringify(d.route),changed=key!=this.key;this.key=key;
  if(!now)render(d.route,'first');
  else if(!own&&changed)render(d.route,'back');
  else if(fresh&&now.page=='stock'&&d.detail.s==now.symbol)render(now)}}}

// The component that carries the day's data also carries this file, so a click never sends either again.
// New data during a visit builds the pages again in a fresh element, so that nothing still answers for the old data.
function mount(c){
  let host=c.parentElement.querySelector('#app');const D=window.__surge.data;
  if(host._for!==D){
    if(host._for){const fresh=host.cloneNode(false);host.previousSibling?.remove();host.replaceWith(fresh);host=fresh}
    host._for=D;host._app=build(host,D,v=>host._tell(v));const s=document.createElement('style');s.textContent=window.__surge.css;host.before(s)}
  host._tell=v=>c.setStateValue('at',v);host._app.update(c.data)}
export default c=>{window.__surge={data:c.data.data,css:c.data.css,mount};dispatchEvent(new Event('surge-ready'))}
