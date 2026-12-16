/* DeliSwipe — « L'ASTUCE DE DAILY » (7.9.0)
   Source unique : astuces.json du dépôt GitHub séparé « deliswipe-astuces » (rien d'autre dedans que ce fichier et images/),
   lu à l'adresse brute. Une astuce par jour, préparée puis validée, même texte et même image que Facebook et Instagram.
   À l'accueil : Daily dit bonjour, puis la carte « L'astuce de Daily » (titre, texte, étapes, image).
   Jour choisi à l'heure belge (Europe/Brussels). Cache local pour la journée (sr517_astuce).
   Fichier injoignable ou pas d'astuce ce jour-là : la dernière astuce connue, sinon un mot de Daily. Jamais de vide.
   Ne touche pas au moteur de recommandation. */
(function(root){
const doc=root.document,LS=root.localStorage,CLE='sr517_astuce',DERN='sr517_astuce_derniere',BASE='https://raw.githubusercontent.com/Kekeboy01/deliswipe-astuces/main/',URL_A=BASE+'astuces.json';
const esc=s=>String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const lire=k=>{try{return JSON.parse(LS.getItem(k)||'null')}catch(e){return null}};
const ecrire=(k,v)=>{try{LS.setItem(k,JSON.stringify(v))}catch(e){}};

/* jour au format AAAA-MM-JJ, à l'heure de Bruxelles */
function jour(d){d=d||new Date();
 try{const p={};for(const x of new Intl.DateTimeFormat('en-GB',{timeZone:'Europe/Brussels',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(d))p[x.type]=x.value;
  if(p.year&&p.month&&p.day)return p.year+'-'+p.month+'-'+p.day}catch(e){}
 const z=n=>String(n).padStart(2,'0');return d.getFullYear()+'-'+z(d.getMonth()+1)+'-'+z(d.getDate())}

/* nettoie une astuce venue du fichier (rien d'inconnu n'est affiché tel quel) */
function propre(a){if(!a||typeof a!=='object'||!/^\d{4}-\d{2}-\d{2}$/.test(String(a.date||''))||!String(a.titre||'').trim())return null;
 const img=String(a.image||'').trim();
 return {date:String(a.date),titre:String(a.titre).trim(),texte:String(a.texte||'').trim(),
  etapes:(Array.isArray(a.etapes)?a.etapes:[]).map(e=>String(e||'').trim()).filter(Boolean).slice(0,8),
  image:/^https:\/\/[^\s"'<>]+$/.test(img)?img:/^images\/[\w\-.]+\.(jpe?g|png|webp|gif)$/i.test(img)?BASE+img:'',
  categorie:String(a.categorie||'').trim(),bonjour:String(a.bonjour||'').trim().slice(0,160)}}
function liste(j){const t=Array.isArray(j)?j:(j&&Array.isArray(j.astuces)?j.astuces:[]);return t.map(propre).filter(Boolean).sort((a,b)=>a.date<b.date?-1:a.date>b.date?1:0)}

/* l'astuce du jour, sinon la plus récente déjà passée (jamais une astuce future) */
function choisir(l,j){let passee=null;for(const a of l){if(a.date===j)return {a,duJour:true};if(a.date<j)passee=a}return passee?{a:passee,duJour:false}:null}

let enCours=false,essaye=false;
function etat(){const j=jour(),c=lire(CLE);
 if(c&&c.jour===j&&c.a)return c;
 const d=lire(DERN);return d&&d.a?{jour:j,a:d.a,duJour:d.a.date===j,ancien:true}:{jour:j,a:null,duJour:false}}

function charger(force){const j=jour(),c=lire(CLE);
 if(!force&&((c&&c.jour===j&&c.duJour)||essaye||enCours))return Promise.resolve(etat());
 if(typeof root.fetch!=='function')return Promise.resolve(etat());
 enCours=true;essaye=true;
 return root.fetch(URL_A+'?j='+j,{cache:'no-store'}).then(r=>{if(!r||!r.ok)throw new Error('astuces '+(r&&r.status));return r.json()}).then(x=>{
  const ch=choisir(liste(x),j);
  if(ch){ecrire(CLE,{jour:j,a:ch.a,duJour:ch.duJour});ecrire(DERN,{a:ch.a})}
  enCours=false;majDom();return etat()}).catch(()=>{enCours=false;majDom();return etat()})}

/* Daily dit l'astuce dans une bulle de dialogue, au-dessus de lui (Daily vivant, en bas de l'écran), sur l'accueil.
   Elle s'ouvre seule une fois par jour ; « Merci Daily ! » la ferme jusqu'au lendemain.
   Sur l'accueil, une petite ligne « 💡 L'astuce du jour » sous « Bonjour » la rouvre. L'image sert aux réseaux, pas au site. */
const VUE='sr517_astuce_vue';let ouverte=false;
function dit(e){const a=e.a;return a?(e.duJour?(a.bonjour||'Bonjour ! Voici mon astuce du jour.'):'Bonjour ! Pas de nouvelle astuce aujourd’hui, je te remets la dernière.')
  :'Bonjour ! Mon astuce du jour arrive bientôt. En attendant, garde les plats qui te tentent, je m’occupe du reste.'}
function dialogue(){const e=etat(),a=e.a;
 const et=a&&a.etapes.length?`<ol class="ast7-et">${a.etapes.map(s=>`<li>${esc(s)}</li>`).join('')}</ol>`:'';
 return `<p class="ast7-b">${esc(dit(e))}</p>${a?`<p class="ast7-t">💡 ${esc(a.titre)}</p>${a.texte?`<p class="ast7-x">${esc(a.texte)}</p>`:''}${et}`:''}<button class="ast7-ok" data-ast7-fermer>Merci Daily !</button>`}
/* la ligne sur l'accueil (rouvre la bulle) */
function bloc(){const e=etat();if(!e.a)return '<div class="ast7z"></div>';
 return `<div class="ast7z"><button class="ast7-lien" data-ast7-ouvrir>💡 L’astuce du jour : <b>${esc(e.a.titre)}</b></button></div>`}
const surAccueil=()=>{try{const S=typeof state!=='undefined'?state:root.state;return S&&S.modal==null&&(S.view==='home'||S.view==='accueil7')}catch(e){return false}};
function ouvrir(){ouverte=true;style();let d=doc.getElementById('ast7-dlg');
 if(!d){d=doc.createElement('div');d.id='ast7-dlg';d.className='ast7-dlg';d.setAttribute('role','dialog');d.setAttribute('aria-label','L’astuce de Daily');doc.body.appendChild(d)}
 d.innerHTML=dialogue();d.hidden=false;try{doc.body.classList.add('ast7-ouvert')}catch(e){}}
function fermer(){ouverte=false;ecrire(VUE,jour());const d=doc.getElementById('ast7-dlg');if(d)d.remove();try{doc.body.classList.remove('ast7-ouvert')}catch(e){}}
function cacher(){const d=doc.getElementById('ast7-dlg');if(d)d.remove();try{doc.body.classList.remove('ast7-ouvert')}catch(e){}}
/* après chaque affichage : bulle ouverte seulement sur l'accueil, une fois par jour (ou si on l'a rouverte) */
function suivre(){if(!surAccueil()){cacher();return}
 if(ouverte||(lire(VUE)!==jour()&&etat().a))ouvrir()}
function majDom(){try{const z=doc.querySelector&&doc.querySelector('.ast7z');if(z&&'outerHTML' in z)z.outerHTML=bloc();suivre()}catch(e){}}

function style(){try{if(!doc.head||doc.getElementById('ast7-css'))return;const s=doc.createElement('style');s.id='ast7-css';
 s.textContent='.ast7z{margin:8px 0 2px}.ast7-lien{background:none;border:0;padding:4px 0;font:inherit;font-size:14px;color:#2F7054;text-align:left;cursor:pointer}.ast7-lien b{font-weight:600}'
 +'.ast7-dlg{position:fixed;z-index:60;right:12px;bottom:calc(140px + env(safe-area-inset-bottom));width:min(320px,calc(100vw - 24px));background:#fff;color:#293A32;border:1px solid #E9DCC3;border-radius:18px 18px 4px 18px;padding:12px 14px;box-shadow:0 6px 22px rgba(41,35,31,.18);font-size:14px;line-height:1.4;animation:ast7-in .35s ease}'
 +'.ast7-dlg::after{content:"";position:absolute;right:34px;bottom:-9px;width:16px;height:16px;background:#fff;border-right:1px solid #E9DCC3;border-bottom:1px solid #E9DCC3;transform:rotate(45deg)}.ast7-dlg{overflow:visible}'
 +'.ast7-dlg p{margin:0}.ast7-b{font-weight:700}.ast7-t{margin-top:8px!important;font-weight:700;color:#1B4D3E}.ast7-x{margin-top:2px!important}'
 +'.ast7-et{margin:4px 0 0;padding-left:18px}.ast7-et li{margin:1px 0}'
 +'.ast7-ok{margin-top:10px;border:0;border-radius:999px;background:#2F7054;color:#fff;font:inherit;font-weight:700;padding:7px 14px;cursor:pointer}'
 +'body.ast7-ouvert .dl-fab.dv7 .dv7-bulle{display:none}'
 +'@keyframes ast7-in{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}@media (prefers-reduced-motion:reduce){.ast7-dlg{animation:none}}';
 doc.head.appendChild(s)}catch(e){}}

/* insertion sur l'accueil, juste sous « Bonjour » */
function inserer(h){h=String(h||'');if(h.indexOf('ast7z')>=0)return h;const b=bloc();
 if(h.indexOf('home7')>=0&&h.indexOf('</header>')>=0)return h.replace('</header>','</header>'+b);
 return b+h}
if(typeof root.home==='function'){const h0=root.home;root.home=function(){style();charger();return inserer(h0.apply(this,arguments))}}
if(typeof root.render==='function'){const r0=root.render;root.render=function(){const o=r0.apply(this,arguments);try{suivre()}catch(e){}return o}}
try{doc.addEventListener('click',ev=>{const t=ev.target&&ev.target.closest&&ev.target.closest('[data-ast7-fermer],[data-ast7-ouvrir]');if(!t)return;
 if(t.dataset&&'ast7Ouvrir' in t.dataset)ouvrir();else fermer()})}catch(e){}

root.astuceDaily={jour,liste,choisir,charger,etat,bloc,inserer,propre,dialogue,ouvrir,fermer,suivre};
})(typeof window!=='undefined'?window:globalThis);
