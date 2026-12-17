# Correction échantillon recettes-app — 17 décembre 2026

## Ce que c'est, ce que ce n'est pas
`recettes-app-corrige.json` corrige les **30 recettes de l'échantillon** `data/recettes-app.json`
(20 wraps/burritos + 10 plats). Ce n'est **pas** `data/recettes.json` (catalogue complet,
13,3 Mo, non relu ligne par ligne, voir rapport d'audit) : rien ici ne remplace le catalogue,
aucun numéro du catalogue complet n'est touché, rien n'est poussé. À Claude de reporter
ces corrections sur les lignes correspondantes du vrai catalogue après vérification,
puis de lancer `tools/verifier_catalogue.py` sur le catalogue complet.
Script reproductible : `produire_corrections.py`. Diff ligne par ligne :
`recettes-app-corrige-diff.csv`.

## Corrections appliquées (30 recettes)
- **Nutrition recalculée** depuis `ingredients.json` (même règle que le vérificateur,
  par portion, 4 portions) : **24/30 lignes modifiées**. Les 20 wraps/burritos partaient
  tous de 450 kcal / 25 P / 45 G / 14 L copiés ; après recalcul (et corrections de
  quantités ci-dessous) : 257 à 675 kcal. Ex. Wrap poulet César 450 → 340 kcal,
  Burrito saumon frais 450 → 675 kcal, Wrap thon crudités 450 → 257 kcal.
- **Tag `vegetarien` retiré : 5** veloutés/bortsch au saumon (carottes-cumin, potiron-coco,
  champignons, épinards, bortsch). Aucun tag végétarien ajouté ailleurs, même quand il
  serait vrai (wraps falafel/houmous/tofu…) : à décider par Claude, pas en douce.
- **Tag `leger` recalculé, seuil documenté : plat ≤ 500 kcal/portion** (seuil provisoire,
  à valider par Jérémy/Claude ; ce n'est pas une allégation santé). Retiré sur **5/6**
  veloutés (556 à 692 kcal) ; conservé sur le seul Velouté de courgettes à la menthe
  et œufs durs (481 kcal). Aucun `leger` ajouté aux recettes sous le seuil qui ne
  l'avaient pas : le seuil sert ici à retirer les tags faux, pas à en créer.
- **Quantités 600 g : 33 occurrences ≥ 600 g signalées** dans le diff/stats, **4 corrigées**
  seulement quand l'excès est évident et sans effet sur les étapes (aucune quantité
  citée dans les étapes) : houmous 600 → 240 g, falafels 600 → 400 g,
  thon en conserve 600 → 400 g, feta 200 → 100 g (wrap lentilles).
  Non corrigées, à trancher par Jérémy/Claude : protéines principales à 600 g/4
  (150 g/pers : poulet, saumon, dinde, bœuf, tofu — élevé mais plausible en plat principal),
  œufs 600 g (~12 œufs, 3/pers), lentilles cuites / haricots rouges / pois chiches 600 g
  (plausible en garniture principale), légumes de velouté 600-1 000 g et pavés de saumon
  650 g (cohérents avec une soupe-repas pour 4). Changer ces quantités changerait
  courses, prix et satiété : décision produit, pas correction évidente.
- **Méta manquante complétée prudemment** sur les 20 wraps (ils n'avaient que
  `form` + `steps`) : `source: "a_preciser_claude"`, `type: "plat"`,
  `statut: "a_verifier"`, `portions: 4`, `entier: false`. Aucune validation inventée.
  Chaque ligne porte `meta.correction_2026_12_17` (notes + raisons de refus santé).

## Tags maladies multi-tags (ajout Jérémy 09:11) — strict, fail-closed
Tags ajoutés au champ tags, préfixe `sante_` (nommage à confirmer par Claude avant
intégration au moteur) : `sante_diabete`, `sante_coeliaque`, `sante_sans_lactose`,
`sante_grossesse`. Une recette peut porter plusieurs tags. **Aucun tag si un critère
est inconnu** ; la raison du refus est écrite par recette dans le diff et la méta.
Un tag veut dire « passe le crible strict ci-dessous », pas un avis médical ;
l'avertissement allergènes n'est pas affaibli : vérifier toujours les étiquettes.

Règles appliquées (fonction `tags_sante` du script) :
- `sante_coeliaque` : champ `al` présent pour **tous** les ingrédients, aucun allergène
  gluten, et aucun transformé à composition non prouvée (bouillon, falafels, houmous,
  sauces, charcuterie, pain/tortillas…) — l'audit a montré des `al: []` non fondés.
- `sante_sans_lactose` : idem, aucun allergène lait (fail-closed : même les fromages
  pauvres en lactose sont exclus, la table ne distingue pas lactose et protéines de lait).
- `sante_diabete` : règles strictes des lots diabète — aucun produit sucrant ni jus de
  fruit (citron en fruit toléré, pas en jus), aucun édulcorant, pas de pain/tortilla/
  farine blanche/semoule (farines autorisées : complète, amande, sarrasin, pois chiches,
  avoine), fruits secs ≤ 15 g/portion, glucides/portion ≤ 60 g (plat), ≤ 45 g
  (petit-déjeuner), ≤ 25 g (entrée), ≤ 20 g et ≤ 200 kcal (collation).
- `sante_grossesse` : aucun aliment « à éviter » du template grossesse
  (alcool, saumon fumé, jambon cru/blanc, chorizo, fromages au lait cru visés,
  tofu ferme, jus d'orange) **et** cuisson à cœur explicite dans les étapes pour
  œufs/viandes/poissons (« œufs durs », « opaque », 9 min à l'eau bouillante…).
  « Fais cuire ou réchauffe » ne suffit pas. Restes/chutes = refus.
- **Non taguées, faute de critère vérifiable dans les données** : reflux, SII, Crohn,
  RCH, MICI, endométriose, ulcère, dyspepsie, intolérance au fructose, allergie
  alimentaire (dépend de l'allergène), hypertension (pas de sodium dans la table),
  cholestérol (pas d'acides gras saturés), goutte, maladie rénale. Les templates
  `health-templates.js` sont des listes « limiter/éviter » individualisées, pas des
  critères de compatibilité d'une recette : les transformer en tags serait une
  promesse médicale non fondée. Si Jérémy veut ces tags, il faut d'abord un critère
  objectif par maladie (ex. sodium/portion) et les données pour le calculer.

### Comptes échantillon (30 recettes)
| Tag | Recettes |
|---|---|
| `sante_grossesse` | 12 |
| `sante_diabete` | 1 |
| `sante_coeliaque` | 1 |
| `sante_sans_lactose` | 1 |

Multi-maladies (≥ 2 tags) : **2 recettes**
- Ratatouille, riz et pois chiches — coeliaque + sans_lactose + grossesse
  (diabète refusé : 91 g de glucides/portion).
- Bortsch et saumon — diabete + grossesse
  (coeliaque/sans_lactose refusés : bouillon transformé, yaourt grec).

Le faible nombre est le résultat voulu du fail-closed : tortillas/pain (gluten + farine
non autorisée diabète), bouillons et transformés, `al` manquant (champignons de Paris,
poireaux, poulet/dinde/bœuf émincés) bloquent la plupart des tags. Corriger `al` et la
composition des transformés débloquera plus de tags que baisser les critères.

## Validation
- JSON valide. `verifier_catalogue.py` sur l'échantillon corrigé : **0 erreur, 0 avertissement**
  (avant : 46 erreurs dont 19 nutrition sur les wraps/burritos).
- Rien poussé, rien intégré, aucun numéro de catalogue touché.
