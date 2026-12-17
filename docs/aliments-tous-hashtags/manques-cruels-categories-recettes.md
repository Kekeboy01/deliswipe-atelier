# Manques cruels par catégorie — recettes DeliSwipe (17 déc. 2026)

> Analyse locale uniquement, aucun envoi GitHub. Sources : `catalogue03.json`
> (3 429 titres, n° 0 à 6050) et les CSV `lot-*/**/*recettes*.csv` des lots
> 13 à 21 (68 fichiers, 1 782 recettes, titres tous uniques entre lots).
> Les fichiers `controle-doublon` et `idees-ecartees` sont exclus du comptage.

## 1. Ce que les chiffres disent vraiment (et leurs limites)

### Le catalogue03 contient déjà les lots 13-A à 13-F

177 des 180 titres des lots 13-A à 13-F sont déjà dans le catalogue03
(à 3 titres près, comme noté à l'atelier). Les autres lots (13-G à 21-F)
n'y sont pas : 1 605 titres nouveaux.

**Union locale vérifiable : 3 429 + 1 605 = 5 034 titres uniques.**
Le catalogue réel annoncé (~6 250 selon Claude) dépasse cette union
d'environ 1 200 titres que je ne vois pas localement. Donc : les priorités
ci-dessous sont solides en relatif, mais **avant de produire un lot,
recompter sur le `recettes.json` actuel** pour ne pas doubler ce qui a été
intégré depuis.

### Types : catalogue03 → union avec les lots non intégrés

| Type | Catalogue03 | + lots restants | Union | Manque pour 150 |
|---|---:|---:|---:|---:|
| plat | 3 055 | +576 | 3 631 | — |
| dessert | 87 | +306 | 393 | — |
| entree | 103 | +190 | 293 | — |
| collation | 39 | +208 | 247 | — |
| boisson | 10 (detox/énergisante) | +215 | 225 | — |
| **petit_dejeuner** | **43** | **+81** | **124** | **26** |
| brique | 74 | +0 | 74 | 76 |
| sauce | 15 | +15 | 30 | 120 |
| potage | 0 | +14 | 14 | 136 |
| base / accompagnement | 3 | +0 | 3 | — |

Le **petit-déjeuner est le seul type « repas » encore sous 150 après
intégration de tous les lots** : 124, manque 26 minimum, un lot de 50
serait plus sain (variété sur 7 jours × plusieurs profils).
Les soupes sont un problème de **taxonomie**, pas de stock : 74 titres
soupe/velouté au catalogue03 et 121 dans les lots, mais le type `potage`
n'en compte que 14 dans l'union — la plupart sont typées `entree` ou
`plat`. Idem `boisson` vs `boisson_detox/energisante` : à fusionner.
`brique` (74) et `sauce` (30) sont des composants, pas des repas : les
gonfler n'aide le swipe que si l'app les propose comme tels.

### Tags : attention au périmètre

Les chiffres « vegan 31, enfants 49, économique 44, low-carb 50,
street-food 50 » correspondent aux **lots restants non intégrés**. En
ajoutant les lots 13-A à 13-F déjà au catalogue, le connu monte à
**enfants 108, économique 74** (si leurs tags ont suivi l'intégration —
le catalogue03 local n'a pas de colonne tags, donc non vérifiable ici).

| Tag (lots) | Total connu | Répartition par type | Trou principal |
|---|---:|---|---|
| vegan | 31 | plat 21, collation 5, entree 4, petit-déj 1 | **0 dessert, 0 boisson, 1 petit-déj** |
| enfants | 108 (49 restants) | plat 52, collation 42, petit-déj 10, dessert 3, entree 1 | entrées/desserts enfants |
| economique | 74 (44 restants) | plat 59, collation 7, entree 7, potage 1 | **0 petit-déj, 0 dessert** |
| low-carb | 50 | plat 49, entree 1 | **0 petit-déj, 0 dessert, 0 collation** |
| street-food | 50 | plat 49, entree 1 | tout est « plat », 0 version petit-déj/collation |
| diabete | 320 | dessert 126, plat 90, collation 54, petit-déj 30, entree 20 | bien couvert en volume |
| vegetarien | 1 092 | partout | mais étiquetage à revérifier (cf. audit : veloutés au saumon tagués végétariens) |
| familial | 124 | plat 79, petit-déj 18, collation 17, entree 10 | 0 dessert familial tagué |
| **sans-gluten** | **0** | — | **aucun tag, aucun titre** |
| **sans-lactose** | **0** | — | **aucun tag, aucun titre** |

## 2. Le vrai manque cruel : l'étiquetage, avant la production

### Sans gluten / cœliaque et sans lactose : 0 étiquette, des centaines de candidates

Aucune recette des lots ne porte de tag `sans-gluten` ou `sans-lactose`
(1 seule mention « sans gluten » dans une note). Pourtant, un tri grossier
par mots-clés d'ingrédients sur les 1 782 recettes des lots donne :

- **~1 164 candidates sans gluten** (aucun ingrédient gluten évident :
  plat 342, dessert 253, boisson 209, collation 141, entree 136,
  petit-déj 41, potage 30, sauce 12) ;
- **~664 candidates sans lactose** (plat 240, boisson 166, collation 76,
  entree 74, dessert 62…) ;
- **~447 candidates aux deux**.

Ce tri n'est **pas une preuve** : gluten caché (sauce soja classique,
bouillons, avoine non certifiée, chapelures, malt), lactose caché
(beurre, fromages affinés pauvres en lactose mais pas « sans lait »),
contaminations croisées à la maison. Mais il prouve l'essentiel :
**le manque sans-gluten/sans-lactose est d'abord un manque
d'étiquetage vérifié, pas un manque de recettes.** Produire 150 recettes
« sans gluten » avant d'étiqueter l'existant, c'est payer deux fois.

Même logique pour les autres maladies (reflux, Crohn/RCH/MICI, SII,
fructose, hypertension, cholestérol, goutte, grossesse, rénal…) :
0 recette dédiée par maladie dans les lots, et c'est normal — la couverture
se joue par **dérivation depuis les ingrédients, en fail-closed**
(inconnu = exclu, jamais « absent par défaut »), pas par production
maladie par maladie. Le diabète fait exception parce que ses règles
strictes ont été produites en lots dédiés (320 recettes taguées).

### Priorité n° 1 — étiqueter l'existant au maximum, mais seulement du vrai

Principe demandé par Jérémy : moteur en entonnoir, **plus d'étiquettes
vraies = plus de propositions pertinentes**. Un aliment peut appartenir à
plusieurs catégories, une recette cumuler des dizaines de tags — à
condition que chaque tag soit **dérivé et vérifiable**, jamais posé à la
main pour « remplir ». Santé : fail-closed, aucun tag santé faux,
l'avertissement allergènes actuel n'est pas affaibli.

Axes d'étiquetage à générer (aliment → recette) :

- **Identité** : type de repas, cuisine/pays, plat de fête/saison,
  ingrédient vedette, famille d'aliments (légumineuse, céréale sans
  gluten, lait végétal…).
- **Contraintes santé/régimes** (dérivés des ingrédients, fail-closed) :
  sans-gluten, sans-lactose, sans lait, vegan, végétarien, pescétarien,
  low-carb (seuil glucides/portion défini), diabète (règles strictes
  déjà fixées), sans-sucre-ajouté, sans alcool, allergènes présents/
  absents par allergène, grossesse (règles cuisson), etc.
- **Pratique** : équipement (four, air-fryer, poêle, sans cuisson,
  mixeur…), temps total par tranches (≤15, ≤30, ≤45 min), difficulté,
  nombre d'ingrédients, budget/portion par tranches, économique,
  anti-gaspi/restes, lunchbox/emporter, batch-cooking, congélation.
- **Public/occasion** : enfants, familial, invités, apéro, brunch,
  goûter, street-food, réconfort, léger.
- **Signaux d'envie** (section 3).

Programme (à porter dans la PR #4 « génération de tags + comptages ») :

1. Table aliments multi-catégories (un aliment, plusieurs catégories,
   avec provenance de chaque étiquette).
2. Générateur de tags recettes depuis ingrédients + métadonnées,
   seuils écrits (leger, low-carb, économique, rapide…), jamais de tag
   santé manuel.
3. **Comptages avant/après par tag et par type** livrés avec la PR :
   c'est eux qui diront le vrai manque restant, catégorie par catégorie.
4. Tests : tag végétarien/vegan incompatible avec poisson/viande/œuf/
   lait = échec ; ingrédient inconnu = tag santé refusé (fail-closed).
5. Seulement ensuite, produire les lots ciblés sur les trous confirmés.

## 3. Signaux d'envie : mieux cibler sans inventer

À intégrer comme axes d'étiquetage **seulement quand ils sont dérivables
de champs vérifiables**. Distinguer trois natures :

| Signal | Dérivable de | Garde-fou |
|---|---|---|
| Texture (croquant, fondant, crémeux, mijoté) | ingrédients + méthode de cuisson | vocabulaire fermé, règles par méthode |
| Effort / flemme du soir | temps actif, nb d'étapes, vaisselle (récipients) | seuils, pas d'impression |
| Restes / anti-gaspi | ingrédients « frigo » courants, réutilise un reste nommé | tag seulement si la recette le dit |
| Lunchbox / emporter | se mange froid/tiède, transportable, réchauffable | critères écrits |
| Invités / impressionner | présentation, portions modulables, préparation à l'avance | pas de tag « gastro » flou |
| Saison / météo | ingrédients de saison ; météo = contexte utilisateur | la météo n'est pas une propriété de la recette : l'app croise, la recette porte la saison |
| Satiété | protéines + fibres + kcal/portion, seuils | dérivé nutrition, jamais promis |
| Familiarité / nouveauté | historique de swipe de l'utilisateur | **relatif à l'utilisateur**, pas un tag de recette |
| Humeur (réconfort, légèreté, fête) | occasion + texture + richesse, en suggestion | jamais présenté comme effet santé/psychologique |
| Plaisir / gourmand vs allégé | kcal et seuils « leger » recalculés | « allégé » seulement si le seuil est tenu |
| Épicé / doux, chaud / froid, sucré / salé | ingrédients, température de service | direct et vérifiable |

Règle d'or : un signal non dérivable d'un champ (humeur du jour, météo,
familiarité) vit côté **profil/contexte**, pas en tag de recette. Le
moteur croise les deux ; on n'écrit jamais dans la recette ce qu'on ne
peut pas vérifier.

## 4. Priorités de production (après étiquetage)

1. **Sans-gluten/cœliaque + sans-lactose combinés** là où la substitution
   compte vraiment : petit-déjeuner, street-food, desserts, plats
   « normalement avec pâte/pain ». Le reste viendra de l'étiquetage.
2. **Petit-déjeuner : +50** (124 → ~174), en le croisant avec
   sans-gluten, vegan (1 seul !), économique (0 !), enfants, low-carb (0).
3. **Vegan : +70 à 120**, surtout dessert/boisson/petit-déj (quasi vides),
   pas encore des plats.
4. **Low-carb et street-food : élargir les types** (petit-déj, collation,
   dessert low-carb ; street-food sans gluten) plutôt que +50 plats.
5. **Enfants/économique : combler les types vides** (entrées et desserts
   enfants ; petit-déj et desserts économiques).
6. Entrées (293), soupes (stock réel ~195 titres, type à corriger),
   boissons (225) : **pas de production**, d'abord corriger la taxonomie
   (`potage`, fusion des boissons) et étiqueter.

## 5. 30 titres ciblés (contrôle doublon fait)

Contrôle : aucun titre exact (normalisé sans accents/ponctuation) dans le
catalogue03 ni dans les 1 782 titres des lots ; plus proche voisin vérifié
à l'œil, 4 titres initiaux écartés comme trop proches d'existants
(brownie haricots noirs, soupe de lentilles blondes, muffins sarrasin-
myrtilles, quiche poireaux-saumon) et remplacés. Tags = **visés**, à
confirmer à la rédaction (ingrédients certifiés sans gluten quand le tag
cœliaque est visé, aucun tag diabète sans les règles strictes).

| # | Titre | Raison | Tags visés |
|---|---|---|---|
| 1 | Galettes de sarrasin aux champignons, épinards et œuf mollet | plat SG/SL « comme une crêpe » | sans-gluten, sans-lactose, végétarien, familial, réconfort |
| 2 | Crêpes de riz et lait de coco aux bananes caramélisées | dessert/petit-déj SG/SL gourmand | sans-gluten, sans-lactose, vegan, enfants, plaisir |
| 3 | Pain de maïs doré aux graines de courge et romarin | brique SG/SL qui manque (pain) | sans-gluten, sans-lactose, brique, économique, batch |
| 4 | Pizza de polenta aux tomates cerises, olives et basilic | street-food SG/SL | sans-gluten, sans-lactose, vegan, street-food, enfants |
| 5 | Burger de lentilles corail et quinoa, sauce yaourt de soja au citron | street-food vegan SG | sans-gluten, sans-lactose, vegan, street-food, protéiné |
| 6 | Tacos de maïs au poulet effiloché, avocat et chou rouge | street-food SG/SL familial | sans-gluten, sans-lactose, street-food, familial, restes (poulet) |
| 7 | Wrap de laitue au thon, riz vinaigré et concombre croquant | low-carb + street-food | sans-gluten, sans-lactose, low-carb, lunchbox, frais |
| 8 | Nuggets de pois chiches et patate douce au paprika fumé | enfants + street-food vegan | sans-gluten, sans-lactose, vegan, enfants, économique, croquant |
| 9 | Pâtes de lentilles corail sauce tomate, courgettes et basilic | plat SG/SL du quotidien | sans-gluten, sans-lactose, vegan, économique, rapide |
| 10 | Gnocchis de patate douce à la sauge et noisettes grillées | plat SG/SL réconfort | sans-gluten, sans-lactose, végétarien, réconfort, invités |
| 11 | Flan de poireaux et truite fumée à l'aneth, sans pâte | low-carb sans pâte | sans-gluten, sans-lactose, low-carb, entree/plat, lunchbox |
| 12 | Clafoutis de courgettes à la farine de pois chiches et menthe | entree SG/SL vegan | sans-gluten, sans-lactose, vegan, entree, été |
| 13 | Porridge de quinoa au lait d'amande, poires et cardamome | petit-déj SG/SL vegan | sans-gluten, sans-lactose, vegan, petit-déjeuner, satiété |
| 14 | Overnight de chia au lait de coco, mangue et citron vert | petit-déj à préparer la veille | sans-gluten, sans-lactose, vegan, petit-déjeuner, sans cuisson, lunchbox |
| 15 | Muffins de farine de châtaigne aux poires et noisettes | petit-déj/goûter enfants SG | sans-gluten, sans-lactose, petit-déjeuner, enfants, goûter |
| 16 | Pancakes de banane et farine de riz aux fruits rouges | petit-déj enfants SG/SL | sans-gluten, sans-lactose, petit-déjeuner, enfants, week-end |
| 17 | Granola de millet soufflé aux noix de pécan et cannelle | petit-déj batch SG | sans-gluten, sans-lactose, vegan, petit-déjeuner, batch, économique |
| 18 | Tartine de patate douce grillée, houmous et graines germées | petit-déj salé vegan | sans-gluten, sans-lactose, vegan, petit-déjeuner, rapide |
| 19 | Salade de quinoa noir, betteraves rôties et oranges sanguines | entree SG/SL hiver | sans-gluten, sans-lactose, vegan, entree, hiver, invités |
| 20 | Soupe de haricots blancs, chou kale et citron confit | soupe économique vegan | sans-gluten, sans-lactose, vegan, potage, économique, satiété |
| 21 | Velouté de panais et pommes aux chips de sauge | soupe SG/SL sans crème | sans-gluten, sans-lactose, vegan, potage, réconfort |
| 22 | Gaspacho de concombre, avocat et menthe fraîche | soupe froide été | sans-gluten, sans-lactose, vegan, potage, été, sans cuisson |
| 23 | Brochettes de tofu mariné au tamari sans gluten et légumes grillés | plat vegan SG (tamari certifié) | sans-gluten, sans-lactose, vegan, low-carb, été |
| 24 | Curry de pois cassés et aubergines au lait de coco | plat vegan économique | sans-gluten, sans-lactose, vegan, économique, satiété |
| 25 | Chili de haricots noirs et maïs, riz complet au citron vert | familial vegan batch | sans-gluten, sans-lactose, vegan, familial, batch, économique |
| 26 | Risotto de millet aux champignons des bois et persil plat | plat SG/SL invités | sans-gluten, sans-lactose, végétarien, invités, réconfort |
| 27 | Poêlée de riz de chou-fleur, crevettes et petits pois | low-carb rapide | sans-gluten, sans-lactose, low-carb, rapide, léger |
| 28 | Omelette roulée aux herbes, tomates séchées et olives noires | low-carb lunchbox | sans-gluten, sans-lactose, low-carb, végétarien, lunchbox, économique |
| 29 | Fondant de patate douce et cacao aux éclats de fèves de cacao | dessert SG/SL | sans-gluten, sans-lactose, dessert, plaisir, enfants |
| 30 | Tarte de fruits frais sur croûte d'amandes et dattes | dessert vegan sans cuisson | sans-gluten, sans-lactose, vegan, dessert, sans cuisson, invités |

Répartition des 30 : petit-déjeuner 6, street-food 5, low-carb 5,
vegan 19, enfants 6, économique 8, entrées/soupes 6, desserts 4 —
tous sans-gluten + sans-lactose visés, pour qu'un seul lot serve
plusieurs manques à la fois.

## 6. Ordre de bataille recommandé

1. PR #4 : génération de tags maximale + comptages avant/après sur le
   catalogue réel (~6 250), taxonomie corrigée (`potage`, boissons).
2. Relire les comptages : les trous qui restent après étiquetage sont
   les seuls vrais manques de production.
3. Produire un premier lot de 30 (titres ci-dessus) en statut proposé,
   contrôle doublon complet contre le catalogue réel du moment.
4. Puis lot petit-déjeuner +50 croisé vegan/économique/enfants, et lot
   vegan dessert/boisson, si les comptages les confirment.
