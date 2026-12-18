# Moteur de reconstruction de repas — v5, spec pour Claude

Demande Jérémy (18 déc. 2026, 21 h 03) : « Crée un moteur de
reconstruction qui apprendra grâce aux recettes dispo de ce qui va
ensemble ou non », après avoir vu au swipe du vin chaud et un cordon
bleu seuls. Règle posée par Jérémy : **le swipe propose des repas,
pas des recettes isolées**.

Prototype : `tools/reconstruction_repas.py` (v5, étend v1 goût,
v2 foyer/contexte, v3 substitution, v4 reconstitution pré-swipe sans
les modifier) + `tools/test_reconstruction_repas.py`
(**24 tests verts, 94 au total** avec v1–v4). Catalogue démo :
28 recettes, 30 composants. Rien en production, moteur compacté
intouché, feu vert Jérémy avant production. Règles allergènes PR #4
inchangées : certain exclusion, possible présence avertissement
fort / exclusion selon niveau, traces pictogramme, inconnu exclusion
strict, « possiblement » obligatoire, étiquette prime, aucune
promesse médicale. L'apprentissage des associations ne ressuscite
jamais un ingrédient interdit.

## 1. Apprentissage depuis les recettes disponibles

`ModeleAssociations.entrainer(recettes, composants)` compte, sur
tout le catalogue disponible (exemples positifs uniquement) :

- cooccurrences **composant↔composant** (cordon bleu↔frites,
  saumon↔sauce citron…) avec titres de recettes en preuves ;
- cooccurrences **emplacement↔emplacement** (principal↔féculent,
  principal↔sauce…) pour généraliser aux composants rares ;
- fréquences par cuisine et cooccurrences de textures.

Pour chaque paire, `association(a, b)` rend : support, Jaccard,
P(b|a) et P(a|b) lissées, PMI lissé, confiance
`support/(support+3)`, attendu sous indépendance, preuves, score
0–1,5 et verdict :

| Verdict | Sens |
|---|---|
| `va_bien_ensemble` | PMI ≥ 0,8 et confiance ≥ 0,45 |
| `va_ensemble` | vu ensemble, PMI positif |
| `neutre_vu_ensemble` | vu ensemble sans attraction particulière |
| `jamais_vu_ensemble_sans_preuve` | aucun exemple, **pas** une incompatibilité |
| `probablement_pas_ensemble` | fréquents séparément, presque jamais ensemble alors que l'indépendance en attendait ≥ 2 (observé ≤ 25 % de l'attendu) |
| `inconnu_catalogue` | un des deux absent du catalogue : aucune association apprise, score plafonné bas |

Exemples démo vérifiés : cordon bleu + frites support 2, PMI 1,5,
score 1,01 ; saumon + sauce citron support 3, `va_bien_ensemble` ;
cordon bleu + riz jamais vu ensemble, dit sans preuve, pas interdit.

## 2. Ce qui ne va pas ensemble — trois niveaux, pas de mensonge

1. **Structurel** : une boisson n'est pas un repas, deux plats
   principaux se concurrencent dans une carte, un dessert ne
   complète pas un plat salé. Règles d'emplacements, pas apprises.
2. **Probablement pas ensemble** (appris, signal faible) : pénalité
   forte dans la reconstruction et alerte expliquée, jamais un
   interdit dur — le catalogue peut simplement manquer la
   combinaison. `paires_incompatibles_probables()` sert à faire
   relire ces paires par un humain avant d'en faire des règles.
3. **Interdits durs utilisateur** : allergies (certain/possible/
   traces selon niveau), « jamais », régime, grossesse alcool.
   Filtre avant tout score, comme v3. Un ajout appris ne contourne
   jamais ce filtre (testé : purée au lait jamais ajoutée à un
   saumon pour une allergie lait).

L'absence dans le catalogue ne prouve **jamais** une incompatibilité
culinaire : c'est écrit dans les verdicts et les raisons affichées.

## 3. Repas complet avant swipe (garde-fou Jérémy)

`completude()` exige pour une carte swipe repas : **1 plat principal
+ 1 féculent + 1 légume/accompagnement**. Sauce et garniture sont
des bonus appris, jamais des substituts d'assiette.

- Vin chaud seul, tiramisu seul, sauce seule → `pas_un_repas`,
  hors deck repas avec raison, gardés pour idées fête / dessert /
  accompagnement. Jamais complétés en douce en « repas ».
- Cordon bleu seul → incomplet, reconstruit (ci-dessous).
- Repas déjà complet → présenté tel quel, ajouts bonus seulement si
  l'association apprise est forte (pas de sauce forcée).

## 4. Reconstruction par beam search

`reconstruire_repas(modele, depart, contraintes)` complète les
emplacements manquants puis les bonus, largeur de faisceau 24,
max 4 ajouts. Score d'un candidat contre l'assiette en cours :

- associations apprises avec chaque composant présent (poids 2,2),
  pénalité −0,45 par paire « probablement pas ensemble » ;
- cohérence cuisine avec l'assiette et cuisine souhaitée ;
- contraste de textures (croustillant + frais/fondant) ;
- goût du foyer (aimé / moins aimé), frigo, prix.

Contraintes dures filtrées avant score ; budget strict et temps max
vérifiés sur le bilan recalculé, prix inconnu affiché « prix
inconnu », jamais 0 € ni deviné. Bilan final : allergènes en union
par niveau, prix, temps, avertissement étiquette.

Chaque ajout est expliqué avec ses preuves catalogue, ex. démo :
cordon bleu seul → **cordon bleu + frites + salade verte**
(frites vues avec cordon bleu dans 2 recettes, salade avec frites
dans 4) ; saumon seul → repas complet reconstruit ; deck démo
5 cartes → 3 repas au deck, vin chaud et tiramisu hors deck.

`preparer_deck_repas()` applique le garde-fou à tout le deck :
complètes, reconstruites, ou hors deck avec raison, jamais en
silence. À chaîner avec v4 : sécurité/allergies et prédiction des
dégoûts d'abord, complétude repas ensuite, swipe enfin.

## Branchement demandé à Claude

1. **Données** : composants = table 448 (PR #4) + recettes composées
   du catalogue, avec par composant `emplacement`
   (principal/féculent/légume/sauce/garniture/boisson/dessert),
   `type_carte`, cuisine, textures, saveurs, allergènes par niveau,
   prix Open Prices (inconnu affiché), temps. Recettes catalogue =
   exemples d'entraînement, numéro=position intact, aucun plat
   inventé présenté comme du catalogue ; une assiette reconstruite
   est étiquetée « repas constitué pour toi », pas une recette du
   catalogue.
2. **Entraînement hors ligne** sur catalogue complet, modèle
   sérialisé léger (paires + mesures), réentraîné à chaque ajout de
   lot de recettes validé. Mesurer couverture : composants sans
   aucune association, paires probablement incompatibles à relire.
3. **Deck swipe** : `preparer_deck_repas()` après v3/v4 ; cartes
   boisson/dessert/sauce/accompagnement routées vers leurs onglets
   (fêtes, desserts), jamais dans le deck repas ; badge et phrase
   Daily pour les repas reconstruits, ajouts modifiables
   (« changer l'accompagnement » réutilise les meilleurs
   accompagnements appris).
4. **Retours** : swipe droite/gauche sur repas reconstruit nourrit
   v1/v4 (goût) ; ne pas réentraîner les associations catalogue sur
   les swipes d'un seul utilisateur — séparer « ce qui va ensemble
   en cuisine » (catalogue) de « ce que ce foyer aime » (v1).
5. **Validation** : rejouer les 94 tests, entraîner sur catalogue
   complet, mesurer taux de cartes non-repas filtrées, repas
   reconstruits acceptés au swipe, paires probablement
   incompatibles relues, violations allergie cible 0, puis feu vert
   Jérémy. Rien en production avant.
