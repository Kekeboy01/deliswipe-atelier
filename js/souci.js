/* DeliSwipe — « SIGNALER UN SOUCI » (6.5.2) : les testeurs disent ce qui cloche en 2 clics.
   Où : Profil → Aide (1re ligne) et bas de chaque fiche recette (« Un problème avec cette recette ? »).
   7.11.0 (demande de Jérémy du 13/12) : plus de bouton flottant 💡. On dit son problème à Daily (dans la conversation,
   ou via ces liens qui ouvrent Daily) ; Daily l'envoie ici (transmettre) et il remonte dans l'admin, onglet « 🐞 Soucis signalés »,
   d'où l'on télécharge le fichier à traiter. Le formulaire ci-dessous ne sert plus que si Daily n'est pas chargé.
   Envoie : le message, l'écran (et la recette ouverte), la version de l'app, le modèle de téléphone/navigateur, et une adresse si la personne en donne une.
   Lu dans la page admin, onglet « 🐞 Soucis signalés ». */
(function(root){
if(typeof state==='undefined'||typeof root.render!=='function')return;
const S=state,app=root.document.getElementById('app'),doc=root.document;
const SUPA='https://vpgmogaauycrozgitxnw.supabase.co',PUB='sb_publishable_m7z5qaPnCa9Zj-JHiomJrQ_W7cIfKuq';
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const version=()=>{try{const m=(doc.querySelector('script[src*="app.js"]')||{}).src||'';return (m.match(/v=(\d+)/)||[])[1]||''}catch(e){return ''}};
const appareil=()=>{const u=navigator.userAgent||'';const os=/android/i.test(u)?'Android':/iphone|ipad/i.test(u)?'iPhone/iPad':/windows/i.test(u)?'Windows':/mac/i.test(u)?'Mac':'autre';
 const nav=/edg\//i.test(u)?'Edge':/samsungbrowser/i.test(u)?'Samsung':/crios|chrome/i.test(u)?'Chrome':/fxios|firefox/i.test(u)?'Firefox':/safari/i.test(u)?'Safari':'?';
 let inst=false;try{inst=root.matchMedia('(display-mode: standalone)').matches||navigator.standalone===true}catch(e){}return `${os} · ${nav}${inst?' · app installée':''} · ${root.innerWidth}×${root.innerHeight}`};
let ctx='';
/* 7.6.0 : catégorie (envoyée en tête du message, sans changer le serveur) */
const CATS=[['bug','🐞 Bug'],['idee','💡 Idée'],['plat','🍽️ Plat'],['autre','Autre']];
async function jeton(){try{return root.SRAuth&&root.SRAuth.jeton?await root.SRAuth.jeton():null}catch(e){return null}}
function ouvrir(contexte){ctx=contexte||'';fermer();const o=doc.createElement('div');o.className='souci7';o.innerHTML=`<div class="souci7-f" role="dialog" aria-modal="true" aria-label="Signaler un souci">
 <h2>Un souci ? Dis-le-moi</h2>
 <p class="muted">Ce qui ne marche pas, ce qui est bizarre, une recette fausse, une idée… Je lis tout.</p>
 ${ctx?`<p class="souci7-ctx">À propos de : <b>${esc(ctx)}</b></p>`:''}
 <div class="chips souci7-cat" role="group" aria-label="Catégorie">${CATS.map(([k,l],i)=>`<button type="button" class="chip ${i===0?'on':''}" data-soucicat="${k}" aria-pressed="${i===0}">${l}</button>`).join('')}</div>
 <label for="souci7-t" class="muted small">Ton message</label>
 <textarea id="souci7-t" rows="5" maxlength="2000" placeholder="Ex. : quand j’appuie sur « Valider ma semaine », rien ne se passe."></textarea>
 <label for="souci7-c" class="muted small">Ton e-mail, si tu veux une réponse (facultatif)</label>
 <input id="souci7-c" type="email" maxlength="120" placeholder="ton@email.be" autocomplete="email">
 <p class="muted small">J’ajoute automatiquement l’écran, la version de l’app et le type de téléphone, pour retrouver le problème.</p>
 <p class="souci7-msg" aria-live="polite"></p>
 <div class="souci7-b"><button class="btn secondary" data-souciferme>Annuler</button><button class="btn" data-souciok>Envoyer</button></div></div>`;
 doc.body.appendChild(o);setTimeout(()=>{const t=o.querySelector('textarea');t&&t.focus()},50)}
function fermer(){doc.querySelectorAll('.souci7').forEach(x=>x.remove())}
async function envoyer(o){const cat=(o.querySelector('[data-soucicat].on')||{dataset:{}}).dataset.soucicat||'autre',t0=o.querySelector('textarea').value.trim(),t=t0?'['+cat+'] '+t0:'',c=o.querySelector('#souci7-c').value.trim(),m=o.querySelector('.souci7-msg'),b=o.querySelector('[data-souciok]');
 if(t0.length<3){m.textContent='Écris quelques mots 🙂';return}b.disabled=true;m.textContent='Envoi…';
 const tk=await jeton();const h={apikey:PUB,'Content-Type':'application/json',Authorization:'Bearer '+(tk||PUB)};
 try{const r=await fetch(SUPA+'/rest/v1/rpc/signaler',{method:'POST',headers:h,body:JSON.stringify({texte:t,ecran:(S.view||'?')+(ctx?' · '+ctx:''),version:version(),appareil:appareil(),contact:c||null})});
  if(!r.ok)throw new Error((await r.text()).slice(0,120));
  o.querySelector('.souci7-f').innerHTML=`<h2>Merci ! 🙏</h2><p>C’est bien reçu. ${c?'Je te réponds par e-mail dès que possible.':'Je regarde ça rapidement.'}</p><div class="souci7-b"><button class="btn" data-souciferme>Fermer</button></div>`}
 catch(e){b.disabled=false;m.textContent=/Failed to fetch|NetworkError/i.test(String(e))?'Pas de connexion : réessaie quand tu as du réseau.':'Ça n’a pas marché ('+String(e.message||e)+'). Tu peux aussi écrire à contact@deliswipe.com.'}}
/* 7.11.0 : envoi utilisé par Daily (assistant.js) */
async function transmettre({texte,cat,ecran,contact}){const tk=await jeton();const h={apikey:PUB,'Content-Type':'application/json',Authorization:'Bearer '+(tk||PUB)};
 const r=await fetch(SUPA+'/rest/v1/rpc/signaler',{method:'POST',headers:h,body:JSON.stringify({texte:'['+(cat||'autre')+'] '+String(texte||'').slice(0,1990),ecran:String(ecran||S.view||'?').slice(0,40),version:version(),appareil:appareil(),contact:contact||null})});
 if(!r.ok)throw new Error((await r.text()).slice(0,120));return true}
function parDaily(contexte){if(root.SRDaily&&root.SRDaily.signaler){root.SRDaily.signaler(contexte||'');return true}return false}
const chev='<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M9 6l6 6-6 6"/></svg>';
function injecter(){
 if(S.view==='profile'){const g=[...app.querySelectorAll('.grp7')].find(x=>/aide/i.test((x.querySelector('h2')||{}).textContent||''));const l=g&&g.querySelector('.lst7');
  if(l&&!l.querySelector('[data-souci]')){const b=doc.createElement('button');b.className='ligne7';b.dataset.souci='';b.innerHTML=`<span>Signaler un problème à Daily</span><small>il fait remonter</small>${chev}`;l.insertBefore(b,l.firstChild)}}
 /* 7.11.0 : le bouton flottant 💡 est retiré, c'est Daily qui écoute */
 doc.querySelectorAll('.souci7-fab').forEach(x=>x.remove());doc.body.classList.remove('fab7');
 const sh=app.querySelector('.sheet6');if(sh&&S.modal!=null&&!sh.querySelector('.souci7-lien')){const r=S.recipes[S.modal];const p=doc.createElement('p');p.className='souci7-lien';p.innerHTML=`<button class="lien7" data-souci="${esc(r?r[1]:'')}">Un problème avec cette recette ?</button>`;sh.appendChild(p)}}
/* 7.21.0 (demande de Jérémy du 14/12) : bouton « 📷 Photo non retenue », visible seulement pour lui (le navigateur où il a ouvert la page admin).
   Il écrit ce qui ne va pas, et ça remonte dans l'admin (onglet Soucis signalés) avec la miniature, le nom et le n° du plat. */
const estAdmin=()=>{try{return root.localStorage.getItem('deliswipe_admin_vu')==='1'}catch(e){return false}};
function recetteVisible(){if(S.modal!=null&&S.recipes[S.modal])return S.modal;if((S.view==='swipe'||S.view==='replaceSwipe')&&S.deck&&S.deck[S.deckIndex])return S.recipes.indexOf(S.deck[S.deckIndex]);return -1}
function injecterPhoto(){doc.querySelectorAll('.photoko7').forEach(x=>x.remove());if(!estAdmin())return;const i=recetteVisible();if(i<0)return;
 const b=`<div class="photoko7"><button type="button" class="lien7" data-photoko="${i}">📷 Photo non retenue</button></div>`;
 const sh=app.querySelector('.sheet6');if(S.modal!=null&&sh){const v=sh.querySelector('img');if(v)v.insertAdjacentHTML('afterend',b);else sh.insertAdjacentHTML('beforeend',b);return}
 const c=app.querySelector('.swipe-card');if(c)c.insertAdjacentHTML('afterend',b)}
const urlPhoto=r=>{try{const u=root.img?root.img(r):'';return /^https?:|^\.\/assets\//.test(u)?u:''}catch(e){return ''}};
function ouvrirPhoto(i){const r=S.recipes[i];if(!r)return;fermer();const u=urlPhoto(r),o=doc.createElement('div');o.className='souci7';o.dataset.photo=String(i);
 o.innerHTML=`<div class="souci7-f" role="dialog" aria-modal="true" aria-label="Photo non retenue">
 <h2>📷 Photo non retenue</h2>
 <div class="photoko7-v">${u?`<img src="${esc(u)}" alt="" width="120" height="90">`:'<span class="muted">Pas de photo : carte emoji</span>'}<div><b>${esc(r[1])}</b><br><small class="muted">n° ${i}</small></div></div>
 <div class="chips souci7-cat" role="group" aria-label="Motifs courants">${['Pas le bon plat','Mal cadrée ou floue','Pas appétissante','Mauvais ingrédients'].map(t=>`<button type="button" class="chip" data-photomotif="${esc(t)}">${t}</button>`).join('')}</div>
 <label for="souci7-t" class="muted small">Ce qui ne va pas</label>
 <textarea id="souci7-t" rows="4" maxlength="800" placeholder="Ex. : on voit un poulet entier, c’est un plat en sauce."></textarea>
 <p class="souci7-msg" aria-live="polite"></p>
 <div class="souci7-b"><button class="btn secondary" data-souciferme>Annuler</button><button class="btn" data-photook>Envoyer</button></div></div>`;
 doc.body.appendChild(o);setTimeout(()=>{const t=o.querySelector('textarea');t&&t.focus()},50)}
async function envoyerPhoto(o){const i=Number(o.dataset.photo),r=S.recipes[i],t=o.querySelector('textarea'),m=o.querySelector('.souci7-msg'),b=o.querySelector('[data-photook]');
 const motif=t.value.trim();if(motif.length<3){m.textContent='Écris ce qui ne va pas 🙂';return}b.disabled=true;m.textContent='Envoi…';
 const u=urlPhoto(r),slug=(u.match(/\/([^\/?]+)\.webp/)||[])[1]||'';
 try{await transmettre({cat:'photo',ecran:'photo',texte:`n°${i} · ${r[1]}\nphoto : ${u?(u.startsWith('http')?u:new URL(u,root.location.href).href):'aucune (carte emoji)'}${slug?'\nfichier : '+slug+'.webp':''}\nmotif : ${motif}`});
  o.querySelector('.souci7-f').innerHTML=`<h2>C’est noté 📷</h2><p>La photo de « ${esc(r[1])} » est signalée dans l’admin.</p><div class="souci7-b"><button class="btn" data-souciferme>Fermer</button></div>`}
 catch(e){b.disabled=false;m.textContent='Ça n’a pas marché ('+String(e.message||e)+')'}}
const render0=root.render;root.render=function(){render0.apply(this,arguments);try{injecter();injecterPhoto()}catch(e){}};
doc.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('button');
 if(e.target.classList&&e.target.classList.contains('souci7')){fermer();return}if(!b)return;
 if(b.dataset.souci!==undefined){e.stopPropagation();e.preventDefault();if(!parDaily(b.dataset.souci))ouvrir(b.dataset.souci);return}
 if(b.dataset.photoko!==undefined){e.stopPropagation();e.preventDefault();ouvrirPhoto(Number(b.dataset.photoko));return}
 if(b.dataset.photomotif!==undefined){const t=b.closest('.souci7').querySelector('textarea');t.value=(t.value?t.value.replace(/\s*$/,'. '):'')+b.dataset.photomotif;t.focus();return}
 if(b.dataset.photook!==undefined){envoyerPhoto(b.closest('.souci7'));return}
 if(b.dataset.soucicat!==undefined){b.parentNode.querySelectorAll('[data-soucicat]').forEach(x=>{x.classList.toggle('on',x===b);x.setAttribute('aria-pressed',x===b)});return}
 if(b.dataset.souciferme!==undefined){fermer();return}
 if(b.dataset.souciok!==undefined){envoyer(b.closest('.souci7'));return}},true);
doc.addEventListener('keydown',e=>{if(e.key==='Escape'&&doc.querySelector('.souci7'))fermer()});
root.SRSouci={ouvrir,transmettre,version,appareil};
})(window);
