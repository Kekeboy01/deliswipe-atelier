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
- Tests verts : 448/448 classés, aucun aliment sans vecteur.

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
| crevettes → poulet émincé | 0,55 | refuser (élasticité perdue) |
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
