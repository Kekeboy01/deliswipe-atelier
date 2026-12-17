# Profil aliment de référence et allergènes possibles — spec honnête (2026-12-17)

Demandé par Jérémy : préciser qu'il y a **possiblement** certains
allergènes ; décider sur quelle base on part (bio 100 % ou non) ; rester
strict avec nous-mêmes et honnêtes ; dans les conditions d'utilisation,
dire 1) les bases vérifiées, 2) la façon dont ça a été vérifié,
3) le profil d'aliment de départ.

**Avertissement inchangé, non affaibli : DeliSwipe fait attention mais
n'est pas infaillible : vérifie toujours les étiquettes.** Aucune promesse
médicale, aucune certification absolue. L'étiquette du produit précis
acheté prime toujours sur la table générique.

## Réponse courte à la question « bio ou non ? »

**Recommandation : base générique prudente, pas bio 100 %.**

- Le bio ne supprime pas les allergènes : un lait bio contient du lait,
  un pain bio contient du gluten, un tofu bio contient du soja. Le bio
  encadre surtout production, intrants et résidus autorisés ; il ne
  garantit ni absence d'allergène, ni absence de traces d'atelier, ni
  composition d'un produit transformé.
- Supposer « bio 100 % » alors que l'utilisateur achète le produit
  ordinaire du supermarché serait moins honnête et moins sûr : on
  effacerait des possibles réels (traces, additifs, recettes variables).
- Le profil de référence doit donc décrire le produit que l'utilisateur
  achète le plus souvent, pas le meilleur produit imaginable. Un produit
  précis vérifié (bio ou non) peut ensuite rouvrir une recette via le
  mécanisme « étiquette vérifiée », jamais l'inverse.

Choix à confirmer par Jérémy (voir § Décision) : base générique prudente
recommandée, ou base bio affichée comme telle partout. Ne pas mélanger
les deux en silence.

## Profil aliment de référence (définition à afficher)

> **Produit générique de supermarché en Belgique / France, dans sa forme
> la plus simple : brut et nature sauf si le nom dit le contraire**
> (préparé, mariné, en conserve, en mélange, aromatisé, fumé, pané…).
> **Pas bio certifié**, sauf mention explicite dans le nom de l'aliment
> ou tag vérifié sur l'étiquette. Marque inconnue, recette du fabricant
> inconnue, atelier de conditionnement inconnu.

Conséquences directes, à assumer dans l'UI :

1. **Certain** (`al`) : allergène constitutif de l'aliment générique ou
   dérivé non exempté (ex. lait dans le fromage, gluten dans le pain,
   soja dans le tofu, sulfites déclarés dans le vin).
2. **Possible** (`al_possibles`) : allergène fréquent selon marque ou
   recette, ou traces documentées sur des étiquettes génériques de la
   famille. Wording utilisateur : « possiblement présent ».
3. **Traces possibles** : sous-cas du possible quand seule la
   contamination croisée d'atelier/rayon est documentée. En l'état
   (fail-closed demandé), traces et ingrédient variable bloquent tous
   deux le profil strict ; les distinguer à l'affichage reste utile
   (« traces possibles » ≠ « ingrédient possible »). Champ séparé
   `al_traces_possibles` = décision Jérémy/Claude, pas tranchée ici.
4. **Inconnu** (`al_inconnu`) : composition générique inconnue (plat
   composé, lait végétal sans précision). Inconnu ≠ absent.
5. **Aucun des 14 relevé** : seulement pour le brut nature du profil de
   référence, avec raison explicite (131 aliments après audit du
   2026-12-17). Ne jamais écrire « sans allergène » tout court :
   écrire « aucun des 14 allergènes relevé pour la forme brute nature —
   vérifie l'étiquette de ton produit ».

## Le cas du bœuf : ce qu'on peut et ne peut pas dire

Exemple de Jérémy : pièce de bœuf bon marché, animal possiblement élevé
loin, nourri au soja, champs traités. Peut-on certifier que ce bœuf n'a
que les allergènes marqués ? **Non. Et il ne faut pas le prétendre.**

- Dans la table, « steak de bœuf » brut nature = aucun des 14 allergènes
  UE constitutif relevé. C'est tout ce que la ligne affirme.
- **Alimentation animale** (soja, etc.) : ce n'est pas un allergène
  ingrédient du morceau au sens de l'annexe II ; les protéines du fourrage
  ne se retrouvent pas telles quelles comme ingrédient déclaré de la
  viande. DeliSwipe ne peut ni certifier l'alimentation de l'animal, ni
  certifier son absence d'effet pour une personne précise. Cas
  particuliers hors liste 14 (ex. alpha-gal, allergie aux viandes de
  mammifère) : non couverts par les 14, à signaler comme tels.
- **Pesticides / résidus** : hors périmètre allergènes EU14. DeliSwipe
  n'a ni analyses, ni traçabilité d'élevage, ni certification bio du
  produit acheté : aucun discours « propre », « sain » ou « sans
  résidus » ne doit être attaché à une recette sur cette base.
- **Préparation réelle** : haché, émincé, mariné, injecté, attendri,
  en barquette préparée = possibles lait/soja/gluten/sulfites/céleri/
  moutarde déjà codés dans l'audit. La pièce brute et le produit préparé
  ne partagent pas la même ligne, et l'UI doit montrer laquelle s'applique.
- Wording honnête pour ce cas, dans la fiche et la FAQ : « Pour une pièce
  de bœuf brute nature, aucun des 14 allergènes n'est relevé. DeliSwipe
  ne connaît ni l'élevage, ni l'alimentation de l'animal, ni les résidus
  éventuels, et ne certifie rien là-dessus. Si ton produit est préparé,
  mariné ou haché, vérifie son étiquette : des allergènes peuvent y être
  possiblement présents. »

Même raisonnement pour lait, œufs, poisson d'élevage, fruits et légumes
traités : la table parle allergènes EU14 du produit générique, pas
qualité, origine, bien-être animal ni résidus.

## Bases vérifiées, méthode, dates, limites (à publier)

Ce bloc est la matière du texte conditions/FAQ
(`conditions-allergenes-texte-pret.md`, même dossier). Résumé spec :

- **Périmètre** : les 14 allergènes de l'annexe II du règlement (UE)
  1169/2011. Pas toutes les allergies : sarrasin, pignon, kiwi, pois,
  lentilles, coco, graines, alpha-gal, etc. hors liste, signalés.
- **Table** : 448 aliments génériques, audit approfondi du 2026-12-17 :
  162 avec allergène certain, 282 avec possibles, 2 inconnus, 131 bruts
  sans certain/possible/inconnu avec raison explicite ; 947 ajouts de
  possibles, zéro retrait. Détail :
  `audit-allergenes-approfondi-17-dec.md` et `changements-allergenes.json`.
- **Sources consultées le 2026-12-17** : SPF Santé publique Belgique
  (déclarations des allergènes, annexe II, sulfites >10 mg/kg ou mg/L) ;
  Commission européenne, Allergies 2026 (« peut contenir » =
  contamination croisée) ; ANSES 2019 (allergènes émergents hors 14) ;
  ANSES Ciqual (nutrition générique uniquement, **pas** une preuve
  d'absence d'allergène) ; étiquettes génériques réelles Open Food Facts /
  Delhaize pour justifier les possibles par famille ; sources ciblées
  céleri/moutarde/sésame discrets, lupin boulangerie, sulfites crevettes
  et fruits secs, lysozyme E1105, collage du vin. URLs et limites dans le
  rapport d'audit.
- **Méthode** : aliment source de vérité ; allergènes du plat = union des
  ingrédients + sauces + composants + tout-fait, jamais soustraction ;
  remplacement/retrait = recalcul depuis zéro ; possible ou inconnu =
  exclu du profil strict (fail-closed) ; aucun « aucun allergène » sans
  raison explicite ; tags maladies dérivés, jamais manuels, multi-tags
  seulement si critères stricts vérifiés.
- **Limites** : exemples d'étiquettes datés et variables, pas un
  recensement de toutes les marques ; mention traces volontaire en UE,
  son absence ne prouve rien ; vrac et artisanat sans étiquette non
  couverts ; pasteurisation inconnue en générique ; alimentation
  animale, pesticides, origine et qualité hors périmètre ; catalogue
  recettes complet à repasser par Claude (dry-run union → plat) avant
  intégration. Aucune source ne garantit l'absence pour le produit
  précis de l'utilisateur : étiquette prime.

## Affichage interface / Daily (wording à coder par Claude)

Quatre états distincts, jamais fusionnés, sur fiche recette et swipe :

| État | Libellé court | Phrase Daily |
|---|---|---|
| Certain | « Contient : lait, gluten » | « Dans ce plat, il y a du lait et du gluten, chef. » |
| Possible | « Possiblement : soja, sésame » | « Attention, chef : soja et sésame peuvent possiblement être présents selon la marque. Vérifie l'étiquette de ton produit. » |
| Traces possibles | « Traces possibles : arachides » | « Des traces d'arachides sont possibles selon l'atelier. Si c'est strict pour toi, choisis un produit qui le précise sans. » |
| Inconnu | « Composition inconnue » | « Là, je ne sais pas, chef : la composition peut changer. Je te l'écarte en profil strict, et l'étiquette décide. » |
| Aucun des 14 relevé | « Aucun des 14 relevé (brut nature) » | « Pour la forme brute nature, je n'ai relevé aucun des 14 allergènes. Vérifie quand même l'étiquette de ton produit, surtout s'il est préparé. » |

Règles d'affichage :

- Le mot **« possiblement »** est obligatoire dès qu'un possible ou une
  trace concerne le profil de l'utilisateur ; jamais « peut-être » vague
  sans nommer l'allergène, jamais possible présenté comme certain, jamais
  certain adouci en possible.
- Profil strict : plat avec possible/inconnu sur l'allergène déclaré =
  écarté, avec raison visible (« écarté : soja possiblement présent »),
  pas disparition silencieuse.
- Bouton « Mon étiquette est vérifiée » (à coder) : l'utilisateur
  confirme le produit précis sans l'allergène ; la recette rouvre pour
  ce produit, la table générique ne change pas. Journaliser date/produit
  côté utilisateur seulement, aucune donnée santé partagée.
- Ne jamais afficher « sans allergène », « sûr pour toi », « certifié »,
  « garanti », « bio » sans tag vérifié. Formulations interdites listées
  dans le test `tools/test_textes_allergenes.py`.
- Hors liste 14 déclaré par l'utilisateur : message explicite « cette
  allergie n'est pas dans les 14 que je sais filtrer, je ne peux pas
  t'écarter les plats pour elle » plutôt que silence.

## Décision demandée à Jérémy

1. **Base générique prudente (recommandée)** : profil ci-dessus, possibles
   bloquants en strict, étiquette vérifiée pour rouvrir. Honnête pour le
   produit réellement acheté, au prix d'une sur-exclusion assumée
   (282/448 aliments avec possibles).
2. **Base bio 100 % affichée** : seulement si DeliSwipe assume de dire
   partout « calculé pour des produits bio » et d'écarter ou marquer tout
   le reste ; ne supprime ni allergènes constitutifs ni traces, donc
   gain allergène faible, risque de fausse reassurance élevé. Non
   recommandée comme base allergènes.
3. **Traces séparées** (`al_traces_possibles` en avertissement sans
   exclusion) : rouvre des recettes, affaiblit le fail-closed actuel ;
   à ne décider qu'avec l'impact mesuré par Claude sur le catalogue.

En attendant la décision : garder le fail-closed actuel, ajouter le
wording « possiblement » et les textes conditions/FAQ prêts, ne rien
publier en production sans feu vert.

## Mise à jour 2026-12-17 — niveaux et prix

Décision Jérémy : certain = exclusion ; possible présence =
avertissement fort + exclusion profil strict ou choix éclairé ;
traces risque minime = pictogramme « possible présence », sans
exclusion automatique sauf traces strictes. Reclassement et prix
selon profil générique (bio séparé, non mélangé) :
`niveaux-allergenes-prix-profil.md`, script
`tools/classer_allergenes_niveaux.py`.
