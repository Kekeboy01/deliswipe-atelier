# Table de textures — fidélité des substitutions (prototype, rien branché)

Préparée le 19 décembre 2026 depuis la table des 448 aliments
(`aliments-tous.json`, PR #4). Aucun branchement app, aucune production :
à montrer et valider avant quoi que ce soit.

## Ce qui est livré

- `data/table-textures-448.json` + `.csv` : les 448 aliments, chacun avec
  rôle culinaire, forme, cuissons compatibles, profil de texture et vecteur
  sur 12 axes (floconneux, filandreux, ferme/mâche, fondant/crémeux,
  croustillant, croquant, juteux, spongieux, granuleux, élastique, liquide,
  poudreux), confiance et source de la classification.
- 39 profils de référence (poisson floconneux, volaille émincée, champignon
  spongieux, légumineuse fondante…) assignés par règles mots-clés relisibles,
  5 overrides documentés (lait de coco = crème en sauce, chapelure/flocons
  d'avoine = panure croustillante, endive préparation-dépendante).
- `tools/similarite_texture.py` : score = texture 55 % + rôle 20 % + forme
  15 % + cuisson 10 %. Seuil reconstitution goût ≥ 0,70 ; 0,55–0,70 =
  confirmation seulement ; < 0,55 = refus, plat dénaturé.
- Tests automatisés : intégrité 448/448, parité JSON/CSV, seuils et garde-fous
  de sécurité ; exécution continue par GitHub Actions sur cette branche et la PR.

## Cas de démonstration (le test de Jérémy)

| Substitution | Score | Verdict |
|---|---:|---|
| thon → poulet émincé | 0,82 | reconstituer |
| thon → champignons | 0,27 | refuser, dénaturé |
| saumon → champignons | 0,29 | refuser, dénaturé |
| bœuf haché → poulet haché | 1,00 | reconstituer |
| crème fraîche → lait de coco | 0,91 | reconstituer |
| chapelure → flocons d'avoine | 0,91 | reconstituer |
| moules → cabillaud | 0,52 | refuser (texture coquillage perdue) |
| tofu ferme → filet de poulet | 0,61 | confirmation seulement |
| crevettes → poulet émincé | 0,55 | confirmation seulement (borne exacte ; éasticité perdue, à confirmer) |
| chèvre frais → mozzarella | 0,59 | confirmation seulement |
| endive → poireaux | 0,18 | refuser en cru ; braisée, l'endive devient tendre |

## Limites honnêtes

- Classification par règles sur les noms : rapide et relisible, mais des
  aliments ambigus (préparation-dépendants : endive crue/braisée, oignon
  cru/fondu, fromages selon affinage) n'ont qu'un vecteur de référence.
  Étape suivante si validé : vecteur par préparation pour ~40 aliments pivots.
- Scores 1,00 = même profil de référence, pas identité réelle : à calibrer
  sur retours testeurs (swipe sur cartes reconstituées).
- La texture ne décide jamais seule : allergènes certain/possible/traces,
  « jamais », régime et grossesse restent le filtre dur avant tout score,
  recalcul union depuis zéro, « possiblement présent… vérifie l'étiquette ».
- Corrections explicites préservées : endives aimées et haricots rouges
  adorés ne déclenchent aucune reconstitution inutile.

## Avant branchement (décision Jérémy + chef)

1. Relire les 39 profils et les cas limites ci-dessus.
2. Choisir le seuil (0,70 proposé) et le sort de la zone 0,55–0,70.
3. Seulement ensuite : champs texture sur la table 448 (PR #4), deck
   branché, mesure sur vrais swipes.

## Définition exacte des 12 axes (valeurs 0..1, préparation classique)

| Axe | Sens |
|---|---|
| floconneux | se sépare en flocons/feuillets (poisson cuit) |
| filandreux | fibres qui s'effilochent (volaille, mijotés) |
| ferme_mache | résistance/mâche sous la dent |
| fondant_cremeux | fondant, crémeux, enrobant |
| croustillant | croustille en surface (panure, croûte) |
| croquant | croque net (crudités, oléagineux) |
| juteux | libère du jus/eau en bouche |
| spongieux | spongieux, absorbe (champignon, pain) |
| granuleux | grains/miettes perceptibles |
| elastique | élastique, rebond (fruits de mer, pâtes) |
| liquide | liquide franc (bouillon, lait) |
| poudreux | poudre sec (farine, épices) |

## Garde-fous (audit 19 déc, PR #12)

- Schéma validé : 448 entrées, noms uniques, 12 axes dans [0,1], champs
  requis, métadonnées de source (table 448, PR #4) dans le JSON.
- Parité JSON/CSV vérifiée en CI (`tools/sync_table_textures_csv.py --check`,
  `tools/generer_table_textures.py --check`, workflow `test-textures.yml`).
- Filtre dur fail-closed AVANT score : allergènes certain/possible/traces/
  inconnu bloqués ; un allergène exclu absent de la fiche ou un statut inconnu
  bloque aussi le candidat. Régimes et grossesse non confirmés bloqués,
  familles exclues bloquées même à similarité élevée.
- Validation des vecteurs avant calcul : exactement 12 axes numériques,
  finis et compris entre 0 et 1 ; pas de comparaison tronquée si dimensions
  différentes.
- Noms d'allergènes et favoris normalisés (casse/accents) ; un favori est
  reconnu par son nom même si son objet possède aussi un identifiant.
- Favoris conservés : un aliment aimé (endives, haricots rouges) ne déclenche
  aucune substitution.
- Recalcul d'union des allergènes après substitution, sévérité maximale,
  jamais de soustraction ; tout statut non reconnu devient « inconnu » et
  déclenche la mention « possiblement présent, vérifier l'étiquette ».
- Bornes exactes testées : 0,70 = accepté, 0,55 = confirmation, <0,55 = refus.

## Critères de validation avant branchement

1. Relecture profils/cas limites par Jérémy + le chef ; seuil 0,70 et zone
   de confirmation tranchés.
2. Vecteurs par préparation pour les aliments pivots (endive, oignon…).
3. Branchement sur la table 448 réelle (PR #4) : allergènes/régimes/grossesse
   alimentés par la source de vérité, pas par des dicts de test.
4. Mesure sur vrais swipes testeurs (cartes reconstituées acceptées/refusées),
   calibration des seuils, violations sécurité cible 0.
5. Feu vert explicite de Jérémy avant fusion main et avant tout branchement app.
