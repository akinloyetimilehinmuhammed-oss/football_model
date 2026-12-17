"""Write the self-contained HTML dashboard."""
import json

TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Football predictions</title>
<style>
:root{--bg:#f6f5f1;--card:#fff;--ink:#1d1d1b;--mute:#6b6a64;--line:#e4e2da;--acc:#c2410c;--good:#15803d;--bad:#b91c1c;--chip:#ecebe4}
@media (prefers-color-scheme:dark){:root{--bg:#141413;--card:#1f1f1d;--ink:#eceae3;--mute:#9b998f;--line:#33322e;--acc:#fb923c;--good:#4ade80;--bad:#f87171;--chip:#2a2a27}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.4 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
header{position:sticky;top:0;z-index:5;background:var(--bg);border-bottom:1px solid var(--line);padding:10px 14px 0}
h1{font-size:18px;margin:0 0 2px}.sub{color:var(--mute);font-size:12px}
nav.tabs{display:flex;gap:18px;margin-top:8px}nav.tabs button{background:none;border:0;padding:8px 0;color:var(--mute);font:inherit;font-weight:600;border-bottom:2px solid transparent;cursor:pointer}
nav.tabs button.on{color:var(--ink);border-color:var(--acc)}
.chips{display:flex;gap:6px;overflow-x:auto;padding:10px 14px;scrollbar-width:none}
.chip{flex:none;border:1px solid var(--line);background:var(--chip);color:var(--ink);border-radius:99px;padding:5px 11px;font:inherit;font-size:13px;cursor:pointer}
.chip.on{background:var(--ink);color:var(--bg);border-color:var(--ink)}
main{padding:0 12px 40px;max-width:760px;margin:0 auto}
.day{margin:16px 2px 6px;font-size:13px;font-weight:700;color:var(--mute);text-transform:uppercase;letter-spacing:.04em}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px;margin-bottom:10px}
.meta{display:flex;justify-content:space-between;font-size:12px;color:var(--mute)}
.teams{margin:8px 0 6px}.tr{display:flex;align-items:baseline;gap:8px;padding:2px 0}
.tn{flex:1;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ts{font-variant-numeric:tabular-nums;font-weight:700;width:52px;text-align:right}
.tp{font-variant-numeric:tabular-nums;color:var(--mute);width:44px;text-align:right;font-size:13px}
.fav .tp{color:var(--acc);font-weight:700}
.spread{font-size:13px;color:var(--mute);margin-bottom:6px}
table{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}
th{font-size:11px;color:var(--mute);font-weight:600;text-align:right;padding:4px 3px;border-bottom:1px solid var(--line)}
th:first-child,td:first-child{text-align:left}
td{padding:5px 3px;border-bottom:1px solid var(--line);text-align:right;font-size:14px}
tr:last-child td{border-bottom:0}
input.ln{width:64px;padding:4px 5px;border:1px solid var(--line);border-radius:6px;background:var(--bg);color:var(--ink);font:inherit;font-size:14px;text-align:right}
input.ln.book{border-color:var(--acc)}
.odds{display:block;font-size:10px;color:var(--mute)}
.hi{color:var(--good);font-weight:700}.edge{font-size:10px;display:block}
.pos{color:var(--good)}.neg{color:var(--bad)}
.alert{background:#fff4dc;border:1px solid #e0a63a;color:#7a4b00;border-radius:8px;padding:6px 8px;font-size:12px;margin:6px 0}
.badge{display:inline-block;font-size:10px;padding:1px 5px;border-radius:6px;background:#e3f5ea;color:#1d7a46;margin-left:4px;font-weight:600}
.mv{font-size:10px;display:block}.mv.big{color:#b7791f;font-weight:700}
details{margin-top:8px}summary{cursor:pointer;font-size:13px;color:var(--acc);font-weight:600}
.sm{font-size:12px}.sm td,.sm th{font-size:12px;padding:3px}
.mute{color:var(--mute)}.note{font-size:12px;color:var(--mute);margin:6px 2px}
.w{color:var(--good);font-weight:700}.l{color:var(--bad);font-weight:700}
.empty{padding:40px 10px;text-align:center;color:var(--mute)}
h2{font-size:15px;margin:18px 2px 8px}
.kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:10px}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px}
.kpi b{display:block;font-size:20px;font-variant-numeric:tabular-nums}.kpi span{font-size:11px;color:var(--mute)}
.hide{display:none}
.dates{display:flex;overflow-x:auto;scrollbar-width:none;margin:0 -14px;padding:0 6px;border-top:1px solid var(--line)}
.dates::-webkit-scrollbar{display:none}
.dt{flex:none;min-width:64px;background:none;border:0;border-bottom:3px solid transparent;color:var(--mute);font:inherit;padding:8px 6px 6px;cursor:pointer;text-align:center;line-height:1.25}
.dt b{display:block;font-size:12px;letter-spacing:.04em}.dt span{display:block;font-size:13px;font-weight:600}.dt i{display:block;font-style:normal;font-size:10px}
.dt.past b{opacity:.75}
.dt.on{color:var(--acc);border-bottom-color:var(--acc)}
.pick{flex:none;display:flex;align-items:center;padding:0 8px}
.pick input{font:inherit;font-size:12px;padding:4px;border:1px solid var(--line);border-radius:6px;background:var(--card);color:var(--ink);width:118px}
.sect{font-size:12px;font-weight:700;letter-spacing:.06em;color:var(--acc);margin:16px 2px 4px;text-transform:uppercase}
.comps{background:var(--card);border:1px solid var(--line);border-radius:12px;overflow:hidden}
.comp{display:flex;align-items:center;gap:12px;padding:11px 12px;border-bottom:1px solid var(--line);cursor:pointer}
.comp:last-child{border-bottom:0}.comp:hover{background:var(--chip)}
.flag{flex:none;width:30px;height:20px;border-radius:3px;overflow:hidden;display:flex;align-items:center;justify-content:center;font-size:10px;font-weight:700;background:var(--chip);color:var(--mute)}
.flag img{width:100%;height:100%;object-fit:cover}
.cn{flex:1;min-width:0}.cn b{display:block;font-size:15px}.cn small{display:block;font-size:11px;color:var(--mute);text-transform:uppercase;letter-spacing:.05em}
.cc{font-weight:700;font-variant-numeric:tabular-nums}
.star{background:none;border:0;font-size:18px;color:var(--mute);cursor:pointer;padding:0 2px}.star.on{color:#eab308}
.back{display:flex;align-items:center;gap:10px;margin:12px 0 8px}
.back button{background:var(--chip);border:1px solid var(--line);color:var(--ink);border-radius:99px;padding:5px 12px;font:inherit;font-size:13px;cursor:pointer}
.chev{width:14px;color:var(--mute);font-size:12px}.comp.open{background:var(--chip)}
.inl{padding:10px 8px 2px;background:var(--bg);border-bottom:1px solid var(--line)}
.inl .card{margin-bottom:8px}
h4{font-size:13px;margin:14px 0 4px}.morebody input.ln{width:58px}
.lghead{display:flex;align-items:center;gap:10px;margin:6px 2px 10px}.lghead b{font-size:17px}

.card table td input.ln{width:54px;display:block;margin:3px 0 0 auto;font-size:13px}
</style></head><body>
<header><h1>Football predictions</h1><div class="sub" id="gen"></div>
<nav class="tabs"><button data-t="games" class="on">Games</button><button data-t="acc">Accuracy</button><button data-t="lg">Leagues</button><button data-t="best">Best picks</button></nav>
<div class="dates" id="dates"></div></header>
<main>
<section id="games"></section>
<section id="acc" class="hide"></section>
<section id="lg" class="hide"></section>
<section id="best" class="hide"></section>
</main>
<script>
const D = __DATA__;
const store = {get(k){try{return localStorage.getItem(k)}catch(e){return null}},set(k,v){try{v===""?localStorage.removeItem(k):localStorage.setItem(k,v)}catch(e){}}};
const esc = s => String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const pc = p => p==null?"–":Math.round(p*100)+"%";
const fo = p => p>0?(1/p).toFixed(2):"–";
const MINEV=(D.settings||{}).min_ev||0.03;
const MKT=D.markets, GROUPS=[...new Set(MKT.map(m=>m.g))];
const pad=n=>String(n).padStart(2,"0");
const dkey=d=>`${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}`;
D.games.forEach(g=>g.day=dkey(new Date(g.date)));
const PAST=(D.past||[]);PAST.forEach(g=>g.day=dkey(new Date(g.date)));
const META=D.meta||{};
const meta=c=>META[c]||{name:c,region:"",flag:""};
const lab=c=>{const m=meta(c);return `${m.region} ${m.name}`.trim()};
const todayKey=dkey(new Date());
let day=todayKey;
let favs=new Set(JSON.parse(store.get("ffavs")||"[]"));
document.getElementById("gen").textContent=(D.demo?"DEMO with made-up teams · ":"")+"Updated "+new Date(D.generated).toLocaleString()+" · "+D.games.length+" upcoming games";
const tm=(s,g)=>s.replace("{H}",g.home).replace("{A}",g.away);

function flagHtml(f){
  if(!f) return `<span class="flag">⚽</span>`;
  return `<span class="flag"><img alt="" src="https://flagcdn.com/w40/${f}.png" onerror="this.parentNode.textContent='${f.toUpperCase().slice(0,3)}'"></span>`;
}

function dates(){
  const el=document.getElementById("dates");
  const start=new Date(); start.setHours(12,0,0,0);
  const last=D.games.length?D.games[D.games.length-1].day:todayKey;
  const PD=D.past_days||0, days=[];
  for(let i=-PD;i<14;i++){const d=new Date(start);d.setDate(start.getDate()+i);const k=dkey(d);days.push([k,d,i]);if(i>=6&&k>=last)break}
  const wd=["SU","MO","TU","WE","TH","FR","SA"];
  el.innerHTML=days.map(([k,d,i])=>{
    const n=i<0?PAST.filter(g=>g.day===k).length:D.games.filter(g=>g.day===k).length;
    const l=i===0?"TODAY":i===1?"TMRW":i===-1?"YDAY":wd[d.getDay()];
    return `<button class="dt${k===day?" on":""}${i<0?" past":""}" data-d="${k}"><b>${l}</b><span>${pad(d.getDate())}.${pad(d.getMonth()+1)}.</span><i>${n} ${i<0?"results":"games"}</i></button>`;
  }).join("")+`<label class="pick"><input type="date" id="pick" value="${day}" min="${days[0][0]}" max="${days[days.length-1][0]}"></label>`;
  el.querySelectorAll(".dt").forEach(b=>b.onclick=()=>{day=b.dataset.d;dates();games();best();window.scrollTo(0,0)});
  document.getElementById("pick").onchange=e=>{if(e.target.value){day=e.target.value;dates();games();best()}};
  const on=el.querySelector(".dt.on"); if(on) on.scrollIntoView({inline:"center",block:"nearest"});
}

// ---------------------------------------------------------------- odds for a market side
// Bet365 odds come with the data for over/under 2.5; anything else you can type in.
function oddsFor(g,k,yes){
  const typed=store.get(`fo_${g.id}_${k}_${yes?1:0}`);
  if(typed!==null&&typed!=="") return {v:parseFloat(typed),src:"you"};
  if(k==="o2.5"&&g.odds){const v=g.odds[yes?"o25":"u25"]; if(v) return {v,src:"Bet365"};}
  return null;
}
function evOf(p,o){return o&&o.v>1?p*o.v-1:null}
function evTag(ev){if(ev==null)return"";return `<span class="edge ${ev>=MINEV?"pos":ev<0?"neg":""}">EV ${ev>0?"+":""}${Math.round(ev*100)}%${ev>=MINEV?" ✓":""}</span>`}

function mRow(g,m){
  const p=g.p[m.k]; if(p==null) return "";
  const base=(g.base||{})[m.k];
  const side=(yes)=>{
    const q=yes?p:1-p, o=oddsFor(g,m.k,yes), ev=evOf(q,o), key=`fo_${g.id}_${m.k}_${yes?1:0}`;
    const typed=store.get(key);
    return `<td><span class="${q>=.6?"hi":""}">${pc(q)}</span><input class="ln${o&&o.src==="Bet365"&&!typed?" book":""}" inputmode="decimal" data-k="${key}" data-g="${g.id}" value="${typed||(o?o.v:"")}" placeholder="${fo(q)}">${evTag(ev)}</td>`;
  };
  return `<tr><td>${esc(tm(m.y,g))}<span class="odds">${base!=null?"league avg "+pc(base):""}</span></td>${side(true)}${side(false)}</tr>`;
}

function card(g){
  const t=new Date(g.date), tl=t.toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"});
  if(g.nodata) return `<div class="card"><div class="meta"><span>${esc(lab(g.comp))}</span><span>${tl}</span></div>
     <div class="teams"><div class="tr"><span class="tn">${esc(g.home)}</span></div><div class="tr"><span class="tn">${esc(g.away)}</span></div></div>
     <p class="note">Not enough past results for these teams yet.</p></div>`;
  const P=g.p, top=Math.max(P["1"],P["X"],P["2"]);
  const groups=GROUPS.map(gr=>{
    const rows=MKT.filter(m=>m.g===gr).map(m=>mRow(g,m)).join("");
    if(!rows) return "";
    const extra=gr==="Corners"&&g.xk?` · expected ${(g.xk[0]+g.xk[1]).toFixed(1)}`:gr==="Cards"&&g.xc?` · expected ${g.xc[0].toFixed(1)}–${g.xc[1].toFixed(1)}`:"";
    const open=gr==="Goals"||store.get("fopen_"+gr)==="1";
    return `<details data-gr="${gr}" ${open?"open":""}><summary>${gr}${extra}</summary><table><tr><th>Market</th><th>Yes</th><th>No</th></tr>${rows}</table></details>`;
  }).join("");
  const pk=g.pick;
  const form=(arr,name)=>`<b>${esc(name)}</b> `+(arr.length?arr.map(x=>`<span class="${x.r==="W"?"w":x.r==="L"?"l":"mute"}">${x.r}</span>`).join(" "):"<span class='mute'>no games</span>")+
     `<table class="sm">${arr.map(x=>`<tr><td>${x.d}</td><td style="text-align:left">${x.v==="H"?"vs":"@"} ${esc(x.o)}</td><td>${x.s}</td></tr>`).join("")}</table>`;
  return `<div class="card">
   <div class="meta"><span>${esc(lab(g.comp))}</span><span>${t.toLocaleDateString([], {weekday:"short"})} ${tl}</span></div>
   <div class="teams">
    <div class="tr ${P["1"]===top?"fav":""}"><span class="tn">${esc(g.home)}</span><span class="ts">${g.xg[0].toFixed(2)}</span><span class="tp">${pc(P["1"])}</span></div>
    <div class="tr ${P["X"]===top?"fav":""}"><span class="tn mute">Draw</span><span class="ts"></span><span class="tp">${pc(P["X"])}</span></div>
    <div class="tr ${P["2"]===top?"fav":""}"><span class="tn">${esc(g.away)}</span><span class="ts">${g.xg[1].toFixed(2)}</span><span class="tp">${pc(P["2"])}</span></div>
   </div>
   <div class="spread">Expected goals ${(g.xg[0]+g.xg[1]).toFixed(2)}${g.known?"":" · <b>new team, low confidence</b>"}${pk?` · Bet365 O/U 2.5: ${g.odds.o25}/${g.odds.u25}`:""}</div>
   ${groups}
   <details><summary>Head-to-head (${g.h2h.length})</summary><table class="sm"><tr><th>Date</th><th style="text-align:left">Game</th><th>FT</th><th>HT</th><th>Cor</th></tr>${g.h2h.map(x=>`<tr><td>${x.d}</td><td style="text-align:left">${esc(x.h)} v ${esc(x.a)}</td><td>${x.s}</td><td>${x.ht}</td><td>${x.cr??""}</td></tr>`).join("")||'<tr><td colspan="5" class="mute">No meetings in the data</td></tr>'}</table></details>
   <details><summary>Recent form</summary><div class="note">${form(g.fh,g.home)}</div><div class="note">${form(g.fa,g.away)}</div></details>
  </div>`;
}

// ---------------------------------------------------------------- games tab
let openL=new Set();
function compList(list, rowFn, openSet, attr){
  const counts={};list.forEach(g=>counts[g.comp]=(counts[g.comp]||0)+1);
  const codes=Object.keys(counts).sort((a,b)=>lab(a).localeCompare(lab(b)));
  const fav=codes.filter(c=>favs.has(c)), rest=codes.filter(c=>!favs.has(c));
  const row=c=>{const m=meta(c),op=openSet.has(c);
    return `<div class="comp${op?" open":""}" data-${attr}="${c}">${flagHtml(m.flag)}<div class="cn"><b>${esc(m.name)}</b><small>${esc(m.region)}</small></div><span class="cc">${counts[c]}</span><button class="star${favs.has(c)?" on":""}" data-s="${c}">${favs.has(c)?"★":"☆"}</button><span class="chev">${op?"▾":"▸"}</span></div>`+
      (op?`<div class="inl">${list.filter(g=>g.comp===c).map(rowFn).join("")}</div>`:"")};
  const allOpen=openSet.has("ALL");
  let html=`<div class="comps"><div class="comp${allOpen?" open":""}" data-${attr}="ALL"><span class="flag">☰</span><div class="cn"><b>All games</b><small>tap to ${allOpen?"close":"open"}</small></div><span class="cc">${list.length}</span><span class="chev">${allOpen?"▾":"▸"}</span></div>${allOpen?`<div class="inl">${list.map(rowFn).join("")}</div>`:""}</div>`;
  if(fav.length) html+=`<div class="sect">Favourite competitions</div><div class="comps">${fav.map(row).join("")}</div>`;
  html+=`<div class="sect">Competitions [A–Z]</div><div class="comps">${rest.map(row).join("")||'<div class="comp mute">All in favourites</div>'}</div>`;
  return html;
}
function bindList(el, openSet, attr, redraw){
  el.querySelectorAll(`.comp[data-${attr}]`).forEach(r=>r.onclick=e=>{
    if(e.target.closest(".star")) return;
    const c=r.dataset[attr]; openSet.has(c)?openSet.delete(c):openSet.add(c); redraw();
  });
  el.querySelectorAll(".star").forEach(b=>b.onclick=()=>{
    const c=b.dataset.s; favs.has(c)?favs.delete(c):favs.add(c);
    store.set("ffavs",JSON.stringify([...favs])); games(); best();
  });
}
function games(){
  const el=document.getElementById("games"), y=window.scrollY;
  if(day<todayKey){pastView(el);window.scrollTo(0,y);return}
  const list=D.games.filter(g=>g.day===day);
  let html=`<div class="sect" style="color:var(--mute)">${dayLabel(day)}</div>`;
  html+=list.length?compList(list,g=>`<div data-card="${g.id}">${card(g)}</div>`,openL,"l"):`<div class="empty">No games on this day.</div>`;
  html+=`<p class="note">Percentages are the model's chances. Under each % is a box for odds: the Bet365 price is filled in for over/under 2.5 (orange); for any other market, type your bookmaker's odds to see the EV. The grey number in the box is the model's fair odds. "league avg" is how often that happens in this competition.</p>`;
  el.innerHTML=html; window.scrollTo(0,y);
  bindList(el,openL,"l",games);
}
function dayLabel(k){const [y,m,d]=k.split("-").map(Number);const s=new Date(y,m-1,d).toLocaleDateString([], {weekday:"long",day:"numeric",month:"long"});return k===todayKey?"Today · "+s:s}

document.addEventListener("change",e=>{
  const inp=e.target; if(!inp.classList||!inp.classList.contains("ln")) return;
  store.set(inp.dataset.k,inp.value.trim());
  const g=D.games.find(x=>x.id===inp.dataset.g);
  setTimeout(()=>{document.querySelectorAll(`[data-card="${g.id}"]`).forEach(w=>{w.innerHTML=card(g)}); best();},0);
});
document.addEventListener("toggle",e=>{const d=e.target; if(d.dataset&&d.dataset.gr&&d.dataset.gr!=="Goals") store.set("fopen_"+d.dataset.gr,d.open?"1":"");},true);

// ---------------------------------------------------------------- past days
function pastCard(p){
  const t=new Date(p.date);
  const rows=MKT.filter(m=>p.p[m.k]!=null&&p.o[m.k]!=null).map(m=>{
    const q=p.p[m.k], yes=q>=.5, conf=yes?q:1-q, ok=(p.o[m.k]===1)===yes;
    return {m,yes,conf,ok};
  }).filter(r=>r.conf>=.6).sort((a,b)=>b.conf-a.conf).slice(0,10);
  const g={home:p.home,away:p.away};
  return `<div class="card"><div class="meta"><span>${esc(lab(p.comp))}</span><span>${t.toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})} · ${p.src==="live"?"live prediction":"replayed"}</span></div>
   <div style="font-weight:600;margin:6px 0">${esc(p.home)} <b>${p.score}</b> ${esc(p.away)}</div>
   <div class="spread">${p.ht?"HT "+p.ht:""}${p.corners!=null?" · corners "+p.corners:""}${p.cards?" · cards "+p.cards:""}</div>
   <table class="sm"><tr><th>Model's strong calls (60%+)</th><th>%</th><th></th></tr>${rows.map(r=>`<tr><td>${esc(tm(r.yes?r.m.y:r.m.n,g))}</td><td>${pc(r.conf)}</td><td>${r.ok?'<span class="w">✓</span>':'<span class="l">✗</span>'}</td></tr>`).join("")||'<tr><td colspan="3" class="mute">No calls above 60%</td></tr>'}</table>
   ${p.bet?`<div class="note">O/U 2.5 value pick: ${p.bet.side==="over"?"Over":"Under"} 2.5 @ ${p.bet.odd}${p.bet_result?` → <span class="${p.bet_result.won?"w":"l"}">${p.bet_result.pl>0?"+":""}${p.bet_result.pl.toFixed(2)}u</span>`:""}</div>`:""}
  </div>`;
}
function pastView(el){
  const list=PAST.filter(g=>g.day===day);
  let calls=0,right=0,pl=0,nb=0;
  list.forEach(p=>{MKT.forEach(m=>{const q=p.p[m.k],o=p.o[m.k];if(q==null||o==null)return;const c=Math.max(q,1-q);if(c>=.6){calls++;if((o===1)===(q>=.5))right++}});if(p.bet_result){nb++;pl+=p.bet_result.pl}});
  let html=`<div class="sect" style="color:var(--mute)">${dayLabel(day)} · results</div>`;
  if(list.length) html+=`<div class="kpis"><div class="kpi"><b>${list.length}</b><span>games</span></div><div class="kpi"><b>${calls?Math.round(100*right/calls)+"%":"–"}</b><span>60%+ calls right (${right}/${calls})</span></div><div class="kpi"><b class="${pl>0?"pos":pl<0?"neg":""}">${nb?(pl>0?"+":"")+pl.toFixed(2)+"u":"–"}</b><span>O/U 2.5 value picks (${nb})</span></div></div>`;
  html+=list.length?compList(list,pastCard,openL,"l"):`<div class="empty">No finished games saved for this day.</div>`;
  el.innerHTML=html; bindList(el,openL,"l",games);
}

// ---------------------------------------------------------------- best picks
function gamePicks(g){
  const out=[];
  for(const m of MKT){
    const p=g.p[m.k]; if(p==null) continue;
    for(const yes of [true,false]){
      const q=yes?p:1-p, o=oddsFor(g,m.k,yes), ev=evOf(q,o);
      const b=(g.base||{})[m.k], bs=b==null?null:(yes?b:1-b);
      out.push({k:m.k,label:tm(yes?m.y:m.n,g),q,ev,o,bs,lift:bs==null?0:q-bs,value:ev!=null&&ev>=MINEV});
    }
  }
  // value picks first; then the calls that differ most from the league's normal rate
  const strong=out.filter(x=>x.value||(x.ev==null&&x.q>=0.55));
  strong.sort((a,b)=>(b.value-a.value)||((b.value?b.ev-a.ev:0))||(b.lift-a.lift));
  // at most one side per market
  const seen=new Set(), res=[];
  for(const x of strong){ if(seen.has(x.k)) continue; seen.add(x.k); res.push(x); if(res.length===2) break; }
  return res;
}
let openB=new Set();
function pickCard(g){
  const t=new Date(g.date), picks=gamePicks(g);
  return `<div class="card"><div class="meta"><span>${esc(lab(g.comp))}</span><span>${t.toLocaleTimeString([], {hour:"2-digit",minute:"2-digit"})}</span></div>
   <div style="font-weight:600;margin:4px 0 6px">${esc(g.home)} <span class="mute">v</span> ${esc(g.away)}</div>
   <table class="sm">${picks.map((p,i)=>`<tr><td style="text-align:left">${i+1}. ${esc(p.label)}${p.o?` <span class="mute">@ ${p.o.v} ${p.o.src}</span>`:` <span class="mute">fair ${fo(p.q)}</span>`}${p.value?'<span class="badge">VALUE</span>':""}</td><td class="${p.q>=.6?"hi":""}">${pc(p.q)}</td><td>${p.ev!=null?evTag(p.ev):`<span class="mute">avg ${pc(p.bs)}</span>`}</td></tr>`).join("")||'<tr><td class="mute">No strong picks</td></tr>'}</table></div>`;
}
function best(){
  const el=document.getElementById("best"), y=window.scrollY;
  if(day<todayKey){el.innerHTML=`<div class="empty">Best picks are for today and upcoming days.</div>`;return}
  const list=D.games.filter(g=>g.day===day&&!g.nodata).map(g=>({...g,_s:(()=>{const p=gamePicks(g)[0];return p?(p.value?10+p.ev:p.lift):-1})()})).sort((a,b)=>b._s-a._s);
  let html=`<div class="sect" style="color:var(--mute)">${dayLabel(day)} · best picks</div>`;
  html+=list.length?compList(list,pickCard,openB,"b"):`<div class="empty">No games on this day.</div>`;
  html+=`<p class="note">Two picks per game. <span class="badge">VALUE</span> means the odds (Bet365 for over/under 2.5, or odds you typed on the Games tab) give at least ${Math.round(MINEV*100)}% expected profit. Without odds, picks are the model's calls of 55%+ that differ most from the league average ("avg"). "fair" is the lowest odds worth taking. These are estimates, not guarantees.</p>`;
  el.innerHTML=html; window.scrollTo(0,y);
  bindList(el,openB,"b",best);
}

// ---------------------------------------------------------------- accuracy and leagues
function profitBox(s,title){
  if(!s) return `<h2>${title}</h2><p class="note">No settled picks yet.</p>`;
  return `<h2>${title}</h2><div class="kpis"><div class="kpi"><b class="${s.pl>0?"pos":"neg"}">${s.pl>0?"+":""}${s.pl}u</b><span>profit (${s.n} bets, ${s.hit}% won)</span></div><div class="kpi"><b class="${s.roi>0?"pos":"neg"}">${s.roi>0?"+":""}${s.roi}%</b><span>ROI</span></div><div class="kpi"><b>${s.clv==null?"–":(s.clv>0?"+":"")+s.clv+"%"}</b><span>beat closing price${s.clv_beat!=null?` (${s.clv_beat}%)`:""}</span></div></div>`;
}
function calib(rows,title){
  if(!rows||!rows.length) return `<h2>${title}</h2><p class="note">Not enough results yet.</p>`;
  return `<h2>${title}</h2><div class="card"><table class="sm"><tr><th>Model chance</th><th>Calls</th><th>Average said</th><th>Actually happened</th></tr>${rows.map(r=>{const d=r.hit-r.pred;return `<tr><td>${r.bin}</td><td>${r.n}</td><td>${r.pred}%</td><td class="${Math.abs(d)<=3||r.n<50?"":(d>0?"pos":"neg")}">${r.hit}%</td></tr>`}).join("")}</table></div>`;
}
function accTable(A,title,n){
  const ks=Object.keys(A||{}); if(!ks.length) return `<h2>${title}</h2><p class="note">Not enough finished games yet.</p>`;
  return `<h2>${title} (${n} games)</h2><div class="card"><table class="sm"><tr><th>Market</th><th>Games</th><th>Side right</th><th>Said</th><th>Happened</th></tr>${MKT.filter(m=>A[m.k]).map(m=>{const r=A[m.k];return `<tr><td>${esc(m.y.replace("{H}","Home").replace("{A}","Away"))}</td><td>${r.n}</td><td>${r.hit}%</td><td>${r.avg_p}%</td><td>${r.base}%</td></tr>`}).join("")}</table></div>`;
}
function acc(){
  const A=D.accuracy, el=document.getElementById("acc");
  let h=`<p class="note">"Side right" is how often the side the model rated more likely happened. "Said" is the model's average chance of "yes" and "Happened" is how often "yes" actually happened; close numbers mean the model isn't biased.</p>`;
  h+=profitBox(A.profit_live,"Live O/U 2.5 value picks (Bet365 prices)");
  h+=profitBox(A.profit_bt,"Backtest O/U 2.5 value picks (last 12 weeks, Bet365 prices)");
  h+=`<p class="note">Profit swings with luck; judge it over hundreds of bets. "Beat closing price" (CLV) is the best early sign of a real edge. Model weight in the O/U 2.5 mix with the market: ${Math.round(A.blend.w*100)}% (${A.blend.source==="fitted"?"learned from "+A.blend.n+" games":"default"}).</p>`;
  h+=accTable(A.live,"Live record",A.live_n);
  h+=accTable(A.backtest,"Backtest (refitted every week)",A.backtest_n);
  h+=calib(A.calib_live,"Calibration: live");
  h+=calib(A.calib_bt,"Calibration: backtest");
  el.innerHTML=h;
}
function lg(){
  const el=document.getElementById("lg");
  el.innerHTML=`<p class="note">Competitions with recent or upcoming games. Half-time, cards and corners markets only appear where the free data has them.</p><div class="card"><table class="sm"><tr><th>Competition</th><th>Games</th><th>Goals/game</th><th>HT</th><th>Cards</th><th>Corners</th><th>O/U 2.5 right</th></tr>${D.leagues.map(l=>`<tr><td style="text-align:left">${esc(l.label)}</td><td>${l.games}</td><td>${l.goals??"–"}</td><td>${l.ht?"✓":"–"}</td><td>${l.cards?"✓":"–"}</td><td>${l.corners?"✓":"–"}</td><td>${l.bt?l.bt.hit+"% ("+l.bt.n+")":"–"}</td></tr>`).join("")}</table></div>`;
}
document.querySelectorAll("nav.tabs button").forEach(b=>b.onclick=()=>{
  document.querySelectorAll("nav.tabs button").forEach(x=>x.classList.toggle("on",x===b));
  ["games","acc","lg","best"].forEach(id=>document.getElementById(id).classList.toggle("hide",id!==b.dataset.t));
  document.getElementById("dates").classList.toggle("hide",b.dataset.t==="acc"||b.dataset.t==="lg");
});
dates(); games(); best(); acc(); lg();
</script></body></html>"""


def write(payload, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = json.dumps(payload, separators=(",", ":"), default=str).replace("</", "<\\/")
    path.write_text(TEMPLATE.replace("__DATA__", data), encoding="utf-8")
    return path
