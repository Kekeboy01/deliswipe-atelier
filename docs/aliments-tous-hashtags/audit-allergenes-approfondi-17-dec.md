# Audit allergènes approfondi — 448 aliments (2026-12-17)

Demandé par Jérémy : repasser tout au crible, trouver les allergènes
possibles, ne pas déclarer « aucun allergène » sans raison, vérifier avec
des sources que les aliments sont OK pour les plans allergies établis.

**Avertissement inchangé, non affaibli : DeliSwipe fait attention mais
n'est pas infaillible : vérifie toujours les étiquettes.** Aucune promesse
médicale. L'étiquette du produit précis acheté prime toujours sur cette
table générique.

## Règle fail-closed (inchangée, renforcée par les données)

- `al` = allergène certain (constitutif / dérivé non exempté).
- `al_possibles` = allergène fréquent selon marque/recette, ou traces
  documentées sur étiquettes génériques de la famille.
- `al_inconnu: true` = composition générique inconnue.
- Profil allergie strict : exclu si allergène dans `al` **ou**
  `al_possibles`, ou si `al_inconnu`. `al: []` seul ne prouve l'absence
  que sans possible ni inconnu, et seulement pour l'aliment brut nature
  supposé (voir § Bruts).
- Aucun allergène certain/possible existant n'a été retiré dans cet audit :
  ajouts uniquement (947 ajouts de possibles, 278 aliments changés).
- Traces ≠ ingrédient : la mention « peut contenir des traces » est
  volontaire en UE ; son absence sur une marque ne prouve pas l'absence de
  contamination croisée. D'où les possibles par famille.
- Exceptions légales annexe II à ne pas confondre : sirop de
  glucose/dextrose et maltodextrines de blé, huile de soja entièrement
  raffinée, gélatine/ichtyocolle de poisson pour collage vin/bière,
  distillats (rhum). Si le dérivé exempté est vérifié sur l'étiquette, ne
  pas le coder `contient` ; origine inconnue = possible.
- Hors liste 14, à ne pas fusionner silencieusement : noix de coco,
  pignon de pin (rattaché ici aux fruits à coque en fail-closed, comme
  déjà fait), châtaigne/marron, graines de tournesol/courge/lin/chia/
  pavot. Une allergie à ces aliments n'est pas couverte par les 14.
- Pasteurisation ≠ allergène : lait/fromages génériques = statut
  cru/pasteurisé inconnu sauf mention ; « thermisé » ≠ pasteurisé.
  Grossesse : règle séparée déjà en place (lait cru et pâtes molles non
  cuites refusés, cuisson à cœur signalée), non modifiée ici.
- Traces vs ingrédient variable : cet audit verse les deux dans
  `al_possibles` (bloquant), conformément au fail-closed demandé.
  Alternative à trancher par Jérémy/Claude : champ séparé
  `al_traces_possibles` (avertissement étiquette sans exclusion
  automatique) pour les traces d'atelier seules — épices, graines,
  grains, pâtes sèches, fromages râpés, contact rayon poisson. Sans ce
  champ, ne pas retirer les possibles : le fail-closed protège, au prix
  d'une sur-exclusion mesurée au point 1 des incertitudes.
- Hors liste 14 (ANSES, allergènes émergents) : sarrasin, pignon de pin,
  kiwi, pois, lentilles, alpha-gal (viandes de mammifère), lait de
  chèvre/brebis comme risque spécifique. DeliSwipe couvre les 14 de
  l'annexe II, pas toutes les allergies : l'avertissement doit le dire.
  Arachide ≠ fruit à coque ; crustacés ≠ mollusques ; huile d'arachide
  même raffinée = arachide (aucune exemption, contrairement à l'huile de
  soja entièrement raffinée) ; « sans lactose » reste lait ; « sans
  gluten » <20 mg/kg n'efface pas la céréale déclarée (avoine comprise).

## Couverture avant → après

| Mesure | Avant | Après |
|---|---|---|
| Aliments | 448 | 448 |
| Avec allergène certain | 162 | 162 (aucun retrait, aucun ajout certain) |
| Avec `al_possibles` | 146 | **282** |
| `al_inconnu` | 1 (lait végétal) | **2** (+ blanquette de veau) |
| Sans certain, ni possible, ni inconnu | 209 | **131** |
| Aliments changés | — | 278 |
| Ajouts de possibles | — | 947 |

Possibles par type après : gluten 185, soja 174, sésame 145, lait 142,
arachides 134, fruits à coque 122, sulfites 117, œufs 106, céleri 101,
moutarde 96, lupin 93, crustacés 28, mollusques 27, poissons 13.
Détail aliment par aliment, avant/après et raison :
`changements-allergenes.json` (même dossier) et champ
`audit_allergenes_2026_12_17` dans `data/aliments-tous.json`.

## Ce qui était faux / trop optimiste, corrigé

- **Blanquette de veau** : plat composé à zéro allergène → `al_inconnu`
  + possibles lait, gluten, céleri, moutarde, soja, œufs, sulfites
  (sauce/liaison/bouillon inconnus).
- **Épices/herbes séchées** (22 : cumin, paprika, poivre, cannelle,
  herbes de Provence…) : zéro → possibles gluten, céleri, moutarde,
  sésame, arachides, fruits à coque, soja (atelier épices, céleri/
  moutarde cachés). Mélanges (curry, garam masala, zaatar, cinq épices…) :
  + lait, sulfites, lupin.
- **Graines** (chia, courge, lin, pavot, tournesol, sésame, cacahuètes,
  amandes…) : lignes partagées → sésame/arachide/fruits à coque/gluten/
  soja/lait/moutarde possibles.
- **Légumineuses** (pois chiches, lentilles, haricots, fèves, petits
  pois, germes/pousses de soja, edamame) : gluten, soja, sésame, lupin
  possibles (tri/conditionnement, lupin légumineuse protéinée).
- **Céréales naturellement sans gluten sans mention certifiée** (riz,
  quinoa, millet, polenta, sarrasin, nouilles/vermicelles/galettes de
  riz, farines de riz/sarrasin/pois chiches/maïs, lait/noix de coco,
  marrons) : gluten, soja, sésame, lupin possibles. « Sans gluten »
  vérifié sur étiquette (≤20 mg/kg) reste la seule preuve.
- **Pâtes de blé / boulgour / semoule / farine / avoine** : certain
  gluten conservé, + œufs, lait, soja, sésame, lupin possibles.
  **Boulangerie** (pains, tortillas, pâtes à tarte/pizza, biscuits,
  spéculoos) : + arachides/fruits à coque/sésame/lupin/œufs selon cas.
- **Charcuterie** (19 : jambon cru/blanc, bacon, lardons, chorizo,
  merguez, saucisses, boudins, confit, demi-sel) : aucun produit
  transformé générique supposé sans allergène ; lait (lactose/caséinate),
  gluten, soja, céleri, moutarde, sulfites, œufs, lupin, fruits à coque,
  sésame possibles.
- **Viandes hachées/émincées/rôties** (16) : préparation injectée/marinée
  possible → lait, soja, gluten, sulfites, céleri, moutarde possibles.
  Pièce brute nature (filets, côte, steak) : inchangée, voir Bruts.
- **Poissons/crustacés/mollusques** (25) : + sulfites (conservation,
  E223 crevettes), contact croisé crustacés/mollusques/poisson possibles.
  Poisson, crustacés, mollusques = trois allergènes distincts.
- **Fromages affinés/râpés** (parmesan, comté, gruyère, emmental,
  beaufort, cheddar, raclette, râpés, tartinable) : lait certain conservé,
  + œufs (lysozyme E1105 de certains affinés type Grana), gluten, soja,
  sésame, sulfites possibles (coupe/râpé/croûtes). Lait/yaourts/fromages
  frais nature : lait certain seul, pas de possibles inventés.
- **Sauces/bouillons préparés** (22) : bouillons + œufs/arachides/fruits
  à coque/sésame/sulfites ; sauce soja + sulfites et traces ; pesto +
  céleri/moutarde/sésame/sulfites ; béchamel + sulfites ; ketchup/mayo/
  houmous/moutarde/tahini/beurre de cacahuète/pâte de pistache élargis ;
  concentré/coulis/tomates concassées + sulfites et traces ;
  sauce yaourt préparée élargie.
- **Conserves/saumures** (câpres, cornichons, olives, citrons confits,
  choucroute, légumes surgelés mélangés) : céleri, moutarde, sulfites,
  gluten, soja, lait possibles.
- **Fruits secs/compotes/confiture/chocolat/nougat** (22) : sulfites
  (couleur/conservation) + traces arachide/fruits à coque/gluten/soja/
  lait/sésame ; chocolat noir : lait+soja certains conservés (fail-closed,
  pas d'allègement), + sulfites possible.
- **Vin/champagne/cidre/bière brune** : sulfites + collage œufs, lait,
  poissons (ichtyocolle), gluten possibles. Rhum (distillat) et vinaigres
  de vin/balsamique (sulfites certains déjà) : pas d'ajout collage.
- **Tofu/miso/laits végétaux** : miso + gluten (miso d'orge) ; tofu +
  gluten/sésame/arachide/fruits à coque/céleri/moutarde traces ;
  lait végétal reste inconnu, possibles élargis.
- **Cacao, matcha, jus, levures, gélatine, sucre glace/vanillé, eau de
  fleur d'oranger, fruits rouges mélangés, agar-agar/algues** : traces
  atelier / sulfites / contact mer possibles selon famille.
- Normalisation : `al`, `al_possibles`, `al_inconnu`, `al_a_verifier`
  présents sur les 448 lignes de `ingredients.json` et de la table
  (avant : clés parfois absentes = risque fail-open si le moteur lit
  `undefined` comme absent).

## Bruts restés à zéro — raison explicite, pas un oubli

131 aliments sans certain/possible/inconnu : fruits, légumes, herbes
fraîches, viandes/pièces brutes nature, eau, sel, sucre, miel, café,
sirop d'érable, huiles d'olive/colza/tournesol, zestes frais, etc.
Raison : aucun des 14 allergènes UE n'est constitutif de l'aliment brut
nature, et aucune famille d'étiquettes génériques ne documente de traces
systématiques pour la forme brute. **Condition** : forme brute/nature
supposée. Dès que le produit acheté est préparé, mariné, en conserve,
en mélange, en vrac partagé ou aromatisé, cette ligne ne s'applique plus :
étiquette prime, et les lignes « préparées » correspondantes portent les
possibles. Allergies hors liste 14 (ex. fruits, graines) non couvertes.

## Sources (consultées 2026-12-17) et limites

- S1. SPF Santé publique Belgique, « Déclarations des allergènes » —
  14 substances annexe II règlement (UE) 1169/2011, sulfites >10 mg/kg
  ou 10 mg/l SO2 total, mise en évidence, exceptions :
  https://www.health.belgium.be/fr/professionnels/entreprises/alimentation/etiquetage/declarations-allergenes
- S2. Plat composé générique sans composition : règle fail-closed
  interne (composition inconnue = inconnu), pas une source externe.
- Commission européenne, Allergies (publiée 28/01/2026, màj 10/02/2026) :
  14 allergènes, sulfites >10 mg/kg ou mg/L, « peut contenir » =
  présence involontaire par contamination croisée, évaluation du risque :
  https://food.ec.europa.eu/food-safety/campaign-2026/allergies_en
- ANSES, Allergies alimentaires (15/02/2019) : les 14 ne couvrent pas
  toutes les allergies graves, allergènes émergents hors annexe II :
  https://www.anses.fr/en/content/food-allergies-improve-information-prevent-risks
- S3. ANSES Ciqual : table de composition nutritionnelle d'aliments
  génériques (énergie/macros/vitamines/minéraux), **pas** une base
  d'allergènes de marques ; ne permet pas de conclure « sans lait/soja/
  gluten » pour un produit acheté. Ciqual 2025, 3 484 aliments :
  https://nutri-track.fr/table-ciqual/
- S4. Étiquettes génériques Open Food Facts / Delhaize (exemples réels,
  justifient un possible, pas une vérité universelle ; collaboratif,
  OCR/recettes variables) : bouillon légumes U (céleri ; traces œuf/
  gluten/lait/moutarde/soja)
  https://fr.openfoodfacts.org/produit/3256225451081/bouillon-cube-de-legumes-x15-150g-u ;
  bouillon Maggi (céleri, gluten, soja ; traces œuf, lait)
  https://fr.openfoodfacts.org/produit/3033710077182/bouillon-en-cubes-maggi ;
  pesto Panzani (œuf, lait, fruits à coque ; traces arachide)
  https://fr.openfoodfacts.org/produit/3038359912597/pesto-panzani ;
  béchamel sulfites
  https://fr.openfoodfacts.org/produit/3222476701053/sauce-bechamel-casino ;
  ketchup U (céleri, moutarde ; traces lait)
  https://fr.openfoodfacts.org/produit/3256222819754/ketchup-epice-flacon-souple-560g-u ;
  mayonnaise La William (œuf, moutarde ; atelier gluten/crustacés/soja/
  lait/céleri)
  https://fr.openfoodfacts.org/produit/5410426127116/mayonnaise-la-william ;
  saucisson Delhaize (peut contenir lait/œuf/soja/fruits à coque/céleri/
  moutarde/sulfites)
  https://www.delhaize.be/fr/shop/Viandes-poissons-et-produits-vegetariens/Charcuterie/Autre-charcuterie/Saucisson-de-jambon/p/F2019051300037650000 ;
  boudins noir/blanc (œuf, lait, gluten ; peut contenir moutarde/soja/
  fruits à coque)
  https://www.delhaize.be/fr/shop/Viandes-poissons-et-produits-vegetariens/Preparations/Boudins/Boudins-de-campagne-Noir-Blanc/p/F2011090900528200000 ;
  tofu nature (traces gluten/arachide/fruits à coque/céleri/moutarde/
  sésame)
  https://www.delhaize.be/fr/shop/Epicerie-salee/Cuisine-du-monde/Asiatique/Chine/Tofu-Nature-Bio/p/S2022120600663580000
- S5. Céleri/moutarde/sésame discrets (bouillons, sauces, mélanges
  d'épices, marinades, pains) :
  https://oaformation.com/celeri-moutarde-sesame-allergenes-discrets/ ;
  curry (moutarde, herbes céleri ; usine gluten/œuf/soja/lait/céleri/
  moutarde/sésame/sulfites/lupin)
  https://www.walepices.be/fr/Attachment/DownloadFile?downloadId=285
- S6. Traces conditionnement graines/farines/produits secs ; mix sans
  gluten (traces soja/moutarde/sésame)
  https://www.calicote.com/fr/p/269-farine-multi-usage-sans-gluten ;
  farine de riz (traces soja/lait/œuf/lupin)
  https://www.calicote.com/fr/p/1320-farine-de-riz-pour-pates-sans-gluten-komeko ;
  mélange de graines (traces arachide/fruits à coque/gluten/lait/
  moutarde/sésame/soja/sulfites)
  https://cascarija.pt/fr/products/melange-de-graines-pour-petit-dejeuner?variant=47357685334339
- S7. Lupin caché : farine de lupin en boulangerie/pâtes sans gluten et
  protéinées, substituts viande/lait, sauces :
  https://mein-allergie-pass.de/en/knowledge/lupin-allergy
- S8. Sulfites crevettes/produits de la mer (E223, seuil UE) :
  https://www.solucious.be/tech-fiche/132845/pdf?_locale=fr
- S9. Lysozyme E1105 (œuf) fromages affinés type Grana Padano, vin/bière ;
  étiquetage œuf obligatoire :
  https://www.health.belgium.be/fr/professionnels/entreprises/alimentation/substances-specifiques-ajoutees/enzymes-alimentaires/regles-etiquetage ;
  https://www.riaponline.it/article/view/1511
- S10. Sulfites fruits secs/conserves (choucroute, cornichons, olives,
  jus) : https://allergies-alimentaires.org/autres-allergenes-et-declencheurs/ ;
  seuil 10 mg/kg :
  https://palimex-fruits-secs.com/blog/conseils-pro/guides/allergenes-epicerie-seche-sesame-arachide-moutarde-celeri
- S11. Collage vin (sulfites, caséine lait, albumine/lysozyme œuf,
  ichtyocolle poisson, protéines de blé) :
  https://www.oiv.int/fr/node/2659/download/pdf ;
  vinaigre balsamique sulfites sans gluten :
  https://www.solucious.be/tech-fiche/113130/pdf?_locale=fr
- S12. Open Food Facts : allergens et traces champs séparés, traces =
  exclusion pour « sans allergène » :
  https://openfoodfacts.github.io/openfoodfacts-server/api/explain-product-attributes/
- Charcuterie lait/lactose/sulfites fréquents, gluten liants :
  https://saucback.com/blogs/infos/charcuterie-allergenes-lactose-sulfites
- Sauce soja/tamari gluten : seule mention « sans gluten » tranche :
  https://gluten-free.fr/blog/sauce-soja-sans-gluten
- Kimchi poisson/crustacés possibles :
  https://www.numberanalytics.com/blog/ultimate-kimchi-allergy-guide

Limites : exemples d'étiquettes datés/variables, pas un recensement de
toutes les marques ; traces volontaires inconstantes ; artisanat/vrac
sans étiquette non couvert ; Ciqual ne tranche pas les allergènes ;
aucune source ne peut garantir l'absence pour le produit précis de
l'utilisateur. C'est exactement pourquoi possible/inconnu = exclu en
profil strict et étiquette prime.

## Incertitudes restantes / à trancher par Claude + Jérémy

1. Sur-exclusion assumée : 282/448 aliments avec possibles réduira les
   recettes proposées aux profils allergie stricts (surtout soja/sésame/
   gluten). C'est le prix du fail-closed demandé ; un produit précis
   vérifié sans l'allergène devrait pouvoir rouvrir la recette
   (mécanisme « étiquette vérifiée » à coder, hors de cet audit).
2. Viandes hachées/émincées : si DeliSwipe suppose « 100 % viande nature »
   et l'affiche, les possibles lait/soja/sulfites pourraient passer en
   simple avertissement étiquette. En l'état générique, gardés.
3. Épices simples : possibles larges (atelier). Une épice certifiée
   mono-ligne rouvrirait ; générique = gardé.
4. Fromages : œuf possible seulement affinés/râpés/tartinable listés ;
   autres fromages lait certain seul. Pasteurisation toujours inconnue
   en générique.
5. Coco/pignon/châtaigne/graines hors 14 : signaler dans l'UI si un
   utilisateur déclare ces allergies ; moteur 14 ne les couvre pas.
6. Catalogue recettes complet non relu ici (fichiers trop gros pour le
   connecteur, comme avant) : Claude doit relancer dry-run union
   ingrédients → plat avec la nouvelle table et mesurer l'impact
   (recettes exclues par profil) avant intégration.
7. `tools/generer_table_aliments.py` régénère depuis `ingredients.json` ;
   prototype 20 aligné sur les nouveaux possibles dans cette PR.
   `tools/corrections_allergenes.py` = overlay reproductible de cet audit
   (ajouts seulement, raisons par famille).
8. Tests : `tools/test_audit_allergenes.py` (6 tests pièges/couverture/
   cohérence) + `tools/test_hashtags_aliments.py` inchangé (22 tests,
   1 skipped) — programme hashtags déjà fail-closed sur possibles/inconnu,
   aucun changement de logique nécessaire.

Rien sur `main`, rien en production, moteur compacté intouché.
