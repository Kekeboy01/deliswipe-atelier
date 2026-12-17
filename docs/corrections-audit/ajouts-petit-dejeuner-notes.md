# Ajouts petit-déjeuner — proposition à valider (17 décembre 2026)

## Contexte chiffré
Catalogue03 local (3 429 titres, n° 0 à 6050) : `petit_dejeuner` = **43**, famille la plus
loin des 150 après les lots déjà déposés (le message à Claude estime 43 → ~124 après
intégrations réelles, manque au moins 26). Proposition ici : **32 recettes**, pour
garder une marge si Claude écarte les 2 proches signalées ci-dessous.
**Rien n'est intégré** : statut `propose`, à ajouter en fin de fichier seulement après
validation Jérémy + contrôle doublon de Claude sur le catalogue complet actuel
(~6 250 recettes, non relu ici).

## Format
`ajouts-petit-dejeuner.json` : tableau de lignes au format du lisez-moi,
`[emoji, titre, minutes, tags, ingrédients, étapes, "", kcal, P, G, L, méta]`,
ingrédients `nom;quantité;unité;E` pour 4 portions, **uniquement des ingrédients
existants dans `ingredients.json`** (448), nutrition calculée depuis la table,
méta `{source: "idée originale", type: "petit_dejeuner", statut: "propose", steps}`.
Kcal/portion : 225 à 585. Validation : JSON valide, `verifier_catalogue.py` sur le lot
seul : **0 erreur, 0 avertissement**.

## Contrôle doublon
Comparé à : `desire.json` (**3 209 titres**), catalogue03 local (**3 429 titres**),
et en plus les lots petit-déjeuner locaux 13-A / 14-A1 / 14-A2 (**80 titres**) déjà
déposés, pour ne pas doubler ce qui attend validation. Méthode : titre normalisé
(exact) + similarité de mots (Jaccard) ; détail par recette dans
`ajouts-petit-dejeuner-controle.csv` (plus proche, source, score).
Résultat : **0 doublon exact, 30 sans proche détecté, 2 proches à valider par Claude**
(plat très proche = doublon, c'est Claude/Jérémy qui tranchent, pas le score) :
- Galettes de lentilles corail, carottes et cumin, yaourt grec
  ≈ Soupe de lentilles corail et carottes au cumin (catalogue03, score 0,50 ;
  forme différente : galettes contre soupe).
- Galettes de pommes de terre et courgettes, saumon fumé et fromage blanc citronné
  ≈ Galettes de pommes de terre et carottes, fromage blanc à la ciboulette
  (catalogue03, score 0,45).
Limite : le contrôle porte sur les titres, pas sur les ingrédients du catalogue complet
(non accessible) ; deux titres différents peuvent cacher le même plat. D'où
« proposition à valider », pas intégration.

## Tags maladies sur les ajouts (mêmes règles strictes que l'échantillon)
Voir `rapport-echantillon.md` pour les règles fail-closed. Comptes sur 32 recettes :
`sante_grossesse` 30, `sante_coeliaque` 10, `sante_sans_lactose` 9, `sante_diabete` 5.
Multi-maladies (≥ 2 tags) : **15 recettes**, dont 2 avec les 4 tags
(Œufs au plat sur patates douces rôties… ; Bol salé de lentilles cuites, œuf dur…).
Refus typiques : pain complet/tortillas/pain de mie (gluten + farine non autorisée
diabète), miel/compote/pétales de maïs (sucrant ou transformé), avoine/orge/semoule
(gluten déclaré dans la table), champignons de Paris et lentilles corail (`al` manquant),
saumon fumé et sardines sans cuisson explicite (grossesse). Raisons par recette dans
la méta `sante_refus` et le CSV de contrôle.
