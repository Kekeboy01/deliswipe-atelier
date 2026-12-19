import fs from 'fs'; import vm from 'vm'; import assert from 'assert';
const html=fs.readFileSync(new URL('./demo-20-swipes.html',import.meta.url),'utf8');
const logic=html.split('/*__LOGIC_START__*/')[1].split('/*__LOGIC_END__*/')[0];
const ctx={}; vm.createContext(ctx); vm.runInContext(logic+';this.MEALS=MEALS;this.newProfile=newProfile;this.learn=learn;this.bilan=bilan;this.reconstitue=reconstitue;',ctx);
const {MEALS,newProfile,learn,bilan,reconstitue}=ctx;
assert.equal(MEALS.length,20,'20 cartes');
assert.equal(new Set(MEALS.map(m=>m.t)).size,20,'titres uniques');
MEALS.forEach(m=>{assert.ok(m.p&&m.s&&m.v&&m.c&&m.x.length,m.t+' repas complet principal+féculent+légume')});
assert.ok(!MEALS.some(m=>/vin chaud|tiramisu/i.test(m.t)),'pas de boisson/dessert seul');
// profil 1 : aime poulet/crémeux, déteste thon/moules/tofu/épicé
let p=newProfile(); MEALS.forEach(m=>learn(p,m,['poulet','bœuf','mozzarella','œufs'].includes(m.p)));
let b=bilan(p),r=reconstitue(p);
assert.ok(b.aimes.some(i=>i.k==='poulet'),'poulet aimé détecté');
assert.ok(b.evites.some(i=>i.k==='thon'),'thon évité détecté');
assert.ok(!['thon','moules','tofu'].includes(r.p),'reconstitution évite le détesté: '+r.p);
assert.equal(b.gardes+b.passes,20);
// profil 2 : tout passer -> pas de crash, reconstitution prudente
p=newProfile(); MEALS.forEach(m=>learn(p,m,false)); b=bilan(p); r=reconstitue(p);
assert.equal(b.gardes,0); assert.ok(r.titre.length>5);
// profil 3 : tout garder
p=newProfile(); MEALS.forEach(m=>learn(p,m,true)); b=bilan(p);
assert.equal(b.evites.length,0,'rien évité si tout gardé');
// un seul refus ne condamne pas : confiance basse
p=newProfile(); learn(p,MEALS[5],false); b=bilan(p);
const thon=b.evites.find(i=>i.k==='thon'); assert.ok(!thon||thon.conf<=60,'1 refus = confiance prudente');
// charte couleurs présente, pas de magenta pub
assert.ok(html.includes('#F27D68')&&html.includes('#6D7C6D')&&html.includes('#FFF4E0'),'charte logo');
assert.ok(!/#A92F54/i.test(html),'pas de magenta app dans la pub/démo');
console.log('Tests OK — profil1 bilan aimés:',bilan((()=>{let q=newProfile();MEALS.forEach(m=>learn(q,m,['poulet','bœuf','mozzarella','œufs'].includes(m.p)));return q})()).aimes.map(i=>i.k).join(', '));
let q=newProfile();MEALS.forEach(m=>learn(q,m,['poulet','bœuf','mozzarella','œufs'].includes(m.p)));console.log('Reconstitution profil1:',reconstitue(q).titre);console.log('Évités profil1:',bilan(q).evites.map(i=>i.k+' '+i.conf+'%').join(', '));
