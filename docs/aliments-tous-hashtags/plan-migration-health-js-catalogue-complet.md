# Plan de migration — table tous aliments, `health.js`, catalogue complet

17 décembre 2026. Pour Claude, dans les sources lisibles, en branche +
Pull Request pour relecture. Rien en production sans feu vert de Jérémy.
Le programme et la table « tous aliments » n'étant pas encore prêts, ce
plan est écrit pour être suivi dès qu'ils le seront ; les phases 0–2
peuvent démarrer sans eux.

Règles permanentes : numéro de recette = position, jamais
retirer/déplacer/réordonner (quarantaine si retrait) ; union des
allergènes, jamais de soustraction ; fail-closed ; avertissement
allergènes non affaibli ; aucune promesse médicale ; scripts compactés de
l'atelier intouchés, corrections dans les sources qui les génèrent.

## Phase 0 — Gel et référence

1. Photographier l'état actuel : vérificateur sur le catalogue complet
   (`--git origin/main`), rapport + JSON archivés ; comptages par tag
   santé, dont grossesse, avant tout changement.
2. Figer l'échantillon de régression : les 30 recettes de
   `recettes-app-corrige.json` + les 6 de `recettes-entree.json` du
   prototype + `exemples-attendus-grossesse.json` de ce dossier.
3. Confirmer les décisions ouvertes (spec §10) avec Jérémy avant de coder
   les seuils : limiter sans hashtag, tofu/soja, jambon blanc, œuf
   coulant, germes/jus non pasteurisés, nom du tag champ 3.

## Phase 1 — Table tous aliments

1. Partir de `data/ingredients.json` (448 ingrédients) corrigé (PR #4 :
   `al`, `al_possibles`, `al_inconnu`, germes de soja → soja, pignons de
   pin → fruits à coque, levure maltée → gluten, lupin ajouté, lait
   végétal générique en inconnu).
2. Ajouter à **chaque** ligne le bloc `grossesse` (statut, raison,
   avertissement, conditions, source) selon la grille
   `criteres-grossesse-interdits-stricts-vs-cuisson-requise.md`.
   Défaut `inconnu`, jamais `neutre` par silence ; rapport des lignes
   restées `inconnu` à relire une à une.
3. Créer les lignes de préparation distinctes quand le statut change :
   saumon frais / saumon fumé, thon / thon en conserve, gruyère en bloc /
   gruyère râpé industriel, mayonnaise industrielle / mayonnaise maison
   œuf cru, jambon cru / jambon blanc, crevettes crues / crevettes
   décortiquées cuites, cidre, rhum et tout alcool manquant.
4. Même passe pour les autres maladies (statut par aliment), nutrition
   complète quand sourcée (sel, fibres, sucres, saturés — sans eux, pas
   de hashtag HTA/cholestérol strict), prix manquants (45 ingrédients :
   prix inconnu affiché, jamais 0 €).
5. Livrable : table versionnée + rapport de couverture (classés /
   inconnus par statut), relecture Jérémy sur les inconnus et les
   interdits avant la phase 2.

## Phase 2 — Moteur de dérivation (hors app)

1. Programme unique qui, pour chaque recette, résout ingrédients +
   sauces + composants + tout-fait dans la table, additionne (union),
   et produit par maladie le contrat de la spec §5 (verdict, éligible,
   hashtag, avertissements, raisons, à qualifier).
2. Détection titre/étapes limitée aux signaux de refus/qualification de
   la spec §4, avec les pièges en tests (crudités, œufs durs, tartare,
   alcool flambé, paprika fumé).
3. Tags du champ 3 et `méta.sante` **générés**, plus aucun tag santé
   manuel ; vérificateur étendu : tag présent mais faux = ERREUR,
   placeholder = ERREUR, aliment sans statut = ERREUR de table.
4. Tests : exemples attendus grossesse (poulet César accordé
   avertissement, tartare refusé, et les autres cas), union/remplacement/
   retrait, substitution refiltrée, fail-closed, multi-hashtags.
5. Dry-run sur l'échantillon 30 : vérifier les bascules attendues
   (wraps/burritos poulet, dinde, bœuf, saumon, œuf → accordé
   avertissement ; thon → limiter ; tofu → refusé ; soupe de chutes →
   inconnu refusé), rapport avant/après par numéro.

## Phase 3 — `health.js` / `health-templates.js` (sources lisibles)

1. Template grossesse : AVOID → STRICT_EXCLUSION pour les interdits
   stricts de la grille, ajout `cidre` et `rhum`, poissons à éviter de la
   note (espadon, marlin, siki, requin, lamproie) si présents en table ;
   LIMIT conservés pour thon/dorade/bar/crevettes avec le nouveau sens
   « proposable avec avertissement, pas de hashtag » ; nouveau statut
   `cuisson_a_coeur` porté par la table, pas codé en dur recette par
   recette.
2. `decide()` : STRICT_EXCLUSION et inconnu (placeholder, non résolu,
   générique) ⇒ `exclude` avec raison ; cuisson/hygiène ⇒ avertissement
   via `warningBeforeSelection`, sans exclusion ni rétrogradation ;
   limiter ⇒ avertissement + rétrogradation douce permise.
3. `recipeFoods()` étendu : sauces `méta.sauces`, composants
   `plat_type`, tout-fait, version allégée ; `unresolved` enfin pris en
   compte par `matches()` / `decide()` / `strictHit()`.
4. Raccords : `allergyHit`, `phasePool`, `swipe`, `adaptAll` ne
   réintroduisent jamais une recette exclue ; substitutions (composants,
   ⇄ fiche, COOK_SWAPS, tout-fait) refiltrées par le même chemin,
   recalcul complet après choix, delta allergènes/statuts affiché pour le
   tout-fait avec « vérifie l'étiquette ».
5. « Appliquer d'un coup » (`gentleCount` / `applyGentle`) : appliquer ou
   afficher tout, comptes avant clic, reste « À vérifier pour moi » et
   `skipped` de `loadTemplate` affichés après clic.
6. Libellés : « sourcés, non relus médicalement » partout, statut
   explicite dans les données templates au lieu de « vérifié » déduit,
   migration des profils déjà stockés à la lecture.
7. UI selon `affichage-profil-grossesse.md` : badges swipe, bandeau
   fiche, étape de cuisson injectée, refus hors pool avec alternative
   refiltrée, hashtag jamais seul avec avertissement.

## Phase 4 — Catalogue complet, en copie

Ordre d'exécution (adapter les noms si le programme livré diffère, pas
l'ordre) :

```bash
python3 tools/verifier_catalogue.py --git origin/main --rapport rapport-avant.md --json rapport-avant.json
python3 tools/corriger_catalogue.py --rapport rapport-corrections.md --json rapport-corrections.json   # dry-run, relire
python3 tools/corriger_catalogue.py --apply --out data/recettes-corrige.json --ingredients-out data/ingredients-corrige.json --rapport rapport-corrections.md --json rapport-corrections.json
python3 tools/verifier_catalogue.py --catalogue data/recettes-corrige.json --ingredients data/ingredients-corrige.json --reference data/recettes.json --rapport rapport-apres.md --json rapport-apres.json
```

Contrôles de sortie, tous obligatoires avant feu vert :

- Nombre de lignes et titres par numéro inchangés ; aucune recette
  retirée/déplacée/réordonnée ; quarantaine respectée.
- Comptages grossesse avant/après : accordés, accordés avertissement,
  limiter, refusés, inconnus refusés ; liste des bascules par numéro
  relue à la main sur un échantillon (dont tous les nouveaux accordés
  avec viande/poisson/œufs).
- Zéro hashtag grossesse sur un plat contenant alcool, cru par nature,
  charcuterie crue, poisson fumé, œuf cru ou inconnu : contrôle
  automatique dans le vérificateur, pas seulement visuel.
- Inconnus restants listés avec ce qu'il faut qualifier ; prix inconnus
  et nutrition absente toujours signalés, jamais masqués en 0.
- Poids du catalogue mesuré (`méta.sante` partout ou seulement signalées,
  décision ouverte du doc santé) ; si le catalogue statique léger est
  adopté, les verdicts/avertissements grossesse voyagent dans le fichier
  léger du swipe, le détail complet à l'ouverture de la fiche.

## Phase 5 — Validation et mise en production

1. Simulation profil grossesse dans l'app de test : pool, swipe avec
   avertissement avant sélection, fiche César, fiche tartare hors pool,
   substitution refusée, semaine déjà planifiée signalée, « Appliquer
   d'un coup » sans reste silencieux. Idem profils cœliaque et diabète en
   non-régression.
2. Relecture Jérémy (+ le chef pour les visuels/textes affichés) sur les
   rapports et les écrans ; décisions §10 tranchées et consignées.
3. Remplacement des fichiers et déploiement seulement après feu vert
   explicite de Jérémy ; rien pour les testeurs avant.
4. Après déploiement : revérifier en visiteur/profil test quelques
   recettes connues (César accordé avertissement, tartare absent du
   pool), surveiller les retours smileys et les remontées via Daily.

## Retour arrière

- Table, moteur et catalogue sont versionnés : retour = redéployer la
  version précédente des données et des sources, sans toucher aux numéros
  de recettes ni aux profils stockés (statuts migrés à la lecture,
  compatibles dans les deux sens).
- Si un verdict grossesse faux est découvert en production : corriger la
  ligne de table (source de vérité), régénérer, revérifier — jamais
  corriger le tag à la main sur la recette.
