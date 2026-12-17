# Tous aliments → hashtags — grossesse, cuisson à cœur (17 déc. 2026)

Documentation indépendante, prête pour Claude. Au début de l'écriture, le
programme « tous aliments » et sa table complète n'étaient **pas encore
prêts** (le dossier `aliments-tous-hashtags-17-dec/` n'existait pas) : ces
docs ne dépendent d'aucun code livré, elles fixent la règle, le contrat
d'interface et les exemples attendus. La table est arrivée en parallèle
(`data/aliments-tous.json`, 448 aliments, voir `rapport-table.md`) :
correspondance avec ses classes en fin de spec (§3). **Rien n'a été poussé
sur GitHub, rien en production.**

## Le changement de règle en une phrase

Aujourd'hui (échantillon corrigé comme prototype), une recette de poulet
dont les étapes ne disent pas explicitement « cuisson à cœur » est
**refusée** pour la grossesse. Nouvelle règle : si l'aliment se cuit à cœur
sans dénaturer le plat, la recette est **accordée avec avertissement
obligatoire** (cuisson à cœur affichée avant sélection et dans les étapes).
Si le plat est cru par nature (tartare…), ou contient un interdit strict
(alcool, charcuterie crue, poisson fumé…), il reste **refusé** : aucun
avertissement ne le sauve.

Exemples attendus, non négociables :

- **Wrap poulet César → accordé avec avertissement** cuisson à cœur du
  poulet (+ laver la salade romaine, vérifier l'étiquette de la sauce
  yaourt).
- **Tartare (bœuf, saumon…) → refusé**, raison « cru par nature ».

## Pièces

| Fichier | Rôle | Pour qui |
|---|---|---|
| `spec-claude-grossesse-cuisson-a-coeur-tous-aliments.md` | La spec complète : verdicts, schéma table tous aliments, contrat de sortie du programme, détection, substitutions, tests | Claude (implémentation) |
| `criteres-grossesse-interdits-stricts-vs-cuisson-requise.md` | La grille de classement aliment par aliment : interdit strict / cuisson requise / à limiter / inconnu | Claude + Jérémy (validation) |
| `affichage-profil-grossesse.md` | Textes exacts et emplacements : carte swipe, fiche, étapes, refus, hashtag | Claude (UI) + Jérémy (validation des textes) |
| `plan-migration-health-js-catalogue-complet.md` | Plan par phases : table complète, moteur, `health.js`, catalogue complet, contrôles, feu vert | Claude |
| `exemples-attendus-grossesse.json` | Cas de test attendus (entrée → verdict, hashtag, avertissements, raisons) | Programme + tests |

## Sources relues pour écrire ces docs

- Échantillon accessible : `corrections-audit-17-dec/pr-final/docs/corrections-audit/recettes-app-corrige.json`
  (30 recettes, format 12 champs, tags champ 3, méta champ 11). Le Wrap
  poulet César (n° 0) y est refusé grossesse : « cuisson à cœur des produits
  animaux non explicite dans les étapes ». Idem wraps/burritos poulet,
  dinde, bœuf, saumon, œuf, thon ; accordés : burrito haricots rouges,
  ratatouille, veloutés saumon/œufs durs (cuisson longue explicite).
- Prototype : `prototype-aliments-hashtags-17-dec/docs/prototype-aliments/`
  (`recettes-entree.json` 6 recettes réelles, `aliments-20.json`,
  `recettes-reecrites.json`). Même refus pour le poulet César :
  « cuisson à cœur non explicite pour: ['filets de poulet'] ».
- `doc-sante-pour-claude.md` et `architecture-aliment-source-verite.md`
  (même dossier corrections-audit) : fail-closed, union des allergènes,
  jamais de soustraction, grossesse/alcool en exclusion stricte,
  « Appliquer d'un coup » qui doit tout appliquer ou tout afficher.
- Template grossesse actuel (`js/health-templates.js` compacté, copie
  d'audit) : note Santé publique France, AVOID alcool/fromages lait cru/
  saumon fumé/jambon cru/chorizo/jambon blanc/tofu ferme, LIMIT
  crevettes/thon/dorade/bar, FAVOR poissons bien cuits non fumés.

Ces docs **remplacent** sur un point précis la règle « cuisson explicite
dans les étapes ou refus » du prototype et de l'échantillon corrigé. Tout
le reste (fail-closed, union, avertissement allergènes non affaibli,
aucune promesse médicale) est inchangé.

## Comment s'en servir

1. Jérémy valide la grille des critères et les textes d'affichage
   (décisions listées en fin de spec).
2. Claude implémente table + programme selon le contrat de la spec, puis
   fait passer `exemples-attendus-grossesse.json` en tests : poulet César
   accordé avec avertissement, tartare refusé, et les autres cas.
3. Claude suit le plan de migration : dry-run sur le catalogue complet,
   rapports de comptage avant/après, relecture, feu vert de Jérémy,
   seulement ensuite production.
4. Si le programme ou la table arrivent avec d'autres noms de champs,
   adapter les noms, pas la règle : les verdicts et les exemples attendus
   font foi.

## Règles qui ne changent pas

- Table par aliment = source de vérité ; allergènes du plat = **union** des
  ingrédients, jamais de soustraction ; remplacer/retirer = recalcul
  depuis zéro, substitutions refiltrées.
- **Fail-closed** : inconnu, possible ou placeholder = pas de hashtag
  santé, exclu des profils stricts, raison affichable.
- Avertissement allergènes **non affaibli** : l'app fait attention mais
  n'est pas infaillible, la vérification des étiquettes par l'utilisatrice
  prime. Aucune promesse médicale, aucun hashtag ne vaut avis médical.
- Numéro de recette = position, jamais retirer/déplacer/réordonner ;
  quarantaine si retrait.
- Scripts compactés de l'atelier intouchés : corrections dans les sources
  lisibles de Claude, travail en branche + Pull Request, rien en
  production sans relecture Claude et feu vert de Jérémy.
