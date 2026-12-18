# Moteur de goûts v2 — complément PR #9, spec pour Claude

Demande Jérémy (18 déc. 2026, 20 h 03) : « Pousse plus loin le
moteur ». Prototype : `tools/moteur_gouts_v2.py` (étend
`algorithme_gouts.py` sans le modifier) + `tools/test_moteur_gouts_v2.py`
(18 tests verts, 33 au total avec la v1). Rien en production, moteur
compacté intouché, feu vert Jérémy avant production. Règles allergènes
PR #4 inchangées : certain exclusion, possible présence avertissement
fort, traces pictogramme, inconnu exclusion strict, « possiblement »
obligatoire, étiquette prime, aucune promesse médicale.

## 1. Foyer multi-profils

- Chaque membre : profil goût + allergies + jamais + régime, poids,
  enfant ou adulte, présent ou absent ce soir.
- **Sécurité = union des présents** : l'allergie d'un enfant présent
  exclut le plat pour tout le foyer, raison nominative. Un absent
  n'exclut rien et ne compte pas dans le goût (soirée à deux ≠ famille).
- **Goût = moyenne pondérée + équité « least misery » douce**
  (0,45 × score du membre le plus malheureux s'il est négatif) : un plat
  adoré par un adulte mais détesté par un enfant présent ne gagne pas
  tout seul. Bonus tag `enfants` pour les enfants présents.
- Scores par membre exposés : Daily peut dire « les enfants vont aimer,
  toi un peu moins » au lieu d'une boîte noire.

## 2. Contexte réel (score, sauf strict déclaré)

Budget/portion, temps, équipements, saison, météo, frigo (grammes),
restes, envies, nombre de personnes, fatigue du soir (effort +
vaisselle pénalisés). Frigo = bonus proportionnel à la couverture des
quantités ; reste valorisé +1,2. **Budget/temps stricts et équipement
manquant excluent avec une raison pratique**, distincte de la santé ;
prix ou temps inconnu en mode strict = exclu, on ne devine pas
(prix inconnu jamais 0 €, cf. Open Prices PR #4).

## 3. Semaine + courses

Composition gloutonne jour par jour : meilleur plat compte tenu des
déjà-choisis, de l'historique et du budget semaine restant recalculé
chaque jour. Liste de courses agrégée en grammes moins le frigo,
coût estimé, plats à prix inconnu listés séparément.
Anti-répétition : même plat −2,2, même protéine −0,7, même cuisine
−0,35, décroissance demi-vie 4 jours (historique daté).

## 4. Exploration / exploitation

Quota de nouveauté dans le deck swipe : 40 % profil neuf → 10 % profil
riche (décroissance exponentielle sur le nombre de signaux, jamais 0 :
l'entonnoir ne doit pas enfermer). Bonus UCB sur les plats peu vus
dans le classement du deck. Jamais un plat exclu dans le deck,
ordre déterministe (pas de mélange caché, testable).

## 5. Signaux implicites (pondérés, prudents)

Ouvre fiche +0,15, lecture longue +0,25, ajoute semaine +0,8,
ajoute courses +0,6, commence cuisson +1,0, termine +1,3,
**refait le plat +1,8** (le plus fiable), partage +0,5,
ignore −0,08 (très faible). Note smiley 1-5 → −1,4…+1,6, 3 = neutre.
**Abandon en cuisson : pénalise l'effort/type, jamais les
ingrédients** (cause probable = temps/difficulté, pas dégoût).
Remplacement d'ingrédient : −0,8 retiré / +0,8 substitut, sans en
faire un « jamais » (l'allergie reste au filtre dur).

## 6. Cold start minimal

3 questions seulement : allergies/jamais (filtre dur, séparé du goût),
temps/budget semaine, équipements. Puis 5 plats de calibration
maximalement différents (glouton maximin ingrédients+tags+cuisine)
en swipe. Profil « assez connu » à ~18 signaux et 3 aliments aimés :
l'exploration baisse alors d'elle-même.

## 7. Explicabilité Daily

`phrase_daily()` : « Je te propose X parce que tu as déjà 45 % des
ingrédients et utilise ton reste de poulet. » 2 raisons max, voix
douce, avertissements allergènes ajoutés tels quels
(« possiblement présent… vérifie l'étiquette »). Exclu = raison dite
franchement, jamais de plat dangereux proposé « parce qu'il score haut ».

## 8. Simulations (banc d'essai, aucune donnée réelle)

Utilisateurs synthétiques à goûts cachés, 30 tours de deck :
précision top-5 vs oracle, diversité cuisines, **violations allergie
= 0** dans les tests (profil crémeux/poulet allergie gluten :
précision 1,0 sur le catalogue démo, 4 cuisines dans le top 5).
À rejouer par Claude sur le vrai catalogue (table 448, étiquetage
maximal PR #4) avec plus d'archétypes avant tout branchement.

## Branchement demandé à Claude

1. Événements réels : swipe, favori, smiley, jamais, ouverture fiche,
   ajout semaine/courses, début/fin/abandon cuisson, refaire, partage,
   remplacement ingrédient — stockage par membre du foyer, jamais de
   donnée santé dans le goût appris, allergies confidentielles.
2. Métadonnées plats : prix Open Prices (inconnu affiché), temps,
   équipements, saisons, quantités par portion depuis les recettes.
3. Deck swipe avec quota exploration, semaine + courses du moteur v2,
   écran « Mes goûts » par membre, modifiable à la main.
4. Rejouer 33 tests + simulations sur catalogue complet, mesurer
   précision/diversité/violations (cible violations = 0), puis feu
   vert Jérémy. Rien en production avant.
