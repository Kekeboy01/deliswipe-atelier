# Correctif crèmes → pâtes d'oléagineux (2026-12-20)

Prototype atelier uniquement : rien branché à l'app, rien en production,
aucune fusion sans feu vert explicite de Jérémy.

## Défaut signalé

Signalé par Claude, reproduit dans la table 448 de la PR #14 : crème
fraîche (et épaisse/légère/liquide), crème de marrons, lait de coco et lait
de coco léger gagnaient **beurre de cacahuète** et **pâte de pistache** comme
remplaçants automatiques, score texture 0,707 (≥ seuil 0,70), dans les deux
sens. Le menu de remplaçants de DeliSwipe ne propose rien pour ces
ingrédients ; c'est la table/le moteur atelier qui devait refuser.

Cause : beurre de cacahuète et pâte de pistache sont au profil texture
« puree » avec le rôle `sauce_gras` ; aucune fonction culinaire ne les
distinguait des crèmes, donc le garde-fou liquide ne voyait pas la
transition.

## Correction (moteur réel, score brut inchangé)

- Nouvelle fonction culinaire `pate_oleagineuse` : beurre de cacahuète,
  pâte de pistache/noisette/amande/cajou/sésame, purée de
  noisettes/amandes/cajou/cacahuètes/pistaches. Le tahini reste une sauce
  (base de sauce, bons du benchmark préservés).
- Refus par famille, jamais simple confirmation :
  `pate_oleagineuse` face à crème/liquide/sauce/sauce crémeuse/gras, purée
  de fruits, pâte sucrée ou sucrant, dans les deux sens
  (motif `famille_pate_oleagineuse_vers_creme_liquide_refusee`).
- Pâte d'oléagineux → autre pâte d'oléagineux : confirmation explicite
  (saveur et allergène différents, cacahuète ↔ pistache jamais automatique).
- Pièges du même profil « creme » relevés au scan complet de la classe :
  - crème de marrons = `pate_sucree` (pâte sucrée de dessert), refusée face
    aux crèmes de cuisine dans les deux sens ;
  - béchamel toute prête = `sauce_cremeuse`, refusée face aux crèmes et
    aux sauces ;
  - tomates concassées refusées face aux crèmes/liquides/gras/pâtes
    (la crème fraîche les gagnait à 0,777) ; tomates → concassées et
    concassées → coulis restent en confirmation (même ingrédient transformé).

Après correction, les seuls remplaçants automatiques des crèmes de cuisine
sont les autres crèmes de cuisine et le lait de coco ; beurre de cacahuète
et pâte de pistache n'ont plus aucune source automatique dans la table.

## Vérifications

- Tests de non-régression ajoutés dans
  `tools/test_pr14_substitution_regression.py` : 8 sources × 2 pâtes ×
  2 sens refusés avec score brut 0,707 inchangé, voisins préservés
  (crème fraîche → lait de coco accepté, tahini sauce, tomate transformée
  en confirmation). Régression moteur : 20 tests verts.
- Benchmark recalculé inchangé : 295 bons = 201 acceptés / 94 confirmation /
  0 refusé ; 300 mauvais = 0 auto-accepté / 26 confirmation voulue /
  274 refusés ; dérive de score 0 ; audit 448 : 0 erreur, 3 avertissements
  lexicaux connus.
- Aucune étiquette du jeu d'essai modifiée.

## Limites

Règles lexicales bornées dans le moteur atelier, à porter dans le gros
moteur DeliSwipe par Claude (pas de remplacement du moteur existant) et à
relire par Jérémy et le chef avant tout branchement. La table
fonction/saveur des 448 (PR #4) reste la généralisation attendue.
