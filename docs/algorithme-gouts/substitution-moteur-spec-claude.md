# Substitution dans le moteur de goûts — complément PR #9, spec pour Claude

Demande Jérémy (18 déc. 2026, 20 h 41) : « Ajoute la substitution au
moteur ». Prototype : `tools/substitution_moteur.py` (étend v1
`algorithme_gouts.py` et v2 `moteur_gouts_v2.py` sans les modifier) +
`tools/test_substitution_moteur.py` (**18 tests verts, 51 au total**
avec v1+v2). Rien en production, moteur compacté intouché, feu vert
Jérémy avant production. Règles allergènes PR #4 inchangées : certain
exclusion, possible présence avertissement fort / exclusion selon
niveau, traces pictogramme, inconnu exclusion strict, « possiblement »
obligatoire, étiquette prime, aucune promesse médicale.

## Principe

Un plat exclu par le filtre dur n'est plus simplement jeté : le moteur
cherche une **adaptation** (remplacer ou retirer les ingrédients
fautifs), puis **recalcule tout depuis zéro** — union des allergènes,
nutrition, prix, courses, étapes. Si aucune adaptation sûre n'existe,
il dit « aucun substitut sûr » et propose autre chose. Jamais la fausse
mention « recette adaptée » vue au test live du 17-18 déc. (vol-au-vent
« adapté » avec farine, crème et pâte feuilletée encore dedans).

## Comment ça marche

1. **Fautifs directs** : chaque ingrédient responsable d'une violation
   est identifié directement (allergène certain/possible/traces selon
   niveau, « jamais », allergie déclarée hors EU14 type bœuf, régime,
   grossesse alcool/cru, inconnu en strict). Direct, pas par différence
   de compteur : pâte + farine portent toutes deux le gluten, les deux
   sont fautives même si retirer l'une ne change pas l'union.
2. **Candidats par rôle culinaire principal** : protéine hachée →
   protéine hachée, panure → panure, liquide mijoté → liquide mijoté.
   Pas de poulet haché dans les moules marinières. Régime
   végétarien/vegan = élargissement protéine animale → végétale
   (burrito haricots, velouté champignons) ; sans régime, non.
   Retrait sans remplacement seulement si la recette déclare
   l'ingrédient retirable (garniture, cheddar, pâte du vol-au-vent =
   garniture seule), avec pénalité si l'ingrédient était central.
3. **Combinatoire bornée** (6 candidats/ingrédient pré-triés goût +
   frigo, 4 000 combinaisons max) : chaque combinaison est recalculée
   et repassée au filtre dur complet du foyer. Sécurité d'abord,
   toujours : aucun score ne ressuscite un ingrédient interdit.
4. **Choix explicable** parmi les adaptations sûres : goût appris du
   foyer (affinité substitut), frigo (+0,8, courses réduites), budget
   recalculé, même rôle/forme, pénalités doublon de substitut et
   nouveaux allergènes certains à afficher. Budget strict : prix
   inconnu ou dépassé = adaptation rejetée, on ne devine pas.
5. **Recalcul depuis zéro** (`recalculer()`) : union allergènes par
   niveau (un certain absorbe possible/traces), ingrédient absent de
   la table = inconnu fail-closed, nutrition par portion, prix
   Open Prices (inconnu = `None` + liste, jamais 0 €), courses en
   grammes × personnes moins frigo, étapes réécrites (aucun ingrédient
   interdit caché dans une étape).
6. **Entonnoir** (`classer_avec_substitution()`) : compatibles
   d'origine, adaptés ensuite triés par score, bloqués à part avec la
   raison. L'adaptation est un service, pas un passe-droit.

## Les 10 cas contradictoires (test live 17-18 déc., rejoués en démo)

| # | Cas | Résultat prototype |
|---|---|---|
| 1 | Boulets, allergique bœuf | adapté : poulet haché (frigo), allergènes recalculés vides |
| 2 | Burger bœuf cheddar, sans bœuf/lait | adapté : poulet, sans cheddar, pain sans gluten certifié, traces sésame signalées |
| 3 | Carbonnade bière, enceinte + gluten | adapté : bouillon maison sans gluten + poulet, avertissement cuisson à cœur |
| 4 | Vol-au-vent, gluten + lait | adapté : garniture seule, crème coco, fécule de maïs, traces gluten pictogramme |
| 5 | Moules, allergique mollusques strict | **aucun substitut sûr** dit franchement (poisson = possibles mollusques en strict) → proposer autre plat |
| 6 | Nuggets, œufs + gluten | adapté : panure sans gluten certifiée + fécule, traces signalées |
| 7 | Wrap César, gluten/lait/œufs | adapté : tortilla maïs certifiée, crème coco |
| 8 | Burrito bœuf, végétarien + soja | adapté : protéine végétale (goût champignons), tortilla maïs |
| 9 | Velouté saumon, végétarien + poisson | adapté : champignons, lait certain restant affiché |
| 10 | Stroganoff tofu, soja/lait/moutarde | adapté : champignons, crème coco, levure nutritionnelle, étapes nettoyées |

9 adaptés, 1 refus honnête. Le goût oriente (champignons aimés
gagnent le burrito et le stroganoff), le frigo aussi (poulet haché déjà
à la maison), la sécurité ne négocie jamais.

## Branchement demandé à Claude

1. Table réelle des 448 aliments (PR #4, gardée par Claude pour le
   moment) : rôles culinaires par aliment à ajouter (rôle principal +
   forme), allergènes certain/possible/traces/inconnu, nutrition,
   prix Open Prices générique BE/FR (bio séparé), viande/produit
   animal, alcool, cru par nature.
2. Recettes réelles : quantités par portion, étapes avec ingrédients
   référencés (pas du texte libre à deviner), ingrédients retirables
   déclarés par recette, composants/sauces/tout-fait en union.
3. Foyer réel : contraintes par membre présent (allergies
   confidentielles, jamais dans le goût appris), grossesse, régime,
   budget/frigo/équipements du contexte v2.
4. UI fiche : bouton « Remplacer » branché sur `adapter()` — substitut
   sûr proposé avec raisons Daily, ou « aucun substitut sûr » explicite ;
   mention « adaptée » seulement si violations finales = 0 et
   changement réel ; allergènes restants, prix et courses recalculés
   affichés ; signal `apprendre_remplacement()` v2 à l'acceptation.
5. Rejouer les 51 tests + les 10 cas sur catalogue complet, mesurer
   taux d'adaptation par profil et violations (cible 0), puis feu vert
   Jérémy. Rien en production avant.
