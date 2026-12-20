# Audit catalogue : substitutions automatiques bizarres en contexte (20 déc. 2026)

Prototype d'atelier, branche PR #14 : rien branché à l'app, rien en production,
aucune fusion. Objectif : occuper Muse et GPT sur un test de la table de
textures contre des recettes réelles, plat par plat, pour lister les
remplacements automatiques qui sembleraient bizarres dans leur contexte.
C'est un stress-test de la table et du moteur d'atelier, destiné à améliorer
le gros moteur DeliSwipe existant, pas à le remplacer.

## Périmètre et méthode

- Source recettes : les lots accessibles de l'atelier (`lot-*/*-recettes.csv`,
  lots 13 à 21), soit **1 470 recettes** avec ingrédients, quantités, type,
  tags et notes. Ce n'est pas le catalogue complet de production
  (~6 250 recettes annoncées côté app, catalogue03 = 3 429 titres sans
  ingrédients) : les chiffres valent pour ce corpus accessible, à rejouer
  sur le vrai catalogue avec le même outil.
- Pour chaque ingrédient de recette mappé sur la table 448 (88,7 % des
  occurrences ; alias bornés dans l'outil), toutes les paires que le moteur
  réel accepte en automatique (`evaluer_substitution` = `accepte`, score
  >= 0,70 après garde-fous actuels) sont rejouées dans le contexte du plat :
  type, titre, tags (végétarien, vegan, diabète, enfants), quantité et
  ingrédients déjà présents.
- 120 141 décisions automatiques plat par plat, 5 833 paires distinctes,
  38 053 constats signalés par au moins un signal de contexte, 33 classes.
- Nuance importante : l'audit rejoue la table **sans profil foyer**. Le
  filtre dur fail-closed du moteur (allergènes, régimes, grossesse) n'a pas
  de données à filtrer dans la table 448 (pas de champs allergènes/régimes),
  et le menu de remplaçants du gros moteur peut déjà restreindre les
  candidats (Claude l'a vérifié pour les crèmes). Un constat « critique »
  veut donc dire : si cette paire arrivait en automatique sans couche
  contexte/profil, elle serait bizarre ou casserait le plat. Ce n'est pas
  une preuve qu'elle s'affiche en production.

## Verdict en une phrase

Le benchmark 100 ingrédients est propre (0 mauvais auto-accepté), mais le
contexte réel révèle des classes entières que le benchmark ne couvrait pas :
**les liquides sont interchangeables** (lait -> vin rouge, eau -> rhum,
jus de citron -> bouillon de bœuf, bouillon de légumes -> champagne, tous à
score 1,000), **les aromates deviennent des ingrédients principaux**
(ail -> betterave rouge, persil -> feuilles de nori, cannelle/poivre ->
poudre d'amandes), **les légumes à cuire deviennent des feuilles de salade
ou du maïs à popcorn** (oignon -> laitue dans 249 plats/potages), et
**beurre -> chocolat** passe en automatique dans 153 recettes.

## Ce qu'il faut porter dans le gros moteur (par gravité)

1. **Fonction liquide** : lait, bouillon, eau, jus, vinaigre, alcool, café et
   eau aromatique ne sont pas interchangeables au même volume. Alcool jamais
   automatique hors source alcoolisée ; vinaigre/jus acide jamais au volume
   d'un lait ou d'un bouillon ; bouillon carné jamais dans un plat
   végétarien/vegan (la table doit porter régime/allergènes par aliment,
   PR #4, ou le menu de candidats doit être restreint par fonction).
2. **Aromate != principal** : ail, échalote, gingembre, herbes, épices et
   zestes ne gagnent ni légumes racines, ni algues/germes, ni poudre
   d'oléagineux en automatique, et inversement un légume principal ne
   devient pas un aromate. La quantité de la recette (cc/cs/pièce) doit
   borner le rôle du candidat.
3. **Légume cuit != feuille crue ni popcorn** : laitue, salade, mesclun,
   roquette, cresson, oseille et maïs à popcorn refusés ou en confirmation
   face à un légume à cuire dans un plat/potage (épinards, blettes et
   pak choï se cuisent et restent acceptables).
4. **Sauce = saveur dominante** : mayonnaise, moutarde, sauce soja/poisson,
   pesto, houmous, tahini, coulis et lait concentré sucré ne sont pas
   interchangeables ; lait concentré sucré jamais dans un plat salé ni en
   contexte diabète, compote -> confiture/miel/sirop seulement avec
   recalcul du sucre et jamais en diabète automatique.
5. **Fonctions déjà connues, confirmées en contexte** : beurre <-> chocolat
   refusé, cheddar râpé <-> noix de coco râpée refusé, feuilles de brick ->
   pâte à pizza/lasagne/brisée refusé, tofu/fruits de mer <-> saucisses
   refusé ou confirmation explicite, moules/crevettes -> halloumi/paneer
   en confirmation.
6. **Forme et état** : riz/quinoa -> galettes de riz, polenta ou quinoa
   soufflé refusé ; forme déjà cuite (riz cuit, pâtes cuites) seulement
   avec quantités et étapes recalculées ; produit préparé (wontons,
   tortellini farcis, sauce toute prête) pas comme ingrédient de
   remplacement automatique ; candidat déjà présent dans la recette écarté
   ou signalé comme doublon.
7. **Fruit de dessert** : fruit doux -> citron, pamplemousse, rhubarbe,
   coings, avocat ou banane plantain en confirmation seulement.

## Reproduction

```bash
python tools/audit_catalogue_substitutions.py 'lot-*/*-recettes.csv' \
    --md rapport.md --csv-plat-par-plat plat-par-plat.csv \
    --resume-json resume.json
PYTHONPATH=. python -m unittest tools.test_audit_catalogue_substitutions -v
```

Le CSV `data/audit-catalogue-plat-par-plat.csv` donne le pire constat de
chaque recette (liste plat par plat bornée). Les 4 tests de gate du moteur
sont en `expectedFailure` documenté : ils deviendront des échecs réels dès
qu'un garde-fou refusera ces paires, forçant à retirer le marqueur.

## Limites honnêtes

- Corpus = lots accessibles, pas le catalogue de production complet ;
  11,3 % des occurrences non mappées (tempeh, vinaigre de riz, edamame
  écossés, citron pour décorer...) ne sont pas auditées.
- Alias d'appariement bornés et assumés (blanc de poulet -> filets de
  poulet, champignons -> champignons de Paris...) : une erreur d'alias peut
  créer ou masquer un constat, à relire sur les exemples.
- Signaux de contexte lexicaux (tags, titre, type) : un plat sans tag
  végétarien mais végétarien de fait n'est pas protégé par l'audit, et
  inversement un tag peut sur-signaler.
- Aucune validation culinaire humaine des 38 053 constats : les classes et
  paires représentatives sont à relire par Jérémy et le chef, comme les
  26 confirmations du jeu d'essai.
- Le score texture ne mesure ni goût, ni prix, ni allergènes : les
  constats régime/diabète montrent surtout que la table 448 doit porter ces
  champs (PR #4) avant tout branchement automatique.

- Recettes auditées plat par plat : **1470**
- Occurrences d'ingrédients : 12421, mappées sur la table 448 : 11017 (88.7 %)
- Décisions automatiques rejouées : 120141 (5833 paires distinctes)
- Constats signalés : 38053

## Classes de bizarrerie, par gravité puis recettes touchées

| Gravité | Code | Recettes | Occurrences | Raison | Exemples |
|---|---|---:|---:|---|---|
| critique | `alcool_automatique` | 578 | 4266 | un alcool remplace un ingrédient non alcoolisé en automatique | Bouillie de millet à la vanille, pruneaux et compote de pommes : lait -> bière brune<br>Bouillie de millet à la vanille, pruneaux et compote de pommes : lait -> champagne<br>Bouillie de millet à la vanille, pruneaux et compote de pommes : lait -> cidre |
| critique | `vegetarien_casse` | 429 | 2260 | candidat carné/poisson automatique dans un plat végétarien | Bouillie de millet à la vanille, pruneaux et compote de pommes : lait -> bouillon de bœuf<br>Bouillie de millet à la vanille, pruneaux et compote de pommes : lait -> bouillon de poisson<br>Bouillie de millet à la vanille, pruneaux et compote de pommes : lait -> bouillon de poulet |
| critique | `sucre_dans_sale` | 40 | 41 | lait concentré sucré automatique dans un plat salé | Arancini aux petits pois et mozzarella, sauce tomate douce : coulis de tomate -> lait concentré sucré<br>Roulés pizza au jambon, mozzarella et épinards : coulis de tomate -> lait concentré sucré<br>Bâtonnets de mozzarella panés, sauce tomate : coulis de tomate -> lait concentré sucré |
| critique | `diabete_sucrant` | 30 | 79 | produit sucrant automatique dans un contexte diabète | Dip au cacao et tahini, quartiers de pomme et de poire : tahini -> lait concentré sucré<br>Panna cotta au café et au cacao amer : compote de pommes -> confiture<br>Panna cotta au café et au cacao amer : compote de pommes -> miel |
| critique | `vegan_casse` | 27 | 373 | candidat animal automatique dans un plat vegan | Bol de quinoa, edamame, chou rouge et carottes, sauce tahini-citron : tahini -> lait concentré sucré<br>Bol de quinoa, edamame, chou rouge et carottes, sauce tahini-citron : tahini -> sauce poisson<br>Bol de quinoa, edamame, chou rouge et carottes, sauce tahini-citron : jus de citron -> bouillon de bœuf |
| haute | `aromate_principal` | 1286 | 5498 | un aromate en petite quantité devient un ingrédient principal | Granola de sarrasin aux graines de courge et cannelle : cannelle -> poudre d’amandes<br>Muesli toasté au quinoa soufflé, abricots secs et amandes : cannelle -> poudre d’amandes<br>Bouillie de millet à la vanille, pruneaux et compote de pommes : vanille -> poudre d’amandes |
| haute | `epice_poudre` | 755 | 1606 | épice/aromate en poudre et poudre d'oléagineux interchangeables | Granola de sarrasin aux graines de courge et cannelle : cannelle -> poudre d’amandes<br>Muesli toasté au quinoa soufflé, abricots secs et amandes : cannelle -> poudre d’amandes<br>Bouillie de millet à la vanille, pruneaux et compote de pommes : vanille -> poudre d’amandes |
| haute | `mais_popcorn` | 614 | 802 | maïs à popcorn automatique comme légume | Socca aux pois chiches, tomates, olives et oignon rouge : oignons rouges -> maïs à popcorn<br>Œufs mollets, asperges vertes au parmesan et mouillettes : asperges vertes -> maïs à popcorn<br>Tortilla espagnole aux pommes de terre, oignons et poivrons : oignon -> maïs à popcorn |
| haute | `liquide_fonction` | 579 | 15946 | liquide de fonction lait remplacé par alcool au même volume (goût, acidité, sel ou alcool non recalculés) | Bouillie de millet à la vanille, pruneaux et compote de pommes : lait -> bière brune<br>Bouillie de millet à la vanille, pruneaux et compote de pommes : lait -> bouillon de bœuf<br>Bouillie de millet à la vanille, pruneaux et compote de pommes : lait -> bouillon de légumes |
| haute | `feuille_crue_cuit` | 509 | 5774 | légume à cuire remplacé par une feuille de salade crue en automatique | Velouté de patate douce au lait de coco et gingembre : oignon -> chicorée frisée<br>Velouté de patate douce au lait de coco et gingembre : oignon -> cresson<br>Velouté de patate douce au lait de coco et gingembre : oignon -> laitue |
| haute | `quantite_aromate` | 304 | 1232 | quantité d'aromate remplacée par un ingrédient principal | Œufs pochés sur yaourt grec au beurre de paprika : ail -> betterave rouge<br>Œufs pochés sur yaourt grec au beurre de paprika : ail -> céleri-rave<br>Œufs pochés sur yaourt grec au beurre de paprika : ail -> panais |
| haute | `fruit_acide_dessert` | 211 | 2061 | fruit doux remplacé par un fruit acide/amer/salé en automatique | Porridge de quinoa au lait de coco, mangue et pistaches : mangue -> avocat<br>Porridge de quinoa au lait de coco, mangue et pistaches : mangue -> bananes plantain mûres<br>Porridge de quinoa au lait de coco, mangue et pistaches : mangue -> citron |
| haute | `cafeine_contexte` | 206 | 232 | café automatique dans un contexte enfant/dessert | Muffins à la carotte, orange et épices douces : jus d’orange -> café<br>Muffins betterave et cacao : lait -> café<br>Mini marbrés vanille et cacao : lait -> café |
| haute | `feculent_forme` | 185 | 547 | féculent en grain remplacé par une forme flocon/galette/polenta | Bouillie de millet à la vanille, pruneaux et compote de pommes : millet -> galettes de riz<br>Bouillie de millet à la vanille, pruneaux et compote de pommes : millet -> polenta<br>Bouillie de millet à la vanille, pruneaux et compote de pommes : millet -> quinoa soufflé |
| haute | `gras_chocolat` | 158 | 623 | matière grasse de cuisson et chocolat interchangeables en automatique | Œufs pochés sur yaourt grec au beurre de paprika : beurre -> chocolat<br>Œufs pochés sur yaourt grec au beurre de paprika : beurre -> chocolat au lait<br>Œufs pochés sur yaourt grec au beurre de paprika : beurre -> chocolat noir |
| haute | `sauce_saveur` | 139 | 804 | sauce soja remplacée par une sauce poisson en automatique (saveur dominante changée) | Tamagoyaki roulé aux œufs et ciboule, riz vinaigré : sauce soja -> sauce poisson<br>Congee de riz au poulet, gingembre et ciboule : sauce soja -> sauce poisson<br>Soupe miso au tofu, algues wakamé et ciboule : sauce soja -> sauce poisson |
| haute | `mer_tofu_saucisse` | 74 | 814 | fruits de mer/tofu remplacés par une saucisse en automatique | Soupe miso au tofu, algues wakamé et ciboule : tofu ferme -> boudin blanc<br>Soupe miso au tofu, algues wakamé et ciboule : tofu ferme -> boudin noir<br>Soupe miso au tofu, algues wakamé et ciboule : tofu ferme -> chipolatas de porc |
| haute | `principal_aromate` | 57 | 356 | un ingrédient principal devient un aromate en automatique | Soupe de rutabaga, carottes et thym : rutabaga -> ail<br>Soupe de rutabaga, carottes et thym : rutabaga -> échalote<br>Soupe de rutabaga, carottes et thym : rutabaga -> gingembre |
| haute | `fromage_garniture` | 56 | 144 | fromage râpé et garniture sucrée interchangeables (cheddar/coco) | Strata de pain rassis aux champignons, épinards et gruyère : gruyère râpé -> noix de coco râpée<br>Gaufres salées aux pommes de terre, cheddar et ciboulette : cheddar râpé -> noix de coco râpée<br>Soufflés au comté et à la ciboulette en ramequins : comté râpé -> noix de coco râpée |
| haute | `brick_pate` | 8 | 32 | feuille de brick remplacée par une pâte épaisse en automatique | Samoussas au thon, pommes de terre et petits pois : feuilles de brick -> feuilles de lasagne<br>Samoussas au thon, pommes de terre et petits pois : feuilles de brick -> pâte à pizza<br>Samoussas au thon, pommes de terre et petits pois : feuilles de brick -> pâte brisée |
| moyenne | `titre_faux` | 1039 | 7912 | l'ingrédient du titre est remplacé par un candidat signalé bizarre | Granola de sarrasin aux graines de courge et cannelle : cannelle -> poudre d’amandes<br>Bouillie de millet à la vanille, pruneaux et compote de pommes : millet -> galettes de riz<br>Bouillie de millet à la vanille, pruneaux et compote de pommes : millet -> polenta |
| moyenne | `deja_present` | 695 | 1548 | le remplaçant est déjà dans la recette : doublon, perte d'un rôle | Granola de sarrasin aux graines de courge et cannelle : graines de courge -> noisettes<br>Granola de sarrasin aux graines de courge et cannelle : noisettes -> graines de courge<br>Muesli toasté au quinoa soufflé, abricots secs et amandes : amandes -> graines de tournesol |
| moyenne | `cuit_pour_cru` | 359 | 815 | forme déjà cuite automatique : quantités et étapes fausses | Granola de sarrasin aux graines de courge et cannelle : flocons de sarrasin -> quinoa cuit<br>Granola de sarrasin aux graines de courge et cannelle : flocons de sarrasin -> riz cuit<br>Muesli toasté au quinoa soufflé, abricots secs et amandes : quinoa soufflé -> quinoa cuit |
| moyenne | `plat_prepare` | 266 | 453 | un produit préparé/plat fini sert d'ingrédient de remplacement | Soupe miso au tofu, algues wakamé et ciboule : tofu ferme -> wontons aux crevettes surgelés<br>Tofu brouillé au curcuma, champignons et épinards sur tartines : tofu ferme -> wontons aux crevettes surgelés<br>Soupe de moules au safran et fenouil : moules -> wontons aux crevettes surgelés |
| moyenne | `legumineuse_marron` | 204 | 211 | légumineuse remplacée par des marrons (protéines/goût changés) | Hash de patates douces et haricots noirs, œufs au plat : haricots noirs -> marrons cuits<br>Ful medames aux fèves, citron et persil, pain pita : fèves cuites -> marrons cuits<br>Burritos brunch aux œufs, pommes de terre et haricots noirs : haricots noirs -> marrons cuits |
| moyenne | `laitier_fonction` | 150 | 600 | yaourt/fromage blanc remplacé par un laitier de fonction différente | Œufs pochés sur yaourt grec au beurre de paprika : yaourt grec -> fromage de chèvre frais<br>Œufs pochés sur yaourt grec au beurre de paprika : yaourt grec -> kéfir nature<br>Œufs pochés sur yaourt grec au beurre de paprika : yaourt grec -> mascarpone |
| moyenne | `poisson_fort` | 48 | 192 | poisson blanc remplacé par un poisson gras/fumé/salé en automatique | Croquettes de cabillaud, pommes de terre et ciboulette : cabillaud -> anchois<br>Croquettes de cabillaud, pommes de terre et ciboulette : cabillaud -> maquereau<br>Croquettes de cabillaud, pommes de terre et ciboulette : cabillaud -> sardines |
| moyenne | `mer_fromage` | 45 | 90 | fruits de mer remplacés par un fromage à griller en automatique | Soupe de moules au safran et fenouil : moules -> halloumi<br>Soupe de moules au safran et fenouil : moules -> paneer<br>Soupe de wontons aux crevettes et pak choï : wontons aux crevettes surgelés -> halloumi |
| moyenne | `tomate_potage` | 39 | 49 | légume de potage remplacé par des tomates (acidité/eau changées) | Velouté de patate douce au lait de coco et gingembre : oignon -> tomates<br>Soupe de salsifis à la crème et au citron : salsifis -> tomates<br>Soupe de salsifis à la crème et au citron : oignon -> tomates |
| moyenne | `compote_sucrant` | 33 | 99 | compote remplacée par un sucrant concentré (sucre non recalculé) | Bouillie de millet à la vanille, pruneaux et compote de pommes : compote de pommes -> confiture<br>Bouillie de millet à la vanille, pruneaux et compote de pommes : compote de pommes -> miel<br>Bouillie de millet à la vanille, pruneaux et compote de pommes : compote de pommes -> sirop d’érable |
| moyenne | `pates_forme` | 22 | 42 | pâtes remplacées par une forme farcie/de riz très différente | Soupe de canard, nouilles et pak choï aux cinq épices : nouilles de blé -> gâteaux de riz coréens<br>Soupe de canard, nouilles et pak choï aux cinq épices : nouilles de blé -> tortellini au fromage<br>Laksa de tofu, légumes et lait de coco au curry : nouilles de riz -> gâteaux de riz coréens |
| moyenne | `fromage_fort` | 17 | 68 | fromage doux/fondant remplacé par un fromage fort ou râpé | Roulés feuilletés au pesto et mozzarella : mozzarella -> maroilles<br>Roulés feuilletés au pesto et mozzarella : mozzarella -> parmesan<br>Roulés feuilletés au pesto et mozzarella : mozzarella -> raclette |
| moyenne | `pain_forme` | 5 | 20 | pain de forme fonctionnelle (wrap/burger) remplacé par un pain ordinaire | Souvlaki de porc en pita au tzatziki : pains pita -> baguettes<br>Souvlaki de porc en pita au tzatziki : pains pita -> pain de campagne<br>Souvlaki de porc en pita au tzatziki : pains pita -> pain de mie |

## Paires représentatives par classe

| Classe | Gravité | Remplacement automatique | Score | Recettes (classe) | Exemples |
|---|---|---|---:|---:|---|
| `alcool_automatique` | critique | bouillon de légumes -> bière brune | 1.000 | 135 | Velouté de patate douce au lait de coco et gingembre; Soupe de salsifis à la crème et au citron; Soupe de rutabaga, carottes et thym |
| `alcool_automatique` | critique | bouillon de légumes -> champagne | 1.000 | 135 | Velouté de patate douce au lait de coco et gingembre; Soupe de salsifis à la crème et au citron; Soupe de rutabaga, carottes et thym |
| `alcool_automatique` | critique | bouillon de légumes -> cidre | 1.000 | 135 | Velouté de patate douce au lait de coco et gingembre; Soupe de salsifis à la crème et au citron; Soupe de rutabaga, carottes et thym |
| `alcool_automatique` | critique | bouillon de légumes -> rhum | 1.000 | 135 | Velouté de patate douce au lait de coco et gingembre; Soupe de salsifis à la crème et au citron; Soupe de rutabaga, carottes et thym |
| `vegetarien_casse` | critique | lait -> bouillon de bœuf | 1.000 | 91 | Bouillie de millet à la vanille, pruneaux et compote de pommes; Strata de pain rassis aux champignons, épinards et gruyère; Pancakes salés au sarrasin, champignons et crème ciboulette |
| `vegetarien_casse` | critique | lait -> bouillon de poisson | 1.000 | 91 | Bouillie de millet à la vanille, pruneaux et compote de pommes; Strata de pain rassis aux champignons, épinards et gruyère; Pancakes salés au sarrasin, champignons et crème ciboulette |
| `vegetarien_casse` | critique | lait -> bouillon de poulet | 1.000 | 91 | Bouillie de millet à la vanille, pruneaux et compote de pommes; Strata de pain rassis aux champignons, épinards et gruyère; Pancakes salés au sarrasin, champignons et crème ciboulette |
| `vegetarien_casse` | critique | bouillon de légumes -> bouillon de bœuf | 1.000 | 90 | Velouté de patate douce au lait de coco et gingembre; Soupe de salsifis à la crème et au citron; Soupe de rutabaga, carottes et thym |
| `sucre_dans_sale` | critique | tahini -> lait concentré sucré | 1.000 | 15 | Carottes fanes à la harissa, tahini et citron; Sauce tahini au citron et ail; Bol de boulgour, falafels de pois chiches au four, crudités et sauce skyr-tahini |
| `sucre_dans_sale` | critique | mayonnaise -> lait concentré sucré | 1.000 | 14 | Elote, épis de maïs grillés au citron vert; Banh mi au poulet mariné et légumes marinés; Bokit au poulet épicé et crudités |
| `sucre_dans_sale` | critique | coulis de tomate -> lait concentré sucré | 1.000 | 6 | Arancini aux petits pois et mozzarella, sauce tomate douce; Roulés pizza au jambon, mozzarella et épinards; Bâtonnets de mozzarella panés, sauce tomate |
| `sucre_dans_sale` | critique | concentré de tomate -> lait concentré sucré | 1.000 | 3 | Sauce andalouse au poivron et tomate; Muhammara aux poivrons, noix et grenade; Seitan bourguignon aux champignons, carottes et oignons, purée de céleri-rave |
| `diabete_sucrant` | critique | compote de pommes -> confiture | 1.000 | 24 | Bouillie de millet à la vanille, pruneaux et compote de pommes; Bouchées moelleuses compote de pomme et avoine; Parfait au skyr, compote de pommes, avoine toastée et cannelle |
| `diabete_sucrant` | critique | compote de pommes -> miel | 1.000 | 24 | Bouillie de millet à la vanille, pruneaux et compote de pommes; Bouchées moelleuses compote de pomme et avoine; Parfait au skyr, compote de pommes, avoine toastée et cannelle |
| `diabete_sucrant` | critique | compote de pommes -> sirop d’érable | 1.000 | 24 | Bouillie de millet à la vanille, pruneaux et compote de pommes; Bouchées moelleuses compote de pomme et avoine; Parfait au skyr, compote de pommes, avoine toastée et cannelle |
| `diabete_sucrant` | critique | tahini -> lait concentré sucré | 1.000 | 5 | Carottes fanes à la harissa, tahini et citron; Sauce tahini au citron et ail; Bol de boulgour, falafels de pois chiches au four, crudités et sauce skyr-tahini |
| `vegan_casse` | critique | tofu ferme -> boudin blanc | 0.765 | 16 | Soupe miso au tofu, algues wakamé et ciboule; Tofu brouillé au curcuma, champignons et épinards sur tartines; Laksa de tofu, légumes et lait de coco au curry |
| `vegan_casse` | critique | tofu ferme -> boudin noir | 0.765 | 16 | Soupe miso au tofu, algues wakamé et ciboule; Tofu brouillé au curcuma, champignons et épinards sur tartines; Laksa de tofu, légumes et lait de coco au curry |
| `vegan_casse` | critique | tofu ferme -> chipolatas de porc | 0.765 | 16 | Soupe miso au tofu, algues wakamé et ciboule; Tofu brouillé au curcuma, champignons et épinards sur tartines; Laksa de tofu, légumes et lait de coco au curry |
| `vegan_casse` | critique | tofu ferme -> merguez | 0.765 | 16 | Soupe miso au tofu, algues wakamé et ciboule; Tofu brouillé au curcuma, champignons et épinards sur tartines; Laksa de tofu, légumes et lait de coco au curry |
| `aromate_principal` | haute | ail -> betterave rouge | 1.000 | 313 | Œufs pochés sur yaourt grec au beurre de paprika; Ful medames aux fèves, citron et persil, pain pita; Chilaquiles à la salsa verde, œufs, feta et avocat |
| `aromate_principal` | haute | ail -> céleri-rave | 1.000 | 313 | Œufs pochés sur yaourt grec au beurre de paprika; Ful medames aux fèves, citron et persil, pain pita; Chilaquiles à la salsa verde, œufs, feta et avocat |
| `aromate_principal` | haute | ail -> panais | 1.000 | 313 | Œufs pochés sur yaourt grec au beurre de paprika; Ful medames aux fèves, citron et persil, pain pita; Chilaquiles à la salsa verde, œufs, feta et avocat |
| `aromate_principal` | haute | ail -> rutabaga | 1.000 | 313 | Œufs pochés sur yaourt grec au beurre de paprika; Ful medames aux fèves, citron et persil, pain pita; Chilaquiles à la salsa verde, œufs, feta et avocat |
| `epice_poudre` | haute | poivre -> poudre d’amandes | 0.707 | 241 | Socca aux pois chiches, tomates, olives et oignon rouge; Œufs mollets, asperges vertes au parmesan et mouillettes; Tortilla espagnole aux pommes de terre, oignons et poivrons |
| `epice_poudre` | haute | cannelle -> poudre d’amandes | 0.707 | 136 | Granola de sarrasin aux graines de courge et cannelle; Muesli toasté au quinoa soufflé, abricots secs et amandes; Bouillie de millet à la vanille, pruneaux et compote de pommes |
| `epice_poudre` | haute | cumin -> poudre d’amandes | 0.707 | 100 | Hash de patates douces et haricots noirs, œufs au plat; Ful medames aux fèves, citron et persil, pain pita; Soupe de haricots noirs au cumin et à la coriandre |
| `epice_poudre` | haute | vanille -> poudre d’amandes | 0.707 | 84 | Bouillie de millet à la vanille, pruneaux et compote de pommes; Horchata de riz à la cannelle et vanille; Chocolat blanc chaud à la vanille et cardamome |
| `mais_popcorn` | haute | oignon -> maïs à popcorn | 1.000 | 310 | Tortilla espagnole aux pommes de terre, oignons et poivrons; Strata de pain rassis aux champignons, épinards et gruyère; Tofu brouillé au curcuma, champignons et épinards sur tartines |
| `mais_popcorn` | haute | oignons rouges -> maïs à popcorn | 1.000 | 93 | Socca aux pois chiches, tomates, olives et oignon rouge; Hash de patates douces et haricots noirs, œufs au plat; Salade de boulgour aux lentilles, concombre et menthe |
| `mais_popcorn` | haute | courgettes -> maïs à popcorn | 1.000 | 81 | Mini pancakes salés courgette et parmesan; Brochettes de saumon et courgette au citron; Crumble salé de courgettes, tomates et parmesan |
| `mais_popcorn` | haute | petits pois -> maïs à popcorn | 1.000 | 41 | Arancini aux petits pois et mozzarella, sauce tomate douce; Samoussas au thon, pommes de terre et petits pois; Soupe de tortellini, tomate et légumes |
| `liquide_fonction` | critique | bouillon de légumes -> bière brune | 1.000 | 135 | Velouté de patate douce au lait de coco et gingembre; Soupe de salsifis à la crème et au citron; Soupe de rutabaga, carottes et thym |
| `liquide_fonction` | critique | bouillon de légumes -> champagne | 1.000 | 135 | Velouté de patate douce au lait de coco et gingembre; Soupe de salsifis à la crème et au citron; Soupe de rutabaga, carottes et thym |
| `liquide_fonction` | critique | bouillon de légumes -> cidre | 1.000 | 135 | Velouté de patate douce au lait de coco et gingembre; Soupe de salsifis à la crème et au citron; Soupe de rutabaga, carottes et thym |
| `liquide_fonction` | critique | bouillon de légumes -> lait | 1.000 | 135 | Velouté de patate douce au lait de coco et gingembre; Soupe de salsifis à la crème et au citron; Soupe de rutabaga, carottes et thym |
| `feuille_crue_cuit` | haute | oignon -> laitue | 0.723 | 249 | Velouté de patate douce au lait de coco et gingembre; Soupe de salsifis à la crème et au citron; Soupe de rutabaga, carottes et thym |
| `feuille_crue_cuit` | haute | oignon -> roquette | 0.723 | 249 | Velouté de patate douce au lait de coco et gingembre; Soupe de salsifis à la crème et au citron; Soupe de rutabaga, carottes et thym |
| `feuille_crue_cuit` | haute | oignon -> chicorée frisée | 0.723 | 249 | Velouté de patate douce au lait de coco et gingembre; Soupe de salsifis à la crème et au citron; Soupe de rutabaga, carottes et thym |
| `feuille_crue_cuit` | haute | oignon -> cresson | 0.723 | 249 | Velouté de patate douce au lait de coco et gingembre; Soupe de salsifis à la crème et au citron; Soupe de rutabaga, carottes et thym |
| `quantite_aromate` | haute | ail -> betterave rouge | 1.000 | 260 | Œufs pochés sur yaourt grec au beurre de paprika; Ful medames aux fèves, citron et persil, pain pita; Chilaquiles à la salsa verde, œufs, feta et avocat |
| `quantite_aromate` | haute | ail -> céleri-rave | 1.000 | 260 | Œufs pochés sur yaourt grec au beurre de paprika; Ful medames aux fèves, citron et persil, pain pita; Chilaquiles à la salsa verde, œufs, feta et avocat |
| `quantite_aromate` | haute | ail -> panais | 1.000 | 260 | Œufs pochés sur yaourt grec au beurre de paprika; Ful medames aux fèves, citron et persil, pain pita; Chilaquiles à la salsa verde, œufs, feta et avocat |
| `quantite_aromate` | haute | ail -> rutabaga | 1.000 | 260 | Œufs pochés sur yaourt grec au beurre de paprika; Ful medames aux fèves, citron et persil, pain pita; Chilaquiles à la salsa verde, œufs, feta et avocat |
| `fruit_acide_dessert` | haute | pommes -> citron | 1.000 | 34 | Dutch baby aux pommes, cannelle et sirop d'érable; Pommes farcies à l'avoine, noisettes et cannelle; Wontons à la pomme, cannelle et miel |
| `fruit_acide_dessert` | haute | pommes -> citrons | 1.000 | 34 | Dutch baby aux pommes, cannelle et sirop d'érable; Pommes farcies à l'avoine, noisettes et cannelle; Wontons à la pomme, cannelle et miel |
| `fruit_acide_dessert` | haute | pommes -> avocat | 1.000 | 34 | Dutch baby aux pommes, cannelle et sirop d'érable; Pommes farcies à l'avoine, noisettes et cannelle; Wontons à la pomme, cannelle et miel |
| `fruit_acide_dessert` | haute | pommes -> bananes plantain mûres | 1.000 | 34 | Dutch baby aux pommes, cannelle et sirop d'érable; Pommes farcies à l'avoine, noisettes et cannelle; Wontons à la pomme, cannelle et miel |
| `cafeine_contexte` | haute | lait -> café | 1.000 | 65 | Bouillie de millet à la vanille, pruneaux et compote de pommes; Strata de pain rassis aux champignons, épinards et gruyère; Pancakes salés au sarrasin, champignons et crème ciboulette |
| `cafeine_contexte` | haute | jus de citron -> café | 1.000 | 55 | Esquimaux jus de pomme, poire et gingembre; Salade de boulgour aux lentilles, concombre et menthe; Salade de haricots blancs, oignons rouges, persil et citron |
| `cafeine_contexte` | haute | lait demi-écrémé -> café | 1.000 | 45 | Flans d'œufs au skyr, vanille et framboises; Gâteau d'avoine au four à la carotte, cannelle et fromage blanc; Mini-frittatas au brocoli, blanc de dinde et mozzarella |
| `cafeine_contexte` | haute | eau -> café | 1.000 | 44 | Porridge de quinoa au lait de coco, mangue et pistaches; Socca aux pois chiches, tomates, olives et oignon rouge; Congee de riz au poulet, gingembre et ciboule |
| `feculent_forme` | haute | riz -> galettes de riz | 1.000 | 53 | Soupe de blettes, riz et citron; Avgolemono de poulet au citron, œuf et riz; Brochettes de saumon et courgette au citron |
| `feculent_forme` | haute | riz -> polenta | 1.000 | 53 | Soupe de blettes, riz et citron; Avgolemono de poulet au citron, œuf et riz; Brochettes de saumon et courgette au citron |
| `feculent_forme` | haute | riz -> quinoa soufflé | 1.000 | 53 | Soupe de blettes, riz et citron; Avgolemono de poulet au citron, œuf et riz; Brochettes de saumon et courgette au citron |
| `feculent_forme` | haute | quinoa -> galettes de riz | 1.000 | 40 | Porridge de quinoa au lait de coco, mangue et pistaches; Soupe de quinoa, tomates et épinards au citron; Espadon grillé, salsa tomates-olives et quinoa |
| `gras_chocolat` | haute | beurre -> chocolat | 0.709 | 153 | Œufs pochés sur yaourt grec au beurre de paprika; Œufs mollets, asperges vertes au parmesan et mouillettes; Strata de pain rassis aux champignons, épinards et gruyère |
| `gras_chocolat` | haute | beurre -> chocolat au lait | 0.709 | 153 | Œufs pochés sur yaourt grec au beurre de paprika; Œufs mollets, asperges vertes au parmesan et mouillettes; Strata de pain rassis aux champignons, épinards et gruyère |
| `gras_chocolat` | haute | beurre -> chocolat noir | 0.709 | 153 | Œufs pochés sur yaourt grec au beurre de paprika; Œufs mollets, asperges vertes au parmesan et mouillettes; Strata de pain rassis aux champignons, épinards et gruyère |
| `gras_chocolat` | haute | beurre -> chocolat noir à 85 % | 0.709 | 153 | Œufs pochés sur yaourt grec au beurre de paprika; Œufs mollets, asperges vertes au parmesan et mouillettes; Strata de pain rassis aux champignons, épinards et gruyère |
| `sauce_saveur` | critique | sauce soja -> sauce poisson | 1.000 | 93 | Tamagoyaki roulé aux œufs et ciboule, riz vinaigré; Congee de riz au poulet, gingembre et ciboule; Soupe miso au tofu, algues wakamé et ciboule |
| `sauce_saveur` | critique | tahini -> lait concentré sucré | 1.000 | 22 | Carottes fanes à la harissa, tahini et citron; Sauce tahini au citron et ail; Bol de boulgour, falafels de pois chiches au four, crudités et sauce skyr-tahini |
| `sauce_saveur` | critique | tahini -> sauce poisson | 1.000 | 22 | Carottes fanes à la harissa, tahini et citron; Sauce tahini au citron et ail; Bol de boulgour, falafels de pois chiches au four, crudités et sauce skyr-tahini |
| `sauce_saveur` | haute | tahini -> mayonnaise | 1.000 | 22 | Carottes fanes à la harissa, tahini et citron; Sauce tahini au citron et ail; Bol de boulgour, falafels de pois chiches au four, crudités et sauce skyr-tahini |
| `mer_tofu_saucisse` | critique | tofu ferme -> boudin blanc | 0.765 | 66 | Soupe miso au tofu, algues wakamé et ciboule; Tofu brouillé au curcuma, champignons et épinards sur tartines; Laksa de tofu, légumes et lait de coco au curry |
| `mer_tofu_saucisse` | critique | tofu ferme -> boudin noir | 0.765 | 66 | Soupe miso au tofu, algues wakamé et ciboule; Tofu brouillé au curcuma, champignons et épinards sur tartines; Laksa de tofu, légumes et lait de coco au curry |
| `mer_tofu_saucisse` | critique | tofu ferme -> chipolatas de porc | 0.765 | 66 | Soupe miso au tofu, algues wakamé et ciboule; Tofu brouillé au curcuma, champignons et épinards sur tartines; Laksa de tofu, légumes et lait de coco au curry |
| `mer_tofu_saucisse` | critique | tofu ferme -> merguez | 0.765 | 66 | Soupe miso au tofu, algues wakamé et ciboule; Tofu brouillé au curcuma, champignons et épinards sur tartines; Laksa de tofu, légumes et lait de coco au curry |
| `principal_aromate` | haute | betterave rouge -> ail | 1.000 | 18 | Soupe froide de betterave au kéfir, concombre et aneth; Fusilli roses à la betterave et fromage frais; Maquereau fumé, salade de pommes de terre, betterave et raifort |
| `principal_aromate` | haute | betterave rouge -> échalote | 1.000 | 18 | Soupe froide de betterave au kéfir, concombre et aneth; Fusilli roses à la betterave et fromage frais; Maquereau fumé, salade de pommes de terre, betterave et raifort |
| `principal_aromate` | haute | betterave rouge -> gingembre | 1.000 | 18 | Soupe froide de betterave au kéfir, concombre et aneth; Fusilli roses à la betterave et fromage frais; Maquereau fumé, salade de pommes de terre, betterave et raifort |
| `principal_aromate` | haute | panais -> ail | 1.000 | 14 | Soupe d'orge perlé, légumes racines et champignons; Crumble salé de légumes d'hiver et pois chiches, avoine et parmesan; Panais et chou rouge rôtis, tempeh grillé, sarrasin et sauce tahini-skyr |
| `fromage_garniture` | haute | noix de coco râpée -> cheddar râpé | 1.000 | 22 | Crevettes panko à la noix de coco et curry doux; Ananas rôti à la vanille, citron vert et coco; Tapioca au lait et skyr, mangue et citron vert |
| `fromage_garniture` | haute | noix de coco râpée -> comté râpé | 1.000 | 22 | Crevettes panko à la noix de coco et curry doux; Ananas rôti à la vanille, citron vert et coco; Tapioca au lait et skyr, mangue et citron vert |
| `fromage_garniture` | haute | noix de coco râpée -> emmental râpé | 1.000 | 22 | Crevettes panko à la noix de coco et curry doux; Ananas rôti à la vanille, citron vert et coco; Tapioca au lait et skyr, mangue et citron vert |
| `fromage_garniture` | haute | noix de coco râpée -> fromage râpé allégé | 1.000 | 22 | Crevettes panko à la noix de coco et curry doux; Ananas rôti à la vanille, citron vert et coco; Tapioca au lait et skyr, mangue et citron vert |
| `brick_pate` | haute | feuilles de brick -> feuilles de lasagne | 1.000 | 8 | Samoussas au thon, pommes de terre et petits pois; Briouates au chèvre, miel et noix; Samoussas aux pois chiches, épinards et curry |
| `brick_pate` | haute | feuilles de brick -> pâte à pizza | 1.000 | 8 | Samoussas au thon, pommes de terre et petits pois; Briouates au chèvre, miel et noix; Samoussas aux pois chiches, épinards et curry |
| `brick_pate` | haute | feuilles de brick -> pâte brisée | 1.000 | 8 | Samoussas au thon, pommes de terre et petits pois; Briouates au chèvre, miel et noix; Samoussas aux pois chiches, épinards et curry |
| `brick_pate` | haute | feuilles de brick -> pâte brisée allégée | 1.000 | 8 | Samoussas au thon, pommes de terre et petits pois; Briouates au chèvre, miel et noix; Samoussas aux pois chiches, épinards et curry |
| `titre_faux` | haute | menthe -> feuilles de nori | 1.000 | 68 | Sarrasin de la veille au kéfir, myrtilles et citron; Labneh aux tomates, concombre, olives et menthe; Manakish au zaatar, tomates et concombre |
| `titre_faux` | haute | menthe -> germes de soja | 1.000 | 68 | Sarrasin de la veille au kéfir, myrtilles et citron; Labneh aux tomates, concombre, olives et menthe; Manakish au zaatar, tomates et concombre |
| `titre_faux` | haute | menthe -> pousses de soja | 1.000 | 68 | Sarrasin de la veille au kéfir, myrtilles et citron; Labneh aux tomates, concombre, olives et menthe; Manakish au zaatar, tomates et concombre |
| `titre_faux` | critique | tofu ferme -> boudin blanc | 0.765 | 66 | Soupe miso au tofu, algues wakamé et ciboule; Tofu brouillé au curcuma, champignons et épinards sur tartines; Laksa de tofu, légumes et lait de coco au curry |
| `deja_present` | moyenne | oignons rouges -> tomates | 0.775 | 38 | Socca aux pois chiches, tomates, olives et oignon rouge; Salade de boulgour aux lentilles, concombre et menthe; Salade de haricots blancs, oignons rouges, persil et citron |
| `deja_present` | haute | pommes -> citron | 1.000 | 29 | Dutch baby aux pommes, cannelle et sirop d'érable; Pommes farcies à l'avoine, noisettes et cannelle; Wontons à la pomme, cannelle et miel |
| `deja_present` | moyenne | sucre -> sucre glace | 1.000 | 29 | Roulés briochés à la cannelle et aux raisins; Donuts au yaourt, citron et pavot; Vacherin aux fruits rouges, glace vanille et meringue |
| `deja_present` | moyenne | sucre glace -> sucre | 1.000 | 29 | Roulés briochés à la cannelle et aux raisins; Donuts au yaourt, citron et pavot; Vacherin aux fruits rouges, glace vanille et meringue |
| `cuit_pour_cru` | moyenne | pois chiches -> fèves cuites | 1.000 | 63 | Lotte rôtie au chorizo, pois chiches et épinards; Keftas d'agneau, patates douces et pois chiches rôtis; Poivrons farcis au boulgour et pois chiches |
| `cuit_pour_cru` | moyenne | pois chiches -> lentilles cuites | 1.000 | 63 | Lotte rôtie au chorizo, pois chiches et épinards; Keftas d'agneau, patates douces et pois chiches rôtis; Poivrons farcis au boulgour et pois chiches |
| `cuit_pour_cru` | moyenne | riz -> quinoa cuit | 1.000 | 53 | Soupe de blettes, riz et citron; Avgolemono de poulet au citron, œuf et riz; Brochettes de saumon et courgette au citron |
| `cuit_pour_cru` | moyenne | riz -> riz cuit | 1.000 | 53 | Soupe de blettes, riz et citron; Avgolemono de poulet au citron, œuf et riz; Brochettes de saumon et courgette au citron |
| `plat_prepare` | critique | tofu ferme -> wontons aux crevettes surgelés | 0.778 | 66 | Soupe miso au tofu, algues wakamé et ciboule; Tofu brouillé au curcuma, champignons et épinards sur tartines; Laksa de tofu, légumes et lait de coco au curry |
| `plat_prepare` | moyenne | filets de poulet -> blanquette de veau | 0.742 | 54 | Avgolemono de poulet au citron, œuf et riz; Brochettes de poulet, ananas et poivron; Orzo crémeux au poulet, brocoli et cheddar |
| `plat_prepare` | moyenne | crevettes -> wontons aux crevettes surgelés | 1.000 | 29 | Banh xeo aux crevettes et germes de soja; Dombrés aux crevettes et lait de coco; Pain complet garni aux crevettes, œuf dur et fromage blanc citronné |
| `plat_prepare` | haute | tahini -> mayonnaise en pot | 1.000 | 22 | Carottes fanes à la harissa, tahini et citron; Sauce tahini au citron et ail; Bol de boulgour, falafels de pois chiches au four, crudités et sauce skyr-tahini |
| `legumineuse_marron` | moyenne | pois chiches -> marrons cuits | 0.743 | 63 | Lotte rôtie au chorizo, pois chiches et épinards; Keftas d'agneau, patates douces et pois chiches rôtis; Poivrons farcis au boulgour et pois chiches |
| `legumineuse_marron` | moyenne | lentilles vertes -> marrons cuits | 0.743 | 40 | Salade de boulgour aux lentilles, concombre et menthe; Soupe-repas de lentilles vertes, chou et pommes de terre; Mujadara aux lentilles, riz et oignons caramélisés |
| `legumineuse_marron` | moyenne | haricots blancs -> marrons cuits | 0.743 | 32 | Chipolatas, haricots blancs, tomates et romarin au four; Cabillaud confit à l'huile d'olive, haricots blancs et tomates; Bol de haricots blancs, thon, tomates et œuf dur |
| `legumineuse_marron` | moyenne | lentilles corail -> marrons cuits | 0.743 | 20 | Oignons farcis au riz, lentilles et tomates concassées; Pâtes aux lentilles corail, tomates et carottes râpées; Courge spaghetti, sauce tomate aux lentilles corail et champignons, parmesan |
| `laitier_fonction` | moyenne | yaourt grec -> fromage de chèvre frais | 1.000 | 63 | Œufs pochés sur yaourt grec au beurre de paprika; Labneh aux tomates, concombre, olives et menthe; Sandwichs glacés biscuits avoine et yaourt aux fruits |
| `laitier_fonction` | moyenne | yaourt grec -> kéfir nature | 1.000 | 63 | Œufs pochés sur yaourt grec au beurre de paprika; Labneh aux tomates, concombre, olives et menthe; Sandwichs glacés biscuits avoine et yaourt aux fruits |
| `laitier_fonction` | moyenne | yaourt grec -> mascarpone | 1.000 | 63 | Œufs pochés sur yaourt grec au beurre de paprika; Labneh aux tomates, concombre, olives et menthe; Sandwichs glacés biscuits avoine et yaourt aux fruits |
| `laitier_fonction` | moyenne | yaourt grec -> sauce yaourt | 1.000 | 63 | Œufs pochés sur yaourt grec au beurre de paprika; Labneh aux tomates, concombre, olives et menthe; Sandwichs glacés biscuits avoine et yaourt aux fruits |
| `poisson_fort` | moyenne | thon en conserve -> anchois | 0.803 | 33 | Samoussas au thon, pommes de terre et petits pois; Œufs durs farcis au thon et fromage blanc, pain complet; Bol de haricots blancs, thon, tomates et œuf dur |
| `poisson_fort` | moyenne | thon en conserve -> maquereau | 0.803 | 33 | Samoussas au thon, pommes de terre et petits pois; Œufs durs farcis au thon et fromage blanc, pain complet; Bol de haricots blancs, thon, tomates et œuf dur |
| `poisson_fort` | moyenne | thon en conserve -> sardines | 0.803 | 33 | Samoussas au thon, pommes de terre et petits pois; Œufs durs farcis au thon et fromage blanc, pain complet; Bol de haricots blancs, thon, tomates et œuf dur |
| `poisson_fort` | moyenne | thon en conserve -> saumon fumé | 0.803 | 33 | Samoussas au thon, pommes de terre et petits pois; Œufs durs farcis au thon et fromage blanc, pain complet; Bol de haricots blancs, thon, tomates et œuf dur |
| `mer_fromage` | moyenne | crevettes -> halloumi | 0.778 | 29 | Banh xeo aux crevettes et germes de soja; Dombrés aux crevettes et lait de coco; Pain complet garni aux crevettes, œuf dur et fromage blanc citronné |
| `mer_fromage` | moyenne | crevettes -> paneer | 0.778 | 29 | Banh xeo aux crevettes et germes de soja; Dombrés aux crevettes et lait de coco; Pain complet garni aux crevettes, œuf dur et fromage blanc citronné |
| `mer_fromage` | moyenne | moules -> halloumi | 0.714 | 10 | Soupe de moules au safran et fenouil; Moules gratinées à l'ail, persil et chapelure; Moules gratinées à la persillade et chapelure |
| `mer_fromage` | moyenne | moules -> paneer | 0.714 | 10 | Soupe de moules au safran et fenouil; Moules gratinées à l'ail, persil et chapelure; Moules gratinées à la persillade et chapelure |
| `tomate_potage` | moyenne | oignon -> tomates | 0.775 | 37 | Velouté de patate douce au lait de coco et gingembre; Soupe de salsifis à la crème et au citron; Soupe de rutabaga, carottes et thym |
| `tomate_potage` | moyenne | poireaux -> tomates | 0.775 | 3 | Velouté de poireaux, poire et roquefort léger; Soupe de poisson de fête, rouille et croûtons; Soupe de poisson de fête, rouille et croûtons – version allégée |
| `tomate_potage` | moyenne | chou kale -> tomates | 0.775 | 2 | Caldo verde au chou kale, pommes de terre et chorizo; Soupe-repas de haricots blancs, chou kale et tomates au parmesan, pain complet |
| `tomate_potage` | moyenne | aubergines -> tomates | 0.775 | 1 | Soupe d'aubergines rôties, tomates et basilic; Imam bayildi, aubergines farcies tomates oignons; Tian de légumes d'été au chèvre frais |
| `compote_sucrant` | critique | compote de pommes -> confiture | 1.000 | 33 | Bouillie de millet à la vanille, pruneaux et compote de pommes; Bouchées moelleuses compote de pomme et avoine; Parfait au skyr, compote de pommes, avoine toastée et cannelle |
| `compote_sucrant` | critique | compote de pommes -> miel | 1.000 | 33 | Bouillie de millet à la vanille, pruneaux et compote de pommes; Bouchées moelleuses compote de pomme et avoine; Parfait au skyr, compote de pommes, avoine toastée et cannelle |
| `compote_sucrant` | critique | compote de pommes -> sirop d’érable | 1.000 | 33 | Bouillie de millet à la vanille, pruneaux et compote de pommes; Bouchées moelleuses compote de pomme et avoine; Parfait au skyr, compote de pommes, avoine toastée et cannelle |
| `pates_forme` | moyenne | nouilles de riz -> gâteaux de riz coréens | 0.910 | 6 | Laksa de tofu, légumes et lait de coco au curry; Nouilles de riz au tempeh grillé, légumes croquants et sauce cacahuète-skyr légère; Wok de dinde aux brocolis, cacahuètes et nouilles de riz, sauce soja et citron vert |
| `pates_forme` | moyenne | nouilles de riz -> tortellini au fromage | 1.000 | 6 | Laksa de tofu, légumes et lait de coco au curry; Nouilles de riz au tempeh grillé, légumes croquants et sauce cacahuète-skyr légère; Wok de dinde aux brocolis, cacahuètes et nouilles de riz, sauce soja et citron vert |
| `pates_forme` | moyenne | pâtes -> gâteaux de riz coréens | 0.910 | 3 | Fusilli roses à la betterave et fromage frais; Pâtes à la sauce de haricots blancs mixés, citron et épinards; Pâtes aux lentilles corail, tomates et carottes râpées |
| `pates_forme` | moyenne | pâtes -> tortellini au fromage | 1.000 | 3 | Fusilli roses à la betterave et fromage frais; Pâtes à la sauce de haricots blancs mixés, citron et épinards; Pâtes aux lentilles corail, tomates et carottes râpées |
| `fromage_fort` | moyenne | mozzarella -> maroilles | 1.000 | 17 | Roulés feuilletés au pesto et mozzarella; Arancini aux petits pois et mozzarella, sauce tomate douce; Roulés pizza au jambon, mozzarella et épinards |
| `fromage_fort` | moyenne | mozzarella -> parmesan | 1.000 | 17 | Roulés feuilletés au pesto et mozzarella; Arancini aux petits pois et mozzarella, sauce tomate douce; Roulés pizza au jambon, mozzarella et épinards |
| `fromage_fort` | moyenne | mozzarella -> raclette | 1.000 | 17 | Roulés feuilletés au pesto et mozzarella; Arancini aux petits pois et mozzarella, sauce tomate douce; Roulés pizza au jambon, mozzarella et épinards |
| `fromage_fort` | moyenne | mozzarella -> reblochon | 1.000 | 17 | Roulés feuilletés au pesto et mozzarella; Arancini aux petits pois et mozzarella, sauce tomate douce; Roulés pizza au jambon, mozzarella et épinards |
| `pain_forme` | moyenne | pains pita -> baguettes | 1.000 | 1 | Souvlaki de porc en pita au tzatziki |
| `pain_forme` | moyenne | pains pita -> pain de campagne | 1.000 | 1 | Souvlaki de porc en pita au tzatziki |
| `pain_forme` | moyenne | pains pita -> pain de mie | 1.000 | 1 | Souvlaki de porc en pita au tzatziki |
| `pain_forme` | moyenne | pains pita -> petits pains | 1.000 | 1 | Souvlaki de porc en pita au tzatziki |

## Ingrédients non mappés les plus fréquents

- vinaigre de riz : 26
- tempeh : 24
- citrons verts : 15
- edamame écossés : 14
- citron jaune pour décorer : 14
- pâtes complètes : 13
- flocons d'avoine mixés : 13
- citron vert pour décorer : 12
- fromage râpé : 11
- riz basmati : 11
- mangue mûre : 10
- huile de friture : 10
- filets de cabillaud : 10
- poivrons rouges : 10
- pistaches non salées : 10
- chou chinois : 10
- maïzena : 10
- lait d'amande sans sucre ajouté : 10
- piment doux en poudre : 10
- jus de citron jaune : 10
- mozzarella allégée : 9
- bouillon de volaille dégraissé : 9
- orange pour décorer : 9
- compote de pomme sans sucre ajouté : 9
- vanille liquide : 8
- vinaigre de vin rouge : 8
- vin blanc sec : 8
- pommes grenaille : 8
- tortillas de blé complet : 8
- pains pita complets : 8
