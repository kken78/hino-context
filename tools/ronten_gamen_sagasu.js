/* The search of the new version of the notebook (docs/design.md 4). It runs in the browser and reads one file of the same folder
   (sagasu-data.js: gzip and base64), so it also works when the page is opened as a file. The words on the screen come from the page
   (K, made from docs/design.md by tools/ronten_gamen.py). No word of the screen is written here. */
(function(){
"use strict";
const CONF=JSON.parse(document.getElementById("k-data").textContent),K=CONF.K;
const $=s=>document.getElementById(s);
const esc=s=>String(s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fmt=(t,o)=>t.replace(/\{(\w+)\}/g,(m,k)=>(k in o)?o[k]:m);
const SP="\u3000",JN="\u3001",CUT="\u0001",MID="\u0002";
const SEP=/[\s\u3000\u3001\u3002\u30fb\u300c\u300d\u300e\u300f\uff08\uff09()\uff3b\uff3d\[\]?\uff1f!\uff01,\uff0c.\uff0e:\uff1a;\uff1b\u301c\uff5e\uff0d\-\/\uff0f"'\u201c\u201d]+/;
const isH=c=>c>="\u3041"&&c<="\u309f";
/* ---- normalization, the same as the council search: the table of the variants of letters (CONF.J.v), NFKC and lower case, letter by
   letter, without white space ---- */
const CM=new Map(),VAR=CONF.J.v;
const nzc=c=>{let m=CM.get(c);if(m===undefined){m=(VAR[c]??c).normalize("NFKC").toLowerCase().replace(/\s+/g,"");CM.set(c,m);}return m;};
const nz=s=>{let r="";for(const c of s)r+=nzc(c);return r;};
const flat=s=>nz(s.split(SEP).join(""));
/* the words of the same meaning (CONF.J.s, the dictionary of the council search): a word -> the words of its group */
const SYN=new Map();for(const g of CONF.J.s){const f=g.map(flat);for(const k of f)SYN.set(k,f);}
/* ---- the data ---- */
let P,N,R,M,FP,FN,FS,BODY,ST,NAMES,PNAMES,DW,NW,YET=null;
function load(){
  if(YET)return YET;
  YET=new Promise((ok,ng)=>{const s=document.createElement("script");s.src=CONF.f;
    s.onload=()=>open(window.RG_KENSAKU).then(ok,ng);s.onerror=ng;document.head.appendChild(s);});
  return YET;}
async function open(z){
  const b=atob(z),u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);
  const o=JSON.parse(await new Response(new Blob([u]).stream().pipeThrough(new DecompressionStream("gzip"))).text());
  P=o.P;N=o.N;R=o.R;M=o.M;
  FP=P.map(x=>nz(x[1]));FS=P.map(x=>nz(x[2]));FN=N.map(x=>nz(x[2]));
  const t=R.map(x=>x[4]+MID+x[5]).join(CUT);
  const ks=[...new Set(t)].filter(c=>c!==CUT&&c!==MID&&nzc(c)!==c);
  BODY=ks.length?t.replace(new RegExp("["+ks.map(c=>"\\u{"+c.codePointAt(0).toString(16)+"}").join("")+"]","gu"),nzc):t;
  ST=new Int32Array(R.length+1);let p=0;
  for(let i=0;i<R.length;i++){ST[i]=p;const q=BODY.indexOf(CUT,p);p=q<0?BODY.length+1:q+1;}
  ST[R.length]=BODY.length+1;
  NW=new Set([...FP,...FN]);
  DW=[...new Set([...NW,...SYN.keys()])].filter(w=>w.length>=2).sort((a,b)=>b.length-a.length);
  NAMES=CUT+DW.join(CUT)+CUT;PNAMES=CUT+[...NW].join(CUT)+CUT;}
function rowAt(pos){let lo=0,hi=R.length-1;while(lo<hi){const m=(lo+hi+1)>>1;if(ST[m]<=pos)lo=m;else hi=m-1;}return lo;}
/* the rows with a word, or with a word of the same meaning */
function rowsOf(alts){const out=new Set();
  for(const w of alts){let i=BODY.indexOf(w);while(i>=0){const r=rowAt(i);out.add(r);i=BODY.indexOf(w,ST[r+1]);}}
  return [...out].sort((a,b)=>a-b);}
/* ---- the input cut into words of 2 or more letters: at white space and marks, then by the names of the notebook and the words of the
   dictionary (the longest first), and the rest at hiragana (kept when the hiragana with the letters on both sides is in a name) ---- */
function seg(p){
  const L=p.length,own=new Array(L).fill(false),sp=[];
  for(const w of DW){if(w.length>L)continue;let i=p.indexOf(w);
    while(i>=0){if(!own.slice(i,i+w.length).some(Boolean)){own.fill(true,i,i+w.length);sp.push([i,i+w.length,NW.has(w)]);}i=p.indexOf(w,i+1);}}
  /* a word of the dictionary that is not a name is joined with the kanji or katakana next to it when the joined form is in a name
     (kaigo + yobou), as in the search of the old version */
  for(const s of sp){if(s[2])continue;
    let e=s[1];while(e<L&&!own[e]&&!isH(p[e]))e++;
    if(e>s[1]&&NAMES.includes(p.slice(s[0],e))){own.fill(true,s[1],e);s[1]=e;}
    let a=s[0];while(a>0&&!own[a-1]&&!isH(p[a-1]))a--;
    if(a<s[0]&&NAMES.includes(p.slice(a,s[1]))){own.fill(true,a,s[0]);s[0]=a;}}
  const out=sp.map(([a,e])=>[a,p.slice(a,e)]);
  for(let i=0;i<L;){if(own[i]){i++;continue;}let j=i;while(j<L&&!own[j])j++;
    let cur="",ci=i;const push=()=>{if([...cur].filter(c=>!isH(c)).length>=2)out.push([ci,cur]);cur="";};
    for(let x=i;x<j;){if(!isH(p[x])){if(!cur)ci=x;cur+=p[x];x++;continue;}
      let y=x;while(y<j&&isH(p[y]))y++;const run=p.slice(x,y);
      if(run.length>=2&&x>i&&y<j&&NAMES.includes(p[x-1]+run+p[y])){if(!cur)ci=x;cur+=run;}else push();
      x=y;}
    push();i=j;}
  return out.sort((a,b)=>a[0]-b[0]).map(x=>x[1]);}
/* a word that is found nowhere: its parts of 2 or more letters that are in a name (not in the dictionary) */
function parts(w){const out=[];
  for(let i=0;i<w.length-1;){let L=0;for(let n=w.length-i;n>=2;n--){const s=w.substr(i,n);if(n<w.length&&PNAMES.includes(s)&&[...s].filter(c=>!isH(c)).length>=2){L=n;break;}}
    if(L){out.push(w.substr(i,L));i+=L;}else i++;}
  return out;}
function terms(q){
  const ws=[];
  for(const x of q.split(SEP)){const p=nz(x);if(p.length<2)continue;
    const s=p.length>=3&&NAMES.includes(p)?[p]:seg(p);ws.push(...(s.length?s:[p]));}
  return [...new Set(ws)];}
/* where a word, or a word of the same meaning (alts), is found: names of the pages, names of the issues, descriptions, rows */
function basho(w){
  const alts=SYN.get(w)||[w],inc=f=>alts.some(a=>f.includes(a));
  const o={w,alts,inc,p:new Set(),n:new Map(),s:new Set(),r:new Map(),rs:new Set()};
  FP.forEach((f,i)=>{if(inc(f))o.p.add(i);});
  FN.forEach((f,k)=>{if(inc(f)){const i=N[k][0];if(!o.n.has(i))o.n.set(i,[]);o.n.get(i).push(k);}});
  FS.forEach((f,i)=>{if(inc(f))o.s.add(i);});
  for(const r of rowsOf(alts)){const i=R[r][0];o.rs.add(r);if(!o.r.has(i))o.r.set(i,[]);o.r.get(i).push(r);}
  o.all=new Set([...o.p,...o.n.keys(),...o.s,...o.r.keys()]);
  return o;}
/* ---- the order (docs/design.md 4): the page or the issue named by the whole input, then the pages with all the words, then by the
   place (a name, the description, a row), then by the strength: the sum of the weights of the words (a word found in fewer pages is
   heavier) times the weight of the place. A word found in more than a tenth of the pages makes a result by itself only when it is
   in a name. The
   members are not counted and not used for the order. ---- */
const W={p:10,n:8,s:4,r:1},COMMON=.1;
function find(q){
  const id=nz(q);
  const ip=P.findIndex(x=>x[0]===id);
  if(ip>=0)return {ts:[],res:[{i:ip,ns:[],rs:[]}],full:true,id:true};
  const inn=N.map((x,k)=>k).filter(k=>N[k][1]===id);
  if(inn.length)return {ts:[],res:inn.map(k=>({i:N[k][0],ns:[k],rs:[]})),full:true,id:true};
  /* the whole input is an ID of the old version: only the page that shows where the issue went */
  const m=M.findIndex(x=>x[0]===id);
  if(m>=0)return {ts:[],res:[{m}],full:true,id:true};
  let ws=terms(q);
  if(!ws.length)return {ts:[],res:[],one:true};
  let ts=[];const mi=new Set();
  const add=w=>{if(!mi.has(w)){mi.add(w);const b=basho(w);ts.push(b);return b.all.size;}return 1;};
  for(const w of ws)if(!add(w)){const ps=parts(w).filter(x=>!mi.has(x));if(ps.length){ts.pop();ps.forEach(add);}}
  const aru=ts.filter(t=>t.all.size);if(!aru.length)return {ts,res:[]};
  const wt=ts.map(t=>Math.log(1+P.length/Math.max(1,t.all.size)));
  const need=ts.map(t=>t.all.size>0&&t.all.size<=P.length*COMMON);const any=need.some(Boolean);
  const cand=new Set();ts.forEach((t,j)=>{if(need[j]||!any)t.all.forEach(i=>cand.add(i));else [...t.p,...t.n.keys()].forEach(i=>cand.add(i));});
  const qf=flat(q),sum=wt.reduce((a,b)=>a+b,0),res=[];
  for(const i of cand){
    let s=0,cov=0,n=0,tier=1;const ns=new Set(),cnt=new Map();
    ts.forEach((t,j)=>{
      const a=t.p.has(i),b=t.n.get(i)||[],c=t.s.has(i),d=t.r.get(i)||[];
      b.forEach(k=>ns.add(k));d.forEach(r=>cnt.set(r,(cnt.get(r)||0)+wt[j]));
      if(!(a||b.length||c||d.length))return;
      n++;cov+=wt[j];
      tier=Math.max(tier,a||b.length?3:c?2:1);
      s+=wt[j]*(Math.max(a?W.p:0,b.length?W.n:0,c?W.s:0,d.length?W.r:0)+Math.min(1,.2*Math.log2(1+b.length))+Math.min(.9,.2*Math.log2(1+d.length)));});
    s*=.5+.5*cov/sum;
    /* words found in the same row or in the names of the same row */
    let best=0;
    for(const [r,v] of cnt){let u=v;ts.forEach((t,j)=>{if(!t.rs.has(r)&&(t.p.has(i)||(t.n.get(i)||[]).includes(R[r][1])))u+=wt[j];});cnt.set(r,u);if(u>best)best=u;}
    if(ts.length>1)s+=2*best;
    const nk=[...ns];
    const top=FP[i]===qf?3:nk.some(k=>FN[k]===qf)?2:qf.length>=2&&(FP[i].includes(qf)||nk.some(k=>FN[k].includes(qf)))?1:0;
    const nw=k=>ts.reduce((a,t,j)=>a+(t.inc(FN[k])?wt[j]:0),0);
    nk.sort((a,b)=>nw(b)-nw(a)||a-b);
    res.push({i,s,tier,top,all:n===ts.length?1:0,ns:nk,rs:[...cnt.keys()].sort((a,b)=>cnt.get(b)-cnt.get(a)||a-b)});}
  res.sort((a,b)=>b.top-a.top||b.all-a.all||b.tier-a.tier||b.s-a.s||a.i-b.i);
  return {ts,res,full:res.some(x=>x.all)};}
/* ---- the text with the words, and the words of the same meaning, marked (ts: the words of the search). haba: only the part from the first word (in the words one), haba letters on each side ---- */
function iti(t,ts){let n="";const m=[];
  for(let i=0;i<t.length;){const ch=String.fromCodePoint(t.codePointAt(i));for(const c of nzc(ch)){n+=c;m.push([i,i+ch.length]);}i+=ch.length;}
  const rg=[];for(const w of ts.flatMap(x=>x.alts))for(let p=n.indexOf(w);p>=0;p=n.indexOf(w,p+w.length))rg.push([m[p][0],m[p+w.length-1][1]]);
  rg.sort((a,b)=>a[0]-b[0]||b[1]-a[1]);
  const out=[];for(const x of rg){const l=out[out.length-1];if(l&&x[0]<=l[1])l[1]=Math.max(l[1],x[1]);else out.push(x);}
  return out;}
function mark(t,ts,a,z){a=a||0;z=z===undefined?t.length:Math.min(z,t.length);let h=a>0?K["sagasu-hb-ryaku"]:"",p=a;
  for(const [x,y] of iti(t,ts)){if(y<=a)continue;if(x>=z)break;h+=esc(t.slice(p,Math.max(p,x)))+"<mark>"+esc(t.slice(Math.max(p,x),Math.min(y,z)))+"</mark>";p=Math.min(y,z);}
  return h+esc(t.slice(p,z))+(z<t.length?K["sagasu-hb-ryaku"]:"");}
const HAJIME=60,HABA=40,MAXN=3,MAXR=3,PER=20;
const ji=h=>`<span data-d>${h}</span>`;
function mae_ato(t,ts,one){const x=iti(t,one)[0];return ji(mark(t,ts,Math.max(0,x[0]-HABA),x[1]+HABA));}
function rowHtml(r,ts){
  const [i,k,id,hi,y,q]=R[r],pg=P[i][0]+".html";
  const no=k>=0?`<a href="${pg}#n-${N[k][1]}">${ji(esc(N[k][2]))}</a>`:"";
  /* the head of the summary, then the text around the words that are not in it */
  let h=`<li><p class="ln-hosoku"><a href="${pg}#${id}">${esc(hi)||esc(K["rg-keika"])}</a>${no?SP+no:""}</p><p class="rg-kbun">${ji(mark(y,ts,0,y.length>HAJIME+20?HAJIME:y.length))}</p>`;
  const a=nz(y.length>HAJIME+20?y.slice(0,HAJIME):y),nokori=ts.filter(t=>!t.inc(a)),ny=nz(y),nq=nz(q);
  const wy=nokori.filter(t=>t.inc(ny)),wq=nokori.filter(t=>!t.inc(ny)&&t.inc(nq));
  if(wy.length)h+=`<p class="rg-kbun"><span class="ln-hosoku">${esc(K["rg-youyaku"])}</span>${SP}${mae_ato(y,ts,wy)}</p>`;
  if(wq.length)h+=`<p class="rg-kbun"><span class="ln-hosoku">${esc(K["rg-inyo"])}</span>${SP}${mae_ato(q,ts,wq)}</p>`;
  return h+"</li>";}
function kekkaHtml(x,ts){
  if(x.m>=0)return `<li class="rg-gyo"><p class="ln-hosoku">${esc(K["rg-mae-id"])}</p><h2 class="rg-h3n"><a href="mae-${M[x.m][0]}.html">${ji(esc(M[x.m][1]))}</a></h2></li>`;
  const p=P[x.i],pg=p[0]+".html";
  let h=`<li class="rg-gyo"><h2 class="rg-h3n"><a href="${pg}">${ji(mark(p[1],ts))}</a></h2>`;
  if(x.ns.length)h+=`<p class="ln-hosoku">${esc(K["rg-ronten"])}${SP}${x.ns.slice(0,MAXN).map(k=>`<a href="${pg}#n-${N[k][1]}">${ji(mark(N[k][2],ts))}</a>`).join(JN)}</p>`;
  const s=ts.filter(t=>t.inc(FS[x.i]));
  if(s.length)h+=`<p class="rg-kbun"><span class="ln-hosoku">${esc(K.setsumei)}</span>${SP}${mae_ato(p[2],ts,s)}</p>`;
  if(x.rs.length)h+=`<ul class="rg-kgyo">${x.rs.slice(0,MAXR).map(r=>rowHtml(r,ts)).join("")}</ul>`;
  const n=Math.max(0,x.ns.length-MAXN)+Math.max(0,x.rs.length-MAXR);
  if(n)h+=`<p class="ln-hosoku">${esc(fmt(K["sagasu-hb-hoka"],{n:n.toLocaleString("en-US")}))}</p>`;
  return h+"</li>";}
/* ---- the page. The words are in the # of the URL (q) ---- */
let NOW=null,MISE=PER;
const qw=w=>fmt(K["sagasu-kz-q"],{w});
function dasu(){
  const {q,f}=NOW,ws=f.ts.map(t=>t.w);
  const dai=fmt(K["sagasu-res-q"],{q,n:f.res.length.toLocaleString("en-US")});
  $("k-dai").textContent=dai;document.title=dai+"\uff5c"+K["gamen-title-ato"];
  $("k-narabi").hidden=f.res.length<2;
  let h="";
  if(f.one)h=`<p>${esc(K["rg-sagasu-1ji"])}</p>`;
  else if(!f.res.length)h=`<p>${esc(K["rg-sagasu-nashi"])}</p>`;
  const raw=q.split(SEP).map(nz).filter(Boolean);
  if(ws.length&&ws.join(CUT)!==raw.join(CUT))h+=`<p class="ln-hosoku">${esc(fmt(K["sagasu-kz-kotoba"],{list:ws.map(qw).join(JN)}))}</p>`;
  if(f.res.length&&!f.full)h+=`<p class="ln-hosoku">${esc(fmt(K["rg-sagasu-zenbu-nashi"],{all:ws.map(qw).join("")}))}</p>`;
  if(f.res.length)h+=`<ul class="rg-klist">${f.res.slice(0,MISE).map(x=>kekkaHtml(x,f.ts)).join("")}</ul>`;
  const n=f.res.length-MISE;
  if(n>0)h+=`<button type="button" class="ln-btn" id="k-motto">${esc(fmt(K["sagasu-motto-10"],{n:Math.min(PER,n)}))}</button>`;
  $("k-kekka").innerHTML=h;}
function apply(){
  const q=(new URLSearchParams(location.hash.slice(1)).get("q")||"").trim();
  $("q").value=q;$("k-hajime").hidden=!!q;$("k-kekka").hidden=!q;
  $("k-crumb").textContent=q?fmt(K["sagasu-crumb-q"],{q}):K["sagasu-title"];
  if(!q){$("k-dai").textContent=K["sagasu-title"];document.title=K["sagasu-title"]+"\uff5c"+K["gamen-title-ato"];$("k-narabi").hidden=true;$("k-kekka").innerHTML="";return;}
  if(!P)$("k-kekka").innerHTML=`<p>${esc(K["rg-sagasu-junbi"])}</p>`;
  load().then(()=>{if(q!==$("q").value.trim()&&q!==(new URLSearchParams(location.hash.slice(1)).get("q")||"").trim())return;
    NOW={q,f:find(q)};MISE=PER;dasu();},()=>{$("k-kekka").innerHTML=`<p>${esc(K["rg-sagasu-yomenai"])}</p>`;});}
$("f").addEventListener("submit",e=>{e.preventDefault();const h="#"+new URLSearchParams({q:$("q").value.trim()});if(h===location.hash)apply();else location.hash=h;});
$("k-kekka").addEventListener("click",e=>{if(e.target.id!=="k-motto")return;const n=MISE;MISE+=PER;dasu();
  const a=$("k-kekka").querySelectorAll(".rg-klist>li")[n];if(a)a.querySelector("a").focus();});
window.addEventListener("hashchange",apply);
/* the search box of the other pages opens this page with ?q=; move it into the # */
const u=new URLSearchParams(location.search).get("q");
if(u!==null&&!location.hash)history.replaceState(null,"",location.pathname+"#"+new URLSearchParams({q:u.trim()}));
apply();
})();
