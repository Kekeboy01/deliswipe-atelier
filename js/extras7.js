/* DeliSwipe — NOTES DE COURSES + INVITER UN PROCHE (6.6.0).
   - Notes : un bloc « 📝 Mes notes » dans la liste de courses (gardé sur ce téléphone). Interrupteur admin : « notes ».
   - Inviter : un bouton dans Profil → Aide qui partage juste le lien de l'app (pas de gros message). Interrupteur admin : « inviter ». */
(function(root){
if(typeof state==='undefined')return;
const S=state,doc=root.document,app=doc.getElementById('app');if(!app)return;
const KN='sr517_notesCourses',KO='deliswipe_notes_ouvert';
const lire=(k,d)=>{try{const v=root.localStorage.getItem(k);return v===null?d:v}catch(e){return d}};
const ecrire=(k,v)=>{try{root.localStorage.setItem(k,v)}catch(e){}};
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const ouvert=()=>{const e=root.SRServeur&&root.SRServeur.etat?root.SRServeur.etat('notes'):'on';return (e==='on'||e==='pub')&&lire(KO,'')==='1'};

function notes(){if(S.view!=='shopping'||app.querySelector('.notesc7'))return;
 const ancre=app.querySelector('.prog7')||app.querySelector('h1');if(!ancre)return;
 const d=doc.createElement('section');d.className='panel notesc7';
 const txt=lire(KN,'');
 d.innerHTML=ouvert()?`<div class="row6" style="display:flex;justify-content:space-between;align-items:center"><b>📝 Mes notes</b><button class="chip" data-notesfermer>Replier</button></div><textarea data-notestxt rows="4" maxlength="2000" style="width:100%;font:inherit;padding:.7rem;border-radius:14px;border:1px solid var(--border,#E9DCC3);margin-top:.5rem" placeholder="ex. demander le pain tranché, prendre des sacs, promo sur le café…">${esc(txt)}</textarea><p class="muted"><small>Gardé sur ce téléphone.</small></p>`
  :`<button class="btn secondary wide" data-notesc>📝 Mes notes${txt.trim()?' ('+esc(txt.trim().split('\n')[0].slice(0,30))+'…)':''}</button>`;
 ancre.insertAdjacentElement('afterend',d)}

function inviter(){if(S.view!=='profile'||app.querySelector('[data-inviter]'))return;
 const grp=[...app.querySelectorAll('.prof7 .grp7')].pop();const lst=grp&&grp.querySelector('.lst7');if(!lst)return;
 const b=doc.createElement('button');b.className='ligne7';b.dataset.inviter='';b.type='button';b.innerHTML='🎁 Inviter un proche';
 b.style.cssText='width:100%;text-align:left';lst.insertBefore(b,lst.firstChild)}

app.addEventListener('click',async e=>{const b=e.target.closest&&e.target.closest('button');if(!b)return;const D=b.dataset;
 if(D.notesc!==undefined){ecrire(KO,'1');const s=app.querySelector('.notesc7');if(s)s.remove();notes();const t=app.querySelector('[data-notestxt]');if(t)t.focus();return}
 if(D.notesfermer!==undefined){ecrire(KO,'');const s=app.querySelector('.notesc7');if(s)s.remove();notes();return}
 if(D.inviter!==undefined){const url='https://deliswipe.com/';
  try{if(root.navigator.share){await root.navigator.share({title:'DeliSwipe',text:'Je prépare mes repas de la semaine avec DeliSwipe, essaie :',url});return}}catch(x){return}
  try{await root.navigator.clipboard.writeText(url);if(typeof root.toast==='function')root.toast('Lien copié : colle-le dans un message 😉')}catch(x){if(typeof root.toast==='function')root.toast(url)}}});
app.addEventListener('input',e=>{if(e.target&&e.target.matches&&e.target.matches('[data-notestxt]'))ecrire(KN,e.target.value)});

new MutationObserver(()=>{notes();inviter()}).observe(app,{childList:true});
setInterval(()=>{notes();inviter()},1200);
})(typeof window!=='undefined'?window:globalThis);
