/* DeliSwipe — PLATS FAITS ET CADDIE (7.14.0, demande de Jérémy du 13/12/2026).
   1) Menu de la semaine : un plat marqué « Je l'ai cuisiné » (fiche, fin du mode cuisine, ou nouveau bouton
      « Je l'ai fait » sur la ligne du menu) devient grisé avec « ✓ Fait ». « Pas encore fait » l'enlève.
      La marque est rangée par date réelle du créneau + créneau + titre (localStorage sr517_faits7) :
      la semaine suivante repart à zéro, un plat changé n'est plus marqué.
   2) Courses : toucher la case met l'article dans « Dans le caddie », en bas de la liste, grisé et barré.
      Il reste visible ; toucher à nouveau la case le remet dans la liste. Avant, rien ne bougeait au moment
      du toucher, puis tout apparaissait barré au milieu de la liste.
   3) Courses : bouton « 🗑️ Vider ma liste » (demande de Jérémy, 13/12), avec confirmation et « Annuler ».
      La liste se calcule à partir du planning : vider retient ce qui était demandé à ce moment (sr517_vide7) et ne
      montre plus que ce qui s'ajoute ensuite (un plat ajouté à la semaine revient dans la liste). Une nouvelle
      semaine (weekStart différent) repart d'une liste complète.
   Chargé en dernier : il enveloppe render() et décore l'écran déjà construit (aucun autre fichier n'est modifié). */
(function(root){
 if(typeof state==='undefined'||typeof root.render!=='function')return;
 const S=state,doc=root.document,app=doc.getElementById('app'),CLE=K+'faits7';
 const lire=()=>{try{return JSON.parse(localStorage.getItem(CLE))||{}}catch(e){return {}}};
 const ecrire=m=>{try{const e=Object.entries(m).sort((a,b)=>a[0]<b[0]?1:-1).slice(0,300);localStorage.setItem(CLE,JSON.stringify(Object.fromEntries(e)))}catch(e){}};
 const iso=d=>d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
 /* même calcul que lundi()/dateDe() de ui6.js */
 function lundi(){let s=load('weekStart','');if(!s){const t=new Date();t.setHours(12);t.setDate(t.getDate()-(t.getDay()+6)%7);return t}return new Date(s+'T12:00:00')}
 function dateCle(key){const x=lundi();x.setDate(x.getDate()+(S.wk||0)*7+Number(String(key).split('-')[0]));return x}
 function marque(key){const id=S.planner[key],r=id==null?null:S.recipes[id];if(!r)return null;const suf=String(key).split('-').slice(1).join('-');return iso(dateCle(key))+'|'+suf+'|'+r[1]}
 function fait(key){const m=marque(key);return !!(m&&lire()[m])}
 function poser(key,v){const m=marque(key);if(!m)return;const L=lire();if(v)L[m]=1;else delete L[m];ecrire(L)}
 /* plat cuisiné depuis la fiche (sans créneau connu) : le créneau de ce plat le plus proche d'aujourd'hui, pas encore fait */
 function creneauDe(id){const auj=new Date();auj.setHours(12,0,0,0);
  const c=Object.keys(S.planner).filter(k=>Number(S.planner[k])===Number(id)&&!fait(k)).map(k=>({k,t:dateCle(k)-auj}));
  if(!c.length)return null;const passe=c.filter(x=>x.t<=0).sort((a,b)=>b.t-a.t);return (passe[0]||c.sort((a,b)=>a.t-b.t)[0]).k}
 root.platFait7={fait,poser,creneauDe};

 let retour=null;
 doc.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('button');if(!b||!b.dataset)return;const D=b.dataset;
  try{
   if(D.fait7off!==undefined){e.preventDefault();e.stopImmediatePropagation();poser(D.fait7off,false);toast('C’est noté : pas encore fait');root.render();return}
   if(D.cooked!==undefined){const k=D.fait7!==undefined?D.fait7:creneauDe(D.cooked);if(k){poser(k,true);if(D.fait7!==undefined)retour={view:S.view}}return}
   if(D.cooknext!==undefined&&S.cook!=null){const r=S.recipes[S.cook];if(r&&typeof steps==='function'&&S.cookStep>=steps(r).length-1){const k=S.cookKey&&S.planner[S.cookKey]!=null?S.cookKey:creneauDe(S.cook);if(k)poser(k,true)}}
  }catch(er){console.warn('[fait7]',er)}},true);

 const r0=root.render;
 root.render=function(){
  if(retour&&S.view==='home'&&S.cook==null){S.view=retour.view;retour=null;setTimeout(()=>toast('Bravo 🎉 Ce plat est marqué fait dans ta semaine'),60)}
  const out=r0.apply(this,arguments);
  try{decorer()}catch(e){console.warn('[fait7]',e)}
  return out};

 const chip=(key)=>{const id=S.planner[key];return fait(key)?`<button class="chip fait7-chip" data-fait7off="${key}">↩️ Pas encore fait</button>`:`<button class="chip fait7-chip" data-cooked="${id}" data-fait7="${key}">✅ Je l’ai fait</button>`};
 function decorer(){
  if(!app)return;
  if(S.view==='planning'){
   /* menu du jour (ui6) */
   for(const m of app.querySelectorAll('.meal6')){const bt=m.querySelector('[data-row6]');if(!bt)continue;const key=bt.dataset.row6,ok=fait(key);
    m.classList.toggle('fait7',ok);
    const txt=m.querySelector('.meal6-txt small');if(txt&&ok&&!txt.querySelector('.fait7-b'))txt.insertAdjacentHTML('beforeend',' <span class="fait7-b">✓ Fait</span>');
    const ch=m.querySelector('.meal6-more .chips');if(ch&&!ch.querySelector('.fait7-chip'))ch.insertAdjacentHTML('afterbegin',chip(key))}
   /* vue complète de la semaine (planning d'origine) */
   for(const c of app.querySelectorAll('.plan-card')){const bt=c.querySelector('[data-change]');if(!bt)continue;const key=bt.dataset.change,ok=fait(key);
    c.classList.toggle('fait7',ok);
    const h=c.querySelector('h3');if(h&&ok&&!c.querySelector('.fait7-b'))h.insertAdjacentHTML('afterend','<span class="fait7-b">✓ Fait</span>');
    const a=c.querySelector('.actions');if(a&&!a.querySelector('.fait7-chip'))a.insertAdjacentHTML('afterbegin',chip(key))}
  }
  if(S.view==='home'){ /* les 7 vignettes « Ta semaine » de l'accueil : soir sinon midi, comme ui7 */
   app.querySelectorAll('.sem7 .jour7').forEach((j,d)=>{const key=S.planner[d+'-1']!=null?d+'-1':d+'-0';j.classList.toggle('fait7',S.planner[key]!=null&&fait(key))})}
  if(S.view==='shopping'&&!app.querySelector('.partage6')){caddie();boutonVider()}
 }

 /* ---------- Courses : les articles cochés descendent dans « Dans le caddie » ---------- */
 function caddie(){
  const rayons=[...app.querySelectorAll('.shop-rayon')].filter(s=>!s.classList.contains('partage6')&&!s.classList.contains('shop-caddie7'));if(!rayons.length)return;
  const faits=rayons.flatMap(s=>[...s.querySelectorAll('.shop-row.done')]);
  const reste=rayons.reduce((n,s)=>n+s.querySelectorAll('.shop-row:not(.done)').length,0);
  if(faits.length){const box=doc.createElement('section');box.className='panel shop-rayon shop-caddie7';
   box.innerHTML=`<h2>✅ Dans le caddie (${faits.length})</h2><p class="muted small">Touche la case pour remettre un article dans la liste.</p>`;
   for(const r of faits)box.appendChild(r);
   rayons[rayons.length-1].after(box);
   for(const s of rayons)if(!s.querySelector('.shop-row'))s.remove();
   if(!reste){const ok=doc.createElement('div');ok.className='tip fait7-fini';ok.innerHTML='🎉 <b>Tout est dans le caddie !</b> Bonnes courses.';box.before(ok)}}
 }

 /* ---------- Vider ma liste ---------- */
 const CV=K+'vide7',ws=()=>localStorage.getItem(K+'weekStart')||'';
 const lireV=()=>{try{const v=JSON.parse(localStorage.getItem(CV));return v&&v.ws===ws()?v:null}catch(e){return null}};
 const ecrireV=v=>{try{v?localStorage.setItem(CV,JSON.stringify(v)):localStorage.removeItem(CV)}catch(e){}};
 if(typeof root.shopRows==='function'){const sr0=root.shopRows;
  root.shopRows=function(){const L=sr0.apply(this,arguments),v=lireV();if(!v)return L;let ch=false;const out=[];
   for(const x of L){const b=v.q[x.key]||0;if(!b){out.push(x);continue}const reste=Math.round((Number(x.qty)-b)*1000)/1000;
    if(reste>0)out.push({...x,qty:reste,deja:false,hint:''})}
   /* ce qui a baissé (plat retiré) : le repère baisse aussi, pour qu'un plat remis plus tard revienne bien */
   const cur=new Map(L.map(x=>[x.key,Number(x.qty)]));for(const k of Object.keys(v.q)){const c=cur.get(k)||0;if(c<v.q[k]){if(c>0)v.q[k]=c;else delete v.q[k];ch=true}}
   if(ch)ecrireV(v);return out}}
 let videAsk=false,annul=null;
 function vider(){const L=sr0rows();const v={ws:ws(),q:{}};for(const x of L)v.q[x.key]=Number(x.qty)||0;
  annul={vide:localStorage.getItem(CV),shop:JSON.stringify(S.shopping)};
  ecrireV(v);S.shopping.checked={};S.shopping.manual=[];save()}
 function sr0rows(){const v=localStorage.getItem(CV);localStorage.removeItem(CV);try{return root.shopRows()}finally{if(v)localStorage.setItem(CV,v)}}
 doc.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('button');if(!b||!b.dataset)return;const D=b.dataset;
  if(D.vide7==='ask'){videAsk=true}else if(D.vide7==='non'){videAsk=false}
  else if(D.vide7==='oui'){vider();videAsk=false;toast('Ta liste est vide')}
  else if(D.vide7==='annuler'&&annul){if(annul.vide)localStorage.setItem(CV,annul.vide);else localStorage.removeItem(CV);S.shopping=JSON.parse(annul.shop);annul=null;save();toast('Ta liste est revenue')}
  else{if(S.view!=='shopping')annul=null;return}
  e.preventDefault();e.stopImmediatePropagation();root.render()},true);
 function boutonVider(){
  const act=[...app.querySelectorAll('section.panel .actions')].find(a=>a.querySelector('[data-addshop]'));
  const plein=app.querySelectorAll('.shop-row,.shop-pl').length>0;
  if(act&&plein&&!act.querySelector('[data-vide7]'))act.insertAdjacentHTML('beforeend',videAsk?`<div class="vide7-ask"><b>Vider toute la liste ?</b> Les articles cochés et ceux ajoutés à la main partent aussi.<div class="actions"><button class="btn" data-vide7="oui">Oui, vider</button><button class="btn secondary" data-vide7="non">Non</button></div></div>`:`<button class="btn secondary" data-vide7="ask">🗑️ Vider ma liste</button>`);
  if(!plein&&!app.querySelector('.vide7-tip')){const t=doc.createElement('div');t.className='tip vide7-tip';t.innerHTML=`🧺 <b>Ta liste est vide.</b> Si tu ajoutes un plat à ta semaine, ses ingrédients reviendront ici.${annul?' <button class="chip" data-vide7="annuler">↩️ Annuler</button>':''}`;const h=app.querySelector('.partage-onglets')||app.querySelector('.prog7')||app.querySelector('h1');if(h)h.after(t)}
  /* le budget est calculé sur toute la semaine : après « Vider », il ne correspond plus à la liste */
  if(lireV())app.querySelectorAll('p.prix').forEach(x=>{if(/Budget à prévoir/.test(x.textContent))x.remove()})
 }
 let attente=null;
 if(app)app.addEventListener('change',e=>{const t=e.target;if(!t||!t.dataset||t.dataset.check===undefined||S.view!=='shopping')return;
  const row=t.closest('.shop-row');if(row)row.classList.toggle('done',t.checked); /* tout de suite : barré et grisé */
  clearTimeout(attente);attente=setTimeout(()=>{const y=root.scrollY;root.render();try{root.scrollTo(0,y)}catch(er){}},500)});

 const st=doc.createElement('style');st.textContent=`
.meal6.fait7 .meal6-main,.plan-card.fait7{opacity:.5;filter:grayscale(1)}
.meal6.fait7 .meal6-txt b,.plan-card.fait7 h3{text-decoration:line-through}
.fait7-b{display:inline-block;margin-left:.3rem;padding:0 .45rem;border-radius:999px;background:#E3E7DF;color:#3F5B3A;font-weight:700;font-size:.78em;text-decoration:none;filter:none}
.jour7.fait7 img,.jour7.fait7 .pt7{opacity:.4;filter:grayscale(1)}
.shop-row{transition:opacity .25s}
.shop-caddie7{background:#F3F1EC}
.shop-caddie7 .shop-row{opacity:.6}
.shop-caddie7 .shop-row input:not([type=checkbox]){text-decoration:line-through;color:#8A8F86}
.fait7-fini{margin:.6rem 0}
.vide7-ask{flex-basis:100%;margin-top:.4rem}
.vide7-tip{margin:.6rem 0}`;
 (doc.head||doc.body).appendChild(st);
 if(S.view==='planning'||S.view==='shopping'||S.view==='home')try{decorer()}catch(e){}
})(typeof window!=='undefined'?window:globalThis);
