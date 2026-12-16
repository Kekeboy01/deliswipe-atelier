/* DeliSwipe — PHOTOS DES PLATS 0.4 (7.11.1) : les plats assemblés reprennent la photo du plat classique.
   0.3 (6.4.3) : + photos faites par l'IA d'OVH sur le PC, rangées dans Supabase (dossier public « photos »,
   liste dans la table photos_plats, gardée sur le téléphone, relue dès qu'elle change). Ordre : ta photo 📷 > photo du dossier assets > photo OVH > dessin.
   0.2 (index : nom du plat → fichier, une photo peut servir à plusieurs variantes)
   0.1 (6.4.0-beta.22).
   Photos créées par la personne (Gemini, Copilot… à partir des prompts fournis) et rangées dans assets/photos/<nom-du-plat>.webp.
   La liste des photos disponibles est dans assets/photos/index.json. La photo de la personne elle-même (📷) reste prioritaire. */
(function(root){
if(typeof root.img!=='function')return;
const slug=t=>String(t||'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase().replace(/œ/g,'oe').replace(/æ/g,'ae').replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'').slice(0,80);
let LISTE=new Map();
fetch('./assets/photos/index.json?v='+Date.now()).then(r=>r.ok?r.json():[]).then(L=>{LISTE=new Map(Array.isArray(L)?L.map(x=>[x,x]):Object.entries(L||{}));if(LISTE.size&&typeof root.render==='function')root.render()}).catch(()=>{});
const img0=root.img;const SUPA='https://vpgmogaauycrozgitxnw.supabase.co',PUB='sb_publishable_m7z5qaPnCa9Zj-JHiomJrQ_W7cIfKuq',KL='deliswipe_photos_ovh';
let OVH=new Map();
try{const c=JSON.parse(localStorage.getItem(KL)||'null');if(c&&c.l)OVH=new Map(c.l)}catch(e){}
function chargerOVH(){let c=null;try{c=JSON.parse(localStorage.getItem(KL)||'null')}catch(e){}
 if(c&&c.t&&Date.now()-c.t<5*60e3)return;
 /* 7.29.3 : la liste n'est plus gardée 12 h à l'aveugle (les photos ajoutées sur Supabase n'apparaissaient pas pendant la journée) :
    au lancement, une petite requête compare le nombre de photos et la dernière date ; la liste n'est relue que si elle a changé. */
 const H={apikey:PUB,Authorization:'Bearer '+PUB};
 if(c&&c.l&&c.l.length&&c.n){fetch(SUPA+'/rest/v1/photos_plats?select=maj&order=maj.desc&limit=1',{headers:Object.assign({Prefer:'count=exact'},H)}).then(r=>{const n=+((r.headers.get('content-range')||'').split('/')[1]);return r.ok?r.json().then(T=>({n,m:T&&T[0]&&T[0].maj})):null}).then(x=>{if(x&&x.n===c.n&&x.m===c.m){try{localStorage.setItem(KL,JSON.stringify(Object.assign({},c,{t:Date.now()})))}catch(e){}return}tout()}).catch(()=>{});return}
 tout();
 function tout(){
 const L=[];const page=de=>fetch(SUPA+'/rest/v1/photos_plats?select=slug,maj&order=slug',{headers:{apikey:PUB,Authorization:'Bearer '+PUB,Range:de+'-'+(de+999)}}).then(r=>r.ok?r.json():[]).then(T=>{(T||[]).forEach(x=>L.push([x.slug,String(x.maj||'').replace(/\D/g,'').slice(0,12)]));return T&&T.length===1000?page(de+1000):null});
 page(0).then(()=>fetch(SUPA+'/rest/v1/photos_plats?select=maj&order=maj.desc&limit=1',{headers:Object.assign({Prefer:'count=exact'},H)}).then(r=>{const n=+((r.headers.get('content-range')||'').split('/')[1]);return r.ok?r.json().then(T=>({n,m:T&&T[0]&&T[0].maj})):{}}).catch(()=>({}))).then(x=>{if(!L.length&&OVH.size)return;OVH=new Map(L);try{localStorage.setItem(KL,JSON.stringify({t:Date.now(),l:L,n:x&&x.n||0,m:x&&x.m||''}))}catch(e){}if(typeof root.render==='function')root.render()}).catch(()=>{})}}
setTimeout(chargerOVH,1500);
/* 7.11.1 : un plat assemblé change de nom (frites au four, purée, burger au poulet…) ; s'il n'a pas de photo à son nom,
   il reprend celle du plat classique (ligne d'origine gardée par assemblage.js, sinon 1re option de chaque place). */
function photoDe(t){const s=slug(t);if(!s)return null;if(LISTE.has(s))return './assets/photos/'+LISTE.get(s)+'.webp';const s7=s.slice(0,70).replace(/-+$/,'');if(s7&&OVH.has(s7))return SUPA+'/storage/v1/object/public/photos/'+s7+'.webp?v='+OVH.get(s7);return null}
function titreClassique(r){const m=(r&&r[11])||{},pt=m.plat_type;if(!pt)return null;
 try{const b=root.SRAssemblage&&root.SRAssemblage.base(r);if(b&&b[1])return b[1]}catch(e){}
 try{const T=root.SRAssemblage&&root.SRAssemblage._table&&root.SRAssemblage._table(),G=(T&&T.groupes)||{};
  let t=String(pt.titre||'').replace(/\{(\w+)\}/g,(x,k)=>{const p=(pt.places||[]).find(y=>y.role===k),o=p&&G[p.groupe]&&(G[p.groupe].options||[])[0];return o?o.nom||'':''}).replace(/\s+/g,' ').trim();
  return t?t[0].toUpperCase()+t.slice(1):null}catch(e){return null}}
root.img=function(r){try{const u=photoDe((r&&r._sr&&r._sr.t)||(r&&r[1]))||photoDe(titreClassique(r))||photoDe(r&&r[11]&&r[11].t0);if(u)return u}catch(e){}return img0.apply(this,arguments)};
root.SRPhotosPro={slug,nb:()=>LISTE.size,nbOVH:()=>OVH.size,recharger:()=>{try{localStorage.removeItem(KL)}catch(e){}chargerOVH()}};
})(window);
