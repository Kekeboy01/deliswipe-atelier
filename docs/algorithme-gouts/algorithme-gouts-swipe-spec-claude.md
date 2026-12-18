# Algorithme de goûts swipe — spec pour Claude

Demande Jérémy (18 déc. 2026) : « Crée-moi un algorithme qui identifie
les plats que souhaite [la personne], les aliments que tu aimes ou
n'aimes pas. »

Livré en prototype : `tools/algorithme_gouts.py` (stdlib seule) +
`tools/test_algorithme_gouts.py` (15 tests verts). Rien en production,
moteur compacté intouché : à relire/brancher par Claude, feu vert
Jérémy avant production. S'appuie sur l'étiquetage maximal et les
règles allergènes PR #4 (certain = exclusion, possible présence =
avertissement fort, traces = pictogramme, inconnu = exclusion strict,
« possiblement » obligatoire, étiquette prime).

## Principe : 3 couches, jamais mélangées

1. **Filtre dur (exclut)** — allergies selon niveau (strict /
   intermédiaire / souple), ingrédient « jamais », régime. Fail-closed,
   avant tout score. Un plat exclu n'est jamais proposé « parce qu'il
   score haut ».
2. **Goût appris (score)** — profil pondéré ingrédients, tags
   (crémeux, rapide, enfants…), cuisine, type de plat.
3. **Contexte session (score seulement)** — envie du moment, temps,
   restes, météo : classe, n'exclut jamais, ne s'apprend pas comme un
   goût durable.

## Signaux et poids (avant répartition)

| Signal | Poids | Pourquoi |
|---|---:|---|
| Cuisiné + smiley content | +1,6 | signal le plus fiable : vrai plat, vrai goût |
| Super-like / favori | +1,8 | intention forte |
| Swipe droite | +1,0 | j'aime ce plat |
| Swipe gauche | −0,55 | pas ce plat ≠ je déteste chaque ingrédient |
| Cuisiné + smiley mécontent | −1,2 | vrai rejet |
| « J'aime X » explicite | +2,2 | direct, fort |
| « Je n'aime pas X » explicite | −2,2 | direct, fort mais pas dur |
| « Jamais X » | filtre dur | exclusion, pas un poids |
| Skip sans avis | 0 | n'apprend rien |

Répartition d'un signal plat : ingrédients 62 % (pondérés par part de
masse et centralité — l'ingrédient principal compte plus que
l'assaisonnement), tags 23 %, cuisine + type de plat 15 %.

## Confiance, oubli, exploration

- **Lissage bayésien** : affinité = tanh(moyenne) × n/(n+4). Un seul
  swipe gauche ne condamne aucun ingrédient ; des refus répétés
  identifient l'aliment évité. La liste « aliments aimés / évités »
  n'affiche que les affinités ≥ |0,12|, avec confiance.
- **Décroissance douce** : demi-vie 120 jours, les goûts récents
  comptent un peu plus, rien n'est figé à vie.
- **Exploration** : bonus nouveauté pour les plats jamais vus,
  fort au début (cold start), décroît quand le profil est riche —
  l'entonnoir ne doit pas enfermer dans 5 plats.
- **Diversité semaine** : pénalité si même protéine ou même cuisine
  déjà choisie dans la semaine en cours de composition.
- **Cold start** : aucun signal = tout est proposé (hors filtre dur),
  ordre par nouveauté ; option : 5 swipes de calibration au premier
  lancement, plats très différents, pour amorcer le profil.

## Score explicable (Daily peut le dire)

Chaque point a une raison : « tu aimes poulet (+0,8) », « tu aimes les
plats réconfort (+0,3) », « envie du moment : réconfort (+1,0) »,
« déjà poulet cette semaine (−0,8) », avertissements allergènes
séparés du score. Daily propose et explique, jamais boîte noire.

## Exemple vérifié (démo du prototype)

Historique : pâtes poulet crème 👍, boulettes 👍, curry poulet cuisiné
adoré, salade thon 👎, saumon grillé 👎, « j'aime les champignons »,
« je n'aime pas le thon », « jamais de crevettes », allergie gluten
intermédiaire.
→ Aimés : champignons, poulet. Évité : thon.
→ Classement : curry poulet coco +3,83, chili haricots +2,41,
omelette champignons +1,70, soupe lentilles +1,16 (traces gluten
signalées), saumon −0,36, salade thon −1,71.
→ Exclus filtre dur : les 4 plats gluten certain, même aimés.

## Branchement demandé à Claude

1. Alimenter le profil depuis les vrais événements app (swipe,
   favori, smiley fin de recette, « jamais » ingrédient) — stockage
   par foyer/personne, jamais de donnée santé dans le goût appris.
2. Brancher ingrédients/tags/allergènes sur la table 448 + étiquetage
   maximal PR #4 ; parts de masse depuis les quantités recettes.
3. Utiliser le classement dans le swipe et la génération semaine
   (diversité incluse) ; afficher les raisons via Daily, en douceur.
4. Écran « Mes goûts » : aliments aimés / évités / jamais, modifiables
   à la main — l'utilisateur corrige l'algorithme, pas l'inverse.
5. Rejouer les 15 tests + test A/B ressenti testeurs avant production.
   Rien en production sans feu vert Jérémy.
