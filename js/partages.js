/* DeliSwipe — LIENS COURTS POUR LES RECETTES ET LA SEMAINE (6.5.5)
   Comme pour la liste de courses : on n'envoie plus le contenu dans le message, seulement un lien court
   (deliswipe.com/r/abc1234 pour une recette, deliswipe.com/s/abc1234 pour une semaine). La personne doit ouvrir DeliSwipe pour voir.
   Le contenu est gardé 90 jours sur le serveur (titre du plat ou noms des plats de la semaine, rien de personnel).
   Sans connexion : un lien vers l'app (sans le contenu). */
(function(root){
if(typeof state==='undefined'||typeof root.render!=='function')return;
const S=state,app=root.document.getElementById('app'),doc=root.document;
const SUPA='https://vpgmogaauycrozgitxnw.supabase.co',PUB='sb_publishable_m7z5qaPnCa9Zj-JHiomJrQ_W7cIfKuq',H={apikey:PUB,Authorization:'Bearer '+PUB,'Content-Type':'application/json'};
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const base=()=>root.location.origin;
const rpc=(n,a)=>fetch(SUPA+'/rest/v1/rpc/'+n,{method:'POST',headers:H,body:JSON.stringify(a||{})}).then(async r=>{if(!r.ok)throw new Error(r.status);const t=await r.text();return t?JSON.parse(t):null});
const toast=m=>{try{typeof root.toast==='function'?root.toast(m):0}catch(e){}};
async function copier(t,msg){try{await navigator.clipboard.writeText(t);toast(msg)}catch(e){root.prompt('Copie ce lien :',t)}}
async function envoyer(titre,texte,url){try{if(navigator.share){await navigator.share({title:titre,text:texte+' '+url});return}}catch(e){if(e&&e.name==='AbortError')return}await copier(url,'Lien copié : colle-le où tu veux')}

/* ---------- créer les liens ---------- */
async function lienRecette(i){const r=S.recipes[i];if(!r)return base()+'/';
 try{const c=await rpc('partager',{type:'recette',contenu:{t:r[1],r:r}});if(/^[a-z0-9]{5,12}$/.test(c))return base()+'/r/'+c}catch(e){}
 return base()+'/#r='+i}
const planCourant=()=>S.planner||{};
async function lienSemaine(){const p={},n={};for(const[k,id]of Object.entries(planCourant())){const r=S.recipes[id];if(r){p[k]=r[1]}}for(const[k,v]of Object.entries(S.plannerPeople||{}))if(p[k])n[k]=v;
 if(!Object.keys(p).length){toast('Ta semaine est vide');return null}
 try{const c=await rpc('partager',{type:'semaine',contenu:{p,n}});if(/^[a-z0-9]{5,12}$/.test(c))return base()+'/s/'+c}catch(e){}
 return base()+'/'}

/* ---------- boutons (on passe avant les anciens, qui envoyaient tout le texte) ---------- */
app.addEventListener('click',async e=>{const b=e.target.closest&&e.target.closest('button');if(!b)return;const D=b.dataset;
 let i=null,mode=null;
 if(D.share!==undefined){i=Number(D.share);mode='envoyer'}
 else if(D.copyrecipe!==undefined){i=Number(D.copyrecipe);mode='copier'}
 else if(D.recipelink!==undefined){i=Number(D.recipelink);mode='copier'}
 else if(D.share6&&D.share6!=='semaine'){i=Number(D.share6.slice(1));mode='envoyer'}
 else if(D.share6==='semaine'){e.stopPropagation();e.preventDefault();const u=await lienSemaine();if(u)envoyer('Ma semaine DeliSwipe','📅 Ma semaine de repas sur DeliSwipe :',u);return}
 if(mode==null||isNaN(i)||!S.recipes[i])return;e.stopPropagation();e.preventDefault();
 const u=await lienRecette(i);if(mode==='copier')copier(u,'Lien de la recette copié');else envoyer(S.recipes[i][1],'🍽️ '+S.recipes[i][1]+' — à découvrir sur DeliSwipe :',u)},true);
/* l'ancien « 📋 Copier » devient « 🔗 Copier le lien » (le bouton 🔗 Lien fait la même chose : on le masque) */
function nettoyer(){app.querySelectorAll('[data-copyrecipe]').forEach(b=>{b.textContent='🔗 Copier le lien'});app.querySelectorAll('[data-recipelink]').forEach(b=>{b.style.display='none'})}

/* ---------- ouvrir un lien reçu ---------- */
function ouvrirRecette(c){rpc('lire_partage',{code:c}).then(x=>{if(!x||x.type!=='recette'){toast('Ce lien a expiré');return}
  const t=x.contenu&&x.contenu.t;let i=S.recipes.findIndex(r=>r&&r[1]===t);
  if(i<0&&Array.isArray(x.contenu.r)){S.recipes.push(x.contenu.r);i=S.recipes.length-1}
  if(i>=0){S.modal=i;root.render()}else toast('Recette introuvable')}).catch(()=>toast('Pas de connexion : ouvre le lien plus tard'))}
let semRecue=null;
function ouvrirSemaine(c){rpc('lire_partage',{code:c}).then(x=>{if(!x||x.type!=='semaine'){toast('Ce lien a expiré');return}semRecue=x.contenu;S.view='planning';root.render()}).catch(()=>toast('Pas de connexion : ouvre le lien plus tard'))}
const JN=['Lundi','Mardi','Mercredi','Jeudi','Vendredi','Samedi','Dimanche'],SL={0:'midi',1:'soir',2:'dessert'};
function feuilleSemaine(){if(!semRecue||doc.querySelector('.souci7.sem7r'))return;const p=semRecue.p||{};const L=Object.keys(p).sort((a,b)=>{const[x1,y1]=a.split('-').map(Number),[x2,y2]=b.split('-').map(Number);return x1-x2||y1-y2});
 const o=doc.createElement('div');o.className='souci7 sem7r';o.innerHTML=`<div class="souci7-f" role="dialog" aria-modal="true" aria-label="Semaine partagée"><h2>On t’a partagé une semaine 📅</h2>
 <p class="muted">${L.length} repas. Tu peux la prendre pour toi : elle remplace ta semaine actuelle et ta liste de courses se fait toute seule.</p>
 <ul class="semr7">${L.map(k=>{const[d,s]=k.split('-').map(Number);return `<li><span>${JN[d]||''} ${SL[s]||''}</span><b>${esc(p[k])}</b></li>`}).join('')}</ul>
 <div class="souci7-b"><button class="btn secondary" data-semnon>Non merci</button><button class="btn" data-semoui>Prendre cette semaine</button></div></div>`;doc.body.appendChild(o)}
doc.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('button');if(!b)return;
 if(b.dataset.semnon!==undefined){semRecue=null;doc.querySelectorAll('.sem7r').forEach(x=>x.remove());return}
 if(b.dataset.semoui!==undefined){const p=semRecue.p||{},n=semRecue.n||{},idx=new Map();S.recipes.forEach((r,i)=>{if(r&&!idx.has(r[1]))idx.set(r[1],i)});
  const np={},nn={};let manque=0;for(const[k,t]of Object.entries(p)){const i=idx.get(t);if(i!=null){np[k]=i;if(n[k])nn[k]=n[k]}else manque++}
  S.planner=np;S.plannerPeople=Object.assign({},nn);try{typeof save==='function'&&save()}catch(x){}semRecue=null;doc.querySelectorAll('.sem7r').forEach(x=>x.remove());
  toast(manque?`Semaine ajoutée (${manque} plat${manque>1?'s':''} introuvable${manque>1?'s':''})`:'Semaine ajoutée 🎉 Ta liste de courses est prête');S.view='planning';root.render()}},true);
function lireLien(){const h=root.location.hash||'';let m;
 if((m=h.match(/^#R=([a-z0-9]{5,12})/))){ouvrirRecette(m[1]);history.replaceState(null,'',root.location.pathname)}
 else if((m=h.match(/^#S=([a-z0-9]{5,12})/))){ouvrirSemaine(m[1]);history.replaceState(null,'',root.location.pathname)}}
const render0=root.render;root.render=function(){render0.apply(this,arguments);try{nettoyer();if(S.view==='planning')feuilleSemaine()}catch(e){}};
setTimeout(lireLien,1200);root.addEventListener('hashchange',lireLien);
root.SRPartages={lienRecette,lienSemaine};
})(window);
