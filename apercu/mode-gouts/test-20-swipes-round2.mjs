import fs from 'fs'; import vm from 'vm'; import assert from 'assert';
const html=fs.readFileSync(new URL('./demo-20-swipes-round2.html',import.meta.url),'utf8');
const logic=html.split('/*__LOGIC_START__*/')[1].split('/*__LOGIC_END__*/')[0];
const ctx={}; vm.createContext(ctx);
vm.runInContext(logic+';this.MEALS=MEALS;this.SUSPECTS=SUSPECTS;this.newProfile=newProfile;this.learn=learn;this.learnTest=learnTest;this.bilan=bilan;this.predictDislikes=predictDislikes;this.selectRound2=selectRound2;this.finalDislikes=finalDislikes;this.reconstitue=reconstitue;this.serializeState=serializeState;this.parseState=parseState;',ctx);
const {MEALS,SUSPECTS,newProfile,learn,learnTest,bilan,predictDislikes,selectRound2,finalDislikes,reconstitue,serializeState,parseState}=ctx;

// Pool de suspects : repas complets, suspect présent dans la carte
assert.ok(SUSPECTS.length>=40,'pool suspects large: '+SUSPECTS.length);
SUSPECTS.forEach(su=>{assert.ok(su.p&&su.s&&su.v&&su.c&&su.x.length,su.t+' repas complet');
 assert.ok([su.p,su.s,su.v,su.sauce,...su.ing].includes(su.suspect),su.suspect+' présent dans sa carte-test');
 assert.ok(su.prior>0&&su.prior<1,'prior valide '+su.suspect)});

// Profil exemple : aime poulet/bœuf/mozzarella/œufs, passe mer + épicé + légumineuses
let p=newProfile(); MEALS.forEach(m=>learn(p,m,['poulet','bœuf','mozzarella','œufs'].includes(m.p)));
const preds=predictDislikes(p);
const get=(list,ing)=>list.find(i=>i.ing===ing);
assert.ok(get(preds,'anchois').p>get(preds,'anchois').prior,'anchois: refus famille mer augmente la prédiction');
assert.ok(get(preds,'harissa').p>get(preds,'harissa').prior,'harissa: refus épicé augmente la prédiction');
assert.ok(get(preds,'fèves').p>get(preds,'fèves').prior,'fèves: refus légumineuses augmente la prédiction');
assert.ok(get(preds,'thon').p>0.5,'thon déjà passé = prédiction forte: '+get(preds,'thon').pct+'%');
// Profil qui garde tout : les prédictions redescendent sous le prior
let p2=newProfile(); MEALS.forEach(m=>learn(p2,m,true));
assert.ok(get(predictDislikes(p2),'anchois').p<get(preds,'anchois').p,'tout garder fait baisser les soupçons mer');

// Sélection round 2 : 20 cartes uniques, diversité familles, pas de principal déjà gardé
const sel=selectRound2(p);
assert.equal(sel.deck.length,20,'20 cartes-test');
assert.equal(new Set(sel.deck.map(d=>d.ing)).size,20,'suspects uniques');
const parFam={}; sel.deck.forEach(d=>parFam[d.fam]=(parFam[d.fam]||0)+1);
assert.ok(Math.max(...Object.values(parFam))<=3,'max 3 par famille: '+JSON.stringify(parFam));
assert.ok(!sel.deck.some(d=>['poulet','bœuf','mozzarella','œufs'].includes(d.ing)),'pas de test sur un principal déjà gardé');
sel.deck.forEach(d=>assert.ok(d.p&&d.s&&d.v&&d.pred>0,d.t+' carte complète avec prédiction'));

// Apprentissage carte-test : passer accuse le suspect bien plus que la base
let p3=newProfile(); MEALS.forEach(m=>learn(p3,m,['poulet','bœuf','mozzarella','œufs'].includes(m.p)));
const carteAnchois=sel.deck.find(d=>d.ing==='anchois')||selectRound2(p3).deck[0];
learnTest(p3,carteAnchois,false);
assert.ok(p3.ing[carteAnchois.ing].sum<-1,'suspect passé fortement accusé');
const base=[carteAnchois.p,carteAnchois.s,carteAnchois.v].find(k=>k!==carteAnchois.ing);
assert.ok(Math.abs(p3.ing[base].sum)<0.6,'base à peine touchée: '+base+' '+p3.ing[base].sum);

// Bilan final : confirmé si passé, innocenté si gardé malgré prédiction
sel.deck.forEach(d=>learnTest(p,d,d.ing!=='anchois'&&d.pred<0.45));
const fin=finalDislikes(sel.predictions,p);
const anchoisFin=get(fin,'anchois');
if(anchoisFin.teste)assert.ok(anchoisFin.p>anchoisFin.predPct/100,'passer la carte-test augmente la probabilité finale');
const confirmes=fin.filter(i=>i.teste&&i.p>=0.70).map(i=>i.ing);
const r=reconstitue(p,confirmes,sel.deck.filter(d=>p.tests[d.ing]&&p.tests[d.ing].like));
assert.ok(!confirmes.includes(r.p)&&!confirmes.includes(r.v),'reconstitution évite les confirmés: '+r.titre);
assert.ok(r.titre.length>5);

// Persistance : aller-retour état complet, rejet des données invalides
const state={phase:'r2',idx:7,prof:p,deck2:sel.deck,predictions:sel.predictions};
const relu=parseState(serializeState(state));
assert.equal(relu.phase,'r2'); assert.equal(relu.idx,7);
assert.equal(relu.prof.liked.length,p.liked.length,'profil relu intact');
assert.equal(relu.deck2.length,20,'deck round 2 relu');
assert.equal(parseState('pas du json'),null);
assert.equal(parseState('{"phase":"nimporte"}'),null);

// Tout passer / tout garder au round 1 : sélection sans crash
for(const like of [true,false]){let q=newProfile();MEALS.forEach(m=>learn(q,m,like));
 const s2=selectRound2(q);assert.equal(s2.deck.length,20);
 s2.deck.forEach(d=>learnTest(q,d,like));const f2=finalDislikes(s2.predictions,q);
 assert.ok(f2.every(i=>i.p>=0&&i.p<=1));assert.ok(reconstitue(q,[]).titre.length>5)}

// Charte couleurs, pas de magenta
assert.ok(html.includes('#F27D68')&&html.includes('#6D7C6D')&&html.includes('#FFF4E0'),'charte logo');
assert.ok(!/#A92F54/i.test(html),'pas de magenta app');
assert.ok(html.includes('localStorage'),'persistance locale présente');
console.log('Tests round2 OK — pool suspects:',SUSPECTS.length);
console.log('Prédictions profil exemple (top 8):',preds.slice(0,8).map(i=>i.ing+' '+i.pct+'%').join(', '));
console.log('Deck round 2:',sel.deck.map(d=>d.ing+'('+d.pct+'%)').join(', '));
console.log('Confirmés après tests simulés:',confirmes.join(', ')||'aucun');
console.log('Reconstitution:',r.titre);
