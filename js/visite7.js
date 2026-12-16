/* DeliSwipe — 7.5.0 : LA VISITE DES MENUS AVEC DAILY (demande de Jérémy, 12/12/2026).
   Après le premier parcours (mode choisi, famille, premier plat ou première semaine), le nouvel utilisateur n'est plus lâché sur la page :
   Daily lui montre chaque menu du bas, l'un après l'autre, avec un rond lumineux et le bouton grossi à l'endroit exact du menu.
     1. Accueil    : tu retrouves tout ici.
     2. Recettes   : toutes les recettes (7.5.1, ex-« Découvrir »).
     3. Semaine    : modifie ta semaine.
     4. Courses    : tes courses à faire, et celles de la famille.
     5. Retour à l'Accueil, le menu Profil allumé : remplis « Mes repas » pour que Daily comprenne ta famille, et crée ton compte pour tout enregistrer.
   Une seule fois (localStorage sr517_visite7 + profile.visite7Vu, qui suit le compte). « Passer » à chaque étape. On peut la refaire : Profil → Aide.
   Si ce fichier ne se charge pas, l'app marche comme avant. */
(function(root){
if(typeof state==='undefined'||typeof root.render!=='function')return;
const S=state,doc=root.document,P=()=>S.profile||{},CLE='sr517_visite7';
const PAGES=['home','search','planning','shopping','profile'];
const ETAPES=[
 {vue:'home',menu:'home',pose:'saluer',titre:'Voici l’Accueil',texte:'Ici, tu retrouves tout : ton prochain repas, ta semaine en un coup d’œil et des idées. Je te fais visiter les menus ?'},
 {vue:'search',menu:'search',pose:'pointer',titre:'Recettes',texte:'Toutes les recettes, en photos. Cherche une envie, un ingrédient, et ajoute un plat à ta semaine.'},
 {vue:'planning',menu:'planning',pose:'reflechir',titre:'Semaine',texte:'Ton planning. Change un plat, ajoute un repas, déplace un jour : tu modifies ta semaine quand tu veux.'},
 {vue:'shopping',menu:'shopping',pose:'cuisiner',titre:'Courses',texte:'Tout ce qu’il faut acheter pour tes repas, rangé par rayon. Tu y retrouves aussi les courses de la famille, partagées.'},
 {vue:'home',menu:'profile',pose:'lit',titre:'Et pour finir : ton Profil',texte:'Pour que je comprenne mieux ta famille, remplis <b>Profil → Mes repas</b> : tes goûts, ton matériel, le temps que tu as.'}];
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const connecte=()=>{try{return !!(root.SRAuth&&root.SRAuth.connecte())}catch(e){return false}};
function dejaVue(){let v=null;try{v=localStorage.getItem(CLE)}catch(e){}return v==='vu'||P().visite7Vu===true}
function marquerVue(){try{localStorage.setItem(CLE,'vu')}catch(e){}P().visite7Vu=true;/* la dernière étape invite déjà au profil : pas besoin du panneau « Compléter mon profil » en plus */P().invite7Vu=true;root.save&&root.save()}
/* le premier parcours est fini : un mode a été lancé (parcours 7) et on est revenu sur une page du menu du bas, sans fenêtre ouverte */
function doitLancer(){if(V.etape!=null||dejaVue())return false;const p=P();if(!p.mode7)return false;
 if(!PAGES.includes(S.view)||S.modal!=null||S.cook!=null||S.a7avert!=null)return false;
 /* une autre fenêtre est ouverte (avertissement santé, « un souci ? ») : on attend qu'elle se ferme */
 try{if(doc.querySelector&&doc.querySelector('#avertissement-sante,.avt-fond,.souci7'))return false}catch(e){}return true}
const V={etape:null,minuteur:null};
/* ---------- l'affichage (un calque posé sur la page, hors de #app que render() réécrit) ---------- */
let style=null;
function css(){if(style||!doc.createElement)return;style=doc.createElement('style');style.id='visite7css';style.textContent=`
.v7-fond{position:fixed;inset:0;z-index:10000;pointer-events:auto}
.v7-trou{position:fixed;border-radius:18px;box-shadow:0 0 0 9999px rgba(30,38,34,.62);pointer-events:none;transition:all .35s ease}
.v7-loupe{position:fixed;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:3px;background:#fff;color:var(--bet,#A92F55);font-weight:700;font-size:12px;border-radius:18px;border:3px solid var(--bet,#A92F55);transform:scale(1.35);transform-origin:center bottom;animation:v7pouls 1.4s ease-in-out infinite;transition:left .35s ease,top .35s ease;cursor:pointer}
.v7-loupe svg{width:26px;height:26px}
@keyframes v7pouls{0%,100%{transform:scale(1.35);box-shadow:0 0 0 0 rgba(169,47,85,.5)}50%{transform:scale(1.5);box-shadow:0 0 0 12px rgba(169,47,85,0)}}
.v7-bulle{position:fixed;left:12px;right:12px;margin:0 auto;max-width:440px;background:#fff;border-radius:18px;padding:14px 14px 12px;box-shadow:0 10px 30px rgba(0,0,0,.25);display:grid;grid-template-columns:64px 1fr;gap:10px;align-items:start}
.v7-bulle .daily-fig{width:64px;height:auto;margin:0}
.v7-bulle h2{font-size:1.05rem;margin:0 0 4px}
.v7-bulle p{margin:0 0 6px;font-size:.95rem;line-height:1.35}
.v7-bulle::after{content:"";position:absolute;bottom:-9px;left:var(--v7x,50%);margin-left:-10px;border:10px solid transparent;border-bottom:0;border-top-color:#fff}
.v7-act{grid-column:1/-1;display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:4px}
.v7-act .btn{min-height:44px}
.v7-pts{margin-right:auto;display:flex;gap:5px}
.v7-pts i{width:7px;height:7px;border-radius:50%;background:#D9D2C7}.v7-pts i.on{background:var(--bet,#A92F55)}
.v7-passer{background:none;border:0;color:#5E6B62;text-decoration:underline;min-height:44px;padding:0 6px}
@media (prefers-reduced-motion:reduce){.v7-loupe{animation:none}.v7-trou{transition:none}}`;(doc.head||doc.body).appendChild(style)}
function bouton(menu){try{return doc.querySelector(`nav.nav7 button[data-go="${menu}"]`)||doc.querySelector(`nav button[data-go="${menu}"]`)}catch(e){return null}}
function contenu(i){const e=ETAPES[i],der=i===ETAPES.length-1,fig=typeof root.dailyFig==='function'?root.dailyFig(e.pose):'';
 const pts=`<span class="v7-pts" aria-label="Étape ${i+1} sur ${ETAPES.length}">${ETAPES.map((_,k)=>`<i class="${k===i?'on':''}"></i>`).join('')}</span>`;
 const compte=connecte()?'<p>Tu es connecté : tout est déjà enregistré dans ton compte.</p>':'<p>Et crée ton <b>compte</b> : tout est enregistré, et tu retrouves ta famille, tes goûts et ta semaine à chaque connexion.</p>';
 const act=der?`<div class="v7-act">${pts}<button class="btn" data-v7profil>Remplir Mes repas</button>${connecte()?'':'<button class="btn secondary" data-v7compte>Créer mon compte</button>'}<button class="v7-passer" data-v7fin>Plus tard</button></div>`
  :`<div class="v7-act">${pts}<button class="v7-passer" data-v7passer>Passer la visite</button><button class="btn" data-v7suite>${i===0?'C’est parti →':'Suivant →'}</button></div>`;
 return `<div class="v7-trou" aria-hidden="true"></div><button class="v7-loupe" data-v7suite aria-label="${esc(e.titre)}"></button><div class="v7-bulle" role="dialog" aria-modal="true" aria-labelledby="v7t" aria-live="polite">${fig}<div><h2 id="v7t">${esc(e.titre)}</h2><p>${e.texte}</p>${der?compte:''}</div>${act}</div>`}
function calque(){let c=doc.getElementById('visite7');if(!c){c=doc.createElement('div');c.id='visite7';c.className='v7-fond';doc.body.appendChild(c)}return c}
/* place le rond et la loupe sur le menu, la bulle juste au-dessus */
function placer(){if(V.etape==null)return;const c=doc.getElementById('visite7'),b=bouton(ETAPES[V.etape].menu);if(!c||!c.querySelector)return;
 const trou=c.querySelector('.v7-trou'),loupe=c.querySelector('.v7-loupe'),bulle=c.querySelector('.v7-bulle');if(!trou||!bulle)return;
 if(!b||!b.getBoundingClientRect){trou.style.display='none';if(loupe)loupe.style.display='none';bulle.style.bottom='90px';return}
 const r=b.getBoundingClientRect(),pad=4,W=root.innerWidth||360;
 Object.assign(trou.style,{display:'',left:(r.left-pad)+'px',top:(r.top-pad)+'px',width:(r.width+2*pad)+'px',height:(r.height+2*pad)+'px'});
 if(loupe){loupe.innerHTML=b.innerHTML;const bord=r.left<W*0.15?'left':r.right>W*0.85?'right':'center';Object.assign(loupe.style,{transformOrigin:bord+' bottom',display:'',left:r.left+'px',top:r.top+'px',width:r.width+'px',height:r.height+'px'})}
 const H=root.innerHeight||640;bulle.style.bottom=Math.max(12,H-r.top+r.height*0.6+18)+'px';
 const bl=bulle.getBoundingClientRect?bulle.getBoundingClientRect():{left:12,width:W-24};bulle.style.setProperty('--v7x',Math.min(Math.max(r.left+r.width/2-bl.left,24),bl.width-24)+'px')}
function montrer(i){V.etape=i;const e=ETAPES[i];css();
 if(S.view!==e.vue){S.view=e.vue;S.modal=null;render0();root.scrollTo&&root.scrollTo(0,0)}
 const c=calque();c.innerHTML=contenu(i);
 const go=()=>{placer();try{const f=c.querySelector('[data-v7suite].btn,[data-v7profil]');f&&f.focus&&f.focus({preventScroll:true})}catch(x){}};
 if(root.requestAnimationFrame)root.requestAnimationFrame(()=>root.requestAnimationFrame(go));else go()}
function fermer(){V.etape=null;const c=doc.getElementById('visite7');if(c)c.remove();marquerVue()}
function demarrer(){if(V.minuteur){clearTimeout(V.minuteur);V.minuteur=null}montrer(0)}
root.visite7={demarrer,doitLancer,etape:()=>V.etape,ETAPES,
 refaire(){try{localStorage.removeItem(CLE)}catch(e){}P().visite7Vu=false;demarrer()}};
/* ---------- quand la lancer : juste après render(), une fois le premier parcours fini ---------- */
const render0=root.render;
root.render=function(){const r=render0.apply(this,arguments);
 try{if(V.etape!=null){/* une page redessinée pendant la visite : on garde le calque bien placé */placer()}
  else if(!V.minuteur&&doitLancer()){/* on laisse le temps de lire le petit message (« C'est noté pour ce soir ! ») */V.minuteur=setTimeout(function essai(){if(doitLancer())return V.minuteur=null,demarrer();if(V.etape==null&&!dejaVue()&&P().mode7&&PAGES.includes(S.view))return V.minuteur=setTimeout(essai,1500);V.minuteur=null},2200)}
  ajouterRefaire()}catch(e){console.warn('[visite7]',e)}
 return r};
/* Profil → Aide : « Refaire la visite des menus » */
function ajouterRefaire(){if(S.view!=='profile'||!doc.querySelector)return;const box=doc.querySelector('.prof7');if(!box||box.querySelector('[data-v7refaire]'))return;
 const grp=[...box.querySelectorAll('section.grp7')].find(g=>/Aide/.test((g.querySelector('h2')||{}).textContent||''));const lst=grp&&grp.querySelector('.lst7');if(!lst)return;
 const b=doc.createElement('button');b.className='ligne7';b.dataset.v7refaire='';b.innerHTML='<span>La visite des menus avec Daily</span>';lst.insertBefore(b,lst.firstChild)}
if(root.addEventListener)root.addEventListener('resize',()=>placer());
/* ---------- clics ---------- */
doc.addEventListener('click',ev=>{const b=ev.target&&ev.target.closest&&ev.target.closest('button');const D=b&&b.dataset||{};
 if(D.v7refaire!==undefined){ev.preventDefault();ev.stopImmediatePropagation();root.visite7.refaire();return}
 if(V.etape==null)return;
 /* pendant la visite, le reste de la page ne répond pas (le calque est par-dessus) */
 ev.preventDefault();ev.stopImmediatePropagation();
 if(D.v7suite!==undefined){if(V.etape>=ETAPES.length-1)return;montrer(V.etape+1);return}
 if(D.v7passer!==undefined||D.v7fin!==undefined){fermer();if(S.view!=='home'){S.view='home';render0()}return}
 if(D.v7profil!==undefined||D.v7compte!==undefined){fermer();S.view='profile';S.secOpen=D.v7compte!==undefined?'compte':'gouts';root.render();root.scrollTo&&root.scrollTo(0,0);
  /* on descend jusqu'au réglage ouvert (Mes repas → Mes goûts, ou Connexion) */
  setTimeout(()=>{try{const d=doc.querySelector(`details[data-sec="${S.secOpen}"]`);if(d){d.open=true;d.scrollIntoView({block:'start',behavior:'smooth'})}}catch(x){}},120);return}
},true);
doc.addEventListener('keydown',ev=>{if(V.etape!=null&&ev.key==='Escape'){fermer()}},true);
})(window);
