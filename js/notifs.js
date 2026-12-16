/* DeliSwipe — RAPPELS PAR NOTIFICATION (6.5.1)
   Le téléphone calcule les rappels des 8 prochains jours d'après la semaine planifiée, et les confie au serveur,
   qui les envoie à l'heure (même app fermée) : 🍳 heure de cuisiner · 🧊 sortir la viande / le poisson du congélateur · 📅 préparer la semaine · 🛒 liste prête.
   Rien de personnel n'est envoyé : seulement le texte des rappels et l'adresse d'envoi du navigateur. Réglages : Profil → Mon compte → Notifications.
   iPhone : il faut d'abord installer l'app (Safari → Partager → Sur l'écran d'accueil). */
(function(root){
if(typeof state==='undefined'||typeof root.render!=='function')return;
const S=state,app=root.document.getElementById('app'),LS='deliswipe_notifs';
const SUPA='https://vpgmogaauycrozgitxnw.supabase.co',PUB='sb_publishable_m7z5qaPnCa9Zj-JHiomJrQ_W7cIfKuq',H={apikey:PUB,Authorization:'Bearer '+PUB,'Content-Type':'application/json'};
let R={on:false,id:null,endpoint:null,soir:'19:00',midi:'12:15',t:{cuisine:true,decongeler:true,semaine:true,courses:true},vu:0,refus:false};
try{R=Object.assign(R,JSON.parse(localStorage.getItem(LS)||'{}'));R.t=Object.assign({cuisine:true,decongeler:true,semaine:true,courses:true},R.t||{})}catch(e){}
const garder=()=>{try{localStorage.setItem(LS,JSON.stringify(R))}catch(e){}};
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const N=s=>String(s||'').toLowerCase().replace(/œ/g,'oe').normalize('NFD').replace(/[̀-ͯ]/g,'');
const rpc=(nom,args)=>fetch(SUPA+'/rest/v1/rpc/'+nom,{method:'POST',headers:H,body:JSON.stringify(args||{})}).then(async r=>{if(!r.ok)throw new Error((await r.text()).slice(0,120)||r.status);const t=await r.text();return t?JSON.parse(t):null});
const possible=()=>'serviceWorker' in navigator&&'PushManager' in root&&'Notification' in root;
const iphone=()=>/iphone|ipad|ipod/i.test(navigator.userAgent||'');
const installe=()=>{try{return root.matchMedia('(display-mode: standalone)').matches||navigator.standalone===true}catch(e){return false}};
const b64=s=>{const p='='.repeat((4-s.length%4)%4),b=(s+p).replace(/-/g,'+').replace(/_/g,'/'),r=atob(b),o=new Uint8Array(r.length);for(let i=0;i<r.length;i++)o[i]=r.charCodeAt(i);return o};

/* ---------- calcul des rappels ---------- */
function lundi(){let s='';try{s=JSON.parse(localStorage.getItem('sr517_weekStart')||'""')}catch(e){}if(s)return new Date(s+'T12:00:00');const t=new Date();t.setHours(12,0,0,0);t.setDate(t.getDate()-((t.getDay()+6)%7));return t}
const planDe=w=>w===(S.wk||0)?S.planner||{}:(S.plans&&S.plans[w])||{};
const jour=(w,d,hm)=>{const x=lundi();x.setDate(x.getDate()+w*7+d);const[h,m]=String(hm).split(':').map(Number);x.setHours(h||0,m||0,0,0);return x};
const hhmm=d=>String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0');
const VIANDE=/boeuf|porc|veau|agneau|poulet|dinde|canard|saucisse|chipolata|lard|steak|hache|merguez|escalope|boulette|cuisse|lapin|filet mignon|saumon|cabillaud|thon frais|poisson|crevette|colin|merlu|truite|scampi|calamar/;
function proteine(r){for(const l of String(r[4]||'').split('|')){const n=l.split(';')[0];if(VIANDE.test(N(n))&&!/bouillon|fond de|cube/.test(N(n)))return n}return null}
function calculer(){const out=[],now=Date.now(),JN=['lundi','mardi','mercredi','jeudi','vendredi','samedi','dimanche'];
 for(const w of [0,1]){const pl=planDe(w);
  for(const[k,id]of Object.entries(pl)){const[d,s]=k.split('-').map(Number);if(s>1)continue;const r=S.recipes[id];if(!r)continue;
   const repas=jour(w,d,s===0?R.midi:R.soir),min=Math.min(180,Math.max(15,Number(r[2])||30)),moment=s===0?'midi':'soir';
   if(R.t.cuisine){const q=new Date(repas.getTime()-(min+5)*60000);if(q>now)out.push({cle:`c${w}-${k}`,quand:q.toISOString(),titre:'🍳 C’est l’heure de cuisiner',texte:`${r[1]} — lance-toi maintenant pour manger vers ${hhmm(repas)}.`,url:'./'})}
   const p=proteine(r);if(R.t.decongeler&&p){const q=jour(w,d-1,'20:30');if(q>now)out.push({cle:`d${w}-${k}`,quand:q.toISOString(),titre:'🧊 Pense à demain',texte:`Pour demain ${moment} (${r[1]}) : si ${p} est au congélateur, c’est le moment de le passer au frigo.`,url:'./'})}
  }}
 const vide=w=>!Object.keys(planDe(w)).some(k=>/-(0|1)$/.test(k));
 if(R.t.semaine&&vide(1)){const q=jour(0,6,'10:00');if(q>now)out.push({cle:'s1',quand:q.toISOString(),titre:'📅 Ta semaine prochaine',texte:'Elle n’est pas encore prête : 2 minutes avec Daily et ta liste de courses est faite.',url:'./'})}
 if(R.t.semaine&&vide(0)){const q=new Date();q.setDate(q.getDate()+1);q.setHours(10,0,0,0);out.push({cle:'s0',quand:q.toISOString(),titre:'📅 On prépare ta semaine ?',texte:'Garde les plats qui te tentent, je range tout et je fais la liste de courses.',url:'./'})}
 if(R.t.courses){for(const w of [0,1]){if(vide(w))continue;const q=jour(w,-1,'10:30');if(q>now){out.push({cle:'k'+w,quand:q.toISOString(),titre:'🛒 Ta liste de courses est prête',texte:'Tout est rangé par rayon. Bonne journée de courses !',url:'./'});break}}}
 return out.sort((a,b)=>a.quand<b.quand?-1:1).slice(0,60)}

/* ---------- abonnement + envoi au serveur ---------- */
let dernier='';
async function planifier(force){if(!R.on||!R.id||!R.endpoint)return;const L=calculer(),j=JSON.stringify([L,R.soir,R.midi,R.t]);if(!force&&j===dernier)return;
 try{await rpc('push_planifier',{id:R.id,endpoint:R.endpoint,rappels:L});dernier=j}catch(e){if(/inconnu/.test(String(e))){R.on=false;R.id=null;garder()}}}
async function activer(){if(!possible())throw new Error(iphone()&&!installe()?'iphone':'navigateur');
 const perm=await Notification.requestPermission();if(perm!=='granted'){R.refus=true;garder();throw new Error('refus')}
 const reg=await navigator.serviceWorker.ready;const cle=await rpc('push_cle_publique');if(!cle)throw new Error('serveur');
 let sub=await reg.pushManager.getSubscription();if(!sub)sub=await reg.pushManager.subscribe({userVisibleOnly:true,applicationServerKey:b64(cle)});
 const js=sub.toJSON();const id=await rpc('push_inscrire',{endpoint:js.endpoint,p256dh:js.keys.p256dh,auth:js.keys.auth});
 R.on=true;R.id=id;R.endpoint=js.endpoint;R.refus=false;garder();await planifier(true)}
async function desactiver(){try{if(R.id)await rpc('push_desinscrire',{id:R.id,endpoint:R.endpoint})}catch(e){}
 try{const reg=await navigator.serviceWorker.ready;const s=await reg.pushManager.getSubscription();if(s)await s.unsubscribe()}catch(e){}R.on=false;R.id=null;R.endpoint=null;garder()}
const MSG={iphone:'Sur iPhone, installe d’abord l’app : dans Safari, touche Partager puis « Sur l’écran d’accueil », et rouvre DeliSwipe depuis l’icône.',navigateur:'Ton navigateur ne permet pas les notifications. Essaie avec Chrome, ou installe l’app.',refus:'Les notifications sont bloquées. Autorise-les dans les réglages du téléphone (Notifications → DeliSwipe ou Chrome), puis réessaie.',serveur:'Le serveur ne répond pas. Réessaie dans un moment.'};
const msgErr=e=>MSG[String(e&&e.message)]||('Ça n’a pas marché : '+String(e&&e.message||e));

/* ---------- réglages dans le Profil ---------- */
let etat='';
function reglages(){const L=R.on?calculer():[],prochain=L[0];
 const cb=(k,l)=>`<label class="nt7"><input type="checkbox" data-ntt="${k}" ${R.t[k]?'checked':''}><span>${l}</span></label>`;
 return `<summary>Notifications${R.on?' <small class="muted">activées</small>':''}</summary><div>
 <p class="muted small">Je te préviens au bon moment, même quand l’app est fermée.</p>
 ${R.on?`${cb('cuisine','🍳 L’heure de commencer à cuisiner')}${cb('decongeler','🧊 Sortir la viande ou le poisson du congélateur, la veille à 20 h 30')}${cb('semaine','📅 Préparer la semaine (dimanche matin)')}${cb('courses','🛒 Liste de courses prête')}
 <div class="row6"><span>On mange le midi vers</span><input type="time" data-ntmidi value="${esc(R.midi)}"></div>
 <div class="row6"><span>On mange le soir vers</span><input type="time" data-ntsoir value="${esc(R.soir)}"></div>
 <p class="muted small">${L.length?`${L.length} rappel${L.length>1?'s':''} prévu${L.length>1?'s':''}. Le prochain : ${new Date(prochain.quand).toLocaleString('fr-BE',{weekday:'long',hour:'2-digit',minute:'2-digit'})} — ${esc(prochain.titre.replace(/^\S+\s/,''))}.`:'Aucun rappel pour l’instant : planifie ta semaine et ils se rempliront tout seuls.'}</p>
 <div class="actions"><button class="btn secondary" data-ntessai>Envoyer un essai</button><button class="btn secondary" data-ntoff>Désactiver</button></div>`
 :`<button class="btn wide" data-nton>🔔 Activer les rappels</button>`}
 ${etat?`<p class="${/^✅/.test(etat)?'bgain':'bwarn'}">${esc(etat)}</p>`:''}</div>`}
function injecter(){if(S.view!=='profile')return;const lst=app.querySelector('.prof7 .grp7 .lst7');if(!lst||lst.querySelector('[data-sec="notifs"]'))return;
 const d=root.document.createElement('details');d.className='sec6 sec7';d.dataset.sec='notifs';if(S.secOpen==='notifs')d.open=true;d.innerHTML=reglages();lst.appendChild(d)}
/* petite invitation sur l'Accueil, une fois la semaine prête */
function invitation(){if(S.view!=='home'||R.on||R.refus||!possible()||Date.now()-R.vu<3*864e5)return;const h7=app.querySelector('.home7'),ap=h7&&h7.querySelector('.sem7');if(!h7||!ap||h7.querySelector('.ntinv'))return;
 if(!Object.keys(S.planner||{}).length)return;
 const div=root.document.createElement('div');div.className='panel ntinv';div.innerHTML=`<p><b>Je te préviens ?</b> L’heure de cuisiner, sortir la viande du congélateur la veille, préparer la semaine…</p><div class="actions"><button class="btn" data-nton>🔔 Oui, préviens-moi</button><button class="btn secondary" data-ntplus>Plus tard</button></div>`;ap.after(div)}
const render0=root.render;root.render=function(){render0.apply(this,arguments);try{injecter();invitation()}catch(e){}clearTimeout(root.__ntT);root.__ntT=setTimeout(()=>planifier(false),4000)};
const rafraichir=()=>{const d=app.querySelector('[data-sec="notifs"]');if(d){const o=d.open;d.innerHTML=reglages();d.open=o}};
app.addEventListener('click',async e=>{const b=e.target.closest&&e.target.closest('button');if(!b)return;const D=b.dataset;
 if(D.nton!==undefined){e.stopPropagation();etat='…';rafraichir();try{await activer();etat='✅ C’est activé ! Je te préviendrai au bon moment.';S.secOpen='notifs'}catch(x){etat=msgErr(x)}R.vu=Date.now();garder();root.render();return}
 if(D.ntoff!==undefined){e.stopPropagation();await desactiver();etat='Notifications désactivées.';rafraichir();return}
 if(D.ntplus!==undefined){e.stopPropagation();R.vu=Date.now();garder();b.closest('.ntinv').remove();return}
 if(D.ntessai!==undefined){e.stopPropagation();try{const q=new Date(Date.now()-1000).toISOString();await rpc('push_planifier',{id:R.id,endpoint:R.endpoint,rappels:[...calculer(),{cle:'essai',quand:q,titre:'👋 Coucou, c’est Daily',texte:'Les rappels marchent ! Tu recevras les vrais au bon moment.',url:'./'}]});dernier='';
  /* on demande l'envoi tout de suite au lieu d'attendre le passage automatique (toutes les 5 min) */
  let parti=false;try{const r=await fetch(SUPA+'/functions/v1/rappels-push',{method:'POST',headers:H,body:'{}'});const j=await r.json().catch(()=>null);parti=!!(j&&j.envoyes>0)}catch(x){}
  etat=parti?'✅ Essai envoyé : la notification arrive dans quelques secondes (sur ta montre aussi, si elle est reliée).':'✅ Essai programmé : la notification arrive dans les 5 minutes (tu peux fermer l’app).'}catch(x){etat=msgErr(x)}rafraichir();return}
},true);
app.addEventListener('change',e=>{const t=e.target,D=t.dataset||{};let ch=false;
 if(D.ntt){R.t[D.ntt]=t.checked;ch=true}if(D.ntsoir!==undefined&&t.value){R.soir=t.value;ch=true}if(D.ntmidi!==undefined&&t.value){R.midi=t.value;ch=true}
 if(ch){garder();planifier(true).then(rafraichir)}},true);
root.document.addEventListener('visibilitychange',()=>{if(root.document.visibilityState==='hidden')planifier(false)});
setTimeout(()=>{if(R.on&&possible()&&Notification.permission!=='granted'){R.on=false;garder()}planifier(true)},3000);
root.SRNotifs={calculer,activer,desactiver,planifier,etat:()=>R};
})(window);
