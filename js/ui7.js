/* DeliSwipe — PRÉSENTATION 7 « carnet de cuisine » (6.5.0), validée le 04/12/2026 sur la maquette.
   - Menu du bas : Accueil · Recettes (7.5.1, ex-« Découvrir » : toutes les recettes en photos) · Semaine · Courses · Profil. « Cuisiner » passe dans l'Accueil.
   - Accueil : la date, « Ce soir » (le plat prévu, en grande photo), la semaine en 7 pastilles, 3 idées.
   - Profil : tout rangé en 4 groupes (Mon compte · Mon foyer · Mes repas · Aide), chaque réglage replié.
   - Le reste (police, cartes, recette, recherche en grille de photos) est dans css/ui7.css.
   Les anciens écrans restent en dessous : si ce fichier ne se charge pas, l'app marche comme avant. */
(function(root){
if(typeof state==='undefined'||typeof root.render!=='function')return;
const S=state,app=root.document.getElementById('app');
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const sv=(d,w=22)=>`<svg viewBox="0 0 24 24" width="${w}" height="${w}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const I={home:'<path d="M4 10l8-6 8 6v9a1 1 0 0 1-1 1h-4v-6h-6v6H5a1 1 0 0 1-1-1z"/>',search:'<rect x="6" y="3" width="12" height="17" rx="2.5"/><path d="M3 6v12M21 6v12"/>',
 planning:'<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/>',shopping:'<path d="M3 4h2l2.2 11h10.6L20 8H6.2"/><circle cx="9" cy="19" r="1.3"/><circle cx="17" cy="19" r="1.3"/>',
 profile:'<circle cx="12" cy="8.5" r="4"/><path d="M4.5 20c1.2-3.8 4.2-5.5 7.5-5.5s6.3 1.7 7.5 5.5"/>',devine:'<path d="M9.5 9a2.5 2.5 0 1 1 3.5 2.3c-.7.3-1 1-1 1.7v.5"/><circle cx="12" cy="17" r=".6"/><circle cx="12" cy="12" r="9"/>',
 frigo:'<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M5 10h14M9 6.5v1.5M9 13v2"/>',rapide:'<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2M10 2h4"/>',chev:'<path d="M9 6l6 6-6 6"/>'};

/* ---------- menu du bas ---------- */
root.nav=function(){const v=S.view,cur=['home','search','planning','shopping','profile'].includes(v)?v:(v==='swipe'||v==='weekSetup'||v==='prep6'?'planning':v==='now'||v==='devine'?'home':v==='health'||v==='pantry'?'profile':'');
 const it=[['home','Accueil'],['search','Recettes'],['planning','Semaine'],['shopping','Courses'],['profile','Profil']];
 return `<nav class="nav6 nav7">${it.map(([k,l])=>`<button data-go="${k}" class="${cur===k?'on':''}" aria-label="${l}">${sv(I[k])}<span>${l}</span></button>`).join('')}</nav>`};

/* ---------- Accueil ---------- */
const JOURS=['Lun','Mar','Mer','Jeu','Ven','Sam','Dim'],LET=['L','M','M','J','V','S','D'];
function lundi(){let s='';try{s=JSON.parse(localStorage.getItem('sr517_weekStart')||'""')}catch(e){}const d=s?new Date(s+'T12:00:00'):(()=>{const t=new Date();t.setHours(12,0,0,0);t.setDate(t.getDate()-((t.getDay()+6)%7));return t})();return d}
function aujourdIdx(){const t=new Date();t.setHours(12,0,0,0);return Math.round((t-lundi())/864e5)}
const plan=()=>S.wk===0||S.wk==null?S.planner||{}:(S.plans&&S.plans[0])||{};
function platDu(d,slot){const id=plan()[d+'-'+slot];return id!=null&&S.recipes[id]?{id,r:S.recipes[id]}:null}
const imgDe=r=>{try{return typeof img==='function'?img(r):''}catch(e){return ''}};
const dur=m=>{m=Number(m)||0;return m>=60?Math.floor(m/60)+' h'+(m%60?' '+String(m%60).padStart(2,'0'):''):m+' min'};
function ceSoir(){const t=aujourdIdx(),h=new Date().getHours(),NOMS=['Lundi','Mardi','Mercredi','Jeudi','Vendredi','Samedi','Dimanche'];
 /* le prochain repas prévu, à partir de maintenant (la semaine préparée peut commencer lundi prochain) */
 for(let d=Math.max(0,t);d<7;d++)for(const s of [0,1]){if(d===t&&s===0&&h>=14)continue;if(d===t&&s===1&&h>=22)continue;const p=platDu(d,s);if(!p)continue;
  const lab=d===t?(s===0?'Ce midi':'Ce soir'):d===t+1?(s===0?'Demain midi':'Demain soir'):NOMS[d]+(s===0?' midi':' soir');return Object.assign(p,{label:lab})}
 return null}
/* 7.6.0 : le mode choisi au départ, rappelé et modifiable depuis l'accueil */
const MODES7=[['soir','Ce soir','une idée pour ce soir'],['semaine','Ma semaine','planifier ta semaine'],['prep','Meal prep','tout préparer en une session']];
function modes7(){const m=(S.profile&&S.profile.mode7)||'semaine',c=MODES7.find(x=>x[0]===m)||MODES7[1];
 return `<div class="mode7"><p class="muted small">Selon ton mode : <b>${c[2]}</b></p><div class="chips" role="group" aria-label="Changer de mode">${MODES7.map(([k,l])=>`<button class="chip ${k===m?'on':''}" data-u7mode="${k}" aria-pressed="${k===m}">${l}</button>`).join('')}</div></div>`}
function home7(){const now=new Date(),h=now.getHours();
 const date=now.toLocaleDateString('fr-BE',{weekday:'long',day:'numeric',month:'long'});
 const salut=h<5||h>=18?'Bonsoir':'Bonjour';
 let F=null;try{const fo=root.SRServeur&&SRServeur.reglages().fete_forcee;if(fo&&fo!=='auto'&&fo!=='aucune'&&typeof currentFete==='function')F=currentFete()}catch(e){}
 const cs=ceSoir(),pl=plan(),t=aujourdIdx();
 const nb=Object.keys(pl).filter(k=>/-(0|1)$/.test(k)).length;
 const carte=cs?`<p class="eyebrow7">${cs.label}</p><article class="soir7"><button class="soir7-img" data-recipe="${cs.id}" aria-label="Voir la recette">${imgDe(cs.r)?`<img src="${imgDe(cs.r)}" alt="">`:''}</button><div class="soir7-b"><h2>${esc(cs.r[1])}</h2><p class="muted">${dur(cs.r[2])}${S.plannerPeople&&S.plannerPeople[Object.keys(pl).find(k=>pl[k]===cs.id)]?' · '+S.plannerPeople[Object.keys(pl).find(k=>pl[k]===cs.id)]+' personnes':''}</p>
  <div class="row7"><button class="btn7" data-cook="${cs.id}">Commencer à cuisiner</button><button class="btn7 sec" data-go="planning">Changer</button></div></div></article>`
  :`<p class="eyebrow7">Cette semaine</p><article class="soir7 vide7"><div class="soir7-b"><h2>Ta semaine n’est pas encore prête</h2><p class="muted">Garde les plats qui te tentent, je range tout et je fais la liste de courses.</p><div class="row7"><button class="btn7" data-go6="preparer">Préparer ma semaine</button></div></div></article>`;
 const jours=JOURS.map((j,d)=>{const p=platDu(d,1)||platDu(d,0),src=p?imgDe(p.r):'';return `<button class="jour7 ${d===t?'auj':''}" data-go="planning" aria-label="${j}${p?' : '+esc(p.r[1]):' : rien de prévu'}"><span>${LET[d]}</span>${p?(src?`<img src="${src}" alt="">`:`<i class="pt7">${esc((p.r[0]||'🍽️'))}</i>`):'<i class="plus7">+</i>'}</button>`}).join('');
 return `<section class="home7"><header class="hd7"><div><p class="date7">${esc(date.charAt(0).toUpperCase()+date.slice(1))}</p><h1 class="t7">${F?esc(F.nom):salut}</h1></div></header>
 ${carte}
 <div class="ent7"><p class="eyebrow7">Ta semaine</p><button class="lien7" data-go="planning">${nb?nb+' repas prévus · Voir':'Voir'}</button></div>
 <div class="sem7">${jours}</div>
 <p class="eyebrow7">Une idée ?</p>
 ${modes7()}
 <div class="idees7"><button class="idee7" data-dvstart><span class="ic bet">${sv(I.devine)}</span><b>Je ne sais pas quoi manger</b></button>
 <button class="idee7" data-go="now"><span class="ic bas">${sv(I.frigo)}</span><b>Avec ce que j’ai au frigo</b></button>
 <button class="idee7" data-u7rapide><span class="ic cit">${sv(I.rapide)}</span><b>Rapide, moins de 25 min</b></button></div>
 <div class="plus7z"></div></section>`}
const home6=root.home;
root.home=function(){let extra='';try{const tmp=root.document.createElement('div');tmp.innerHTML=home6();const sec=tmp.querySelector('.home6')||tmp;
  for(const el of [...sec.children]){if(el.matches('.brand6,.hello6,.actions6'))continue;extra+=el.outerHTML}}catch(e){}
 return home7().replace('<div class="plus7z"></div>',extra?`<div class="plus7z">${extra}</div>`:'')};

/* ---------- Profil rangé en groupes ---------- */
const NETTOIE=t=>String(t||'').replace(/^[\s\u{1F300}-\u{1FAFF}\u{2300}-\u{23FF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}\u{200D}]+/u,'').trim();
function rangerProfil(){if(S.view!=='profile'||app.querySelector('.prof7'))return;
 const kids=[...app.children];const h1=kids.find(e=>e.matches('h1.h6'));if(!h1)return;
 const box=root.document.createElement('div');box.className='prof7';
 const grp=(titre)=>{const g=root.document.createElement('section');g.className='grp7';g.innerHTML=`<h2 class="eyebrow7">${titre}</h2><div class="lst7"></div>`;box.appendChild(g);return g.querySelector('.lst7')};
 const G={compte:grp('Mon compte'),foyer:grp('Mon foyer'),repas:grp('Mes repas'),aide:grp('Aide')};
 /* un bloc (panneau) → un réglage replié, avec le titre de son en-tête */
 const plier=(el,titre,id)=>{const h=el.querySelector('h2,h3');const t=titre||NETTOIE(h?h.textContent:'');if(h&&!titre)h.remove();const d=root.document.createElement('details');d.className='sec6 sec7';d.dataset.sec=id;if(S.secOpen===id)d.open=true;if(id==='fam2'&&!S.secOpen){try{const E=root.SRPartage&&root.SRPartage.etat&&root.SRPartage.etat();const mo=E&&(E.membres||[]).find(m=>m.moi);if(mo&&mo.prenom==='Moi')d.open=true}catch(e){}}d.innerHTML=`<summary>${esc(t)}</summary><div></div>`;d.lastChild.appendChild(el);return d};
 const SECS={foyer:['foyer','Personnes et allergies'],gouts:['repas','Mes goûts'],semaine:['repas','Ma semaine habituelle'],orga:['repas','Mon organisation'],cuisine:['repas','Mon matériel'],modes:['repas','Objectifs et modes']};
 for(const el of kids){
  if(el===h1||el.matches('.top6,nav')){continue}
  if(el.matches('p.muted')&&el.previousElementSibling===h1){el.remove();continue}
  if(el.matches('details.sec6')){const id=el.dataset.sec;const s=el.querySelector('summary');
   if(SECS[id]){s.textContent=SECS[id][1];G[SECS[id][0]].appendChild(el)}else{s.textContent='Tous les réglages (ancienne page)';G.aide.appendChild(el)}continue}
  if(el.matches('.inst6')){if(el.textContent.trim())G.compte.appendChild(plier(el,'Installer l’application','inst'));else el.remove();continue}
  if(el.matches('.compte6')){G.compte.insertBefore(plier(el,'Connexion et synchronisation','compte'),G.compte.firstChild);continue}
  if(el.matches('section.fam')){G.foyer.appendChild(plier(el,'Mes cohabitants','fam'));continue}
  if(el.matches('section.fam2')){G.foyer.appendChild(plier(el,'Cohabitants connectés : ton prénom, code et goûts','fam2'));continue}
  if(el.matches('.hentry')){el.classList.add('ligne7');el.innerHTML=`<span>Santé et tolérances</span><small>facultatif</small>${sv(I.chev,18)}`;G.foyer.appendChild(el);continue}
  if(el.matches('button.act6')&&/tutoriel/i.test(el.textContent)){el.classList.add('ligne7');el.innerHTML=`<span>Le tour de l’app avec Daily</span>${sv(I.chev,18)}`;G.aide.insertBefore(el,G.aide.firstChild);continue}
  if(el.matches('.actions')){for(const b of [...el.querySelectorAll('button')]){b.className='ligne7';const pm=b.matches('[data-go="pantry"]');b.innerHTML=`<span>${pm?'Mon garde-manger':'Refaire la présentation avec Daily'}</span>${sv(I.chev,18)}`;(pm?G.repas:G.aide).appendChild(b)}el.remove();continue}
  G.aide.appendChild(el)}
 for(const k in G)if(!G[k].children.length)G[k].parentNode.remove();
 h1.textContent='Profil';h1.after(box)}


/* ---------- Swipe (6.5.2) : en-tête compact + barre de progression, carte photo, 3 boutons ✕ · ⓘ · ♥ ---------- */
function swipe7(){if(S.view!=='swipe'||S.modal!=null||app.querySelector('.swh7'))return;const card=app.querySelector('.swipe-card');if(!card)return;
 const back=app.querySelector('.swipe-backbar'),ph=app.querySelector('.phase');const p=(S.phases||[])[S.phaseIndex]||{};
 const fait=Number(S.phasePicked)||0,tot=Number(p.count)||0;
 const h=root.document.createElement('div');h.className='swh7';
 h.innerHTML=`<button class="swb7" data-swipeback aria-label="Retour">${sv('<path d="M15 5l-7 7 7 7"/>',20)}</button><div class="swt7"><h1>${esc(NETTOIE(p.label||'Tes repas'))}</h1><p class="muted">${tot?`${fait} sur ${tot} gardé${fait>1?'s':''}`:''}</p></div>`;
 const bar=root.document.createElement('div');bar.className='bar7 swbar7';bar.innerHTML=`<i style="width:${tot?Math.min(100,Math.round(fait/tot*100)):0}%"></i>`;
 (back||ph||card).before(h);h.after(bar);if(back)back.remove();if(ph)ph.remove();
 card.classList.add('sw7');
 card.querySelectorAll('.meta6 span').forEach(x=>{x.textContent=NETTOIE(x.textContent)});
 const act=app.querySelector('.swipe-actions'),ex=app.querySelector('.swipe-extra');const vr=ex&&ex.querySelector('[data-recipe]');
 if(act){act.classList.add('swa7');act.innerHTML=`<button class="swr7 non" data-swipe="no" aria-label="Pas pour moi">${sv('<path d="M6 6l12 12M18 6L6 18"/>',26)}</button>`+
  (vr?`<button class="swr7 info" data-recipe="${vr.dataset.recipe}" aria-label="Voir la recette">${sv('<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>',22)}</button>`:'')+
  `<button class="swr7 oui" data-swipe="yes" aria-label="Je garde">${sv('<path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z"/>',28)}</button>`}
 if(ex){if(vr)vr.remove();ex.classList.add('swx7');ex.querySelectorAll('.chip').forEach(c=>{c.className='lien7';c.textContent=NETTOIE(c.textContent)})}
 const rep=app.querySelector('.rep-row');if(rep)rep.classList.add('rep7')}


/* ---------- Préparer ma semaine (6.5.6) : les soirs par défaut ; midis, desserts et soupes en option, juste avant de swiper ---------- */
function options7(){if(S.view!=='weekSetup'||app.querySelector('.opt7'))return;const ok=app.querySelector('[data-envok]');if(!ok)return;const w=S.week||{};
 const c=(k,l,on)=>`<button class="chip ${on?'on':''}" data-u7opt="${k}" aria-pressed="${on}">${on?'✓ ':'+ '}${l}</button>`;
 const d=root.document.createElement('div');d.className='opt7 panel';
 d.innerHTML=`<p class="eyebrow7" style="margin:0 0 8px">Cette semaine, je prépare</p><div class="chips">${c('eve','Les soirs',(w.eveMeals||0)>0)}${c('mid','Les midis',(w.midMeals||0)>0)}${c('pdj','Les petits-déj',(w.petitdej||0)>0)}${c('col','Des collations',(w.collations||0)>0)}${c('ent','Des entrées',(w.entrees||0)>0)}${c('des','Des desserts',(w.desserts||0)>0)}${c('pot','Des soupes',(w.potage||0)>0)}</div>`;
 const h=app.querySelector('h1,h2');(h&&h.parentNode===ok.closest('section,div')?h:ok.closest('section')||ok.parentNode).before(d)}
app.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-u7opt]');if(!b)return;e.stopPropagation();const w=S.week,k=b.dataset.u7opt,p=(S.profile&&S.profile.people)||2;
 if(k==='eve'){w.eveMeals=w.eveMeals>0?0:5;w.eveOn=w.eveMeals>0;w.evePeople=w.evePeople||p}
 if(k==='mid'){w.midMeals=w.midMeals>0?0:5;w.midOn=w.midMeals>0;w.midPeople=w.midPeople||p}
 if(k==='des')w.desserts=w.desserts>0?0:3;
 if(k==='ent')w.entrees=w.entrees>0?0:3;
 if(k==='pdj')w.petitdej=w.petitdej>0?0:7;
 if(k==='col')w.collations=w.collations>0?0:5;
 if(k==='pot')w.potage=w.potage>0?0:2;
 if(!(w.eveMeals>0)&&!(w.midMeals>0)){w.eveMeals=5;w.eveOn=true}
 const o=app.querySelector('.opt7');if(o)o.remove();options7()},true);

/* ---------- après chaque affichage ---------- */
const TITRES={search:'Recettes',shopping:'Courses',planning:'Ta semaine'};
const render0=root.render;root.render=function(){render0.apply(this,arguments);try{rangerProfil()}catch(e){console.warn('profil7',e)}try{swipe7()}catch(e){console.warn('swipe7',e)}try{options7()}catch(e){}
 try{const h=app.querySelector('h1');if(h&&S.modal==null&&S.cook==null){if(TITRES[S.view])h.textContent=TITRES[S.view];else if(!h.closest('.home7'))h.textContent=NETTOIE(h.textContent)}}catch(e){}
 try{if(S.view==='shopping'&&!app.querySelector('.prog7')){const tot=app.querySelectorAll('.shop-row input[type=checkbox]').length,ok=app.querySelectorAll('.shop-row input[type=checkbox]:checked').length;const h=app.querySelector('h1');
  app.querySelectorAll('#app > p.muted').forEach(x=>{if(/Quantités regroupées/.test(x.textContent))x.remove()});app.querySelectorAll('.shop-rayon h2').forEach(x=>{x.textContent=NETTOIE(x.textContent)});if(h&&tot&&!app.querySelector('.partage6 .shop-row')){const p=root.document.createElement('div');p.className='prog7';p.innerHTML=`<p class="muted">${ok} sur ${tot} dans le caddie</p><div class="bar7"><i style="width:${Math.round(ok/tot*100)}%"></i></div>`;(app.querySelector('.partage-onglets')||h).after(p)}}}catch(e){}};
/* actions */
app.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('button');if(!b)return;
 if(b.dataset.u7mode!==undefined){e.stopPropagation();const k=b.dataset.u7mode;if(k==='soir'){S.profile.mode7='soir';root.save&&root.save();S.view='accueil7';S.a7={step:'soir',mode:'soir',via:null,edit:null};root.render();root.scrollTo&&root.scrollTo(0,0);return}if(typeof root.lancerMode7==='function'){root.lancerMode7(k);return}S.profile.mode7=k;root.save&&root.save();root.render();return}
 if(b.dataset.u7rapide!==undefined){e.stopPropagation();try{if(typeof root.soirRapide7==='function'&&root.soirRapide7())return}catch(x){console.warn('rapide7',x)}S.view='search';S.search=S.search||{};S.search.time=25;S.search.type='meal';S.search.q='';root.render();root.scrollTo&&root.scrollTo(0,0);return}
 if(b.dataset.go==='search'&&b.closest('.nav7')&&S.search){S.search.time=90}
},true);
root.SRUI7={home7,rangerProfil};
})(window);
