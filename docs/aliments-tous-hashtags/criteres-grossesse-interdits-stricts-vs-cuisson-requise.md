# Critères grossesse — interdits stricts vs cuisson requise

Grille de classement de la table tous aliments (17 déc. 2026). Chaque
aliment de la table reçoit un statut grossesse ; le verdict du plat est le
pire statut de ses ingrédients, composants, sauces et produits tout-fait.
Base : note et listes du template grossesse actuel (repères Santé
publique France, sourcés, non relus médicalement) + règle cuisson à cœur
de la spec. Tout aliment non classé = `inconnu` = refusé jusqu'à
qualification. Aucune promesse médicale.

## Le test de classement, en trois questions

1. **Le plat reste-t-il lui-même si on cuit l'aliment à cœur ?**
   Oui (poulet César, saumon au four, œufs durs) → `cuisson_a_coeur`,
   accordé avec avertissement. Non (tartare, carpaccio, ceviche,
   sashimi) → `interdit_strict` pour cette préparation.
2. **L'aliment est-il prêt à manger cru, fumé, mariné ou en charcuterie,
   sans cuisson possible par l'utilisatrice ?** Oui → `interdit_strict`.
3. **Sait-on exactement ce que c'est ?** Non (générique, placeholder,
   absent de la table) → `inconnu`, refusé jusqu'à qualification.

## 1. Interdits stricts — refusés, aucun avertissement ne sauve

| Famille | Exemples (table) | Raison affichable |
|---|---|---|
| Alcool, sous toute forme | vin blanc, vin rouge, bière brune, champagne, **cidre, rhum** (à ajouter au template), tout alcool de la table, y compris flambé ou cuisiné longtemps | « Pas d'alcool pendant la grossesse, même dans un plat cuisiné : il en reste après cuisson. » |
| Viande/poisson crus par nature | tartare de bœuf/saumon, carpaccio, ceviche, sashimi, sushi au poisson cru, viande saignante/bleue imposée par la recette | « Cru par nature : la cuisson à cœur dénaturerait le plat. » |
| Poisson fumé ou mariné prêt à manger | saumon fumé, poisson mariné | « Poisson fumé ou mariné : à éviter, la congélation ne supprime pas la listéria. » |
| Charcuterie crue ou sèche | jambon cru, chorizo, saucisson, jambon sec | « Charcuterie crue ou sèche : à éviter. » |
| Charcuterie cuite conservée au froid | jambon blanc, pâtés, rillettes | « Charcuterie cuite conservée au froid : à éviter (listériose). » Choix éclairé possible seulement si Jérémy le décide et que l'UI l'affiche comme choix, jamais en rétrogradation silencieuse. |
| Fromages à risque | roquefort, reblochon, fromages au lait cru à pâte molle ou pressée non cuite peu affinée, gruyère/emmental **râpés industriels en sachet** | « Fromage au lait cru / râpé industriel : à éviter ; râpe toi-même un fromage à pâte pressée cuite. » |
| Œuf cru ou pas cuit à cœur imposé | mayonnaise maison à l'œuf cru, mousse/tiramisu à l'œuf cru, jaune coulant, œuf mollet, œuf à la coque | « Œufs toujours bien cuits pendant la grossesse. » |
| Crustacés décortiqués vendus cuits | crevettes décortiquées du commerce | « Évite les crustacés décortiqués vendus cuits ; achète-les crus et cuis-les toi-même. » |
| Poissons à éviter (note template) | espadon, marlin, siki, requin, lamproie | « Poisson à éviter pendant la grossesse (polluants). » À ajouter à la table s'ils y entrent un jour. |
| Soja (template actuel) | tofu ferme, tofu soyeux, edamame | « Aliments à base de soja : à éviter (phyto-œstrogènes) ; la sauce soja reste possible de temps en temps. » Maintien à valider par Jérémy. |

## 2. Cuisson requise — accordés avec avertissement cuisson à cœur

L'absence de phrase de cuisson dans les étapes ne refuse plus le plat :
l'app injecte l'avertissement. Refus seulement si la recette impose le
cru/pas-à-cœur (voir §1) ou si l'aliment est ambigu (§4).

| Famille | Exemples (table, échantillon) | Avertissement injecté |
|---|---|---|
| Volaille | filets de poulet, poulet émincé, dinde émincée | « Cuis la volaille à cœur : chair blanche partout, jus clair, aucune partie rosée. » |
| Viandes à cuire | bœuf émincé, blanquette de veau, viandes du catalogue | « Cuis la viande à cœur, sans partie rosée ni saignante. » |
| Poisson frais à cuire | saumon (frais), pavés de saumon, cabillaud, colin, merlu, lieu noir, sardines, maquereau, truite, anchois, filets de sole | « Cuis le poisson à cœur, chair opaque qui se détache, jamais cru ni fumé. » (FAVOR du template quand bien cuit et non fumé.) |
| Fruits de mer crus à cuire soi-même | crevettes crues | « Achète les crevettes crues et cuis-les bien toi-même, jusqu'à ce qu'elles soient roses et fermes. » |
| Œufs à cuire dur / bien cuits | œufs (œufs durs des veloutés, wrap œuf) | « Cuis les œufs bien durs, jaune et blanc fermes, pas de jaune coulant. » |

Cas de l'échantillon qui basculent de refusé à accordé avertissement :
wraps/burritos poulet, dinde, bœuf, saumon frais, œuf (n° 0–4, 7, 8,
10–12, 15, 17, 18 de `recettes-app-corrige.json`). Restent refusés dans
l'échantillon : wrap tofu croquant et burrito végétarien au tofu ferme
(soja, §1), soupe de chutes (composition inconnue, §4). Le wrap thon
crudités passe en `limiter` (§3), pas en cuisson.

## 3. À limiter — proposables avec avertissement, pas de hashtag

| Famille | Exemples | Avertissement |
|---|---|---|
| Poissons à polluants (LIMIT template) | thon, thon en conserve, dorade, bar (+ lotte, raie, anguille dans la raison du template) | « Poisson à limiter pendant la grossesse (polluants) : pas tous les jours, varie les poissons. » |
| Foie et produits à base de foie | foie, produits à base de foie (note template, vitamine A) | « Foie très riche en vitamine A : à limiter fortement. » À classer dans la table dès qu'un aliment foie y entre. |
| Sauce soja | sauce soja (tolérée « de temps en temps » par le template) | Pas d'avertissement bloquant ; ne pas la confondre avec le soja interdit du §1. |

Par défaut : `eligible_profil = true`, `hashtag_grossesse = false`.
Décision Jérémy à confirmer (spec §10.1).

## 4. Inconnus — refusés jusqu'à qualification (fail-closed)

- Aliment absent de la table, ou ligne sans statut grossesse classé.
- Génériques : `lait végétal`, `fromage` sans précision (plat non cuit),
  `jambon` sans cru/blanc, `saumon` sans frais/fumé quand le contexte ne
  tranche pas, `mayonnaise` sans industrielle/maison.
- Placeholders : `légumes`, `protéine principale`, `féculent`, `fruits`,
  composition non listée (soupe de chutes de l'échantillon).
- À classer sur source officielle avant tout accord, donc `inconnu` en
  attendant : germes de soja et graines germées servies crues, jus non
  pasteurisés, lait/fromages dont la pasteurisation n'est pas établie.
- Tout-fait ou substitution dont la composition n'est pas qualifiée :
  même règle, delta inconnu = plat inconnu refusé.

Affichage : « À vérifier pour la grossesse : [aliment] n'est pas encore
qualifié dans la base. » Jamais traité comme absent, jamais accordé en
silence.

## 5. Hygiène — accordés avec avertissement, jamais un refus à eux seuls

| Situation | Avertissement |
|---|---|
| Crudités, salade, fruits, herbes fraîches (salade romaine du César, crudités des wraps) | « Lave soigneusement [aliment] avant de le servir. » |
| Fromage à pâte pressée cuite râpé soi-même (comté, emmental, gruyère en bloc) | « Enlève la croûte et râpe le fromage toi-même. » |
| Produit laitier transformé (sauce yaourt du César, crème légère des veloutés) | « Vérifie sur l'étiquette que c'est au lait pasteurisé. » |
| Restes / plat réchauffé | « Réchauffe bien à cœur avant de servir. » (à n'afficher que si la recette parle de restes/réchauffage) |

Ces avertissements se cumulent avec la cuisson à cœur quand les deux
s'appliquent (poulet César : cuisson + laver la salade + étiquette sauce
yaourt). Ils ne font jamais basculer un plat en refusé à eux seuls, et
ils ne sauvent jamais un interdit strict.

## 6. Ordre de priorité et exemples de cumul

`interdit_strict` > `inconnu` > `limiter` / `cuisson_a_coeur` / hygiène >
`neutre`. Exemples :

- Poulet + vin blanc en sauce → **refusé** (alcool), malgré la cuisson.
- Saumon frais + salade → accordé avertissement (cuisson + laver).
- Thon en conserve + crudités → proposable, avertissements limiter +
  laver, pas de hashtag.
- Poulet + ingrédient absent de la table → **inconnu refusé** : on ne
  sait pas ce qu'on accorde.
- Tartare + œuf cru → refusé, raisons cumulées affichées toutes les deux.
