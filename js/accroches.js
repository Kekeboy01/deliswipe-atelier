/* DeliSwipe — ACCROCHES 0.1 (6.4.0-beta.30).
   Une petite phrase qui donne envie sous le titre de chaque carte du swipe (« Fondant, gratiné, prêt en 25 min »).
   Écrites la nuit par l'IA locale du PC (Ollama), vérifiées automatiquement (pas d'ingrédient inventé, pas de promesse santé),
   envoyées dans le document « accroches » du serveur ; gardées sur le téléphone pour le hors-connexion. */
(function(root){
if(typeof state==='undefined')return;
const S=state,LS='swiperepas_accroches';
const cle=t=>norm(String(t||'')).replace(/[^a-z0-9]+/g,' ').trim();
let A={};try{A=JSON.parse(root.localStorage.getItem(LS)||'{}').a||{}}catch(e){}
const esc=s=>String(s||'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
function accroche(r){return r?A[cle(r[1])]||'':''}
const render0=root.render;root.render=function(){const out=render0.apply(this,arguments);try{if(S.view==='swipe'){const r=S.deck&&S.deck[S.deckIndex],h=document.querySelector('.swipe-card .swipe-body h2');
 const a=accroche(r);if(h&&a&&!h.nextElementSibling?.classList?.contains('accroche')){const p=document.createElement('p');p.className='accroche';p.textContent=a;h.after(p)}}}catch(e){}return out};
function charger(){const sv=root.SRServeur;if(!sv||!sv.documentMoteur)return;sv.documentMoteur('accroches').then(d=>{if(!d||!d.a)return;A=d.a;try{root.localStorage.setItem(LS,JSON.stringify(d))}catch(e){}}).catch(()=>{})}
setTimeout(charger,0);
const st=document.createElement('style');st.textContent='.swipe-card .accroche{margin:.1rem 0 .35rem;font-style:italic;color:#8A2445;font-size:.95rem}';document.head.appendChild(st);
root.SRAccroches={accroche,nb:()=>Object.keys(A).length,_set:d=>{A=d.a||{}}};
})(window);
