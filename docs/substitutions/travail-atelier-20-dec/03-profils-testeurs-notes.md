# 03 — 40 profils testeurs Belgique / France : notes du banc d'essai

Fichier de données : `03-profils-testeurs-40.csv` (40 lignes, une par profil).

## Répartition

- **Pays** : 21 profils Belgique, 19 profils France.
- **Catégories** : 12 famille, 8 solo, 8 sportif/sportive, 7 retraité/retraitée, 5 couple.
- **Âges** : 19 à 76 ans.
- **Dégoûts cachés les plus fréquents** : champignons (9), fromage fort (9), coriandre (8), coco (8), piquant (7), abats (6), poisson (6), puis fruits de mer, anchois, olives (3 chacun) et des dégoûts plus rares (céleri, tofu, ananas salé, oignon cru, ail cru, algues, betterave, poivron, concombre, banane cuite, cannelle salée, chou de Bruxelles, réglisse, œuf mollet, viande de porc).

## Hypothèses explicites (valeurs inventées pour la simulation, pas mesurées)

1. **Prénoms, âges, villes et habitudes sont fictifs**, construits pour ressembler à des foyers belges et français plausibles. Aucune personne réelle.
2. **`proba_refus_plat_contenant_degout`** (0,80 à 0,98) : probabilité supposée que le profil refuse (swipe négatif) un plat contenant au moins un de ses dégoûts cachés, quand le dégoût est visible ou annoncé. Plus le dégoût est viscéral (abats, poisson), plus la valeur est haute ; plus il est contournable (oignon cru, poivron), plus elle est basse.
3. **`proba_refus_autres_plats`** (0,06 à 0,32) : probabilité supposée de refus d'un plat sans dégoût caché (bruit de fond : pas envie, déjà mangé, trop long, etc.). Basse chez les sportifs et les gourmands ouverts, haute chez les profils sélectifs ou aux habitudes très ancrées.
4. **Dégoûts « cachés »** : le profil ne les a pas déclarés dans l'app ; le moteur doit les deviner à partir des swipes. C'est ce qui rend le banc utile pour tester la prédiction.
5. **Nuances dans `note_simulation`** : beaucoup de dégoûts sont partiels (thon en boîte toléré mais pas le poisson cuit, fromage doux accepté mais pas le fort, ail cuit oui / ail cru non). En simulation stricte, on peut ignorer la nuance ; en simulation fine, elle sert à tester les faux positifs.
6. **Indépendance supposée** : chaque swipe est tiré indépendamment avec ces probabilités ; pas d'effet de fatigue, d'ordre ou de répétition modélisé.

## Format banc d'essai (type t53)

Colonnes du CSV :

| Colonne | Contenu |
|---|---|
| `id` | T01 à T40 |
| `prenom_fictif` | Prénom fictif, juste pour lire les résultats facilement |
| `age` | Âge en années |
| `pays_region` | BE ou FR + ville/région |
| `categorie` | famille / solo / sportif / sportive / retraité / retraitée / couple |
| `habitudes` | Foyer, rythme de cuisine, contraintes (temps, budget, enfants) |
| `degouts_caches` | Liste séparée par `;` — vérité terrain de la simulation, inconnue du moteur |
| `proba_refus_plat_contenant_degout` | 0,80–0,98 (hypothèse, voir ci-dessus) |
| `proba_refus_autres_plats` | 0,06–0,32 (hypothèse, voir ci-dessus) |
| `note_simulation` | Nuance utile : tolérances partielles, contexte du refus |

## Usage prévu

- Simuler des sessions de swipe : pour chaque plat proposé, si le plat contient un dégoût caché, refus avec la première probabilité, sinon refus avec la seconde.
- Mesurer si le moteur finit par éviter les dégoûts cachés sans écarter trop de plats aimés (comparer taux de refus avant/après apprentissage).
- Vérifier les faux positifs : un profil qui tolère le thon en boîte ne devrait pas perdre toutes les recettes au poisson sans confirmation.
- Ces probabilités sont des hypothèses de départ : à recalibrer dès que de vrais retours testeurs existent (voir questionnaire, tâche 5).
