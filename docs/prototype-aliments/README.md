# Prototype aliments → hashtags (17 déc. 2026)

Idée de Jérémy : ne plus écrire les allergènes plat par plat. Un tableur
par aliment (source de vérité), le moteur additionne, les hashtags
maladies sont dérivés. Un plat peut correspondre à plusieurs maladies.

## Pièces
- `aliments-20.json` : les 20 aliments les plus fréquents de l'échantillon
  recettes-app (30 recettes), allergènes certains/possibles/inconnus,
  nutrition /100 g, prix €/kg, substitutions à refiltrer. Plus 6 aliments
  pièges pour les tests (germes de soja, pignons de pin, lait végétal,
  sauce soja, sucre, miel).
- `../../tools/prototype_hashtags.py` : le petit programme.
- `recettes-entree.json` : 6 recettes réelles de l'échantillon.
- `recettes-reecrites.json` : sortie du programme sur ces 6 recettes.
- `resultats-tests-pieges.json` : sortie des 10 cas pièges.
- `../../tools/test_prototype_hashtags.py` : tests, 10/10 OK.

## Lancer
```bash
python3 tools/prototype_hashtags.py docs/prototype-aliments/recettes-entree.json
python3 tools/test_prototype_hashtags.py
# une recette à toi :
echo '{"titre":"Mon plat","type":"plat","portions":4,
 "ingredients":[{"nom":"tofu ferme","quantite_g":400},{"nom":"courgettes","quantite_g":400}],
 "etapes":"Cuisson à cœur, bien cuit."}' | python3 tools/prototype_hashtags.py -
```

## Règles
- Allergènes du plat = **union** des ingrédients. Jamais de soustraction :
  remplacer/retirer un ingrédient = recalcul depuis zéro.
- Certain ≠ possible ≠ inconnu. Possible ou inconnu = pas de hashtag
  santé concerné (fail-closed). Lait végétal générique : aucun hashtag
  santé, il faut qualifier le type (soja, avoine, amande…).
- #diabete : aucun produit sucrant + glucides/portion sous le seuil du
  type (plat 60 g, petit-déjeuner 45, collation 20, entrée 25, dessert 35).
- #grossesse : pas d'alcool, pas de cru à risque, cuisson à cœur explicite
  dans les étapes si viande/poisson/œufs.
- #sans-gluten, #coeliaque (plus strict : composition entièrement
  qualifiée), #sans-lactose, #vegetarien, #vegan, #leger dérivés.
- #hta, #cholesterol, #reflux, #crohn, #rch, #sii, #endometriose :
  **jamais accordés** dans ce prototype, la table n'a ni sel, ni saturés,
  ni fibres, ni niveau de preuve. Pas de hashtag sans critère vérifiable,
  aucune promesse médicale.
- Prix inconnu = affiché inconnu, jamais 0 €.
- Avertissement gardé : vérifie toujours les étiquettes.

## Résultats sur les 6 recettes réelles
| Recette | kcal/portion | Hashtags accordés | Bloquant principal |
|---|---:|---|---|
| Wrap poulet César | 340 | #diabete #leger | gluten+lait certains, grossesse : cuisson à cœur non explicite |
| Burrito haricots rouges | 483 | #grossesse #vegetarien #vegan #leger | diabète : 81,6 g glucides > 60 |
| Ratatouille, riz, pois chiches | 666 | #sans-gluten #coeliaque #sans-lactose #grossesse #vegetarien #vegan | diabète 90,6 g, pas léger |
| Velouté carottes saumon | 660 | #diabete | pain+bouillon : 8 allergènes possibles, grossesse cuisson |
| Velouté courgettes œufs | 484 | #diabete #vegetarien #leger | gluten/lait/œufs certains, grossesse cuisson |
| Stroganoff champignons tofu | 649 | #grossesse #vegetarien | diabète 67,3 g, crème = lait, pas vegan |

## Limites / suite pour Claude
Prototype seulement : table de 20 aliments + pièges + ingrédients des
6 recettes. Pour le catalogue complet, brancher la même logique sur
`data/ingredients.json` (448 aliments, PR #4), ajouter sel/saturés/fibres
avant tout hashtag HTA/cholestérol, et décider les seuils définitifs.
Rien en production sans relecture Claude et feu vert de Jérémy.
