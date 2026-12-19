# Correctifs GPT — moteur de goûts PR #11 (19 déc. 2026)

Statut : branche de travail PR #11 uniquement. Rien en production, aucun merge
sur `main`, rien branché à l'application. Attendre le feu vert de Jérémy.

## P0 — Cohérence du modèle

Avant : `observer_repas()` mono-ingrédient utilisait un intercept artificiel
(`base = -0,9 + base_aliment`), `appetit = 0,35` et une force tempérée 0,42,
alors que le générateur de simulation utilisait
`sigmoid(base + vecteur @ theta - appetit_base)`. L'inférence et le générateur
ne parlaient donc pas du même modèle.

Après : mono-ingrédient connu = vraisemblance exacte, `base`, `vecteur` et
`appetit_base` de l'aliment, force 1, aucun décalage. Test de cohérence :
posterior identique entre repas mono-ingrédient et carte-test de référence, et
poids des particules égaux à la formule générative explicite.

Repas composite : approximation documentée dans le code. Moyennes pondérées
normalisées des traits/base/appétit (central 1,0, autres 0,38), pseudo-
vraisemblance tempérée force 0,42. Ce n'est pas un modèle génératif du plat ;
un refus composite reste une preuve diluée. Ingrédients inconnus ignorés :
limite explicite à lever avec la table 448.

## P0 — Simulation indépendante

Avant : 240 utilisateurs, une graine, même processus génératif que le modèle
(priors, bases, traits, appétits identiques), aucun atypique, aucun bruit,
dénominateur sur tout le catalogue. Résultat annoncé : 1,28 → 1,42 dégoût
trouvé, soit +11 %, faux positifs 0,142 → 0,125.

Après : 1 000 utilisateurs synthétiques, 5 graines × 200, processus vrai
distinct du modèle :

- priors décalés par graine (moyenne par axe, dispersion, part d'aversion forte) ;
- 15 % d'atypiques à axe dominant, 15 % d'atypiques globaux difficile/tolérant ;
- bases, traits et appétits vrais perturbés, effets aléatoires par aliment ;
- aliments évalués hors calibration uniquement ;
- bruit de réponse 3 à 7 % selon graine ;
- réponses de calibration appariées entre stratégies ;
- actif branché sur `prochaine_action()` avec cartes de confirmation ;
- intervalles de confiance utilisateur et bootstrap apparié du gain relatif.

Résultats remesurés (`docs/simulation-prediction-degouts-resultats.json`) :

| Stratégie | Trouvés/20 | Rappel hors calibration | Confirmés déclarés | Faux positifs | Précision pooled des confirmés |
|---|---:|---:|---:|---:|---:|
| Ancien statique | 1,505 | 45,9 % | 0,430 | 0,089 | 79,3 % |
| Actif séquentiel + confirmations | 1,541 | 46,4 % | 0,652 | 0,093 | 85,7 % |

Différence appariée trouvés : +0,036/utilisateur, IC95 [-0,006 ; +0,078].
Gain relatif : **+2,4 %, IC95 bootstrap [-0,3 % ; +5,5 %]**.

Conclusion honnête : le +11 % initial ne tient pas sous simulation
indépendante. Le gain de découverte est petit et son intervalle inclut zéro.
Le bénéfice le plus net du parcours actif est ailleurs : plus de dégoûts
déclarés confirmés (+0,222/utilisateur, IC95 [+0,159 ; +0,285]) avec une
meilleure précision pooled, au prix de 4,15 cartes de confirmation en moyenne
sur 20 (17,0 aliments uniques testés). Les faux positifs par utilisateur ne
baissent pas de façon démontrée (+0,004, IC95 [-0,027 ; +0,035]).

Les chiffres avant/après ne sont pas directement comparables : protocole,
dénominateur hors calibration, calibration mono-ingrédient exacte, atypiques
et bruit ont tous changé.

## P1 — Attribution des refus

Tests ajoutés : thon/olives/céleri et rognons/tripes/escargots refusés en plat
composite, avec ou sans central, ne confirment aucun ingrédient ; répéter
cinq fois le même refus composite ne crée toujours pas de confirmation.
Seule une carte directe isolée passée peut confirmer, avec P ≥ 72 %.

## P1 — Confirmation active

`parcours_sequentiel()` appelle réellement `prochaine_action()` à chaque pas.
Un probable incertain déclenche une carte de confirmation isolant le suspect ;
si une preuve directe existe déjà, autre préparation **et** autre base sûre.
La branche d'auto-confirmation `P ≥ 82 %` sans preuve directe a été supprimée :
une prédiction très haute reste probable jusqu'à la carte directe. Tests :
prédiction forcée ≥ 82 % sans confirmé, confirmation déclenchée, contexte
différent après refus direct incertain, parcours séquentiel enregistrant
préparation/base/type de carte.

## P1 — Calibration

`calibrer_temperature()` ajuste sur un jeu de calibration et calcule Brier/ECE
uniquement sur un jeu de validation indépendant fourni, ou sur une moitié
stratifiée disjointe si un seul échantillon hors entraînement est fourni.
La température est liée à `version_modele` + `version_profil` ;
`appliquer_temperature()` refuse une autre version.

Simulation, actif : température 1,10 ajustée sur utilisateurs pairs
(20 000 échantillons aliment), validation utilisateurs impairs (20 000) :
Brier 0,1615 → 0,1609, ECE 0,0247 → 0,0136. Statique : 1,10 aussi,
Brier 0,1605 → 0,1601, ECE 0,0208 → 0,0096. À recalibrer sur vrais testeurs,
jamais sur les swipes d'entraînement du même profil.

## Non-régression Jérémy

Endives aimées (P ≤ 5 %) et haricots rouges adorés (P ≤ 2 %) restent
innocentés même après refus d'aliments voisins, hors deck, hors confirmation,
ni confirmés ni probables : aucune reconstitution inutile pour eux.

## Tests

`tools/test_prediction_degouts_active.py` : **59/59 tests verts**
(18 avant, +41 vérifications : cohérence générateur/vraisemblance, composite
dilué, attribution multi-ingrédients, confirmation active, calibration
indépendante/versions, non-régression renforcée).

## Limites restantes / vrais testeurs nécessaires

1. Priors, traits d'axes, bases et appétits sont des hypothèses prototypes :
   calibrer sur la table 448 et les retours réels, par membre du foyer.
2. Le gain de découverte actif n'est pas démontré hors simulation
   (IC95 inclut zéro) : mesurer sur testeurs, avec cartes appétissantes.
3. Préparations/bases sûres = offsets logit simples ; en vrai, l'effet dépend
   de la recette, de la portion et du contexte familial.
4. Repas composites : approximation diluée, ingrédients inconnus ignorés ;
   il faudra attribution par rôle/centralité réelle et quantités.
5. Seuil « vrai dégoût » latent 65 % = convention ; en produit, seule la
   correction utilisateur et la carte directe doivent trancher.
6. Température, seuils 55/62/72 % et poids découverte/information à
   recalibrer sur validations indépendantes de testeurs, par version.
7. Rien n'est branché à l'app : historique réel, écran « Mes goûts »
   corrigeable, reconstitution seulement sur confirmés, feu vert Jérémy.
