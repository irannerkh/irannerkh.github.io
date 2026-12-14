/* نقشه بازار و گزارش روز؛ از همان bourse.json صفحه بورس استفاده می‌کند */
(function(){
const fa=(n,d=0)=>n.toLocaleString("fa-IR",{maximumFractionDigits:d});
const pct=n=>(n>0?"+":n<0?"−":"")+fa(Math.abs(n),2)+"٪";
const toman=t=>fa(Math.abs(t)/1e9,0)+" میلیارد تومان";
const esc=t=>String(t).replace(/[&<>"]/g,c=>"&#"+c.charCodeAt(0)+";");
const color=c=>{const k=Math.min(Math.abs(c)/3,1);
 const to=c>0?[46,158,87]:[198,48,72];
 return "rgb("+[58,66,86].map((v,i)=>Math.round(v+(to[i]-v)*k)).join(",")+")"};
const sum=(a,f)=>a.reduce((t,x)=>t+f(x),0);

// چیدمان مربعی: هر بار کم‌عرض‌ترین نوار ممکن را روی ضلع کوتاه‌تر می‌چیند
function layout(items,x,y,w,h){
 const out=[],total=sum(items,i=>i.v);
 if(!total||w<=0||h<=0)return out;
 const q=items.map(i=>({i,a:i.v*w*h/total})).sort((a,b)=>b.a-a.a);
 const worst=(row,side)=>{const s=sum(row,r=>r.a);
  return Math.max(side*side*row[0].a/(s*s),s*s/(side*side*row[row.length-1].a))};
 let n=0;
 while(n<q.length){
  const side=Math.min(w,h),row=[q[n++]];
  while(n<q.length&&worst([...row,q[n]],side)<=worst(row,side))row.push(q[n++]);
  const s=sum(row,r=>r.a),t=s/side;let off=0;
  for(const r of row){const len=r.a/t;
   out.push(w>=h?{d:r.i,x,y:y+off,w:t,h:len}:{d:r.i,x:x+off,y,w:len,h:t});off+=len}
  if(w>=h){x+=t;w-=t}else{y+=t;h-=t}
 }
 return out;
}

let stocks=[],zoom=null;
const box=id=>document.getElementById(id);

function groups(){
 const m={};
 for(const s of stocks)(m[s.g||"سایر"]=m[s.g||"سایر"]||[]).push(s);
 return Object.entries(m).map(([name,list])=>{const v=sum(list,s=>s.val);
  return{name,list,v,ch:sum(list,s=>s.ch*s.val)/v,net:sum(list,s=>s.net)}});
}

function map(){
 const el=box("map"),W=el.clientWidth,H=el.clientHeight;
 if(!W)return;
 let html="";
 const all=groups(),sel=all.find(g=>g.name===zoom);
 const place=(r,cls,style,inner,attr)=>`<div class="${cls}" ${attr} style="left:${r.x}px;top:${r.y}px;width:${r.w}px;height:${r.h}px;${style}">${inner}</div>`;
 const cells=(list,x,y,w,h,g)=>layout(list.map(s=>({...s,v:s.val})),x,y,w,h).map(r=>{
  const s=r.d,show=r.w>34&&r.h>26;
  return place(r,"cell",`background:${color(s.ch)}`,show?`<b>${esc(s.s)}</b><span dir="ltr">${pct(s.ch)}</span>`:"",
   `data-g="${esc(g)}" data-s="${esc(s.s)}" title="${esc(s.s)} ${pct(s.ch)}"`)}).join("");
 if(sel)html=cells(sel.list,0,0,W,H,sel.name);
 else for(const r of layout(all,0,0,W,H)){
  const g=r.d,head=r.h>40&&r.w>50?16:0;
  if(head)html+=place(r,"group",`background:${color(g.ch)}`,`<span>${esc(g.name)}</span>`,`data-g="${esc(g.name)}"`);
  html+=cells(g.list,r.x+1,r.y+head+1,r.w-2,r.h-head-2,g.name);
 }
 el.innerHTML=html;
 box("back").hidden=!sel;
 box("info").textContent=sel?sel.name:"برای بزرگ‌نمایی، روی هر صنعت بزنید.";
}

function report(){
 const up=stocks.filter(s=>s.ch>0).length,dn=stocks.filter(s=>s.ch<0).length,n=stocks.length;
 const val=sum(stocks,s=>s.val),net=sum(stocks,s=>s.net);
 // صنعت‌های خیلی کوچک (کمتر از ۳ نماد) در رتبه‌بندی نمی‌آیند
 const g=groups().filter(x=>x.list.length>=3&&x.name!=="سایر").sort((a,b)=>b.ch-a.ch);
 const mood=up>n*.65?"بازار امروز عمدتاً مثبت است":dn>n*.65?"بازار امروز عمدتاً منفی است":"بازار امروز متعادل و دوطرفه است";
 let text=`${mood}: از ${fa(n)} نماد معامله‌شده، ${fa(up)} نماد مثبت، ${fa(dn)} نماد منفی و ${fa(n-up-dn)} نماد بدون تغییر است. ارزش معاملات سهام ${toman(val)} است و ${toman(net)} پول حقیقی ${net>=0?"وارد بازار":"از بازار خارج"} شده است.`;
 if(g.length>1)text+=` بهترین صنعت «${esc(g[0].name)}» (${pct(g[0].ch)}) و ضعیف‌ترین «${esc(g[g.length-1].name)}» (${pct(g[g.length-1].ch)}) است.`;
 const top=(title,list,f)=>`<div class="top"><h3>${title}</h3>${list.slice(0,5).map(s=>`<p><b>${esc(s.s)}</b><span class="${f(s)[1]<0?"dn":"up"}">${f(s)[0]}</span></p>`).join("")||"<p class=mut>موردی نیست</p>"}</div>`;
 const by=f=>[...stocks].sort((a,b)=>f(b)-f(a));
 const chg=s=>[`<span dir="ltr">${pct(s.ch)}</span>`,s.ch],flow=s=>[toman(s.net),s.net];
 box("report").innerHTML=`<p>${text}</p><div class="bar"><i style="flex:${up};background:#3ecf8e"></i><i style="flex:${n-up-dn};background:#59627c"></i><i style="flex:${dn};background:#ff6b6b"></i></div><div class="tops">`+
  top("بیشترین رشد",by(s=>s.ch).filter(s=>s.ch>0),chg)+top("بیشترین ریزش",by(s=>-s.ch).filter(s=>s.ch<0),chg)+
  top("ورود پول حقیقی",by(s=>s.net).filter(s=>s.net>0),flow)+top("خروج پول حقیقی",by(s=>-s.net).filter(s=>s.net<0),flow)+"</div>";
}

box("map").addEventListener("click",e=>{
 const t=e.target.closest("[data-g]");if(!t)return;
 if(!zoom){zoom=t.dataset.g;map();return}
 if(t.dataset.s){const q=box("q");q.value=t.dataset.s;q.dispatchEvent(new Event("input"));
  box("list").scrollIntoView({behavior:"smooth"})}
});
box("back").onclick=()=>{zoom=null;map()};
addEventListener("resize",map);
window.drawMarket=list=>{stocks=list.filter(s=>s.val>0);if(stocks.length){report();map()}};
})();
