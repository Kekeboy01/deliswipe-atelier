# Audit des profils ingrédients — 19 décembre 2026

Prototype atelier (PR #14), rien branché app/prod, aucune fusion sans feu
vert de Jérémy et relecture du chef.

## Outil

`tools/audit_profils_ingredients.py` — adaptation du script fourni par
Jérémy au schéma réel :

- chemin réel par défaut `data/table-textures-448.json` (le script visait
  `data/ingredients_448.json`, absent du dépôt) ;
- format réel `{"aliments": {nom: {"profil_texture": ...}}}` (le format
  liste `key/name` + `profile/group` reste accepté) ;
- profils composés matchés par famille : `fruit` interdit aussi
  `fruit_juteux`, `fromage` → `fromage_fondant`, `conserve` →
  `conserve_tomate` (sans ça, les règles ne voyaient rien) ;
- règle inverse ajoutée `liquide_sans_marqueur` : un profil liquide sans
  mot liquide entier dans le libellé est une erreur — c'est le bug par
  sous-chaîne du générateur (« lait » dans laitue, « eau » dans
  poireaux/pruneaux) ;
- « tomates concassées » en conserve est légitime (marqueur explicite),
  pas une erreur.

Gate : sortie 1 si au moins une ERROR. Tests :
`tools/test_audit_profils_ingredients.py` (8 tests).

## Résultat

| | Avant | Après |
|---|---:|---:|
| Entrées | 448 | 448 |
| ERROR | 14 | **0** |
| WARN | 4 | 3 (collisions connues : beurre de cacahuète, lait de coco ×2) |
| Profils distincts | 39 | 43 |
| Écarts bons jeu d'essai | 21 | **6** |
| Mauvais auto-acceptés (≥ 0,70) | 0 | 0 |

## 18 profils corrigés (+ tomates concassées re-rôlée)

Causes racines dans `tools/generer_table_textures.py` : règles par
sous-chaîne sans bornes de mots, règles génériques avant les cas
spécifiques. Corrections appliquées au générateur (règles spécifiques en
tête, bornes de mots sur liquide/feuille) **et** à la table JSON/CSV,
parité vérifiée (`generer_table_textures.py --check`,
`sync_table_textures_csv.py --check`).

| Aliment | Avant | Après |
|---|---|---|
| beurre | fromage_fondant | **gras_fondant** (nouveau) |
| chocolat, chocolat noir, chocolat noir à 85 % | fromage_fondant | **chocolat** (nouveau) |
| chocolat au lait | liquide | **chocolat** |
| tomates | conserve_tomate | **legume_juteux** (nouveau) |
| tomates concassées | conserve_tomate | conserve_tomate (rôle sauce_ou_legume, vecteur ajusté) |
| pommes de terre, patates douces | fruit_juteux / legume_cuit_tendre | **feculent_racine** (nouveau) |
| poireaux | liquide | legume_cuit_tendre |
| laitue | liquide | legume_feuille |
| groseilles | legume_feuille (« oseille ») | fruit_juteux |
| pruneaux, pruneaux dénoyautés | liquide (« eau ») | fruit_sec |
| gâteaux de riz coréens | liquide (« eau ») | pates |
| sauce aux champignons toute prête | champignon | sauce |
| nouilles aux œufs | oeuf | pates |
| citronnelle hachée | viande_hachee | herbe |
| biscuits à l'avoine | feculent_grain | biscuit |

Cas de Jérémy inchangés : thon → champignons 0,27 refusé, saumon →
champignons 0,29 refusé, thon → poulet émincé 0,82, endives aimées et
haricots rouges adorés conservés, beurre → beurre de cacahuète 0,48
refusé (< 0,50), beurre → huile d'olive 0,62 (confirmation).

## Reste ouvert (non corrigé, à valider avec le chef)

- Écarts bons 6, objectif < 5 pas encore atteint : tomates fraîches →
  coulis/concentré (0,35, écart honnête frais vs sauce), tofu ferme →
  falafels (0,52), champignons → oignon/ail/courgettes (0,55 à
  l'arrondi, 0,546 exact). Le gate benchmark est resserré sur l'état
  réel (≤ 6 écarts, 0 anomalie critique), sans vert artificiel.
- Séparations proposées par la relecture mais **non** appliquées ici
  (elles créeraient de nouveaux écarts au jeu d'essai et demandent
  l'avis du chef) : farine_poudre (sucre/sel/levure/cacao mélangés aux
  farines — farine → sucre score texture 1,00, le garde-fou doit être
  culinaire, pas texture), miel/sirop en sucrant liquide, flocons
  d'avoine/chapelure en panure, feta ≠ mozzarella.
- Vecteurs des 4 nouveaux profils à relire par le chef avant branchement,
  comme les 40 vecteurs par préparation.
