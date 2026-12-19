# Moteur de goûts 20 + 20 + 10 — prototype à brancher (Claude)

Prototype déposé par Muse le 2026-12-19, à la demande de Jérémy. Rien n'est branché
à l'app ni en production : démos autonomes + moteur Python de prédiction + tests.

## Le parcours

1. **20 swipes de calibration** (`apercu/mode-gouts/demo-20-swipes.html`) :
   repas complets variés, Daily apprend ingrédients / textures / cuisines,
   bilan « ce que tu aimes / ce que tu évites plutôt » + carte reconstituée.
2. **20 swipes-test adaptatifs** (`demo-20-swipes-round2.html`) : prédictions de
   dégoûts = probabilité du profil moyen corrigée par les refus et les familles
   refusées ; chaque carte isole un seul suspect dans un repas sur base sûre.
   Bilan : dégoûts confirmés / probables / innocentés. Profil gardé sur l'appareil.
3. **10 swipes reconstitués** (`demo-10-swipes-reconstitues.html`) : plats à base
   d'un aliment pas aimé, reconstitués avant le swipe (même rôle, texture proche),
   badge avant / après, bilan de conversion.

## Prédiction active des dégoûts

- `tools/prediction_degouts_active.py` : profil sur 10 axes cachés (amertume,
  soufre/odeur, mer, abats, piquant, acide/fermenté, texture molle, sucré-salé,
  terreux/légumineuse, herbes/fromage fort), choix actif séquentiel de la carte
  suivante (découverte + information − redondance), préparation prise en compte
  (oignon cru ≠ oignon fondu), anti-faux-positifs par carte de confirmation.
- `tools/test_prediction_degouts_active.py` : 18/18 tests verts.
- `tools/simulation_precision.py` + `docs/simulation-prediction-degouts-resultats.json` :
  240 utilisateurs synthétiques, choix actif +11 % de vrais dégoûts trouvés vs
  statique, précision des confirmés 95,2 %. Priors = estimation prototype,
  à remplacer par les données réelles des testeurs.
- Spec détaillée : `docs/spec-prediction-degouts-active-claude.md`.

## Corrections explicites de Jérémy (2026-12-19)

- **Endives aimées** et **haricots rouges adorés** : innocentés, hors cartes-test
  et hors reconstitution. Une correction explicite ne doit jamais être contredite
  par le modèle ; elle adoucit les axes concernés sans les effacer (aimer les
  endives ne prouve pas aimer toute amertume).

## Reste à Claude

Traits sur la table 448 (PR #4), priors testeurs réels, profil par membre du foyer
enregistré côté compte, écran « Mes goûts » corrigeable, reconstitution seulement
sur dégoûts confirmés, branchement catalogue réel, feu vert de Jérémy avant production.
