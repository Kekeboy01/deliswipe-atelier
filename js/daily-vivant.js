/* DeliSwipe — DAILY VIVANT (7.8.0, demande de Jérémy du 13/12/2026, prototype validé).
   Le bouton flottant « Parler à Daily » devient Daily lui-même : il dépasse du bas de l'écran (tête et toque),
   juste au-dessus de la barre de navigation, et fait quelque chose qui va avec la page :
   accueil = cuillère, recettes/swipe = goûte la sauce, semaine = coche le calendrier, courses = panier,
   profil = main à l'oreille (il écoute), frigo/idée rapide = regarde dans le frigo.
   1er toucher (ou survol à la souris) : il se redresse, « Tu me parles ? ». 2e toucher : l'assistant actuel s'ouvre (inchangé).
   Pendant le swipe : petite pastille pour ne pas gêner. « Réduire les animations » du téléphone respecté.
   Le contenu garde un espace libre en bas (padding) pour que Daily ne recouvre jamais un bouton en fin de page. */
(function(root){
if(typeof state==='undefined'||typeof root.render!=='function')return;
const S=state,doc=root.document;
const IMG='./assets/daily/master/daily-master.png';
const sv=(d,c)=>`<svg viewBox="0 0 24 24" width="26" height="26" fill="none" stroke="${c}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${d}</svg>`;
const PAGES={
 accueil:{acc:sv('<path d="M12 2v6M9 3v4M15 3v4M7.5 9h9M12 9v13"/>','#A92F55'),bulle:'Coucou ! On cuisine quoi ?'},
 recettes:{acc:sv('<ellipse cx="9" cy="16" rx="7" ry="3"/><path d="M14 13l8-9"/><path d="M5 15.5c2 1 6 1 8 0" stroke="#E5C94D"/>','#A92F55'),bulle:'Je goûte la sauce…'},
 semaine:{acc:sv('<rect x="3" y="4" width="18" height="17" rx="2" fill="#fff"/><path d="M3 9h18M7 13l2 2 3-3M14 14h4"/>','#2F7054'),bulle:'Je coche les jours !'},
 courses:{acc:sv('<path d="M3 8h18l-2 12H5z" fill="#fff"/><path d="M8 8l4-5 4 5M9 13l2 2 4-4"/>','#2F7054'),bulle:'Je fais la liste'},
 profil:{acc:sv('<path d="M8 9a4 4 0 1 1 7 3c-1 1-2 2-2 4a3 3 0 0 1-5 1M17 5a7 7 0 0 1 2 6M20 3a10 10 0 0 1 2 9"/>','#A92F55'),bulle:'Je t’écoute'},
 frigo:{acc:sv('<rect x="5" y="2" width="14" height="20" rx="2" fill="#fff"/><path d="M5 9h14M8 5v2M8 12v3"/><circle cx="12" cy="15" r="2.4" fill="#E5C94D" stroke="none"/>','#2F7054'),bulle:'Voyons le frigo…'}};
function page(){const v=S.view;if(S.modal!=null)return 'recettes';
 if(v==='home'||v==='accueil7')return 'accueil';if(v==='swipe'||v==='replaceSwipe'||v==='search')return 'recettes';
 if(v==='planning'||v==='weekSetup'||v==='prep'||v==='prep6')return 'semaine';if(v==='shopping'||v==='pantry')return 'courses';
 if(v==='profile')return 'profil';if(v==='now'||v==='nowCheck')return 'frigo';return 'accueil'}
let leve=false,timer=null,derniere='';
function relacher(){leve=false;const f=doc.querySelector('.dl-fab');if(f)f.classList.remove('dv7-leve')}
function habiller(){const f=doc.querySelector('.dl-fab');if(!f)return;
 const p=page(),P=PAGES[p],pastille=S.view==='swipe'||S.view==='replaceSwipe';
 if(!f.classList.contains('dv7')){f.classList.add('dv7');f.innerHTML=`<span class="dv7-cadre"><img class="dv7-img" src="${IMG}" alt="" width="84" height="104"></span><span class="dv7-acc"></span><span class="dv7-bulle" aria-hidden="true"></span>`}
 {const im=f.querySelector('.dv7-img'),ts=root.dailyTenueSrc&&root.dailyTenueSrc(pastille),src=ts||IMG;if(im&&im.getAttribute('src')!==src){im.setAttribute('src',src);im.classList.toggle('fete',!!ts&&!pastille)}}
 f.dataset.page=p;f.classList.toggle('dv7-pastille',pastille);if(pastille)f.classList.remove('dv7-dit');f.classList.toggle('dv7-gauche',p==='courses');/* courses : à gauche, les ✕ des articles sont à droite */
 const acc=f.querySelector('.dv7-acc');if(acc&&acc.dataset.p!==p){acc.dataset.p=p;acc.innerHTML=P.acc}
 const b=f.querySelector('.dv7-bulle');if(b){b.textContent=leve?'Tu me parles ?':P.bulle;
  /* la bulle de la page se montre quelques secondes à chaque changement de page, puis disparaît */
  if(p!==derniere&&!pastille){derniere=p;f.classList.add('dv7-dit');clearTimeout(f._t);f._t=setTimeout(()=>f.classList.remove('dv7-dit'),3500)}}
 doc.body.classList.add('dv7-on')}
const r0=root.render;root.render=function(){const out=r0.apply(this,arguments);try{habiller()}catch(e){}return out};
/* 1er toucher : il se redresse ; 2e toucher (dans les 6 s) : l'assistant s'ouvre */
root.addEventListener('click',ev=>{const f=ev.target&&ev.target.closest&&ev.target.closest('.dl-fab.dv7');if(!f)return;
 if(leve){clearTimeout(timer);relacher();return}/* laisse passer : assistant.js ouvre le panneau */
 ev.preventDefault();ev.stopImmediatePropagation();leve=true;f.classList.add('dv7-leve');const b=f.querySelector('.dv7-bulle');if(b)b.textContent='Tu me parles ?';
 clearTimeout(timer);timer=setTimeout(()=>{relacher();habiller()},6000)},true);
/* à la souris : le survol suffit à le redresser */
doc.addEventListener('pointerover',ev=>{if(ev.pointerType!=='mouse')return;const f=ev.target&&ev.target.closest&&ev.target.closest('.dl-fab.dv7');if(!f||leve)return;leve=true;f.classList.add('dv7-leve');const b=f.querySelector('.dv7-bulle');if(b)b.textContent='Tu me parles ?';
 const quitter=()=>{f.removeEventListener('mouseleave',quitter);clearTimeout(timer);timer=setTimeout(()=>{relacher();habiller()},600)};f.addEventListener('mouseleave',quitter)});
root.SRDailyVivant={page,habiller};
try{habiller()}catch(e){}
})(window);
