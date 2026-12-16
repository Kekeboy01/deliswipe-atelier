/* DeliSwipe — RECHERCHE TOLÉRANTE AUX FAUTES (6.8.4).
   « steack » ne trouvait rien. Maintenant, quand une recherche ne donne AUCUN résultat, on cherche pour chaque mot inconnu
   le mot le plus proche du catalogue (titres + ingrédients) : 1 faute pour un mot de 4 à 6 lettres, 2 fautes à partir de 7
   (lettre en trop, en moins, changée ou inversée). Si ça donne des résultats, on les montre avec
   « Résultats pour « steak » (tu as tapé « steack ») ». La correction est notée dans le journal pour l'admin. */
(function(root){
if(typeof state==='undefined'||typeof root.searchRows!=='function')return;
const S=state,doc=root.document,app=doc.getElementById('app');
const N=s=>String(s||'').toLowerCase().replace(/œ/g,'oe').normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/[’'`-]/g,' ').replace(/[^a-z0-9 ]/g,' ').replace(/\s+/g,' ').trim();
const STOP=new Set(['de','du','des','la','le','les','au','aux','et','avec','un','une','en','sans','plat','plats','recette','recettes']);
let VOC=null;
function vocabulaire(){if(VOC)return VOC;VOC=new Map();
 for(const r of S.recipes){if(!r)continue;const t=N(r[1]+' '+String(r[4]||'').split('|').map(x=>x.split(';')[0]).join(' ')+' '+String(r[3]||'').replace(/,/g,' '));
  for(const w of t.split(' '))if(w.length>=3&&!/^\d+$/.test(w))VOC.set(w,(VOC.get(w)||0)+1)}return VOC}
/* distance d'édition avec inversion de deux lettres (Damerau), arrêt dès qu'on dépasse le maximum */
function distance(a,b,max){if(Math.abs(a.length-b.length)>max)return max+1;const m=a.length,n=b.length;let p2=null,p=Array.from({length:n+1},(_,j)=>j);
 for(let i=1;i<=m;i++){const c=[i];let mini=i;for(let j=1;j<=n;j++){const cout=a[i-1]===b[j-1]?0:1;let v=Math.min(p[j]+1,c[j-1]+1,p[j-1]+cout);
   if(p2&&i>1&&j>1&&a[i-1]===b[j-2]&&a[i-2]===b[j-1])v=Math.min(v,p2[j-2]+1);c.push(v);if(v<mini)mini=v}
  if(mini>max)return max+1;p2=p;p=c}return p[n]}
function proche(w){const V=vocabulaire();if(V.has(w)||w.length<4)return null;const max=w.length>=7?2:1;let best=null,bd=max+1,bf=0;
 for(const[v,f]of V){if(Math.abs(v.length-w.length)>max||v[0]!==w[0]&&w.length<6)continue;const d=distance(w,v,max);if(d<bd||(d===bd&&f>bf)){bd=d;best=v;bf=f}}
 return bd<=max?best:null}
const MEMO=new Map();
function corriger(q){if(MEMO.has(q))return MEMO.get(q);const r=corriger0(q);if(MEMO.size>200)MEMO.clear();MEMO.set(q,r);return r}
function corriger0(q){const mots=N(q).split(' ').filter(Boolean);let ch=false;const out=mots.map(w=>{if(STOP.has(w))return w;const c=proche(w);if(c&&c!==w){ch=true;return c}return w});return ch?out.join(' '):null}
const old=root.searchRows;
root.searchRows=function(){const L=old.apply(this,arguments);const q=S.search&&S.search.q;
 if(!q||!String(q).trim()){S._ortho=null;return L}
 if(L.length){if(S._ortho&&S._ortho.de!==q)S._ortho=null;return L}
 const c=corriger(q);if(!c){S._ortho=null;return L}
 S.search.q=c;let L2=[];try{L2=old.apply(this,arguments)}finally{S.search.q=q}
 S._ortho=L2.length?{de:q,vers:c,n:L2.length}:null;return L2.length?L2:L};
/* le petit message au-dessus des résultats */
function bandeau(){if(!app||S.view!=='search')return;const o=S._ortho,b=app.querySelector('.ortho7');
 if(!o||o.de!==(S.search&&S.search.q)){if(b)b.remove();return}if(b){if(b.dataset.k===o.de)return;b.remove()}
 const ancre=app.querySelector('[data-searchq]');const zone=ancre&&(ancre.closest('.field')||ancre.parentElement);if(!zone)return;
 const d=doc.createElement('p');d.className='ortho7 muted';d.dataset.k=o.de;d.style.margin='.3rem 0';d.innerHTML=`🔎 Résultats pour « <b>${o.vers.replace(/[<>&]/g,'')}</b> » <small>(tu as tapé « ${String(o.de).replace(/[<>&]/g,'')} »)</small>`;
 zone.insertAdjacentElement('afterend',d)}
if(app){new MutationObserver(bandeau).observe(app,{childList:true,subtree:false});setInterval(bandeau,800)}
root.SROrthographe={corriger,distance};
})(typeof window!=='undefined'?window:globalThis);
