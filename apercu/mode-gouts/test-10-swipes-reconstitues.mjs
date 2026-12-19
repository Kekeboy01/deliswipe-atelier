import fs from 'fs'; import vm from 'vm'; import assert from 'assert';
const html=fs.readFileSync(new URL('./demo-10-swipes-reconstitues.html',import.meta.url),'utf8');
const logic=html.split('/*__LOGIC_START__*/')[1].split('/*__LOGIC_END__*/')[0];
const ctx={}; vm.createContext(ctx);
vm.runInContext(logic+';this.TRANSFOS=TRANSFOS;this.dislikesFromProfile=dislikesFromProfile;this.selectRound3=selectRound3;this.bilanConversion=bilanConversion;this.parseState=parseState;this.serializeState=serializeState;',ctx);
const {TRANSFOS,dislikesFromProfile,selectRound3,bilanConversion,parseState,serializeState}=ctx;

// Chaque transformation : base détestée dans l'avant, absente de l'après, substitut présent
assert.ok(TRANSFOS.length>=18,'pool transformations: '+TRANSFOS.length);
TRANSFOS.forEach(t=>{assert.ok(t.avant.toLowerCase().includes(t.dislike.split(' ')[0]),t.dislike+' dans le plat original');
 assert.ok(!t.apres.toLowerCase().includes(t.dislike),t.dislike+' absent du plat reconstitué: '+t.apres);
 assert.ok(t.sub&&t.role&&t.texture,t.dislike+' rôle+texture documentés')});

// Profil gardé rounds 1-2 : confirmés d'abord, prédictions fortes ensuite
const prof={tests:{thon:{like:false},moules:{like:false},anchois:{like:true}},
 ing:{tofu:{sum:-1.2},poulet:{sum:2}}};
const preds=[{ing:'olives',p:.74,pct:74},{ing:'thon',p:.8,pct:80},{ing:'maïs',p:.3,pct:30}];
const dis=dislikesFromProfile(prof,preds);
assert.equal(dis[0].force,3);assert.ok(dis.some(d=>d.ing==='thon'&&d.source.includes('confirmé')));
assert.ok(!dis.some(d=>d.ing==='anchois'),'innocenté exclu');
assert.ok(dis.some(d=>d.ing==='olives')&&!dis.some(d=>d.ing==='maïs'),'prédiction forte seulement');

// Sélection : 10 cartes uniques, dégoûts du profil en tête, diversité familles
const deck=selectRound3(dis);
assert.equal(deck.length,10);assert.equal(new Set(deck.map(c=>c.dislike)).size,10,'bases uniques');
assert.ok(['thon','moules'].includes(deck[0].dislike)&&['thon','moules'].includes(deck[1].dislike),'confirmés en premier');
const parFam={};deck.forEach(c=>parFam[c.fam]=(parFam[c.fam]||0)+1);
assert.ok(Math.max(...Object.values(parFam))<=4,'diversité familles: '+JSON.stringify(parFam));
deck.forEach(c=>assert.ok(c.source&&c.avant&&c.apres,'carte avant/après complète'));

// Sans profil : 10 cartes profil moyen quand même
const deckVide=selectRound3([]);assert.equal(deckVide.length,10);

// Bilan conversion
const b=bilanConversion(deck,[true,true,true,true,true,true,true,false,false,false]);
assert.equal(b.convertis.length,7);assert.equal(b.taux,70);assert.ok(b.phrase.length>20);
assert.equal(bilanConversion(deck,Array(10).fill(false)).taux,0);
assert.equal(bilanConversion(deck,Array(10).fill(true)).convertis.length,10);

// Persistance round 3 + lecture clé rounds 1-2
const st={deck,choix:[true,false],idx:2,profilTrouve:true};
assert.equal(parseState(serializeState(st)).idx,2);
assert.equal(parseState('pas du json'),null);
assert.ok(html.includes('deliswipe-20swipes-round2-v1'),'relit le profil gardé rounds 1-2');
assert.ok(html.includes('deliswipe-10swipes-round3-v1'),'garde le round 3');
assert.ok(html.includes('#F27D68')&&html.includes('#6D7C6D')&&html.includes('#FFF4E0'),'charte logo');
assert.ok(!/#A92F54/i.test(html),'pas de magenta app');
console.log('Tests round3 OK — pool:',TRANSFOS.length);
console.log('Deck profil exemple:',deck.map(c=>c.dislike+'→'+c.sub).join(', '));
console.log('Bilan 7/10:',b.phrase);
