/* DeliSwipe — FAVORIS (6.8.2).
   🤍 / ❤️ sur la fiche recette. Les favoris se retrouvent dans Recettes (en haut) et dans Profil → Mes repas.
   Gardés par NOM de plat (plus solide que le numéro), synchronisés avec le compte.
   Un favori compte pour Daily comme un plat gardé un peu plus fort (+1,5), dans le même épisode : pas de double comptage. */
(function(root){
if(typeof state==='undefined')return;
const S=state,doc=root.document,app=doc.getElementById('app');if(!app)return;
const KF='sr517_favs';
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function liste(){try{const L=JSON.parse(root.localStorage.getItem(KF)||'[]');return Array.isArray(L)?L:[]}catch(e){return []}}
function garder(L){try{root.localStorage.setItem(KF,JSON.stringify(L))}catch(e){}}
const est=r=>!!r&&liste().some(x=>x.t===r[1]);
const indice=t=>S.recipes.findIndex(r=>r&&r[1]===t);
function basculer(i){const r=S.recipes[i];if(!r)return;let L=liste();const dedans=L.some(x=>x.t===r[1]);
 if(dedans){L=L.filter(x=>x.t!==r[1]);if(root.SRJournal)root.SRJournal.noter('unfav',r)}
 else{L.unshift({t:r[1],d:new Date().toISOString().slice(0,10)});if(root.SRJournal)root.SRJournal.noter('fav',r);
  try{if(root.SRGout&&root.SRGout.episode)root.SRGout.episode(r,1.5,'swipe',false)}catch(e){}}
 garder(L.slice(0,300));if(typeof root.toast==='function')root.toast(dedans?'Retiré de tes favoris':'❤️ Ajouté à tes favoris');if(typeof root.render==='function')root.render()}
const ligne=(t)=>{const i=indice(t);if(i<0)return '';const r=S.recipes[i];const im=typeof img==='function'?img(r):'';
 return `<button class="fav7" data-recipe="${i}" style="display:flex;align-items:center;gap:.6rem;width:100%;text-align:left;padding:.45rem;border:0;background:none;font:inherit">${im?`<img src="${im}" alt="" style="width:44px;height:44px;border-radius:10px;object-fit:cover">`:'<span style="font-size:1.6rem">'+esc(r[0]||'🍽️')+'</span>'}<span style="flex:1">${esc(r[1])}<br><small class="muted">⏱️ ${esc(r[2])} min</small></span></button>`};
/* Profil → Mes repas */
function profil(){if(S.view!=='profile'||app.querySelector('[data-sec="favoris"]'))return;
 const grp=[...app.querySelectorAll('.prof7 .grp7')][2];const lst=grp&&grp.querySelector('.lst7');if(!lst)return;const L=liste();
 const d=doc.createElement('details');d.className='sec6 sec7';d.dataset.sec='favoris';if(S.secOpen==='favoris')d.open=true;
 d.innerHTML=`<summary>Mes favoris${L.length?' ('+L.length+')':''}</summary><div>${L.length?L.map(x=>ligne(x.t)).join(''):'<p class="muted">Touche 🤍 sur une fiche recette pour la retrouver ici.</p>'}</div>`;
 d.addEventListener('toggle',()=>{if(d.open)S.secOpen='favoris'});lst.insertBefore(d,lst.firstChild)}
/* Recettes (ex-Découvrir) : une rangée en haut */
function decouvrir(){if(S.view!=='search'||app.querySelector('.favrow7'))return;const L=liste().filter(x=>indice(x.t)>=0);
 if(!L.length){const h0=app.querySelector('h1');if(!h0)return;const v=doc.createElement('section');v.className='favrow7';v.innerHTML='<p style="margin:.3rem 0"><b>❤️ Mes favoris</b></p><p class="muted small" style="margin:0 0 .5rem">Touche 🤍 sur une recette (en haut de la fiche ou sur la carte) pour la retrouver ici.</p>';h0.insertAdjacentElement('afterend',v);return}
 const h=app.querySelector('h1');if(!h)return;const d=doc.createElement('section');d.className='favrow7';
 d.innerHTML=`<p style="margin:.3rem 0"><b>❤️ Mes favoris</b></p><div style="display:flex;gap:.5rem;overflow-x:auto;padding-bottom:.4rem">${L.slice(0,20).map(x=>{const i=indice(x.t),r=S.recipes[i],im=typeof img==='function'?img(r):'';return `<button data-recipe="${i}" style="flex:0 0 112px;border:0;background:none;padding:0;text-align:left;font:inherit">${im?`<img src="${im}" alt="" style="width:112px;height:80px;border-radius:12px;object-fit:cover">`:''}<small style="display:block;line-height:1.2;margin-top:.2rem">${esc(r[1])}</small></button>`}).join('')}</div>`;
 h.insertAdjacentElement('afterend',d)}
app.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('[data-fav6]');if(!b)return;e.stopPropagation();e.preventDefault();basculer(Number(b.dataset.fav6))},true);
const tout=()=>{profil();decouvrir()};new MutationObserver(tout).observe(app,{childList:true});setInterval(tout,1200);
root.SRFavoris={est,basculer,liste};
})(typeof window!=='undefined'?window:globalThis);
