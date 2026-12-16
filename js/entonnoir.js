/* DeliSwipe — ENTONNOIR TESTEURS (6.5.6).
   6 étapes, comptées UNE seule fois par appareil (compteurs anonymes, aucun identifiant envoyé) :
   1 premier swipe · 2 premier plat gardé · 3 semaine créée · 4 courses ouvertes · 5 plat cuisiné (mode cuisine ouvert ou « je l'ai cuisiné ») · 6 retour la semaine suivante. */
(function(root){
if(typeof state==='undefined')return;
const S=state,P='deliswipe_f_';
const lire=k=>{try{return root.localStorage.getItem(P+k)}catch(e){return '1'}};
const ecrire=(k,v)=>{try{root.localStorage.setItem(P+k,v)}catch(e){}};
/* numéro de semaine (lundi = début) */
const semaine=()=>{const d=new Date();d.setHours(0,0,0,0);d.setDate(d.getDate()-((d.getDay()+6)%7));return Math.floor(d/6048e5)};
function etape(k){if(lire(k))return;ecrire(k,String(semaine()));if(root.SRServeur)root.SRServeur.compter(k)}
const app=root.document.getElementById('app');
if(app&&app.addEventListener)app.addEventListener('click',e=>{const b=e.target.closest&&e.target.closest('button');if(!b||!b.dataset)return;const D=b.dataset;
 if(D.swipe!==undefined){etape('f1_premier_swipe');if(D.swipe==='yes')etape('f2_plat_garde')}
 if(D.validateplanning!==undefined||D.autoplan!==undefined)etape('f3_semaine_creee');
 if(D.go==='shopping')etape('f4_courses');
 if(D.cooked!==undefined||D.cook!==undefined)etape('f5_plat_cuisine')},true);
/* filet de sécurité : écrans atteints autrement (menu du bas, liens) */
const h0=(S.hist||[]).length;
setInterval(()=>{if(S.view==='shopping')etape('f4_courses');if((S.hist||[]).length>h0)etape('f5_plat_cuisine')},2000);
/* retour : la semaine a été créée une semaine précédente et l'appli est rouverte cette semaine */
const w=Number(lire('f3_semaine_creee'));if(w&&semaine()>w)etape('f6_retour_semaine');
})(typeof window!=='undefined'?window:globalThis);
