/* DeliSwipe — INSTALLER L'APPLICATION (6.4.1 ; 6.5.4 : plus de bouton « Installer maintenant » : sur plusieurs tablettes et téléphones
   (Lenovo, Samsung), il affichait « application installée » sans rien installer. Seul le menu ⋮ de Chrome marche partout → on guide vers lui).
   Tant que DeliSwipe n'est pas sur le Play Store, on l'installe depuis le site (application web).
   - En haut du Profil : un encadré « 📲 Installer l'application » avec un bouton direct quand le téléphone le permet,
     sinon les gestes exacts selon le téléphone (Chrome Android, Samsung Internet, iPhone/Safari, ordinateur).
   - L'encadré disparaît quand l'app est déjà installée (ouverte depuis l'icône).
   - root.SRInstall.bloc() est aussi utilisé par la visite guidée de Daily. Rien n'est envoyé nulle part. */
(function(root){
if(typeof state==='undefined'||typeof root.render!=='function')return;
const S=state,app=root.document.getElementById('app'),nav=root.navigator||{};
let invite=null,dejaLa=false;
/* 6.5.3 : le navigateur dit « installée » alors qu'on ne la trouve pas ? On détecte une app déjà installée sur ce téléphone (Chrome Android) */
try{if(nav.getInstalledRelatedApps)nav.getInstalledRelatedApps().then(L=>{dejaLa=!!(L&&L.length);if(dejaLa&&(S.view==='profile'||S.view==='tuto'))root.render()}).catch(()=>{})}catch(e){}
root.addEventListener('beforeinstallprompt',e=>{e.preventDefault();invite=e;if(S.view==='profile'||S.view==='tuto')root.render()});
root.addEventListener('appinstalled',()=>{invite=null;if(S.view==='profile')root.render()});
const installe=()=>{try{return /[?&]source=pwa/.test(root.location.search)|| root.matchMedia('(display-mode: standalone)').matches||root.matchMedia('(display-mode: minimal-ui)').matches||nav.standalone===true}catch(e){return false}};
const ua=String(nav.userAgent||'');
const iphone=/iPhone|iPad|iPod/i.test(ua)||(/Macintosh/.test(ua)&&nav.maxTouchPoints>1);
const samsung=/SamsungBrowser/i.test(ua),android=/Android/i.test(ua),safariIos=iphone&&!/CriOS|FxiOS|EdgiOS/i.test(ua);
const ETAPES={
 chrome:['📱 <b>Android, téléphone ou tablette : avec Chrome</b>','Ouvre <b>deliswipe.com dans Chrome</b> (l’appli Chrome, pas Samsung Internet).','Touche les <b>⋮</b> en haut à droite de Chrome.','Choisis <b>« Installer l’application »</b> (ou <b>« Ajouter à l’écran d’accueil »</b> puis <b>« Installer »</b>, pas « Créer un raccourci »).','Confirme avec <b>Installer</b>. L’icône arrive parfois seulement dans la <b>liste de toutes tes applis</b> : appui long dessus → « Ajouter à l’écran d’accueil ».','Chrome dit « déjà installée » mais tu ne la vois pas ? Cherche DeliSwipe dans toutes tes applis, ou désinstalle-la (Réglages → Applications) et recommence.'],
 samsung:['📱 <b>Samsung Internet</b>','Touche le menu <b>≡</b> en bas à droite.','Choisis <b>« Ajouter page à »</b> puis <b>« Écran d’accueil »</b> (pas « Favoris » ni « Applications »).','Confirme : l’icône DeliSwipe apparaît sur ton écran.','Il dit « déjà installée » ? Cherche DeliSwipe dans la liste de tes applis. Le plus fiable : ouvre deliswipe.com dans <b>Chrome</b> et installe-la depuis Chrome.'],
 iphone:['🍏 <b>iPhone / iPad</b>','Ouvre deliswipe.com dans <b>Safari</b> (obligatoire sur iPhone).','Touche le bouton <b>Partager</b> (le carré avec une flèche vers le haut).','Choisis <b>« Sur l’écran d’accueil »</b> puis <b>Ajouter</b>.'],
 pc:['💻 <b>Ordinateur (Chrome ou Edge)</b>','Clique sur la petite icône d’installation à droite de la barre d’adresse (un écran avec une flèche).','Ou menu <b>⋮</b> → <b>« Installer DeliSwipe »</b>.','DeliSwipe s’ouvre ensuite dans sa propre fenêtre.']};
const liste=k=>{const [t,...e]=ETAPES[k];return `<div class="inst-e"><p>${t}</p><ol>${e.map(x=>`<li>${x}</li>`).join('')}</ol></div>`};
function bloc(court){
 if(installe())return '';
 if(court)return '';  /* visite guidée : le texte est déjà dans la bulle de Daily */
 const moi=iphone?'iphone':android?'chrome':'pc',autres=['chrome','samsung','iphone','pc'].filter(k=>k!==moi);
 return `<div class="panel inst6"><h3>📲 Installer l’application</h3>
  <p>DeliSwipe n’est <b>pas encore sur le Play Store</b> : installe-la directement depuis ce site. C’est <b>gratuit</b>, ça prend 10 secondes, et elle s’ouvre comme une vraie app : icône sur ton écran, plein écran, et ta liste de courses marche même sans connexion.</p>
  ${dejaLa?`<div class="bgain"><p><b>Elle est déjà installée sur ce téléphone</b>, mais tu es dans le navigateur. Ouvre-la depuis son icône :</p><ol><li>Va dans la liste de <b>toutes tes applis</b> (glisse vers le haut sur l’écran d’accueil) et cherche <b>DeliSwipe</b>.</li><li>Pour remettre l’icône sur l’écran : appui long sur DeliSwipe → <b>Ajouter à l’écran d’accueil</b>.</li><li>Tu ne la trouves pas ? Réglages du téléphone → Applications → DeliSwipe → <b>Désinstaller</b>, puis reviens ici et installe-la à nouveau.</li></ol></div>`:''}
  ${iphone&&!safariIos?'<p class="bwarn">Sur iPhone, l’installation se fait seulement depuis <b>Safari</b> : ouvre deliswipe.com dans Safari.</p>':''}
  ${court?'':`${liste(moi)}
  <details class="inst-autres"><summary>Autre téléphone ou ordinateur ?</summary>${autres.map(liste).join('')}</details>`}</div>`}
root.SRInstall={bloc,installe};
/* en haut du Profil */
const profile0=root.profile;root.profile=function(){const out=profile0.apply(this,arguments),b=bloc(false);if(!b)return out;
 const k='</p>',i=out.indexOf(k);return i>=0&&i<600?out.slice(0,i+k.length)+b+out.slice(i+k.length):b+out};
app.addEventListener('click',async e=>{const btn=e.target.closest&&e.target.closest('button');if(!btn||btn.dataset.instnow===undefined)return;e.stopPropagation();e.preventDefault();
 if(!invite)return;try{invite.prompt();const r=await invite.userChoice;invite=null;if(r&&r.outcome==='accepted'&&typeof root.toast==='function')root.toast('DeliSwipe s’installe sur ton téléphone 🎉')}catch(x){}root.render()},true);
})(window);
