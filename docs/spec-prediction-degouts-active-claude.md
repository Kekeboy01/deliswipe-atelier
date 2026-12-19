# Prédiction active des dégoûts — spec prototype (19 déc. 2026)

Statut : gardé de côté, prototype local, rien en production, rien publié.
Corrections Jérémy intégrées : **endives aimées** et **haricots rouges adorés**
sont innocentés, hors cartes-test et hors reconstitution inutile.

## Ce qui change par rapport au round 2

Ancien : après 20 swipes, Daily classait les suspects par probabilité puis
testait les 20 premiers (max 3/famille), deck figé avant les réponses.

Nouveau : **apprentissage actif séquentiel**. Après chaque carte-test, le
profil est mis à jour et la carte suivante est choisie pour :

`score = 0,68 × P(dégoût) + 0,32 × information attendue − 0,48 × redondance − 0,04 × même famille`

- `P(dégoût)` : découvrir un vrai dégoût maintenant.
- Information attendue (BALD) : désaccord du posterior ; une carte incertaine
  mais discriminante peut apprendre plus qu'un suspect déjà quasi certain.
- Redondance : similarité d'axes avec les cartes déjà testées ; ne pas brûler
  5 cartes sur des cousins évidents avant d'explorer un autre axe.
- Réglages issus d'un balayage en simulation ; à recalibrer sur testeurs.

## Profil : axes cachés, pas seulement familles

Posterior par particules (900) sur 10 axes d'aversion :

amertume, soufre/odeur, mer, abats/viande forte, piquant, acide/fermenté,
texture molle/visqueuse, sucré-salé, terreux/légumineuse,
herbes/fromage fort.

Chaque aliment du catalogue prototype (60 suspects) a des chargements sur ces
axes + un prior populationnel. Refuser moules/thon/crevettes fait monter
anchois/sardines (axe mer) sans accuser le piquant. Refuser un repas ordinaire
est une preuve diluée (force 0,42, ingrédient central plus pondéré) : un refus
n'accuse jamais chaque ingrédient.

Priors : mélange populationnel prototype (majorité tolérante, ~22 % aversion
forte par axe). **À remplacer par les données réelles des testeurs**, par
tranche d'âge/foyer si disponible, avec shrinkage vers le prior global.

## Anti-faux-positifs (leçon endives / haricots rouges)

1. Correction explicite prioritaire absolue : `aime` → P ≤ 5 %, `adore` → P ≤ 2 %,
   `jamais` → P ≥ 97 %. Le modèle ne contredit jamais Jérémy/l'utilisateur.
2. La correction adoucit les axes sans les effacer : aimer les endives
   (souvent béchamel) ne prouve pas aimer toute amertume ; adorer les
   haricots rouges ne prouve pas aimer toutes les légumineuses.
3. Confirmé seulement si carte-test directe passée **et** P ≥ 72 %, ou
   P ≥ 82 % avec incertitude faible. Sinon : probable (≥ 62 %) ou à vérifier.
4. Probable incertain → carte de confirmation : même suspect, autre base sûre,
   autre préparation, avant toute déclaration.
5. Préparation/contexte : dominant cru +0,55 logit, discret cuit −0,55,
   masqué sauce −0,85, grillé croustillant −0,35. Oignon cru ≠ oignon fondu.
6. Carte-test gardée innocente fortement ; les innocentés sont affichés et
   corrigeables dans « Mes goûts ».

## Calibration de confiance

- Temperature scaling sur validations réelles séparées de l'entraînement :
  `calibrer_temperature()` retourne température, Brier et ECE avant/après.
- Suivre par tranche de probabilité annoncée : si Daily dit 70 %, environ
  70 % doivent être de vrais dégoûts, sinon adoucir (température > 1).
- Ne jamais afficher une probabilité comme une certitude ; wording Daily :
  « je soupçonne », « si je me trompe, dis-le-moi, j'apprends ».

## Simulation (utilisateurs synthétiques, pas une promesse)

240 utilisateurs synthétiques, 20 repas de calibration dilués puis 20 cartes-test.
Vrai dégoût = probabilité latente ≥ 65 % (moyenne 2,25/utilisateur).

| Stratégie | Vrais dégoûts trouvés/20 | Rappel | Faux positifs/utilisateur | Précision des confirmés |
|---|---:|---:|---:|---:|
| Ancien statique top-suspects | 1,28 | 35,4 % | 0,142 | 94,9 % |
| **Actif séquentiel** | **1,42** | **37,7 %** | **0,125** | **95,2 %** |

Gain modeste mais réel dans ce modèle : +11 % de dégoûts trouvés, moins de
faux positifs. Le gain principal attendu en vrai viendra de priors testeurs
réels, de traits d'aliments calibrés sur la table 448 et de cartes-test
appétissantes (base sûre) qui isolent le suspect sans dégoûter du plat entier.

## Branchement Claude (si Jérémy valide)

1. Traits d'axes + préparation sur la table 448 (PR #4), priors initiaux
   populationnels documentés comme estimations, pas statistiques.
2. Round 1 : 20 repas calibration choisis pour couvrir les 10 axes
   (design D-optimal approché), repas complets appétissants.
3. Round 2 : choix actif carte par carte, badge « Carte test Daily »,
   suspect isolé sur base sûre, raisons en phrase douce.
4. Profil par membre du foyer, corrections explicites prioritaires,
   écran « Mes goûts » : confirmés/probables/innocentés corrigeables.
5. Reconstitution seulement sur confirmés (ou jamais explicite), jamais sur
   un probable non confirmé ni un innocenté.
6. Journal de calibration : P annoncée vs résultat, Brier/ECE par version,
   température recalibrée sur validations, feu vert Jérémy avant production.

## Fichiers

- `tools/prediction_degouts_active.py` — prototype posterior + choix actif
- `tools/test_prediction_degouts_active.py` — 18/18 tests verts
- `tools/simulation_precision.py` + `simulation-resultats.json`
