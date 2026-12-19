# Moteur unifié DeliSwipe — amélioration d'ensemble (19 déc. 2026)

Prototype atelier uniquement : rien branché à l'app, rien en production,
aucune fusion sans feu vert de Jérémy.

## Pourquoi cette couche

Les PR #11 (goûts 20+20+10, prédiction active) et #12 (textures 448) sont
fusionnées dans `main` de l'atelier, mais chaque module décidait dans son
coin. Le risque n'était plus un algorithme isolé, c'était l'ordre entre eux :
un substitut textuellement parfait mais allergène, une prédiction incertaine
qui reconstitue en silence, un aliment aimé qui contourne une allergie, ou
un repas incomplet complété par un ingrédient interdit.

`tools/moteur_unifie.py` impose donc un pipeline unique et auditable.

## Ordre de décision

1. Entrées invalides → bloqué, fail-closed.
2. Boisson/dessert/sauce seuls → hors deck repas (le swipe propose des repas).
3. Sécurité du foyer en union des membres : allergènes
   certain/possible/traces/inconnu/non documenté, régimes, grossesse,
   familles exclues. **Un aliment aimé ne contourne jamais la sécurité**
   (endives aimées et haricots rouges adorés restent conservés seulement
   parce qu'ils sont sûrs).
4. Dégoût actionnable seulement si explicite « jamais », confirmé, ou
   prédit à p ≥ 0,75 avec incertitude ≤ 0,35 **et preuve directe**.
   p ≥ 0,55 sans ces conditions → carte de confirmation, aucune adaptation
   silencieuse, aucune auto-confirmation.
5. Substitut de même rôle : texture ≥ 0,70 automatisée, 0,55–0,70
   confirmation, < 0,55 refusée (plat dénaturé, ex. thon → champignons).
   Un candidat lui-même prédit détesté est exclu.
6. Complétude principal + féculent + légume, ajouts sûrs uniquement ;
   un rôle en attente de confirmation n'est jamais complété en douce.
7. Pertinence ensuite seulement : texture 45 %, goût 20 %, association
   catalogue 15 %, contexte 10 %, frigo 5 %, budget 5 %, pénalités de
   répétition/diversité. Prix inconnu jamais 0 € : bloquant en budget
   strict, signalé sinon.
8. Union des allergènes recalculée sur le plat final, mention
   « possiblement présent, vérifier l'étiquette » dès qu'un
   possible/traces/inconnu subsiste.

Chaque décision porte une `trace` lisible et une phrase Daily limitée à
deux raisons. `auditer_decision()` vérifie les invariants d'une carte
acceptée : rôles présents, aucun composant interdit, aucun dégoût
actionnable restant.

## Feedback

`attribuer_feedback()` dilue un refus composite (central 1,0, autres 0,38,
normalisés, force 0,42) et ne confirme jamais un dégoût à lui seul :
thon/olives/céleri passés ensemble ne condamnent aucun des trois.

## Simulation d'invariants (synthétique, honnête)

`simuler_politiques(300, graine=19)` compare « meilleure texture seule »
contre le pipeline unifié sur des cas construits (allergie poisson,
prédiction incertaine) :

- violations politique naïve : 141/300 ;
- violations pipeline unifié : **0** ;
- reconstituées : 141 ; confirmations demandées : 57 ;
- fausses adaptations évitées : 57.

C'est une mesure d'invariants sur cas synthétiques, **pas** une précision
utilisateur. Le gain réel de découverte reste celui, modeste et incertain,
de la simulation indépendante PR #11 (+2,4 %, IC95 [-0,3 % ; +5,5 %]).

## Audit complémentaire et corrections

La revue de code a identifié puis corrigé plusieurs écarts entre les règles
annoncées et l'implémentation :

- Les prédictions de plusieurs membres sont désormais conservées comme
  observations séparées. Une probabilité élevée d'un membre ne peut plus
  être combinée à la preuve directe d'un autre pour fabriquer une décision
  automatique.
- Les profils mal formés et les probabilités/incertitudes hors plage sont
  rejetés en fail-closed ; ils ne sont plus silencieusement convertis en
  valeurs par défaut.
- Un aliment aimé ne court-circuite plus une prédiction qui exige une
  confirmation.
- Le budget strict est appliqué aux substitutions, aux ajouts et au coût
  total du repas final : prix et budget doivent être numériques, finis,
  non négatifs, chaque coût doit être connu et la somme doit rester sous
  le plafond.
- Les ajouts de complétude évitent maintenant de réintroduire un ingrédient
  déjà présent sous un autre rôle.
- Le feedback distingue maintenant swipe positif et négatif.
- L'audit signale explicitement les décisions en attente ou non éligibles
  au lieu de renvoyer une liste d'erreurs vide ; il vérifie aussi la forme
  des composants et la cohérence de l'union allergènes finale.

## Tests

`tools/test_moteur_unifie.py` : 22 tests, dont neuf nouveaux tests de
non-régression sur la fusion des preuves, les aliments aimés, le budget
des ajouts, la polarité du feedback, l'audit des confirmations et les
profils mal formés.

Le workflow `.github/workflows/test-moteur-unifie.yml` exécute les tests
du moteur unifié et les tests des garde-fous de texture sur chaque push
de cette branche et sur les PR vers `main` touchant ces composants.

## Limites et avant branchement

- Scores goût/association/contexte/frigo sont des entrées du prototype :
  à brancher sur l'historique réel du foyer, le catalogue complet et les
  associations apprises (reconstruction v6), pas à inventer.
- Table 448 : vecteurs par préparation (endive crue/braisée, oignon
  cru/fondu), relecture avec le chef, seuils 0,70/0,55 à valider.
- PR #4 allergènes/étiquetage/prix toujours en conflit, gardée par
  Claude : la table réelle certain/possible/traces/inconnu et les prix
  Open Prices doivent alimenter ce pipeline avant tout branchement.
- Priors de prédiction à remplacer par les données des testeurs ;
  calibration Brier/ECE sur validation indépendante (déjà en PR #11).
- Astuces Noël : blocage d'accès `deliswipe-astuces` inchangé, hors
  périmètre de cette PR.
- Branchement app, deck et production : feu vert explicite de Jérémy,
  après mesure sur vrais swipes (violations cible 0, fausses adaptations,
  taux de confirmation, swipe droite par contexte).
