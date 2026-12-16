/* DeliSwipe — QUESTIONS DE DAILY AU BON MOMENT (7.7.0, demande de Jérémy du 13/12/2026).
   Le parcours de départ ne pose plus que 2 questions (qui mange, allergies). Les autres ne disparaissent pas :
   Daily les pose plus tard, une seule à la fois, dans une bulle, quand elles servent :
   - au premier swipe : grossesse ou souci de santé (sécurité d'abord), puis le régime, puis le temps de cuisine ;
   - en ouvrant une recette : le matériel (four, air fryer…).
   Une question n'est posée que si la réponse manque dans le profil. « Plus tard » les met en pause jusqu'au prochain lancement.
   Les réponses vont dans les mêmes champs du profil qu'avant (rien ne change dans le moteur). */
(function(root){
if(typeof state==='undefined'||typeof root.render!=='function')return;
const S=state,P=()=>S.profile,doc=root.document;
const ses=root.sessionStorage,PAUSE='deliswipe_q7_pause';
let pause=false;const enPause=()=>{if(pause)return true;try{return ses.getItem(PAUSE)==='1'}catch(e){return false}};
/* bulle propre (dailySay est volontairement muet sur certains écrans, dont le swipe) */
const say=(t,body)=>`<div class="q7-r"><img class="q7-fig" src="./assets/daily/master/daily-master.png" alt="" width="40" height="40"><div class="q7-b">${t}</div></div>`+body;
const chips=L=>`<div class="chips">${L.map(([d,l,on])=>`<button class="chip ${on?'on':''}" data-q7="${d}"${on!=null?` aria-pressed="${!!on}"`:''}>${l}</button>`).join('')}<button class="chip" data-q7="pause">Plus tard</button></div>`;
const actif=()=>!!P().mode7&&!enPause();
let eq=null;/* matériel coché, avant de valider */
const Q=[
 {id:'sante',ou:'swipe',manque:()=>!P().saSt7,
  html:()=>say('<b>Une question importante :</b> quelqu’un à table attend un bébé ou a un souci de santé ?<br><small>Pendant la grossesse, j’écarte les plats à risque (listeria, toxoplasmose).</small>',
   chips([['sante|non','Non, rien à signaler'],['sante|enceinte','Oui, une grossesse'],['sante|autre','Un autre souci de santé']]))},
 {id:'regime',ou:'swipe',manque:()=>!P().diet,
  html:()=>say('<b>Chez toi, on mange plutôt comment ?</b>',chips((typeof DIETS!=='undefined'?DIETS:[]).map(([v,l])=>['diet|'+v,l])))},
 {id:'temps',ou:'swipe',manque:()=>!P().cookTime,
  html:()=>say('<b>En semaine, tu as combien de temps pour cuisiner ?</b>',chips([['temps|15','15 min'],['temps|30','30 min'],['temps|45','45 min'],['temps|60','J’ai le temps']]))},
 {id:'materiel',ou:'recette',manque:()=>!(P().equipment||[]).length,
  html:()=>{const L=eq||[];return say('<b>Qu’est-ce que tu as dans ta cuisine ?</b><br><small>Si tu n’as pas de four, je te propose une version sans four.</small>',
   chips([['four','Four'],['plaques','Plaques'],['micro-ondes','Micro-ondes'],['air fryer','Air fryer'],['robot / mixeur','Robot / mixeur']].map(([v,l])=>['eq|'+v,l,L.includes(v)])).replace('<button class="chip" data-q7="pause">',`<button class="chip" data-q7="eqok" ${L.length?'':'disabled'}>Valider</button><button class="chip" data-q7="pause">`))}}];
const suivante=ou=>actif()?Q.find(q=>q.ou===ou&&q.manque()):null;
const bloc=q=>q?`<section class="panel q7" data-q7id="${q.id}" aria-live="polite">${q.html()}</section>`:'';
root.questions7={suivante,Q};
/* au swipe : en tête de l'écran */
{const sw0=root.swipe;if(typeof sw0==='function')root.swipe=function(){const h=sw0.apply(this,arguments);try{return S.view==='swipe'?bloc(suivante('swipe'))+h:h}catch(e){return h}}}
/* dans une recette : sous le bouton de fermeture */
{const md0=root.modal;if(typeof md0==='function')root.modal=function(){const h=md0.apply(this,arguments);try{const b=bloc(suivante('recette'));if(!b)return h;const i=h.indexOf('</button>');return i<0?h:h.slice(0,i+9)+b+h.slice(i+9)}catch(e){return h}}}
function recharger(){if(S.view==='swipe'&&typeof root.loadPhase==='function'){try{return root.loadPhase()}catch(e){}}root.render()}
doc.addEventListener('click',ev=>{const b=ev.target.closest&&ev.target.closest('[data-q7]');if(!b||!b.dataset||b.dataset.q7==null)return;ev.preventDefault();ev.stopImmediatePropagation();
 const[k,v]=b.dataset.q7.split('|'),p=P(),sv=()=>root.save&&root.save();
 if(k==='pause'){pause=true;try{ses.setItem(PAUSE,'1')}catch(e){}return root.render()}
 if(k==='sante'){if(v==='autre'){p.saSt7='oui';sv();S.modal=null;S.view='profile';root.render();root.scrollTo&&root.scrollTo(0,0);root.toast&&root.toast('Daily : note-le dans ta fiche Santé, je m’adapte.');return}
  p.saSt7=v==='non'?'non':'oui';p.sante7=v==='enceinte'?Array.from(new Set((p.sante7||[]).concat('enceinte'))):(p.sante7||[]).filter(x=>x!=='enceinte');if(v==='enceinte')p.grossProt=true;
  sv();if(typeof root.appliquer7==='function')root.appliquer7();if(v==='enceinte'){root.toast&&root.toast('Protection grossesse activée : plats à risque écartés.');return recharger()}return root.render()}
 if(k==='diet'){p.diet=v;sv();return v==='omnivore'||v==='flexitarien'?root.render():recharger()}
 if(k==='temps'){p.cookTime=v;if(S.week)S.week.time=Math.max(20,Number(v));sv();return root.render()}
 if(k==='eq'){eq=eq||[];const i=eq.indexOf(v);i<0?eq.push(v):eq.splice(i,1);return root.render()}
 if(k==='eqok'&&eq&&eq.length){p.equipment=eq.slice();eq=null;sv();root.toast&&root.toast('Daily : noté, j’adapte les recettes à ton matériel.');return root.render()}
},true);
})(window);
