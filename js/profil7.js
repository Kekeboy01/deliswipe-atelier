/* DeliSwipe — PROFIL RANGÉ (7.12.0, demande de Jérémy du 13/12/2026 : « fais le ménage dans Profil, plus simple, plus lisible »).
   Rien n'est supprimé : chaque réglage garde son contenu et son fonctionnement. On ne fait que ranger et renommer,
   après que tous les modules ont posé leurs lignes (ce fichier est chargé en dernier).
   5 groupes, 5 lignes au plus chacun : Mon foyer · Mes goûts · Ma semaine · Mon compte · Aide.
   Les 3 visites guidées sont réunies dans une seule ligne « Visites guidées avec Daily ». */
(function(root){
if(typeof state==='undefined'||typeof root.render!=='function')return;
const S=state,doc=root.document,app=doc.getElementById('app');
const chev='<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>';
/* [groupe, sélecteur, nouveau libellé (null = garder)] dans l'ordre d'affichage */
const PLAN=[
 ['Mon foyer',[['details[data-sec="foyer"]','Personnes, allergies et régime'],['details[data-sec="fam"]','Les goûts de chaque personne'],['details[data-sec="fam2"]','Cohabitants connectés : code et goûts partagés'],['[data-go="health"]',null]]],
 ['Mes goûts',[['details[data-sec="gouts"]','J’aime, je n’aime pas'],['details[data-sec="compris"]','Ce que Daily a appris de mes goûts'],['details[data-sec="favoris"]','Mes favoris'],['details[data-sec="jeu7"]','Entraîne Daily (jeu)']]],
 ['Ma semaine',[['details[data-sec="semaine"]','Ma semaine habituelle'],['details[data-sec="orga"]','Temps de cuisine et meal prep'],['details[data-sec="cuisine"]','Mon matériel'],['details[data-sec="modes"]','Objectifs et modes'],['[data-go="pantry"]','Mon garde-manger']]],
 ['Mon compte',[['details[data-sec="compte"]',null],['details[data-sec="notifs"]',null],['details[data-sec="inst"]',null],['[data-inviter]','Inviter un proche'],['@stats','Statistiques anonymes']]],
 ['Aide',[['[data-souci]','Un souci, une idée ? Dis-le à Daily'],['@visites',null]]],
 /* 7.12.0 (Jérémy : « ceux qui ne servent pas, laisse-les en mode caché ») : doublons et ancienne page, repliés sous « Réglages cachés » */
 ['Réglages cachés',[['details[data-sec="predit"]','Les paris de Daily sur mes goûts (doublon de « appris »)'],['@ancienne','Tous les réglages (ancienne page)']]]];
const CACHE='Réglages cachés';
/* Jérémy : ils ne se réactivent QUE depuis la page admin (Réglages → Fonctions → « Réglages cachés du Profil »), pour tout le monde.
   Par défaut (rien de réglé) : cachés. */
const montrerCaches=()=>{try{const v=((root.SRServeur&&root.SRServeur.reglages()||{}).modules_beta||{}).reglages_caches;return v!=null&&v!==false&&v!=='off'}catch(e){return false}};
const NETTOIE=t=>String(t||'').replace(/^[\s\u{1F300}-\u{1FAFF}\u{2300}-\u{23FF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{FE0F}\u{200D}]+/u,'').trim();
function tous(box,sel){
 if(sel==='@stats')return [...box.querySelectorAll('details')].filter(d=>/Statistiques anonymes/.test((d.querySelector(':scope > summary')||{}).textContent||''));
 if(sel==='@ancienne')return [...box.querySelectorAll('details')].filter(d=>/ancienne page/.test((d.querySelector(':scope > summary')||{}).textContent||''));
 if(sel==='@visites'){/* les 3 visites guidées → une seule ligne repliée */
  let d=box.querySelector('details[data-sec="visites7"]');const L=['[data-v7refaire]','[data-tuto]','[data-dailyagain]'].flatMap(x=>[...box.querySelectorAll('.lst7 > '+x)]);
  if(!d&&!L.length)return [];
  if(!d){d=doc.createElement('details');d.className='sec6 sec7';d.dataset.sec='visites7';if(S.secOpen==='visites7')d.open=true;d.innerHTML='<summary>Visites guidées avec Daily</summary><div class="visites7"></div>'}
  const noms={v7refaire:'La visite des menus',tuto:'Le tour de l’app',dailyagain:'Refaire la présentation (choix du mode)'},c=d.lastChild;
  for(const b of L){const k=Object.keys(noms).find(k=>b.dataset[k]!==undefined);if(c.querySelector('[data-'+k.replace(/[A-Z]/g,m=>'-'+m.toLowerCase())+']')){b.remove();continue}b.className='ligne7';b.innerHTML=`<span>${noms[k]}</span>${chev}`;c.appendChild(b)}
  return [d]}
 return [...box.querySelectorAll('.lst7 > '+sel)]}
function renommer(el,t){if(!t||!el)return;const s=el.querySelector(':scope > summary');if(s){if(s.textContent!==t)s.textContent=t;return}const sp=el.querySelector('span');if(sp){if(sp.textContent!==t)sp.textContent=t}else if(el.textContent!==t)el.textContent=t}
let occupe=false;
function ranger(){if(S.view!=='profile'||occupe)return;const box=app.querySelector('.prof7');if(!box)return;occupe=true;try{
 /* les groupes du plan (créés une fois, retrouvés ensuite) */
 if(!box.classList.contains('prof7r')){box.classList.add('prof7r');for(const [titre] of PLAN){const g=doc.createElement('section');g.className='grp7 grp7r';g.dataset.g7=titre;g.innerHTML=`<h2 class="eyebrow7">${titre}</h2><div class="lst7"></div>`;box.insertBefore(g,box.firstChild&&box.querySelector(':scope > .grp7:not(.grp7r)'))}}
 for(const [titre,lignes] of PLAN){const l=box.querySelector(`.grp7r[data-g7="${titre}"] .lst7`);const rang=[];
  for(const [sel,t] of lignes){const L=tous(box,sel);if(!L.length)continue;
   /* un module qui repose sa ligne : on garde celle qui est déjà rangée (ou la 1re) */
   const garde=L.find(x=>x.parentNode===l)||L[0];for(const x of L)if(x!==garde)x.remove();
   renommer(garde,t);if(sel==='[data-souci]'){const sm=garde.querySelector('small');if(sm)sm.remove()}rang.push(garde)}
  /* 7.29.2 : on ne déplace les lignes que si elles ne sont pas déjà rangées (sinon chaque rangement relançait l'observateur en boucle et l'écran perdait le focus du champ en cours de saisie) */
  const n=l.children.length;if(!rang.every((x,k)=>l.children[n-rang.length+k]===x))for(const x of rang)l.appendChild(x)}
 /* anciens groupes : ce qui n'est pas prévu va dans Aide (jamais perdu), puis ils disparaissent */
 const aide=box.querySelector('.grp7r[data-g7="Aide"] .lst7');
 for(const g of box.querySelectorAll(':scope > .grp7:not(.grp7r)')){for(const el of [...g.querySelectorAll('.lst7 > *')]){const s=el.querySelector(':scope > summary')||el.querySelector('span');if(s)s.textContent=NETTOIE(s.textContent);aide.insertBefore(el,aide.lastElementChild)}g.remove()}
 for(const g of box.querySelectorAll('.grp7r'))g.hidden=!g.querySelector('.lst7').children.length||(g.dataset.g7===CACHE&&!montrerCaches());

 }finally{occupe=false}}
const r0=root.render;root.render=function(){const out=r0.apply(this,arguments);try{ranger()}catch(e){console.warn('[profil7]',e)}return out};
/* des modules posent leur ligne un peu plus tard : on range à nouveau (sans boucle : ranger ne fait rien s'il est déjà en cours) */
let prevu=0;try{new MutationObserver(()=>{if(S.view!=='profile'||occupe||prevu)return;prevu=setTimeout(()=>{prevu=0;try{ranger()}catch(e){}},0)}).observe(app,{childList:true,subtree:true})}catch(e){}
root.document.addEventListener('toggle',e=>{const d=e.target;if(d&&d.dataset&&d.dataset.sec==='visites7')S.secOpen=d.open?'visites7':null},true);
root.SRProfil7={ranger,PLAN};
})(window);
