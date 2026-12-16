/* DeliSwipe — RECHERCHE PAR FAMILLE 0.1 (6.4.0-beta.25).
   « poisson » trouve saumon, cabillaud, colin, thon… ; « bœuf » trouve steak, haché de bœuf, carbonnades… ;
   « viande », « porc », « volaille », « fruits de mer », « pâtes », « fromage », « végétarien » aussi.
   Plusieurs mots = toutes les conditions (« poisson riz »), « sans porc » retire une famille.
   On cherche dans le nom du plat et la liste d'ingrédients (pas dans les étapes : « servir avec une salade » ne compte pas). */
(function(root){
if(typeof root.searchRows!=='function')return;
const N=s=>String(s||'').toLowerCase().replace(/œ/g,'oe').normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/[’'`-]/g,' ').replace(/[^a-z0-9 ]/g,' ').replace(/\s+/g,' ').trim();
const F={
 poisson:/\b(poissons?|saumons?|cabillauds?|colin|merlus?|thon|truites?|sardines?|maquereaux?|lieu|dorades?|daurades?|bar|soles?|harengs?|eglefin|haddock|fletan|tilapia|panga|perches?|anchois|lotte|raie|rougets?|fish)\b/,
 mer:/\b(crevettes?|moules?|scampis?|calamars?|saint jacques|crabes?|homard|gambas|fruits de mer|seiches?|poulpe)\b/,
 boeuf:/\b(boeuf|steaks?(?! de (veau|dinde|poulet|porc|thon|saumon|soja|tofu))|entrecotes?|bavettes?|rumsteck|carbonnades?|americain|filet pur|bourguignon|cote a l os|rosbif|roti de boeuf)\b/,
 porc:/\b(porc|lardons?|jambon(?! de (dinde|poulet))|bacon|chipolatas?|saucisses?(?! de (poulet|dinde|boeuf|volaille|veau|soja))|chorizo|boudins?|filet mignon|lard|pancetta|rillettes|cotes? de porc|saucisson)\b/,
 volaille:/\b(poulets?|dindes?|volailles?|canard|pintade|magret|coquelet|chapon|nuggets?|cordon bleu)\b/,
 agneau:/\b(agneau|gigot|merguez|souris d agneau)\b/,
 veau:/\b(veau|blanquette)\b/,
 pates:/\b(pates|spaghettis?|tagliatelles?|penne|lasagnes?|macaronis?|coquillettes|fusillis?|tortellinis?|raviolis?|farfalle|linguine|nouilles)\b/,
 fromage:/\b(fromages?|emmental|gruyere|mozzarella|parmesan|chevre|comte|cheddar|feta|raclette|reblochon|camembert|brie|ricotta|mascarpone|herve|maredsous|maroilles|tartiflette)\b/
};
F.viande=new RegExp([F.boeuf,F.porc,F.volaille,F.agneau,F.veau,/\b(viandes?|haches?|boulettes?|lapin|gibier|kebab)\b/].map(r=>r.source).join('|'));
const ALIAS={poisson:'poisson',poissons:'poisson','fruits de mer':'mer','fruit de mer':'mer',boeuf:'boeuf','viande de boeuf':'boeuf',porc:'porc',cochon:'porc',volaille:'volaille',volailles:'volaille',viande:'viande',viandes:'viande',agneau:'agneau',veau:'veau',pates:'pates',pate:'pates',fromage:'fromage',fromages:'fromage'};
const VEGE=/^(vegetariens?|vegetariennes?|vege|veggie|sans viande)$/;
const STOP=new Set(['de','du','des','la','le','les','au','aux','et','a','avec','un','une','en','d','l','plat','plats','recette','recettes']);
const cible=r=>N(r[1])+' | '+String(r[4]||'').split('|').map(x=>N(x.split(';')[0])).join(' | ');
const sing=w=>w.length>3?w.replace(/(s|x)$/,''):w;
function analyser(q){q=N(q);const cond=[];let reste=q;
 for(const ph of ['fruits de mer','fruit de mer','viande de boeuf','sans viande']){const re=new RegExp('(sans )?\\b'+ph+'\\b');const m=reste.match(re);if(m){if(ph==='sans viande')cond.push({fam:'viande',sans:true});else cond.push({fam:ALIAS[ph],sans:!!m[1]});reste=reste.replace(m[0],' ')}}
 const mots=reste.split(' ').filter(Boolean);for(let i=0;i<mots.length;i++){let w=mots[i],sans=false;if(w==='sans'&&mots[i+1]){sans=true;w=mots[++i]}if(STOP.has(w))continue;
  if(VEGE.test(w)){cond.push({fam:'viande',sans:true},{fam:'poisson',sans:true},{fam:'mer',sans:true});continue}
  const fam=ALIAS[w]||ALIAS[sing(w)];cond.push(fam?{fam,sans}:{mot:w,sans})}
 return {q,cond}}
const SYN={chicon:['endive'],endive:['chicon'],patate:['pommes de terre'],pdt:['pommes de terre'],frite:['potatoes','frites'],champi:['champignon'],hache:['hache','boulette'],scampi:['crevette'],cabillau:['cabillaud'],cabiau:['cabillaud'],cabillot:['cabillaud'],saumond:['saumon']};
function correspond(r,c){const t=cible(r);if(c.fam)return F[c.fam].test(t);const w=c.mot,ws=sing(w);return t.includes(w)||t.includes(ws)||(SYN[ws]||[]).some(x=>t.includes(x))||N(r[3]).includes(ws)}
function points(r,cond){const ti=N(r[1]);let p=0;for(const c of cond){if(c.sans)continue;if(c.fam?F[c.fam].test(ti):ti.includes(sing(c.mot)))p+=2;else p+=1}return p}
const old=root.searchRows;
root.searchRows=function(){const raw=state.search.q||'';const {q,cond}=analyser(raw);if(!q||!cond.length)return old.apply(this,arguments);
 const base=state.recipes.filter(allowed).filter(r=>(state.search.type==='all'||searchType(r)===state.search.type)&&Number(r[2])<=state.search.time);
 const a=base.filter(r=>cond.every(c=>c.sans?!correspond(r,c):correspond(r,c))).map(r=>({r,p:points(r,cond),d:dislikeHit(r).length?1:0}));
 a.sort((x,y)=>(x.d-y.d)||(y.p-x.p)||((meta(y.r).populaire||0)-(meta(x.r).populaire||0)));
 return a.map(x=>x.r).slice(0,120)};
root.SRRecherche={analyser,F};
})(window);
