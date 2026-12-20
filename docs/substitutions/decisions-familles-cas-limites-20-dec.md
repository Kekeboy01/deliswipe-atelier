# Décisions par famille — cas limites substitutions (2026-12-20)

Décisions de Jérémy et du chef, appliquées dans le moteur réel
`tools/similarite_texture.py`, sur la branche PR #14 uniquement.
Rien n'est fusionné, branché à l'app ni mis en production.

## Les 8 décisions

1. Légume cuit ou aromatique → concombre / radis : **refuser**.
2. Féculent / légumineuse → autre famille féculente : **refuser**.
3. Fromage frais ↔ fromage fondant : **confirmation**.
4. Légume croquant / feuille → autre profil légume : **confirmation**.
5. Huile / sauce / crème → autre fonction liquide : **refuser**.
6. Poisson / fruits de mer → volaille ou tofu : **refuser** dans les cas
   limites tranchés.
7. Tomates → autre légume : **refuser**.
8. Lait → lait de coco, œufs → tofu soyeux, tofu ferme → champignons :
   **confirmation**.

## Interprétation bornée, pour ne pas casser les bons du benchmark

- Les substitutions de même profil ou de même fonction restent évaluables :
  carottes → concombre, salade → épinards, huile → huile, sauce → sauce,
  crème → crème, beurre → huile (fonction gras), tomates → coulis.
- Un aromate ne devient pas non plus un féculent d'accompagnement
  (ail/gingembre → pommes de terre : refusé), mais aromate → légume
  d'accompagnement hors familles refusées reste une confirmation dosée.
- Référence antérieure conservée : filet de poisson → volaille émincée à
  score ≥ 0,70 reste accepté (thon → poulet émincé, 0,817). En revanche,
  crevettes/moules → poulet émincé, poisson → saucisses de poulet et
  poisson/fruits de mer → tofu sont refusés. Si Jérémy et le chef veulent
  un refus absolu poisson → volaille, il faudra retirer explicitement
  cette exception et mettre à jour les tests de référence thon → poulet.
- Le score brut n'est jamais modifié par ces règles ; seuls le statut et
  le motif changent. Sécurité fail-closed, familles exclues et favoris
  restent prioritaires.

## Résultat benchmark recalculé

- 295 bons : 201 acceptés, 94 en confirmation, **0 refusé**.
  Le passage de 202 à 201 acceptés vient de laitue → chou kale, désormais
  en confirmation par la décision 4.
- 300 mauvais : **0 accepté automatiquement**, 26 en confirmation,
  274 refusés.
- Les mauvais en confirmation passent de 97 à **26**, exactement les
  familles confirmation : 12 fromages, 11 légumes croquants/feuilles et
  3 cas particuliers.
- Audit table 448 : 0 erreur, 3 avertissements lexicaux connus.
- Tests locaux : audit 8, jeu d'essai 6, régression moteur 18, tous verts.

Les 26 confirmations restantes ne sont plus une relecture paire par paire
à faire : ce sont des confirmations explicites voulues par les décisions
3, 4 et 8. Elles ne doivent jamais devenir automatiques sans nouvelle
décision. Fusion et branchement restent soumis au feu vert explicite de
Jérémy après relecture et retours testeurs.
