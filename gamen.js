
(function(){
 var bb=document.querySelector('.ln-bbtn'),bp=document.getElementById('ln-bpanel');
 function bset(o){if(!bp)return;bp.hidden=!o;bb.setAttribute('aria-expanded',o?'true':'false');if(o){var i=bp.querySelector('input');if(i)i.focus();}}
 if(bb&&bp){bb.setAttribute('role','button');bb.addEventListener('click',function(e){e.preventDefault();bset(bp.hidden);});
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&!bp.hidden){bset(false);bb.focus();}});}
 var sd=document.querySelector('details.ln-side');if(!sd)return;
 var mq=window.matchMedia('(min-width:900px)');var set=function(){sd.open=mq.matches;};set();
 if(mq.addEventListener)mq.addEventListener('change',set);
 sd.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a');if(a&&!mq.matches&&(a.getAttribute('href')||'').charAt(0)==='#')sd.open=false;});
 var ls=[].slice.call(sd.querySelectorAll('a[data-spy]'));if(!ls.length)return;
 var ima=sd.querySelector('.ln-side-ima'),tick=false;
 function upd(){tick=false;var a=ls[0];ls.forEach(function(l){var t=document.getElementById(l.getAttribute('href').slice(1));if(t&&t.getBoundingClientRect().top<=140)a=l;});
  ls.forEach(function(l){if(l===a)l.setAttribute('aria-current','location');else l.removeAttribute('aria-current');});if(ima)ima.textContent=a.textContent;}
 window.addEventListener('scroll',function(){if(!tick){tick=true;requestAnimationFrame(upd);}},{passive:true});upd();
})();

(function(){
 var ds=function(){return document.querySelectorAll('details')};
 document.querySelectorAll('[data-akeru]').forEach(function(b){b.addEventListener('click',function(){var o=b.getAttribute('data-akeru')==='1',sc=b.getAttribute('data-scope'),r=sc?document.getElementById(sc):document;if(!r)return;r.querySelectorAll('details').forEach(function(d){if(!d.hasAttribute('data-keep'))d.open=o})})});
 function hiraku(id){var t=id&&document.getElementById(id),d=t&&t.hasAttribute('data-hiraku')&&t.querySelector('details');if(d)d.open=true;while(t){if(t.tagName==='DETAILS')t.open=true;t=t.parentElement;}}
 document.querySelectorAll('a[href^="#"]').forEach(function(a){a.addEventListener('click',function(){hiraku(decodeURIComponent(a.getAttribute('href').slice(1)));});});
 if(location.hash)hiraku(decodeURIComponent(location.hash.slice(1)));
 var kd=document.querySelector('details.ln-keikad');if(kd&&window.matchMedia){var km=window.matchMedia('(min-width:600px)');var kset=function(){kd.open=km.matches;};kset();if(km.addEventListener)km.addEventListener('change',kset);}
 var tt=document.querySelector('.ln-totop');if(tt)window.addEventListener('scroll',function(){tt.hidden=window.scrollY<window.innerHeight});
 var before=null;
 var km=document.querySelector('details.ln-keika-mae'),kmr=null;
 function nen(r){var h=r&&r.querySelector('th');return h?h.textContent:null}
 function kmatome(){if(!km||kmr)return;var t=document.querySelector('#s-keika table.ln-keika:not(.ln-keika-maet)>tbody'),rs=[].slice.call(km.querySelectorAll('tbody>tr')),z=t.lastElementChild;
  kmr={rows:[],ido:[],z:null,sg:false};
  if(z&&rs.length&&nen(z)===nen(rs[0])){var c1=z.querySelectorAll('td'),c2=rs[0].querySelectorAll('td');kmr.z=z;kmr.sg=z.classList.contains('ln-k-shitsugi');
   for(var i=0;i<c2.length;i++){var u2=c2[i].querySelector('ul');if(!u2)continue;var u1=c1[i].querySelector('ul'),moto=u1?u2:c2[i],ns=[].slice.call(moto.childNodes);
    ns.forEach(function(x){(u1||c1[i]).appendChild(x)});kmr.ido.push([moto,ns]);}
   if(kmr.sg&&z.querySelector('td:not(.ln-k-shitsugi) li'))z.removeAttribute('class');rs=rs.slice(1);}
  rs.forEach(function(r){t.appendChild(r)});kmr.rows=rs;km.hidden=true}
 function kwakeru(){if(!kmr)return;var t=km.querySelector('tbody');kmr.ido.forEach(function(m){m[1].forEach(function(x){m[0].appendChild(x)})});
  if(kmr.z&&kmr.sg)kmr.z.classList.add('ln-k-shitsugi');kmr.rows.forEach(function(r){t.appendChild(r)});kmr=null;km.hidden=false}
 function phiraku(){if(before)return;before=[];ds().forEach(function(d){before.push(d.open);if(!d.classList.contains('ln-yzen'))d.open=true});kmatome()}
 function pmodosu(){if(!before)return;kwakeru();ds().forEach(function(d,i){if(i<before.length)d.open=before[i]});before=null}
 window.LN_PR={hiraku:phiraku,modosu:pmodosu};
 window.addEventListener('beforeprint',phiraku);window.addEventListener('afterprint',pmodosu);
 var zb=document.body.getAttribute('data-zen'),zd=null,zw=null;
 function zload(){if(zw)return zw;zw=new Promise(function(res,rej){var Z=window.LN_ZEN;if(Z&&Z[zb])return res();
  var s=document.createElement('script');s.src='zen/ronten-'+encodeURIComponent(zb)+'.js';s.onload=function(){(window.LN_ZEN&&window.LN_ZEN[zb])?res():rej()};s.onerror=rej;document.head.appendChild(s);})
  .then(function(){var b=atob(window.LN_ZEN[zb]),u=new Uint8Array(b.length);for(var i=0;i<b.length;i++)u[i]=b.charCodeAt(i);
   return new Response(new Blob([u]).stream().pipeThrough(new DecompressionStream('gzip'))).text();})
  .then(function(t){zd=JSON.parse(t);});return zw;}
 document.querySelectorAll('details[data-zen]').forEach(function(d){d.addEventListener('toggle',function(){
  var c=d.querySelector('.ln-zenin');if(!d.open||!c||(c.childNodes.length&&!c.hasAttribute('data-err')))return;
  zload().then(function(){c.removeAttribute('data-err');c.innerHTML=zd[+d.getAttribute('data-zen')];},
   function(){zw=null;c.setAttribute('data-err','1');c.textContent=document.body.getAttribute('data-zen-err');});});});
})();

function lnHako(d,shita){var cs=getComputedStyle(document.documentElement);
 function v(n){return cs.getPropertyValue(n).trim()}
 function q(s){return '"'+String(s||'').replace(/\\/g,'\\\\').replace(/"/g,'\\"').replace(/[\r\n]/g,' ')+'"'}
 var fs=';font-family:'+v('--ln-font')+';font-size:'+v('--ln-pfs-sub')+';color:'+v('--ln-muted');
 return '@top-left{content:'+q(d.ue)+fs+'}@top-right{content:'+q(d.hi)+fs+'}@bottom-left{content:'+q(shita)+fs+'}'
  +'@bottom-right{content:'+q(d.pa)+' counter(page) '+q(d.pb)+' counter(pages) '+q(d.pc)+fs+'}';}

(function(){
 var P=document.getElementById('ln-insp'),B=document.getElementById('ln-insbtn');if(!P||!B)return;
 var R=document.body,H=document.documentElement,MM=96/25.4;
 var d=P.dataset,mb=lnHako(d,d.shita);
 var st=document.createElement('style');st.textContent='@page ln-rp{'+mb+'}@page ln-yoko{'+mb+'}';document.head.appendChild(st);
 var u=document.querySelector('.ln-prurl');if(u&&/^https?:$/.test(location.protocol))u.textContent=location.href.split('#')[0];
 var cb=[].slice.call(P.querySelectorAll('input[data-ryoiki]')),ip=P.querySelector('input[data-ippan]');
 var S=P.querySelector('[data-ins="suru"]'),T=P.querySelector('[data-ins="tojiru"]');
 function chk(){S.disabled=!cb.some(function(c){return c.checked})}
 cb.forEach(function(c){c.addEventListener('change',chk)});chk();
 if(typeof P.showModal!=='function')return;
 function hiraku(o){if(o){if(!P.open)P.showModal();var f=P.querySelector('input');if(f)f.focus()}else if(P.open)P.close()}
 P.addEventListener('close',function(){B.focus()});
 B.hidden=false;
 B.addEventListener('click',function(){hiraku(true)});
 T.addEventListener('click',function(){hiraku(false)});
 var DAN=5,TATE=(210-2*15)*MM,YOKO=(297-2*15)*MM;
 function dan(t,n){for(var i=1;i<=DAN;i++)t.classList.toggle('ln-dan'+i,i===n)}
 function haba(t){t.style.width='min-content';var w=t.getBoundingClientRect().width;t.style.width='';return w}
 function awase(){
  var n={sonomama:0,a:0,b:0,c:0},main=document.querySelector('main');if(!main)return n;
  var ts=[].slice.call(main.querySelectorAll('table'));
  H.classList.add('ln-sokutei');
  var ml=main.getBoundingClientRect().left;
  ts.forEach(function(t){
   var box=t.closest('figure')||t,i,w;dan(t,0);box.classList.remove('ln-yoko');t.removeAttribute('data-ln-fit');
   if(t.closest('.ln-pr-off')||(R.classList.contains('ln-pr-ippan')&&t.closest('[data-shitsugi]')))return;
   var sb=t.closest('.ln-secb'),adj=0;if(sb){var c=getComputedStyle(sb);adj=parseFloat(c.paddingLeft)+parseFloat(c.borderLeftWidth)}
   var ind=Math.max(0,(t.closest('.ln-hyo-w')||t).getBoundingClientRect().left-ml-adj)+2;
   for(i=0;i<=DAN;i++){dan(t,i);w=haba(t);if(w<=TATE-ind)break}
   if(i<=DAN){t.setAttribute('data-ln-fit',i?'a':'sonomama');n[i?'a':'sonomama']++;return}
   box.classList.add('ln-yoko');
   for(i=0;i<=DAN;i++){dan(t,i);w=haba(t);if(w<=YOKO-ind)break}
   if(i<=DAN){t.setAttribute('data-ln-fit','b');n.b++;return}
   dan(t,DAN);t.setAttribute('data-ln-fit','c');n.c++;});
  H.classList.remove('ln-sokutei');
  return n;}
 function junbi(){
  if(window.LN_PR)window.LN_PR.hiraku();
  cb.forEach(function(c){var s=document.getElementById(c.getAttribute('data-ryoiki'));if(s)s.classList.toggle('ln-pr-off',!c.checked)});
  R.classList.toggle('ln-pr-ippan',!!(ip&&ip.checked));
  var n=awase();window.LN_INSATSU.kekka=n;return n;}
 function modosu(){
  [].slice.call(document.querySelectorAll('.ln-pr-off')).forEach(function(s){s.classList.remove('ln-pr-off')});R.classList.remove('ln-pr-ippan');
  [].slice.call(document.querySelectorAll('main table')).forEach(function(t){dan(t,0);t.removeAttribute('data-ln-fit');(t.closest('figure')||t).classList.remove('ln-yoko')});
  if(window.LN_PR)window.LN_PR.modosu();}
 S.addEventListener('click',function(){if(S.disabled)return;hiraku(false);junbi();window.print()});
 window.LN_INSATSU={junbi:junbi,modosu:modosu,kekka:null};
 window.addEventListener('beforeprint',junbi);window.addEventListener('afterprint',modosu);
})();

(function(){
 var B=document.getElementById('ln-itopbtn'),P=document.getElementById('ln-ipr');if(!B||!P)return;
 var us=[].slice.call(P.querySelectorAll('[data-ln-url]')),mae=null;
 function junbi(){
  if(/^https?:$/.test(location.protocol)){
   if(!mae)mae=us.map(function(u){return u.textContent});
   var base=location.href.split('#')[0].split('?')[0].replace(/[^\/]*$/,'');
   us.forEach(function(u){u.textContent=base+u.getAttribute('data-ln-url')});}
  var n={bunya:P.querySelectorAll('li[data-bunya]').length};window.LN_INSATSU.kekka=n;return n;}
 function modosu(){if(mae){us.forEach(function(u,i){u.textContent=mae[i]});mae=null;}}
 window.LN_INSATSU={junbi:junbi,modosu:modosu,kekka:null};
 window.addEventListener('beforeprint',junbi);window.addEventListener('afterprint',modosu);
 if(typeof window.print!=='function')return;
 B.hidden=false;B.addEventListener('click',function(){junbi();window.print()});
})();
