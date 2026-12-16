/* DeliSwipe — PHOTO DE MON REPAS 0.1 (6.4.0-beta.19).
   Sur la fiche d'une recette : « 📷 Ajouter ma photo ». La photo (prise ou choisie) est réduite (1000 px, JPEG)
   et gardée UNIQUEMENT sur le téléphone (IndexedDB). Elle remplace l'illustration partout : fiche, swipe, listes.
   Plus tard (avec validation dans l'admin) : partager sa photo avec les autres utilisateurs. */
(function(root){
if(typeof state==='undefined'||typeof root.img!=='function')return;
const DBN='swiperepas_photos',ST='p',M=new Map();let db=null;
const cle=r=>(root.SRAdapt&&root.SRAdapt.cle)?root.SRAdapt.cle(r):((r&&r._sr&&r._sr.k)||r[1]+'|'+r[4]);
function ouvrir(){return new Promise((ok,ko)=>{try{const q=indexedDB.open(DBN,1);q.onupgradeneeded=()=>q.result.createObjectStore(ST);q.onsuccess=()=>{db=q.result;ok(db)};q.onerror=()=>ko(q.error)}catch(e){ko(e)}})}
function tout(){return ouvrir().then(d=>new Promise(ok=>{const t=d.transaction(ST,'readonly').objectStore(ST),c=t.openCursor();c.onsuccess=()=>{const x=c.result;if(x){M.set(x.key,x.value);x.continue()}else ok()};c.onerror=()=>ok()}))}
function ecrire(k,v){return ouvrir().then(d=>new Promise((ok,ko)=>{const t=d.transaction(ST,'readwrite');v==null?t.objectStore(ST).delete(k):t.objectStore(ST).put(v,k);t.oncomplete=ok;t.onerror=()=>ko(t.error)}))}
/* l'illustration est remplacée par la photo quand il y en a une */
const img0=root.img;root.img=function(r){try{const p=r&&M.get(cle(r));if(p)return p}catch(e){}return img0.apply(this,arguments)};
function bouton(r,i){const a=M.has(cle(r));return `<div class="photo6">${a?`<button class="chip" data-photoadd="${i}">📷 Changer ma photo</button><button class="chip" data-photodel="${i}">🗑️ Retirer</button>`:`<button class="chip" data-photoadd="${i}">📷 Ajouter la photo de mon repas</button>`}<small class="muted">Gardée sur ton téléphone uniquement.</small></div>`}
/* réduction de l'image avant enregistrement */
function reduire(file){return new Promise((ok,ko)=>{const u=URL.createObjectURL(file),im=new Image();im.onload=()=>{const m=1000,s=Math.min(1,m/Math.max(im.width,im.height)),c=document.createElement('canvas');c.width=Math.round(im.width*s);c.height=Math.round(im.height*s);c.getContext('2d').drawImage(im,0,0,c.width,c.height);URL.revokeObjectURL(u);ok(c.toDataURL('image/jpeg',0.72))};im.onerror=()=>{URL.revokeObjectURL(u);ko(new Error('image'))};im.src=u})}
const inp=document.createElement('input');inp.type='file';inp.accept='image/*';inp.style.display='none';document.body.appendChild(inp);let cible=null;
inp.addEventListener('change',()=>{const f=inp.files&&inp.files[0];inp.value='';if(!f||cible==null)return;const r=state.recipes[cible];if(!r)return;const k=cle(r);
 reduire(f).then(d=>ecrire(k,d).then(()=>{M.set(k,d);toast('📷 Photo enregistrée sur ton téléphone');render()})).catch(()=>toast('Je n’arrive pas à lire cette image'))});
(typeof app!=='undefined'?app:document.body).addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;const D=b.dataset;
 if(D.photoadd!==undefined){e.stopPropagation();e.preventDefault();cible=Number(D.photoadd);inp.click();return}
 if(D.photodel!==undefined){e.stopPropagation();e.preventDefault();const r=state.recipes[Number(D.photodel)];if(!r)return;const k=cle(r);ecrire(k,null).then(()=>{M.delete(k);toast('Photo retirée');render()}).catch(()=>{})}},true);
const st=document.createElement('style');st.textContent='.photo6{display:flex;flex-wrap:wrap;align-items:center;gap:.4rem;margin:.5rem 0}.photo6 small{width:100%}';document.head.appendChild(st);
tout().then(()=>{if(M.size)render()}).catch(()=>{});
root.SRPhoto={bouton,nb:()=>M.size};
})(window);
