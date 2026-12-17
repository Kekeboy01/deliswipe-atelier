# Niveaux allergènes et prix selon profil d'aliment (2026-12-17)

Demandé par Jérémy : certifié sûr et certain = base d'exclusion ;
possible présence = gros avertissement ; risque minime presque excusable
= petit pictogramme allergènes « possible présence » ; liste de prix
établie selon le profil type d'aliment utilisé (ex. bœuf générique
~10 €/kg vs bœuf bio ~25 €/kg : ne pas mélanger).

**Avertissement inchangé : DeliSwipe fait attention mais n'est pas
infaillible : vérifie toujours les étiquettes.** Aucune promesse
médicale, aucune certification absolue. Étiquette du produit précis
prime toujours.

## 3 niveaux (+ inconnu), jamais fusionnés

| Niveau | Champ | Règle profil allergie | Affichage |
|---|---|---|---|
| **Certain** | `al` | **Exclusion** | « Contient : lait, gluten » |
| **Possible présence** | `al_possibles` | **Avertissement fort + exclusion profil strict**, ou choix éclairé seulement via « mon étiquette est vérifiée » sur le produit précis | Encadré visible : « ⚠ Possiblement présent : soja, céleri — selon marque/recette. Vérifie l'étiquette de ton produit. » |
| **Traces possibles** (risque minime) | `al_traces_possibles` | **Pas d'exclusion automatique**, visible toujours ; exclusion si l'utilisateur active « traces strictes » (réglage par allergène) | Petit pictogramme allergènes + « possible présence (traces) : arachides » |
| **Inconnu** | `al_inconnu` | Exclusion profil strict | « Composition inconnue — écarté en profil strict » |

Union par niveau sur le plat (ingrédients + sauces + composants +
tout-fait), jamais soustraction ; remplacement/retrait d'un ingrédient
= recalcul depuis zéro. Un allergène certain dans un ingrédient reste
certain dans le plat même si un autre ingrédient ne l'a qu'en traces :
le niveau du plat = niveau le plus fort présent.

## Reclassement possibles → traces (2026-12-17, sans allègement gratuit)

Script reproductible `tools/classer_allergenes_niveaux.py`, appliqué à
`data/aliments-tous.json` et miroir `data/ingredients.json` :

- Ne déplace en traces que les allergènes **ajoutés par l'audit
  approfondi du 2026-12-17** dont la raison documentée est
  contamination croisée / lignes partagées / contact : graines,
  légumineuses (tri), céréales/farines sans gluten non certifiées
  (gluten de contamination), épices simples (hors céleri/moutarde
  cachés, qui restent possibles), fruits secs (hors sulfites),
  cacao/produits secs, pâtes (hors œuf ingrédient), boulangerie
  (sésame/fruits à coque/arachides traces seulement), poisson brut
  (contact crustacés/mollusques, hors sulfites), fromages affinés
  (hors lysozyme œuf), algues (contact mer), produits soja (traces).
- **Restent possible présence** : ingrédient variable selon marque/
  recette, additif (sulfites de conservation, lysozyme E1105),
  liaison/saumure/marinade/injection, charcuterie, viande préparée,
  sauces/bouillons, conserves, mélanges d'épices, collage du vin,
  miso d'orge, céleri/moutarde cachés, et tout possible préexistant
  non ajouté par l'audit (pas de source traces = pas d'allègement).
- Résultat vérifié : **176 aliments avec traces, 420 allergènes
  déplacés** (arachides 86, gluten 75, sésame 74, fruits à coque 56,
  soja 32, lupin 28, mollusques 23, crustacés 21, lait 18, œufs 5,
  poissons 2) ; **225 aliments gardent au moins un possible
  présence**, 162 avec certain, 2 inconnus. Union
  certain+possible+traces préservée aliment par aliment (assert du
  script), zéro retrait, script idempotent.
- Exemples : amandes certain fruits à coque, traces gluten/sésame/
  arachides ; abricots secs possible sulfites, traces arachides/
  fruits à coque/sésame ; crevettes certain crustacés, possible
  sulfites, traces mollusques/poissons ; bœuf haché possibles
  inchangés (préparation variable) ; cumin possibles céleri/moutarde,
  traces gluten/sésame/arachides ; riz traces gluten (non certifié).

## Prix selon profil type d'aliment

Profil de référence (voir `profil-aliment-reference-allergenes.md`) :
**produit générique de supermarché Belgique/France, brut nature sauf
indication, pas bio certifié**. La liste de prix suit ce profil :

- `prix_eur_kg` = prix du profil générique. Source existante :
  `prix.json` v6.16.0 du 2026-12-09, Open Prices / Open Food Facts
  (ODbL), veilleur DeliSwipe (`prix_source: v` = médiane relevée,
  `r` = repère estimé quand le relevé manque ou sort de la fourchette
  plausible). 403 prix connus, **45 prix inconnus affichés « prix
  inconnu », jamais 0 €** (`prix_inconnu: true`).
- Chaque aliment porte désormais `prix_profil:
  generique_supermarche_be_fr`. Un prix relevé sur un produit bio ne
  doit jamais alimenter `prix_eur_kg` générique, et inversement.
- **Option bio séparée** : `prix_bio_eur_kg` + `prix_bio_source` +
  `prix_bio_inconnu`. En l'état : aucun prix bio sourcé dans la table
  (tous inconnus, affichés comme tels si l'option bio est activée),
  aucun prix bio inventé. Exemple donné par Jérémy le 2026-12-17,
  à titre d'ordre de grandeur et non de relevé : bœuf générique
  ~10 €/kg vs bœuf bio ~25 €/kg — la table générique actuelle porte
  par exemple bœuf haché 12 €/kg (`r`, repère estimé), bœuf à braiser
  15 €/kg (`r`), steak de bœuf 22 €/kg (`r`) : ce sont des repères
  génériques estimés, pas des prix bio, et l'écart entre pièces est
  normal (haché ≠ steak). Avant d'afficher une option bio, Claude/
  Jérémy doivent relever des prix bio datés par aliment (même méthode
  veilleur, champ séparé), sinon « prix bio inconnu ».
- Affichage prix recette : total calculé sur le profil choisi
  (générique par défaut), mention du profil à côté du prix
  (« prix indicatif, produits génériques supermarché »), ingrédient
  sans prix = « prix inconnu » et total marqué partiel, jamais
  complété en silence par un prix bio ou l'inverse.

## Conditions d'utilisation (ajout prêt)

> Allergènes, trois niveaux : « contient » (certain, plat écarté pour
> ton allergie), « possiblement présent » (selon marque ou recette :
> avertissement, plat écarté en profil strict sauf si tu confirmes
> l'étiquette de ton produit précis), « possible présence (traces) »
> (contamination croisée possible en atelier : signalé par un
> pictogramme, plat non écarté sauf si tu actives les traces strictes).
> Base de calcul : produit générique de supermarché en Belgique/
> France, pas bio certifié ; prix indicatifs du même profil, prix bio
> séparés quand ils sont connus. DeliSwipe fait attention mais n'est
> pas infaillible : vérifie toujours les étiquettes.

## Reste pour Claude

Brancher les 3 niveaux dans le moteur (union par niveau, réglage
traces strictes par allergène, pictogramme + encadré avertissement,
choix éclairé étiquette vérifiée), dry-run catalogue complet et
impact par profil avant/après traces, relevés prix bio datés si
option bio retenue, puis feu vert Jérémy. Rien en production ici.
