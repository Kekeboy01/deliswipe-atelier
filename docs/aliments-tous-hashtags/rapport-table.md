# Table des aliments — extension aux 448 ingrédients

Générée le 2026-12-17 par `tools/generer_table_aliments.py` (reproductible, sources locales uniquement). Sortie : `data/aliments-tous.json`.

## Sources

- `corrections-audit-17-dec/pr-final/data/ingredients.json` (CATALOGUE_NUTRITION_1.1, 448 ingrédients, corrigé PR #4) : allergènes certains `al`, `al_possibles`, `al_inconnu`, `al_a_verifier`, nutrition `n`, catégorie `c`, achat `a`, unités `u`.
- `prix.json` (6.16.0, 2026-12-09) : prix €/kg, source `v` (veilleur) ou `r` (repère estimé), liste explicite des prix inconnus.
- `substitutions.json` (SUBSTITUTIONS_COMPOSANTS_0.3) et `tout-fait.json` (6.15.0) : candidats à refiltrer uniquement.
- `prototype-aliments-hashtags-17-dec/tools/aliments-20.json` : prototype (40 entrées dont les 20 classées par fréquence et les pièges) ; ses champs sont repris et vérifiés à l'identique.

Aucun prix ni allergène certain n'a été inventé : `al` et les prix sont copiés tels quels des sources ; un prix absent donne `prix_eur_kg: null` + `prix_inconnu: true` (jamais 0 €).

## Règles

- allergènes du plat = union ; jamais soustraction ; remplacement/retrait = recalcul depuis zéro.
- Fail-closed : Un ingrédient est exclu d'un profil allergie strict si l'allergène est dans al OU dans al_possibles, ou si al_inconnu vaut true. al: [] seul ne prouve l'absence que sans al_possibles/al_inconnu. L'étiquette du produit acheté prime toujours.
- DeliSwipe fait attention mais n'est pas infaillible : vérifie toujours les étiquettes.
- Toute substitution porte `refiltrer: true` : elle n'est jamais affirmée sûre, le refiltrage se fait sur la recette réelle.
- Classes dérivées prudemment du nom et de la catégorie source ; en cas de doute, la classe reste `false` et figure dans `classes_a_verifier`, à traiter comme `true` en filtrage strict jusqu'à qualification du produit précis.

### Définitions des classes

- `alcool` : contient de l'alcool comme ingrédient (cidre classé par prudence) ; vinaigres exclus.
- `cru_risque` : risque spécifique si servi cru, peu cuit, fumé, en salaison ou prêt-à-manger réfrigéré (grossesse / immunodéprimé) ; ne couvre pas le lavage des légumes crus.
- `cuisson_a_coeur_requise` : doit être cuit à cœur / complètement avant consommation (chair crue, œufs, germes, haricots secs) ; False pour conserve, salaison et prêt-à-manger déjà cuits.
- `chair` : viande, volaille, gibier, poisson, crustacé, mollusque ou charcuterie ; exclut œufs, laitages, bouillons et sauces de poisson.
- `produit_animal` : d'origine animale : chair, lait, œufs, miel, gélatine, bouillons animaux, sauce poisson….
- `sucrant` : sucre ajouté, miel, sirop, jus de fruits, produit sucré ou fruits secs concentrés ; fruits frais entiers exclus.
- `classes_a_verifier` : classe incertaine au nom seul (pasteurisation, composition de marque, sec/conserve…) : à traiter comme True en filtrage strict jusqu'à qualification du produit précis.

## Couverture

| Mesure | Nombre |
|---|---:|
| Aliments (total) | 448 |
| Avec allergène(s) certain(s) `al` non vide | 162 |
| Avec `al_possibles` | 146 |
| `al_inconnu` | 1 |
| `al_a_verifier` | 146 |
| Sans certain, ni possible, ni inconnu | 209 |
| Nutrition /100 g présente | 448 |
| Prix connus | 403 |
| — dont source `v` (veilleur) | 166 |
| — dont source `r` (repère estimé) | 237 |
| Prix inconnus | 45 |
| Avec au moins une substitution à refiltrer | 42 |
| Avec au moins une classe à vérifier | 91 |

| Classe | `true` | à vérifier |
|---|---:|---:|
| `alcool` | 6 | 2 |
| `cru_risque` | 83 | 22 |
| `cuisson_a_coeur_requise` | 72 | 1 |
| `chair` | 77 | 3 |
| `produit_animal` | 145 | 57 |
| `sucrant` | 28 | 24 |

Allergènes certains par type : gluten 52, lait 51, poissons 22, fruits_a_coque 12, oeufs 12, soja 10, sulfites 7, sesame 5, moutarde 3, arachides 2, celeri 2, crustaces 2, mollusques 2.

`al_possibles` par type : soja 98, lait 75, gluten 65, sulfites 51, sesame 49, oeufs 42, celeri 37, moutarde 29, arachides 27, lupin 23, fruits_a_coque 23, crustaces 7, poissons 6, mollusques 4.

## Listes à connaître

### `al_inconnu` (exclu de tout profil allergie strict)

lait végétal

### Prix inconnus (45) — afficher « prix inconnu »

abricots, agar-agar, cardamome, cassis, chocolat noir à 85 %, coings, compote d’ananas, compote de coings, compote de poires, cottage cheese, eau de fleur d’oranger, farine d’avoine, framboises, fromage blanc 0 %, fromage frais nature, fruits de la passion, fruits rouges mélangés, goyaves, graines de chia, groseilles, huile de colza, jus de grenade, kakis, lait d’amande, lait d’avoine, lait de coco léger, litchis, matcha, mirabelles, mûres, nectarines, noix de coco râpée, pamplemousses, papaye, pastèque, poudre d’amandes, poudre de noisettes, purée de châtaignes, purée de noisettes, raisins noirs, rhubarbe, tofu soyeux, zeste d’orange, zeste de citron, zeste de citron vert

### Classe `alcool` = true (6)

bière brune, champagne, cidre, rhum, vin blanc, vin rouge

`alcool` à vérifier (2) : kéfir nature, sauce béarnaise toute prête.

### Classe `sucrant` = true (28)

abricots secs, biscuits à l’avoine, biscuits à la cuillère, biscuits secs, chocolat, chocolat au lait, chocolat noir, chocolat noir à 85 %, confiture, crème de marrons, figues séchées, jus d’orange, jus de grenade, jus de pomme, ketchup, lait concentré sucré, miel, nougat, pruneaux, pruneaux dénoyautés, raisin sec, raisins secs, sirop d’érable, spéculoos, sucre, sucre glace, sucre roux, sucre vanillé

`sucrant` à vérifier (24) : compote d’ananas, compote de coings, compote de poires, compote de pommes, concentré de tomate, cornichons, coulis de tomate, kimchi, lait d’amande, lait d’avoine, lait de coco, lait de coco léger, lait végétal, muffins anglais, pain de mie, pains bao, pains burger complets, pains hot-dog complets, pâte de curry rouge, pâte de pistache, purée de châtaignes, sauce aux champignons toute prête, sauce tomate cuisinée, vinaigre balsamique.

### Classes `chair`, `produit_animal`, `cru_risque`, `cuisson_a_coeur_requise`

Listes complètes dans `data/aliments-tous.json` (filtrer sur `classes`). Points de vigilance de la dérivation :

- `chair` = catégorie source `p` moins falafels, fèves cuites, halloumi, haricots blancs, haricots noirs, haricots rouges, haricots rouges en boîte, lentilles corail, lentilles cuites, pois chiches, tofu ferme.
- `cuisson_a_coeur_requise` inclut œufs, germes/pousses de soja, haricots blancs/noirs/rouges (nom ambigu sec/conserve, prudence) et falafels ; exclut conserves, salaisons et prêt-à-manger déjà cuits, qui restent `cru_risque` quand ils se consomment tels quels (jambon cru/blanc, chorizo, saumon fumé, boudins…).
- `produit_animal` = true aussi quand un allergène animal est certain dans la source (ex. biscuits secs et chocolat noir au lait certain, kimchi au poisson certain, feuilles de lasagne aux œufs certains) : c'est la source qui tranche, pas le nom.
- `produit_animal` à vérifier dès qu'un allergène animal (lait, œufs, poissons, crustacés, mollusques) est seulement possible : contamination croisée et composition de marque ne sont pas tranchées au nom seul.
- `cru_risque` à vérifier pour fromages frais/à pâte molle, lait, kéfir, mayonnaises et béarnaise : pasteurisation et fabrication inconnues au nom seul.
- `cru_risque` ne couvre pas le lavage des légumes et salades crus, ni la chaîne du froid : ce sont des règles de recette, pas d'aliment.

## Substitutions

Trois sources, jamais affirmées sûres (`refiltrer: true`) :

1. `prototype_20` : suggestions du prototype, reprises verbatim.
2. `substitutions.json` : options de composants de recettes, rattachées seulement à l'aliment central évident (compote de pommes, filets de poulet, pommes de terre, salade, salade romaine, steak de bœuf) ; ce ne sont pas des équivalents d'ingrédient et leurs `al`/`al_possibles` sont déduits du titre (`al_inconnu: true`).
3. `tout-fait.json` : produit tout-fait acheté, et retraits dans le contexte d'une recette précise (pas de substitution générique).

Les autres aliments ont une liste vide : aucune substitution n'a été inventée pour remplir la table.

## Validation

Le script échoue (code 1, rien d'écrit) si : clés ≠ `ingredients.json`, total ≠ 448, `al`/`al_possibles`/`al_inconnu`/nutrition divergents de la source, allergène hors vocabulaire, prix divergent ou inconnu mal marqué, liste des prix inconnus ≠ `prix.json`, champ du prototype divergent, substitution sans `refiltrer`.

Régénérer : `python3 tools/generer_table_aliments.py` (depuis ce dossier ; `--racine-proactivity` si les sources changent de place).

## Limites

- Nutrition : valeurs sources, dont une partie « approchées Ciqual, à vérifier » (`nutrition_source` par aliment quand elle est renseignée).
- Prix `r` = repères estimés de la source, pas des relevés ; `prix_releves` donne le nombre de relevés pour les `v`.
- Classes : dérivation par nom/catégorie, à relire avant tout usage grossesse/santé en production ; `classes_a_verifier` est le filet fail-closed, pas une qualification.
- Rien n'est poussé sur GitHub ni intégré à l'app par ce générateur.
