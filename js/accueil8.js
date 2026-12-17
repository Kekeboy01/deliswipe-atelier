/* DeliSwipe 7.31.0 — ACCUEIL SIMPLIFIÉ, validé sur maquette par Jérémy le 16/12/2026.
   - Un carrousel vertical des moments du jour (petit-déj, midi, collation, soir, boisson), ouvert sur le moment de l'heure.
   - Glisser vers la gauche = lendemain, vers la droite = veille (flèches ‹ › sous la date).
   - Le « gros plat du jour » porte une toque.
   - Calendrier du mois en haut à droite : miniatures des jours préparés, détail du jour, « Préparer une semaine ».
   - Menu du bas : Accueil · Recettes · toque (actions de cuisine) · Courses · Profil. « Semaine » s'ouvre depuis le calendrier.
   Chargé après ui7.js : si ce fichier échoue, l'ancien accueil reste. */
(function(root){
if(typeof state==='undefined'||typeof root.render!=='function'||typeof root.home!=='function')return;
const S=state,app=root.document.getElementById('app');
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const sv=(d,w=22)=>`<svg viewBox="0 0 24 24" width="${w}" height="${w}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const TOQUE='<path d="M7 14.5a4 4 0 1 1 1.6-7.7A4.5 4.5 0 0 1 15.4 6.8 4 4 0 1 1 17 14.5V19H7z"/><path d="M7 16.5h10"/>';
const NAV={home:'<path d="M4 10l8-6 8 6v9a1 1 0 0 1-1 1h-4v-6h-6v6H5a1 1 0 0 1-1-1z"/>',search:'<rect x="6" y="3" width="12" height="17" rx="2.5"/><path d="M3 6v12M21 6v12"/>',shopping:'<path d="M3 4h2l2.2 11h10.6L20 8H6.2"/><circle cx="9" cy="19" r="1.3"/><circle cx="17" cy="19" r="1.3"/>',profile:'<circle cx="12" cy="8.5" r="4"/><path d="M4.5 20c1.2-3.8 4.2-5.5 7.5-5.5s6.3 1.7 7.5 5.5"/>'};
const JOURS=['Lundi','Mardi','Mercredi','Jeudi','Vendredi','Samedi','Dimanche'],MOIS=['janvier','février','mars','avril','mai','juin','juillet','août','septembre','octobre','novembre','décembre'],MABR=['JANV','FÉVR','MARS','AVR','MAI','JUIN','JUIL','AOÛT','SEPT','OCT','NOV','DÉC'];
const imgDe=r=>{try{return typeof img==='function'?img(r):''}catch(e){return ''}};
const dur=m=>{m=Number(m)||0;return m>=60?Math.floor(m/60)+' h'+(m%60?' '+String(m%60).padStart(2,'0'):''):m+' min'};
/* état de l'écran (jour regardé, moment regardé, calendrier ouvert, menu toque ouvert) */
const M={off:0,idx:null,cal:false,sel:null,menu:false,vue:null};
const MAXOFF=13;
function lundi(){let s='';try{s=JSON.parse(localStorage.getItem('sr517_weekStart')||'""')}catch(e){}return s?new Date(s+'T12:00:00'):(()=>{const t=new Date();t.setHours(12,0,0,0);t.setDate(t.getDate()-((t.getDay()+6)%7));return t})()}
function auj(){const t=new Date();t.setHours(12,0,0,0);return Math.round((t-lundi())/864e5)}
const dateDe=d=>{const x=lundi();x.setDate(x.getDate()+d);return x};
const planW=w=>w===(S.wk||0)?(S.planner||{}):((S.plans&&S.plans[w])||{});
function platDe(d,slot){const w=d>=7?1:0,j=d>=7?d-7:d;if(d<0)return null;const k=j+'-'+slot,id=planW(w)[k];if(id==null||!S.recipes[id])return null;
 const pe=(w===(S.wk||0)?S.plannerPeople:(S.peoples&&S.peoples[w]))||{};return{id,r:S.recipes[id],gens:pe[k]}}
/* les moments, dans l'ordre de la journée : [clé du créneau, fin du moment (h), libellé aujourd'hui, libellé court] */
const MOMENTS=[['8',10.5,'matin','Petit-déjeuner'],['0',14,'midi','Midi'],['9',17,'après-midi','Collation'],['1',22,'soir','Soir'],['3',25,'boisson','Boisson détox'],['4',25,'boisson','Boisson énergisante']];
function momentsDuJour(d){return MOMENTS.map(m=>({m,p:platDe(d,m[0])})).filter(x=>x.p)}
function etiquette(o,j,m){const base=m[2];if(base==='boisson')return m[3];
 if(o===0)return base==='matin'?'Ce matin':base==='midi'?'Ce midi':base==='soir'?'Ce soir':'Cet après-midi';
 return(o===1?'Demain':JOURS[((j%7)+7)%7])+' '+base}
function indexDepart(L,o){if(o!==0||!L.length)return 0;const h=new Date().getHours()+new Date().getMinutes()/60;const i=L.findIndex(x=>x.m[1]>h);return i<0?L.length-1:i}
function grosPlat(L){let k=L.findIndex(x=>x.m[0]==='1');if(k<0)k=L.findIndex(x=>x.m[0]==='0');return k}
function carte(x,i,o,gros,actuel){const p=x.p,src=imgDe(p.r),cl=o===0&&actuel;
 return `<article class="soir7 sl8" data-i="${i}"><button class="soir7-img" data-recipe="${p.id}" aria-label="Voir la recette">${src?`<img src="${src}" alt="">`:`<span class="vide8">${esc(p.r[0]||'🍽️')}</span>`}</button><div class="soir7-b">${gros?`<span class="gros8">${sv(TOQUE,14)} Le gros plat du jour</span>`:''}<h2>${esc(p.r[1])}</h2><p class="muted">${dur(p.r[2])}${p.gens?' · '+p.gens+(p.gens>1?' personnes':' personne'):''}</p>
 <div class="row7">${cl?`<button class="btn7" data-cook="${p.id}">Commencer à cuisiner</button>`:`<button class="btn7" data-recipe="${p.id}">Voir la recette</button>`}<button class="btn7 sec" data-go="planning">Changer</button></div></div></article>`}
function calendrier(){const t=auj(),a=dateDe(t),y=a.getFullYear(),mo=a.getMonth(),n=new Date(y,mo+1,0).getDate(),dec=(new Date(y,mo,1).getDay()+6)%7;
 let g=['L','M','M','J','V','S','D'].map(l=>`<span class="dh8">${l}</span>`).join('')+'<span></span>'.repeat(dec);
 const lun=lundi();
 for(let j=1;j<=n;j++){const dt=new Date(y,mo,j,12),d=Math.round((dt-lun)/864e5),p=d>=0&&d<=13?(platDe(d,'1')||platDe(d,'0')||platDe(d,'8')||platDe(d,'9')):null,src=p?imgDe(p.r):'';
  g+=`<button class="dc8 ${d===t?'auj':''} ${d<t?'pas':''} ${M.sel===d?'sel':''}" data-a8d="${d}"><em>${j}</em>${p?(src?`<img src="${src}" alt="">`:`<i class="pt8">${esc(p.r[0]||'🍽️')}</i>`):'<i class="pl8">+</i>'}</button>`}
 const sel=M.sel==null?t:M.sel,L=momentsDuJour(sel),ds=dateDe(sel);
 const det=`<div class="dd8"><b>${sel===t?'Aujourd’hui, ':''}${JOURS[(ds.getDay()+6)%7].toLowerCase()} ${ds.getDate()} ${MOIS[ds.getMonth()]}</b>${L.length?L.map(x=>`<button class="dr8" data-recipe="${x.p.id}"><span class="im8">${imgDe(x.p.r)?`<img src="${imgDe(x.p.r)}" alt="">`:esc(x.p.r[0]||'🍽️')}</span><span><small>${x.m[3]}</small><br><b>${esc(x.p.r[1])}</b></span></button>`).join('')+(sel>=0&&sel<=MAXOFF&&sel>=t?`<button class="btn7 sec w8" data-a8voir="${sel-t}">Voir ce jour sur l’accueil</button>`:''):'<p class="muted">Rien de prévu ce jour-là.</p>'}</div>`;
 return `<div class="shb8" data-a8close></div><div class="sh8" role="dialog" aria-label="Mon calendrier"><button class="x8" data-a8close aria-label="Fermer">✕</button><h2>${MOIS[mo].charAt(0).toUpperCase()+MOIS[mo].slice(1)} ${y}</h2><div class="mg8">${g}</div>${det}<div class="row7" style="margin-top:14px"><button class="btn7" data-go6="preparer">+ Préparer une semaine</button></div><button class="lien7" data-go="planning" style="margin-top:6px">Voir la semaine en détail</button></div>`}
function home8(){const now=new Date(),h=now.getHours(),t=auj(),o=Math.min(MAXOFF,Math.max(0,M.off)),d=t+o,dt=dateDe(d);
 const jn=JOURS[(dt.getDay()+6)%7],date=`${jn} ${dt.getDate()} ${MOIS[dt.getMonth()]}`;
 const salut=h<5||h>=18?'Bonsoir':'Bonjour',titre=o===0?salut:o===1?'Demain':jn;
 let F=null;try{const fo=root.SRServeur&&SRServeur.reglages().fete_forcee;if(fo&&fo!=='auto'&&fo!=='aucune'&&typeof currentFete==='function')F=currentFete()}catch(e){}
 const L=momentsDuJour(d),gi=grosPlat(L);
 if(M.idx==null||M.idx>=L.length||M.vue!==o)M.idx=indexDepart(L,o);M.vue=o;
 const cur=M.idx;
 let corps;
 if(L.length){corps=`<div class="eh8"><p class="eyebrow7" id="lab8">${esc(etiquette(o,d,L[cur].m))}</p><span class="muted" id="cpt8">${cur+1} / ${L.length}</span></div>
  <div class="cw8"><button class="sa8 hau" data-a8m="-1" aria-label="Moment précédent" ${cur===0?'disabled':''}>${sv('<path d="M6 15l6-6 6 6"/>',22)}</button><button class="sa8 bas" data-a8m="1" aria-label="Moment suivant" ${cur===L.length-1?'disabled':''}>${sv('<path d="M6 9l6 6 6-6"/>',22)}</button>
  <div class="car8" id="car8">${L.map((x,i)=>carte(x,i,o,i===gi,i===cur)).join('')}</div></div>
  <div class="pg8" id="pg8">${L.map((x,i)=>`<i class="${i===cur?'on':''}"></i>`).join('')}</div><p class="hint8">${L.length>1?'↕ les moments de la journée · ':''}← → les autres jours</p>`}
 else corps=(!Object.keys(planW(0)).length&&!Object.keys(planW(1)).length)?
  `<p class="eyebrow7">Cette semaine</p><article class="soir7 vide7"><div class="soir7-b"><h2>Ta semaine n’est pas encore prête</h2><p class="muted">Garde les plats qui te tentent, je range tout et je fais la liste de courses.</p><div class="row7"><button class="btn7" data-go6="preparer">Préparer ma semaine</button></div></div></article>`
  :`<p class="eyebrow7">${o===0?'Aujourd’hui':o===1?'Demain':jn}</p><article class="soir7 vide7"><div class="soir7-b"><h2>Rien de prévu ce jour-là</h2><p class="muted">Ajoute un plat à ta semaine ou prépare-en une nouvelle.</p><div class="row7"><button class="btn7" data-go6="preparer">Préparer une semaine</button><button class="btn7 sec" data-go="planning">La semaine</button></div></div></article>`;
 return `<section class="home7 home8"><header class="hd7"><div><p class="date7">${esc(date.charAt(0).toUpperCase()+date.slice(1))}</p><h1 class="t7">${o===0&&F?esc(F.nom):esc(titre)}</h1>
 <div class="dn8"><button class="ar8" data-a8day="-1" aria-label="Jour précédent" ${o===0?'disabled':''}>‹</button><span>${o===0?'Aujourd’hui':o===1?'Demain':jn}</span><button class="ar8" data-a8day="1" aria-label="Jour suivant" ${o>=MAXOFF?'disabled':''}>›</button></div></div>
 <button class="cal8" data-a8cal aria-label="Mon calendrier"><span class="m8">${MABR[now.getMonth()]}</span><b>${now.getDate()}</b>${Object.keys(planW(0)).length?'<i></i>':''}</button></header>
 ${corps}<div class="plus7z"></div>${M.cal?calendrier():''}</section>`}
const home7prev=root.home;
root.home=function(){let extra='';let base='';try{base=home7prev.apply(this,arguments)}catch(e){console.warn('home7',e)}
 try{const tmp=root.document.createElement('div');tmp.innerHTML=base;const z=tmp.querySelector('.plus7z');if(z&&z.innerHTML.trim())extra=z.innerHTML}catch(e){}
 try{return home8().replace('<div class="plus7z"></div>',extra?`<div class="plus7z">${extra}</div>`:'')}catch(e){console.warn('home8',e);return base}};
/* ---------- menu du bas : toque au centre ---------- */
root.nav=function(){const v=S.view,cur=['home','search','shopping','profile'].includes(v)?v:(v==='swipe'||v==='weekSetup'||v==='prep6'||v==='planning'?'':v==='now'||v==='devine'?'home':v==='health'||v==='pantry'?'profile':'');
 const b=(k,l)=>`<button data-go="${k}" class="${cur===k?'on':''}" aria-label="${l}">${sv(NAV[k])}<span>${l}</span></button>`;
 return `<nav class="nav6 nav7 nav8">${b('home','Accueil')}${b('search','Recettes')}<button class="toque8 toque8-logo" data-a8toque aria-label="Cuisiner"><img src="./assets/icons/toque-logo.png?v=7820" alt="" width="34" height="34"></button>${b('shopping','Courses')}${b('profile','Profil')}</nav>`};
function menuToque(){return `<div class="shb8" data-a8close2></div><div class="sh8 mn8" role="dialog" aria-label="Cuisiner"><button class="x8" data-a8close2 aria-label="Fermer">✕</button><h2>On cuisine quoi ?</h2>
 <button class="mi8 prim" data-go6="preparer"><b>Je prépare ma semaine</b><small>Swipe, planning et courses</small></button>
 <button class="mi8" data-go="now"><b>Avec ce que j’ai au frigo</b><small>Je cuisine maintenant</small></button>
 <button class="mi8" data-dvstart><b>Je ne sais pas quoi manger</b><small>Daily te propose des idées</small></button>
 <button class="mi8" data-u7rapide><b>Rapide, moins de 25 min</b><small>Un plat pour ce soir</small></button>
 <button class="mi8" data-u7mode="prep"><b>Meal prep</b><small>Une séance, des boîtes prêtes</small></button></div>`}
/* ---------- après chaque affichage ---------- */
const render0=root.render;root.render=function(){if(S.view!=='home'){M.off=0;M.idx=null;M.vue=null;M.cal=false;M.sel=null}
 render0.apply(this,arguments);
 try{if(M.menu&&!app.querySelector('.mn8')){const d=root.document.createElement('div');d.className='wrap8';d.innerHTML=menuToque();app.appendChild(d)}}catch(e){}
 try{const c=app.querySelector('#car8');if(c&&M.idx){const hh=c.firstElementChild&&c.firstElementChild.offsetHeight;if(hh)c.scrollTop=M.idx*hh}}catch(e){}};
/* défilement vertical : le moment regardé change le titre, le compteur et les points */
/* 7.31.1 : une seule fois, au premier swipe, on dit honnêtement que Daily apprend (les premiers plats sont un peu au hasard) */
const CLE_AP='sr517_apprend8';
function dejaVu(){try{return localStorage.getItem(CLE_AP)==='1'}catch(e){return true}}
function noteApprend(){if(S.view!=='swipe'||dejaVu()||app.querySelector('.ap8'))return;const h=app.querySelector('.swh7'),bar=app.querySelector('.swbar7'),card=app.querySelector('.swipe-card');const ancre=bar||h||card;if(!ancre)return;
 const d=root.document.createElement('div');d.className='ap8';d.setAttribute('role','note');d.innerHTML='<p><b>Daily apprend tes goûts.</b> Les premiers plats sont un peu au hasard, ça s’affine vite. Réponds franchement : chaque oui et chaque non compte.</p><button type="button" data-a8ap>Compris</button>';ancre.after(d)}
const render1=root.render;root.render=function(){render1.apply(this,arguments);try{noteApprend()}catch(e){}};
app.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-a8ap]');if(!b)return;e.stopPropagation();try{localStorage.setItem(CLE_AP,'1')}catch(x){}const n=b.closest('.ap8');if(n)n.remove()},true);
app.addEventListener('scroll',e=>{const c=e.target;if(!c||c.id!=='car8')return;const hh=c.firstElementChild&&c.firstElementChild.offsetHeight;if(!hh)return;const i=Math.round(c.scrollTop/hh);if(i===M.idx)return;M.idx=i;
 try{const t=auj(),o=M.off,L=momentsDuJour(t+o);if(!L[i])return;const lab=app.querySelector('#lab8'),cpt=app.querySelector('#cpt8');if(lab)lab.textContent=etiquette(o,t+o,L[i].m);if(cpt)cpt.textContent=(i+1)+' / '+L.length;
  app.querySelectorAll('#pg8 i').forEach((x,k)=>x.classList.toggle('on',k===i));
  const hau=app.querySelector('.sa8.hau'),bas=app.querySelector('.sa8.bas');if(hau)hau.disabled=i===0;if(bas)bas.disabled=i===L.length-1;
  app.querySelectorAll('.sl8').forEach((el,k)=>{const b=el.querySelector('.btn7[data-cook],.btn7[data-recipe]');if(b&&b.closest('.row7')){const p=L[k].p;if(o===0&&k===i){b.removeAttribute('data-recipe');b.dataset.cook=p.id;b.textContent='Commencer à cuisiner'}else{b.removeAttribute('data-cook');b.dataset.recipe=p.id;b.textContent='Voir la recette'}}})}catch(x){}
},true);
/* glisser à gauche / à droite : lendemain / veille */
let x0=null,y0=null;
app.addEventListener('pointerdown',e=>{const c=e.target.closest&&e.target.closest('.cw8');if(c){x0=e.clientX;y0=e.clientY}else x0=null},true);
app.addEventListener('pointerup',e=>{if(x0==null)return;const a=e.clientX-x0,b=e.clientY-y0;x0=null;if(Math.abs(a)>60&&Math.abs(a)>Math.abs(b)*1.5)allerJour(M.off+(a<0?1:-1))},true);
app.addEventListener('pointercancel',()=>{x0=null},true);
app.addEventListener('dragstart',e=>{if(e.target.closest&&e.target.closest('.cw8'))e.preventDefault()},true);
function allerJour(n){if(n<0||n>MAXOFF||n===M.off)return;M.off=n;M.idx=null;root.render()}
function bougerMoment(dl){const c=app.querySelector('#car8');if(!c)return;const hh=c.firstElementChild.offsetHeight,i=Math.max(0,Math.min(c.children.length-1,Math.round(c.scrollTop/hh)+dl));c.scrollTo({top:i*hh,behavior:'smooth'})}
/* clics */
app.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('button,[data-a8close],[data-a8close2]');if(!b)return;const D=b.dataset;
 if(D.a8day!==undefined){e.stopPropagation();allerJour(M.off+Number(D.a8day));return}
 if(D.a8m!==undefined){e.stopPropagation();bougerMoment(Number(D.a8m));return}
 if(D.a8cal!==undefined){e.stopPropagation();M.cal=true;M.sel=auj()+M.off;root.render();return}
 if(D.a8close!==undefined){e.stopPropagation();M.cal=false;root.render();return}
 if(D.a8d!==undefined){e.stopPropagation();M.sel=Number(D.a8d);root.render();return}
 if(D.a8voir!==undefined){e.stopPropagation();M.off=Number(D.a8voir);M.idx=null;M.cal=false;root.render();root.scrollTo&&root.scrollTo(0,0);return}
 if(D.a8toque!==undefined){e.stopPropagation();M.menu=true;root.render();return}
 if(D.a8close2!==undefined){e.stopPropagation();M.menu=false;root.render();return}
 if(M.menu&&b.closest('.mn8')){M.menu=false;const w=app.querySelector('.wrap8');if(w)w.remove()}
 if(M.cal&&b.closest('.sh8')&&(D.recipe!==undefined||D.go!==undefined||D.go6!==undefined)){M.cal=false}
},true);
root.SRAccueil8={home8,allerJour,etat:M};
})(window);
