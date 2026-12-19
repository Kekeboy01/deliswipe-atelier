# Amélioration culinaire PR #14 — 19 déc. 2026

Prototype atelier uniquement : rien branché à l'app, rien en production,
aucune fusion. À valider par Jérémy et le chef avant branchement.

## Problème

La table 448 ne décrit que la texture : farine, sucre, sel et levure y sont
identiques (score 1,00) sans être interchangeables. Le jeu d'essai lui-même
jugeait « bons » sucre→farine, farine→levure, cacao→sucre (génération par
groupe texture). De même cumin→paprika et feta→mozzarella sortaient en
acceptation automatique, et menthe→épinards en confirmation.

## Garde-fou ajouté (`tools/similarite_texture.py`)

Après le filtre dur sécurité et avant le statut, sans jamais modifier le
score brut (`fonction_culinaire()` + saveur dominante, règles lexicales
bornées) :

- **Refus** fonction incompatible : poudres fonctionnelles entre fonctions
  (farine/sucrant/salant/levant/gélifiant, levure maltée = aromate, pas un
  levant), assaisonnement ↔ aliment principal (menthe→épinards),
  gras/sauce/liquide ↔ principal, légume ↔ féculent (oignon→pommes de
  terre ; les légumes-racines restent compatibles en confirmation).
- **Confirmation, jamais automatique** : épice→épice et herbe→herbe
  (goût différent), fromages de fonction différente (feta→mozzarella),
  saveur forte différente (acide/piquant/salé/sucré).
- **Confirmation explicite** au lieu d'un refus sec : même ingrédient
  transformé (tomates→coulis/concentré, quantité à ajuster), même fonction
  en zone 0,50-0,55 (tofu→falafels, champignons→oignon).
- Le garde-fou directionnel poisson, les favoris (endives, haricots
  rouges) et le fail-closed allergènes/régimes/grossesse sont inchangés et
  restent prioritaires.

## Jeu d'essai réétiqueté

Entrées sucre/farine/cacao/levure chimique : bons = même fonction
(sucre roux/glace/vanillé, farines de riz/sarrasin/pois chiches,
matcha/poudre de noisettes/cannelle en confirmation, levure de boulanger —
1 seul bon réel, d'où 295 bons au lieu de 297), mauvais = anciennes paires
poudre/poudre. Raisons et méthode mises à jour dans le JSON.

## Résultats mesurés (décision moteur, recalculée)

- Bons : 295 — 217 acceptés, 78 confirmation, **0 refusé** (écarts 6 → 0,
  objectif < 5 atteint).
- Mauvais : 300 — **0 auto-accepté**, 95 confirmation, 205 refusés
  (avant : 110 confirmation, 190 refusés).
- Audit profils 448 : 0 erreur, 3 avertissements lexicaux connus.
- Tests : audit 8, jeu d'essai 6, régression PR #14 14 — tous verts,
  gate benchmark resserré (écarts bons = 0, mauvais auto-acceptés = 0).

## Limites restantes

- 95 mauvais restent en confirmation : c'est un choix sûr (l'utilisateur
  tranche), mais la pertinence culinaire fine (95 paires) reste à relire
  par Jérémy et le chef.
- Règles lexicales bornées, pas une table fonction/saveur des 448 :
  à généraliser avec la table allergènes PR #4 avant branchement.
- Scores goût/association réels, vecteurs par préparation et mesure sur
  vrais swipes testeurs toujours en attente.
