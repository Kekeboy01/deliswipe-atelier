# Corrections audit 17/12/2026 — partie données (notes)

Sources : copies état `main` `/tmp/data_ingredients.json`, `/tmp/data_substitutions.json`,
`/tmp/data_prix.json`, `/tmp/data_tout-fait.json` ; rapport et message d'audit dans
`~/workspace/proactivity/audit-recettes-17-dec/`. Rien poussé sur GitHub, rien intégré à l'app.
Régénération : `python3 generer_corrections.py` (repart des sources, valide les JSON).
Les champs `version` d'origine sont conservés ; chaque fichier porte un bloc
`correction_audit_2026_12_17` — à Claude d'incrémenter la version à l'intégration.

## Chiffres

- `ingredients.json` : 448 ingrédients, `al` présent sur 448/448 (14 absents avant),
  162 avec allergène certain (159 avant), 146 avec `al_possibles` + `al_a_verifier:true`,
  1 `al_inconnu:true` (lait végétal), nutrition `n` complète 448/448 (3 manquantes avant).
- `substitutions.json` : 12 groupes, 27 options, toutes avec garde-fous (voir ci-dessous).
- `prix.json` : 403 prix inchangés, 45 `prix_inconnus` listés, aucun prix inventé.
- `tout-fait.json` : 9 produits, tous avec règle étiquette + delta allergènes.
- 205 changements élémentaires listés en fin de fichier (166 ingredients, 27 substitutions,
  3 prix, 9 tout-fait), hors blocs de métadonnées de tête.

## Schéma allergènes choisi (compatible, additif)

Aucun champ existant n'est renommé ni retiré ; seuls deux `al` préexistants changent de valeur
(germes de soja, levure maltée — corrections certaines). Un consommateur qui ne lit que `al`
continue de fonctionner, mais reste fail-open sur les possibles : il doit être mis à jour.

- `al` : allergènes **certains**, toujours présent (liste, éventuellement vide).
- `al_possibles` : allergènes **plausibles selon marque/recette**, non affirmés
  (ex. céleri dans un bouillon cube, lait dans une pâte brisée au beurre, sulfites dans des cornichons).
- `al_a_verifier: true` : présent dès que `al_possibles` existe → vérifier l'étiquette.
- `al_inconnu: true` : composition générique inconnue (lait végétal : soja, fruits à coque
  ou avoine/gluten selon le produit). Distinct de `al: []`, qui ne prouve l'absence
  que sans `al_possibles`/`al_inconnu`.
- Règle fail-closed (aussi écrite dans `ingredients.json > allergenes`) : un profil allergie
  strict exclut l'ingrédient si l'allergène est dans `al` **ou** `al_possibles`, ou si
  `al_inconnu` vaut true. L'étiquette du produit acheté prime toujours ; avertissement
  allergènes non affaibli.
- Vocabulaire : les 14 allergènes EU, noms existants conservés + **`lupin`** ajouté
  (`ingredients.json > allergenes.vocabulaire`). Le lupin apparaît en `al_possibles` sur pains,
  chapelure, biscuits et farines alternatives (farine de lupin fréquente en boulangerie/mouture).
- **Farine de lupin non ajoutée comme ingrédient** : aucun plat ne la référence dans les données
  vues, et nutrition/achat/prix seraient à inventer (elle deviendrait un 46e prix inconnu).
  À ajouter par Claude si une recette l'utilise, avec `al: ["lupin"]` et valeurs Ciqual sourcées.

## Tags maladies / santé — champs nécessaires en fail-closed (ajout Jérémy 09:11)

Un tag santé strict ne doit jamais être déduit de données absentes : inconnu ≠ conforme.

- Allergies / cœliaque : générer depuis `al` + `al_possibles` + `al_a_verifier` + `al_inconnu`
  (règle ci-dessus). Cœliaque = exclusion `gluten` en fail-closed, donc aussi les
  `al_possibles: ["gluten"]` (bouillons, charcuteries, farines alternatives, lait végétal…).
  Lupin : même traitement, profil lupin à prévoir dans health.js (absent du vocabulaire avant).
- Nutrition actuelle : `n` = [kcal, protéines, glucides, lipides] pour 100 g seulement.
  **Absents du fichier : sel/sodium, fibres, sucres (dont sucres ajoutés), acides gras saturés**
  (et potassium, cholestérol alimentaire, alcool en g…). Conséquences fail-closed :
  - **HTA (hypertension)** : pas de tag « adapté HTA » strict sans sel/sodium par ingrédient
    (bouillons, charcuteries, fromages, sauces soja/ketchup sont précisément les angles morts).
    Au mieux un tri indicatif, affiché comme tel, jamais un tag strict.
  - **Cholestérol** : pas de tag strict sans acides gras saturés (les lipides totaux ne suffisent pas).
  - **Diabète** : les glucides totaux par portion permettent les seuils par type déjà définis,
    mais sans sucres/fibres on ne distingue pas sucre ajouté et glucides complexes :
    tag diabète strict seulement si glucides/portion calculés **et** aucun produit sucrant
    (règles strictes des lots diabète) ; sinon pas de tag, ou tag « à vérifier ».
  - **Régime / léger** : kcal calculables depuis `n`, mais seulement si tous les ingrédients
    ont `n` (désormais 448/448) et des quantités réalistes ; sinon pas de tag `leger`.
  - Grossesse/alcool, reflux, MICI, etc. : mêmes principes, listes d'exclusion à générer
    depuis les champs allergènes + ingrédients, jamais depuis le seul titre.
- Champs à ajouter à `ingredients.json` avant tout tag strict HTA/cholestérol/diabète fin :
  `sel` (g/100 g), `fibres`, `sucres`, `satures`, idéalement sourcés Ciqual comme `n`,
  avec un marqueur d'absence distinct (champ absent = inconnu = pas de tag strict,
  jamais 0 par défaut — même logique que `al_inconnu` et `prix_inconnus`).
- Aucune promesse médicale : les tags restent des filtres d'aide, affichés « sourcé,
  non relu médicalement » tant qu'une relecture professionnelle n'a pas eu lieu.

## ingredients.json — décisions

- Certains corrigés : `germes de soja` → `soja` ; `pignons de pin` → `fruits_a_coque`
  (champ absent) ; `levure maltée` → `gluten` (malt d'orge ; une variante certifiée sans
  gluten relèverait de l'étiquette, pas du générique).
- 13 autres champs `al` absents → `al: []` explicite (produits bruts : viandes émincées,
  haricots rouges, maïs, salade, champignons, muscade, blanquette, lentilles corail,
  oignons rouges, olives noires, poireaux). Olives noires : `al_possibles: ["sulfites"]` en plus.
- `lait végétal` : `al: []` + `al_possibles: ["soja","fruits_a_coque","gluten"]` +
  `al_a_verifier` + `al_inconnu`. Idéal à terme : remplacer le générique par le produit
  précis choisi (lait d'amande/avoine/soja) dans les recettes concernées.
- Transformés en `al_possibles` (146 ingrédients, liste complète en fin de fichier) :
  bouillons (céleri/gluten/soja/lait…), charcuteries et saucisses (lait/gluten/soja/
  céleri/moutarde/sulfites), falafels (gluten/sésame), ketchup (céleri/moutarde/sulfites),
  sauces toutes prêtes, cornichons et choucroute (sulfites/moutarde/céleri), pâtes à
  dérouler et pains (lait/œufs/soja/sésame/lupin), biscuits et chocolats (traces plausibles),
  fruits secs/compotes/jus (sulfites), vinaigre de cidre et bière brune (sulfites, en plus
  du gluten certain de la bière), pâte de curry rouge (crustacés/poissons/arachides…),
  légumes surgelés mélangés (céleri), farines alternatives (gluten/lupin/soja/sésame,
  contacts de mouture), mélanges d'épices, algues, gélatine (poissons possibles selon source).
  Produits bruts mono-ingrédient non flagués (fruits/légumes/viandes frais, huiles raffinées,
  graines entières…) : l'avertissement étiquette général continue de s'appliquer.
- Nutrition complétée en valeurs **approchées**, sourcées comme telles dans `src` :
  haricots rouges = haricots rouges en boîte [108, 8.31, 13.0, 0.97] (achat boîte égouttée,
  cohérent ; si une recette les veut secs, valeurs à revoir), maïs = maïs doux
  [106, 2.82, 18.4, 1.68], salade = laitue [15.1, 1.3, 1.33, 0.2]. À confirmer Ciqual par Claude.
- Faux positifs de l'audit respectés : lait de coco/laitue/beurre de cacahuète/noix de coco
  non reclassés (lait de coco reçoit seulement des possibles sulfites/lait/soja de marque).

## substitutions.json — décisions

Structure de base inchangée (groupes/options/titres). Chaque option reçoit
`al`, `al_possibles`, `al_a_verifier: true`, `al_inconnu: true`, `refiltrer: true`,
plus un bloc `garde_fous` de tête. Les allergènes ne sont déduits que du titre :
certain seulement si l'ingrédient est nommé (moules → mollusques, cheddar → lait),
sinon possibles (burger → gluten/œufs/lait/soja/sésame/moutarde possibles, etc.).
`al: []` + `al_inconnu: true` signifie « rien d'affirmé, composition non vérifiée ici » :
avant de proposer une option à un profil allergie/santé, le code doit **refiltrer la
recette réelle** (ingrédients → `al` + `al_possibles`, seuils santé). Sans ce refiltrage,
l'option est exclue des profils stricts (fail-closed).

## prix.json — décisions

Aucun prix inventé, aucune entrée existante modifiée. Ajouts : `prix_inconnus` (les 45 noms,
surtout fruits/légumes de saison et produits régime/diabète), `affichage_prix_inconnu`
(texte « prix inconnu », règle budget : jamais 0 €, total = minimum partiel affiché
« dès X € (prix inconnu pour : …) » ou avec couverture chiffrés/total, exclusion des
filtres budget stricts tant que le prix est inconnu), entrée de légende. Pas d'entrée
`k: null` dans `prix` pour ne pas casser les consommateurs qui somment `k`.

## tout-fait.json — décisions

La règle « vérifie l'étiquette » existait en texte libre (`regles`) mais pas en champ
machine ni par produit. Ajouts : bloc `regle_etiquette` de tête (obligatoire, texte à
afficher, règle de filtrage) et, par produit, `verifie_etiquette: true`,
`texte_etiquette`, `allergenes_produit` (repris de l'ingrédient d'achat corrigé),
`delta_allergenes` (`ajoutes_certains`, `ajoutes_possibles`,
`possibles_a_verifier_produit`, `retires_certains_maison`), et le texte étiquette
ajouté en fin de `conseil` pour rester visible même si seul `conseil` est affiché.
Exemple audit couvert : pâte brisée → `al: ["gluten"]`, possibles lait/œufs/soja
(au beurre = lait), delta possibles œufs/soja, lait déjà certain dans la version maison.
Aucun `ajoutes_certains` sur les 9 produits : le risque tout-fait est dans les possibles.

## Incertitudes / à trancher par Claude ou Jérémy

1. `al_possibles` est un jugement de plausibilité, pas une mesure : certaines listes sont
   volontairement larges (charcuteries, biscuits, pains). Si le filtrage strict vide trop
   de recettes, resserrer produit par produit sur étiquettes réelles plutôt que retirer
   le mécanisme. À l'inverse, des possibles peuvent manquer (traces d'atelier).
2. Levure maltée en gluten certain : juste pour le générique au malt d'orge ; si DeliSwipe
   vise une levure nutritionnelle sans gluten précise, la renommer plutôt qu'alléger `al`.
3. Nutrition approchée des 3 ingrédients : à confirmer sur Ciqual (surtout haricots rouges
   secs vs boîte selon l'usage réel dans les recettes).
4. Substitutions : allergènes déduits des titres seulement ; le vrai garde-fou est le
   refiltrage recette, à coder côté app (hors partie données).
5. Prix : les 45 inconnus restent inconnus ; les combler par le veilleur, pas par estimation ici.
6. Champs santé manquants (sel, fibres, sucres, saturés) : non ajoutés faute de source
   sous la main ; tant qu'ils manquent, pas de tag strict HTA/cholestérol (voir ci-dessus).
7. Consommateurs actuels de `al` seul : compatibles en lecture, mais doivent lire
   `al_possibles`/`al_inconnu` pour être réellement fail-closed (cœliaque généré depuis
   ces champs, profils lupin/céleri/moutarde/sulfites inclus).

## Liste complète des changements


### ingredients.json (166)

- `germes de soja` : al [] -> ['soja'] (certain)
- `pignons de pin` : al <absent> -> ['fruits_a_coque'] (certain)
- `levure maltée` : al [] -> ['gluten'] (certain)
- `bœuf émincé` : al absent -> al: [] (produit brut, aucun allergène EU certain)
- `dinde émincée` : al absent -> al: [] (produit brut, aucun allergène EU certain)
- `haricots rouges` : al absent -> al: [] (produit brut, aucun allergène EU certain)
- `maïs` : al absent -> al: [] (produit brut, aucun allergène EU certain)
- `poulet émincé` : al absent -> al: [] (produit brut, aucun allergène EU certain)
- `salade` : al absent -> al: [] (produit brut, aucun allergène EU certain)
- `champignons de Paris` : al absent -> al: [] (produit brut, aucun allergène EU certain)
- `muscade` : al absent -> al: [] (produit brut, aucun allergène EU certain)
- `blanquette de veau` : al absent -> al: [] (produit brut, aucun allergène EU certain)
- `lentilles corail` : al absent -> al: [] (produit brut, aucun allergène EU certain)
- `oignons rouges` : al absent -> al: [] (produit brut, aucun allergène EU certain)
- `olives noires` : al absent -> al: [] (produit brut, aucun allergène EU certain)
- `poireaux` : al absent -> al: [] (produit brut, aucun allergène EU certain)
- `lait végétal` : + al_possibles ['soja', 'fruits_a_coque', 'gluten'] + al_a_verifier:true (al certain inchangé : [])
- `bouillon de légumes` : + al_possibles ['celeri', 'gluten', 'soja', 'lait', 'moutarde'] + al_a_verifier:true (al certain inchangé : [])
- `bouillon de volaille` : + al_possibles ['celeri', 'gluten', 'soja', 'lait', 'oeufs'] + al_a_verifier:true (al certain inchangé : [])
- `bouillon de poulet` : + al_possibles ['celeri', 'gluten', 'soja', 'lait', 'oeufs'] + al_a_verifier:true (al certain inchangé : [])
- `bouillon de bœuf` : + al_possibles ['celeri', 'gluten', 'soja', 'lait'] + al_a_verifier:true (al certain inchangé : [])
- `bouillon de poisson` : + al_possibles ['celeri', 'gluten', 'soja', 'lait', 'crustaces', 'mollusques'] + al_a_verifier:true (al certain inchangé : ['poissons'])
- `chipolatas de porc` : + al_possibles ['lait', 'gluten', 'soja', 'celeri', 'moutarde', 'sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `saucisses de bœuf` : + al_possibles ['lait', 'gluten', 'soja', 'celeri', 'moutarde', 'sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `saucisses de dinde` : + al_possibles ['lait', 'gluten', 'soja', 'celeri', 'moutarde', 'sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `saucisses de poulet` : + al_possibles ['lait', 'gluten', 'soja', 'celeri', 'moutarde', 'sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `saucisses de sanglier` : + al_possibles ['lait', 'gluten', 'soja', 'celeri', 'moutarde', 'sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `saucisses de Toulouse` : + al_possibles ['lait', 'gluten', 'soja', 'celeri', 'moutarde', 'sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `saucisses fumées de porc` : + al_possibles ['lait', 'gluten', 'soja', 'celeri', 'moutarde', 'sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `saucisses de Strasbourg` : + al_possibles ['lait', 'gluten', 'soja', 'celeri', 'moutarde', 'sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `merguez` : + al_possibles ['lait', 'gluten', 'soja', 'moutarde', 'celeri', 'sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `chorizo` : + al_possibles ['lait', 'soja', 'moutarde', 'sulfites', 'gluten'] + al_a_verifier:true (al certain inchangé : [])
- `jambon blanc` : + al_possibles ['lait', 'soja', 'gluten', 'celeri'] + al_a_verifier:true (al certain inchangé : [])
- `jambon de dinde` : + al_possibles ['lait', 'soja', 'gluten', 'celeri'] + al_a_verifier:true (al certain inchangé : [])
- `jambon cru` : + al_possibles ['sulfites', 'lait'] + al_a_verifier:true (al certain inchangé : [])
- `lardons` : + al_possibles ['sulfites', 'lait', 'soja'] + al_a_verifier:true (al certain inchangé : [])
- `bacon` : + al_possibles ['sulfites', 'lait', 'soja'] + al_a_verifier:true (al certain inchangé : [])
- `poitrine de porc demi-sel` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `boudin noir` : + al_possibles ['gluten', 'lait', 'oeufs', 'celeri', 'moutarde', 'soja'] + al_a_verifier:true (al certain inchangé : [])
- `boudin blanc` : + al_possibles ['celeri', 'moutarde', 'soja', 'sulfites'] + al_a_verifier:true (al certain inchangé : ['lait', 'oeufs', 'gluten'])
- `cuisses de canard confites` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `falafels` : + al_possibles ['gluten', 'sesame', 'celeri', 'moutarde', 'soja'] + al_a_verifier:true (al certain inchangé : [])
- `ketchup` : + al_possibles ['celeri', 'moutarde', 'sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `houmous` : + al_possibles ['sulfites', 'moutarde', 'gluten', 'lait', 'oeufs'] + al_a_verifier:true (al certain inchangé : ['sesame'])
- `sauce tomate cuisinée` : + al_possibles ['celeri', 'gluten', 'lait', 'soja', 'moutarde'] + al_a_verifier:true (al certain inchangé : [])
- `sauce béarnaise toute prête` : + al_possibles ['moutarde', 'sulfites', 'celeri', 'gluten', 'soja'] + al_a_verifier:true (al certain inchangé : ['oeufs', 'lait'])
- `sauce aux champignons toute prête` : + al_possibles ['gluten', 'celeri', 'soja', 'oeufs', 'moutarde'] + al_a_verifier:true (al certain inchangé : ['lait'])
- `béchamel toute prête` : + al_possibles ['celeri', 'moutarde', 'soja', 'oeufs'] + al_a_verifier:true (al certain inchangé : ['lait', 'gluten'])
- `mayonnaise en pot` : + al_possibles ['sulfites', 'soja', 'gluten'] + al_a_verifier:true (al certain inchangé : ['oeufs', 'moutarde'])
- `mayonnaise` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : ['oeufs', 'moutarde'])
- `pesto en pot` : + al_possibles ['gluten', 'soja', 'oeufs', 'arachides'] + al_a_verifier:true (al certain inchangé : ['lait', 'fruits_a_coque'])
- `sauce nuoc-mâm` : + al_possibles ['soja', 'gluten', 'crustaces'] + al_a_verifier:true (al certain inchangé : ['poissons'])
- `sauce poisson` : + al_possibles ['soja', 'gluten', 'crustaces'] + al_a_verifier:true (al certain inchangé : ['poissons'])
- `pâte de curry rouge` : + al_possibles ['crustaces', 'poissons', 'soja', 'arachides', 'sesame', 'gluten'] + al_a_verifier:true (al certain inchangé : [])
- `kimchi` : + al_possibles ['crustaces', 'soja', 'sesame', 'gluten'] + al_a_verifier:true (al certain inchangé : ['poissons'])
- `concentré de tomate` : + al_possibles ['celeri'] + al_a_verifier:true (al certain inchangé : [])
- `coulis de tomate` : + al_possibles ['celeri', 'gluten', 'lait'] + al_a_verifier:true (al certain inchangé : [])
- `légumes surgelés mélangés` : + al_possibles ['celeri', 'soja', 'gluten', 'lait'] + al_a_verifier:true (al certain inchangé : [])
- `wontons aux crevettes surgelés` : + al_possibles ['oeufs', 'soja', 'sesame', 'poissons', 'mollusques', 'celeri'] + al_a_verifier:true (al certain inchangé : ['gluten', 'crustaces'])
- `tortellini au fromage` : + al_possibles ['soja', 'celeri', 'moutarde'] + al_a_verifier:true (al certain inchangé : ['gluten', 'lait', 'oeufs'])
- `gnocchis` : + al_possibles ['oeufs', 'lait', 'soja'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `cornichons` : + al_possibles ['sulfites', 'moutarde', 'celeri'] + al_a_verifier:true (al certain inchangé : [])
- `choucroute crue` : + al_possibles ['sulfites', 'moutarde', 'celeri'] + al_a_verifier:true (al certain inchangé : [])
- `câpres` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `citrons confits` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `olives vertes` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `olives noires` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `cœurs d’artichauts surgelés` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `vinaigre de cidre` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `moutarde` : + al_possibles ['sulfites', 'gluten', 'celeri'] + al_a_verifier:true (al certain inchangé : ['moutarde'])
- `thon en conserve` : + al_possibles ['soja', 'lait', 'oeufs', 'gluten', 'moutarde', 'celeri'] + al_a_verifier:true (al certain inchangé : ['poissons'])
- `anchois` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : ['poissons'])
- `saumon fumé` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : ['poissons'])
- `bière brune` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `raisins secs` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `abricots secs` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `figues séchées` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `pruneaux` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `pruneaux dénoyautés` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `compote de pommes` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `compote de poires` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `compote de coings` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `compote d’ananas` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `confiture` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `crème de marrons` : + al_possibles ['sulfites', 'lait'] + al_a_verifier:true (al certain inchangé : [])
- `jus d’orange` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `jus de pomme` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `jus de grenade` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `jus de citron` : + al_possibles ['sulfites'] + al_a_verifier:true (al certain inchangé : [])
- `lait de coco` : + al_possibles ['sulfites', 'lait', 'soja'] + al_a_verifier:true (al certain inchangé : [])
- `lait de coco léger` : + al_possibles ['sulfites', 'lait', 'soja'] + al_a_verifier:true (al certain inchangé : [])
- `biscuits secs` : + al_possibles ['oeufs', 'soja', 'fruits_a_coque', 'arachides', 'sesame', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten', 'lait'])
- `biscuits à l’avoine` : + al_possibles ['oeufs', 'soja', 'fruits_a_coque', 'arachides', 'sesame', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten', 'lait'])
- `biscuits à la cuillère` : + al_possibles ['lait', 'soja', 'fruits_a_coque', 'arachides'] + al_a_verifier:true (al certain inchangé : ['gluten', 'oeufs'])
- `spéculoos` : + al_possibles ['lait', 'oeufs', 'soja', 'fruits_a_coque', 'arachides', 'sesame'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `chocolat noir à 85 %` : + al_possibles ['lait', 'fruits_a_coque', 'arachides', 'gluten', 'oeufs', 'sesame'] + al_a_verifier:true (al certain inchangé : ['soja'])
- `chocolat` : + al_possibles ['fruits_a_coque', 'arachides', 'gluten', 'oeufs', 'sesame'] + al_a_verifier:true (al certain inchangé : ['lait', 'soja'])
- `chocolat noir` : + al_possibles ['fruits_a_coque', 'arachides', 'gluten', 'oeufs', 'sesame'] + al_a_verifier:true (al certain inchangé : ['lait', 'soja'])
- `chocolat au lait` : + al_possibles ['soja', 'fruits_a_coque', 'arachides', 'gluten', 'oeufs'] + al_a_verifier:true (al certain inchangé : ['lait'])
- `nougat` : + al_possibles ['lait', 'soja', 'arachides', 'gluten', 'sesame'] + al_a_verifier:true (al certain inchangé : ['fruits_a_coque', 'oeufs'])
- `pâte de pistache` : + al_possibles ['arachides', 'lait', 'soja', 'gluten', 'sesame'] + al_a_verifier:true (al certain inchangé : ['fruits_a_coque'])
- `purée de noisettes` : + al_possibles ['arachides', 'lait', 'soja', 'gluten', 'sesame'] + al_a_verifier:true (al certain inchangé : ['fruits_a_coque'])
- `purée de châtaignes` : + al_possibles ['sulfites', 'lait', 'fruits_a_coque'] + al_a_verifier:true (al certain inchangé : [])
- `poudre d’amandes` : + al_possibles ['arachides', 'lait', 'soja', 'gluten', 'sesame'] + al_a_verifier:true (al certain inchangé : ['fruits_a_coque'])
- `poudre de noisettes` : + al_possibles ['arachides', 'lait', 'soja', 'gluten', 'sesame'] + al_a_verifier:true (al certain inchangé : ['fruits_a_coque'])
- `beurre de cacahuète` : + al_possibles ['fruits_a_coque', 'soja', 'lait', 'gluten', 'sesame'] + al_a_verifier:true (al certain inchangé : ['arachides'])
- `tahini` : + al_possibles ['arachides', 'fruits_a_coque', 'soja', 'gluten'] + al_a_verifier:true (al certain inchangé : ['sesame'])
- `pâte brisée` : + al_possibles ['lait', 'oeufs', 'soja'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pâte brisée allégée` : + al_possibles ['lait', 'oeufs', 'soja'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pâte feuilletée` : + al_possibles ['lait', 'oeufs', 'soja'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pâte filo` : + al_possibles ['lait', 'oeufs', 'soja'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pâte kadaïf` : + al_possibles ['lait', 'oeufs', 'soja'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pâte à pizza` : + al_possibles ['lait', 'oeufs', 'soja', 'sesame', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pâte à gyoza` : + al_possibles ['oeufs', 'soja'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `feuilles de brick` : + al_possibles ['lait', 'oeufs', 'soja'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `piadina` : + al_possibles ['lait', 'oeufs', 'soja'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `feuilles de lasagne` : + al_possibles ['lait', 'soja'] + al_a_verifier:true (al certain inchangé : ['gluten', 'oeufs'])
- `pain` : + al_possibles ['lait', 'oeufs', 'soja', 'sesame', 'fruits_a_coque', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pain de mie` : + al_possibles ['lait', 'oeufs', 'soja', 'sesame', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pain complet` : + al_possibles ['lait', 'oeufs', 'soja', 'sesame', 'fruits_a_coque', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pain de campagne` : + al_possibles ['lait', 'oeufs', 'soja', 'sesame', 'fruits_a_coque', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `petits pains` : + al_possibles ['lait', 'oeufs', 'soja', 'sesame', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `baguettes` : + al_possibles ['lait', 'oeufs', 'soja', 'sesame', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pains pita` : + al_possibles ['lait', 'oeufs', 'soja', 'sesame', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pains naan` : + al_possibles ['lait', 'oeufs', 'soja', 'sesame'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pains bao` : + al_possibles ['lait', 'oeufs', 'soja', 'sesame'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pains burger complets` : + al_possibles ['lait', 'oeufs', 'soja', 'sesame', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pains hot-dog complets` : + al_possibles ['lait', 'oeufs', 'soja', 'sesame', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `pains ciabatta complets` : + al_possibles ['lait', 'oeufs', 'soja', 'sesame', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `muffins anglais` : + al_possibles ['oeufs', 'soja', 'sesame', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten', 'lait'])
- `tortillas` : + al_possibles ['lait', 'soja'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `chapelure` : + al_possibles ['lait', 'oeufs', 'soja', 'sesame', 'lupin'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `nouilles ramen` : + al_possibles ['oeufs', 'soja', 'sesame'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `nouilles de blé` : + al_possibles ['oeufs', 'soja'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `nouilles aux œufs` : + al_possibles ['lait', 'soja', 'sesame'] + al_a_verifier:true (al certain inchangé : ['gluten', 'oeufs'])
- `pétales de maïs nature` : + al_possibles ['gluten', 'lait', 'soja', 'fruits_a_coque', 'arachides'] + al_a_verifier:true (al certain inchangé : [])
- `galettes de riz` : + al_possibles ['soja', 'sesame', 'lait', 'gluten'] + al_a_verifier:true (al certain inchangé : [])
- `gâteaux de riz coréens` : + al_possibles ['soja', 'sesame', 'gluten', 'poissons'] + al_a_verifier:true (al certain inchangé : [])
- `quinoa soufflé` : + al_possibles ['gluten', 'lait', 'soja', 'fruits_a_coque', 'arachides', 'sesame'] + al_a_verifier:true (al certain inchangé : [])
- `farine de sarrasin` : + al_possibles ['gluten', 'lupin', 'soja', 'sesame'] + al_a_verifier:true (al certain inchangé : [])
- `farine de riz` : + al_possibles ['gluten', 'lupin', 'soja', 'sesame'] + al_a_verifier:true (al certain inchangé : [])
- `farine de pois chiches` : + al_possibles ['gluten', 'lupin', 'soja', 'sesame'] + al_a_verifier:true (al certain inchangé : [])
- `farine de maïs précuite` : + al_possibles ['gluten', 'lupin', 'soja', 'sesame'] + al_a_verifier:true (al certain inchangé : [])
- `fécule de maïs` : + al_possibles ['gluten', 'soja'] + al_a_verifier:true (al certain inchangé : [])
- `flocons de sarrasin` : + al_possibles ['gluten', 'lupin', 'soja', 'sesame', 'lait', 'fruits_a_coque'] + al_a_verifier:true (al certain inchangé : [])
- `farine d’avoine` : + al_possibles ['lait', 'soja', 'lupin', 'sesame', 'fruits_a_coque', 'arachides'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `avoine` : + al_possibles ['lait', 'soja', 'lupin', 'sesame', 'fruits_a_coque', 'arachides'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `flocons d’avoine` : + al_possibles ['lait', 'soja', 'lupin', 'sesame', 'fruits_a_coque', 'arachides'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `levure chimique` : + al_possibles ['gluten'] + al_a_verifier:true (al certain inchangé : [])
- `levure de boulanger` : + al_possibles ['gluten', 'soja'] + al_a_verifier:true (al certain inchangé : [])
- `sucre vanillé` : + al_possibles ['lait', 'gluten'] + al_a_verifier:true (al certain inchangé : [])
- `gélatine` : + al_possibles ['poissons'] + al_a_verifier:true (al certain inchangé : [])
- `lait d’amande` : + al_possibles ['soja', 'lait', 'gluten', 'arachides'] + al_a_verifier:true (al certain inchangé : ['fruits_a_coque'])
- `lait d’avoine` : + al_possibles ['lait', 'soja', 'fruits_a_coque', 'arachides'] + al_a_verifier:true (al certain inchangé : ['gluten'])
- `curry` : + al_possibles ['moutarde', 'celeri', 'sesame', 'arachides', 'gluten'] + al_a_verifier:true (al certain inchangé : [])
- `garam masala` : + al_possibles ['moutarde', 'sesame', 'arachides', 'gluten'] + al_a_verifier:true (al certain inchangé : [])
- `épices tandoori` : + al_possibles ['moutarde', 'celeri', 'sesame', 'arachides', 'gluten', 'lait'] + al_a_verifier:true (al certain inchangé : [])
- `cinq épices` : + al_possibles ['moutarde', 'celeri', 'gluten'] + al_a_verifier:true (al certain inchangé : [])
- `quatre-épices` : + al_possibles ['moutarde', 'celeri', 'gluten'] + al_a_verifier:true (al certain inchangé : [])
- `zaatar` : + al_possibles ['gluten', 'fruits_a_coque', 'arachides'] + al_a_verifier:true (al certain inchangé : ['sesame'])
- `algues wakamé séchées` : + al_possibles ['crustaces', 'mollusques', 'poissons', 'soja', 'sesame'] + al_a_verifier:true (al certain inchangé : [])
- `feuilles de nori` : + al_possibles ['crustaces', 'mollusques', 'poissons', 'soja', 'sesame'] + al_a_verifier:true (al certain inchangé : [])
- `lait végétal` : + al_inconnu:true (composition générique inconnue : soja / fruits à coque / avoine-gluten selon le produit choisi)
- `haricots rouges` : n absent -> [108.0, 8.31, 13.0, 0.97] (approché, = haricots rouges en boîte) + src
- `maïs` : n absent -> [106.0, 2.82, 18.4, 1.68] (approché, = maïs doux) + src
- `salade` : n absent -> [15.1, 1.3, 1.33, 0.2] (approché, = laitue) + src

### substitutions.json (27)

- `steak_boeuf / Steak de bœuf à la poêle` : + al [], al_possibles [], al_a_verifier/al_inconnu/refiltrer:true
- `steak_boeuf / Steak de bœuf sans matière grasse` : + al [], al_possibles [], al_a_verifier/al_inconnu/refiltrer:true
- `frites / Frites maison` : + al [], al_possibles ['gluten'], al_a_verifier/al_inconnu/refiltrer:true
- `frites / Potatoes maison au four` : + al [], al_possibles ['gluten'], al_a_verifier/al_inconnu/refiltrer:true
- `frites / Potatoes maison au air fryer` : + al [], al_possibles ['gluten'], al_a_verifier/al_inconnu/refiltrer:true
- `frites / Frites au four` : + al [], al_possibles ['gluten'], al_a_verifier/al_inconnu/refiltrer:true
- `frites / Frites au air fryer` : + al [], al_possibles ['gluten'], al_a_verifier/al_inconnu/refiltrer:true
- `frites / Purée maison` : + al [], al_possibles ['lait'], al_a_verifier/al_inconnu/refiltrer:true
- `salade_verte / Salade verte vinaigrette` : + al [], al_possibles ['moutarde', 'sulfites'], al_a_verifier/al_inconnu/refiltrer:true
- `salade_verte / Salade verte vinaigrette légère` : + al [], al_possibles ['moutarde', 'sulfites'], al_a_verifier/al_inconnu/refiltrer:true
- `sauce_poivre / Sauce au poivre` : + al [], al_possibles ['lait', 'gluten', 'sulfites'], al_a_verifier/al_inconnu/refiltrer:true
- `sauce_poivre / Sauce au poivre allégée` : + al [], al_possibles ['lait', 'gluten', 'sulfites'], al_a_verifier/al_inconnu/refiltrer:true
- `burger_maison / Burgers maison au bœuf` : + al [], al_possibles ['gluten', 'oeufs', 'lait', 'soja', 'sesame', 'moutarde'], al_a_verifier/al_inconnu/refiltrer:true
- `burger_maison / Burgers maison au porc` : + al [], al_possibles ['gluten', 'oeufs', 'lait', 'soja', 'sesame', 'moutarde'], al_a_verifier/al_inconnu/refiltrer:true
- `burger_maison / Burgers maison au poulet` : + al [], al_possibles ['gluten', 'oeufs', 'lait', 'soja', 'sesame', 'moutarde'], al_a_verifier/al_inconnu/refiltrer:true
- `burger_maison / Burgers maison à la dinde` : + al [], al_possibles ['gluten', 'oeufs', 'lait', 'soja', 'sesame', 'moutarde'], al_a_verifier/al_inconnu/refiltrer:true
- `burger_cheddar / Burger classique au cheddar` : + al ['lait'], al_possibles ['gluten', 'oeufs', 'soja', 'sesame', 'moutarde'], al_a_verifier/al_inconnu/refiltrer:true
- `carbonnade / Carbonnade flamande` : + al [], al_possibles ['gluten', 'moutarde', 'sulfites', 'celeri'], al_a_verifier/al_inconnu/refiltrer:true
- `vol_au_vent / Vol-au-vent maison` : + al [], al_possibles ['gluten', 'lait', 'oeufs', 'celeri'], al_a_verifier/al_inconnu/refiltrer:true
- `vol_au_vent / Vol-au-vent maison, garniture seule` : + al [], al_possibles ['lait', 'oeufs', 'celeri'], al_a_verifier/al_inconnu/refiltrer:true
- `poulet_compote / Poulet rôti et compote` : + al [], al_possibles ['sulfites'], al_a_verifier/al_inconnu/refiltrer:true
- `poulet_compote / Poulet à la cocotte et compote` : + al [], al_possibles ['sulfites', 'celeri'], al_a_verifier/al_inconnu/refiltrer:true
- `boulets_liegeoise / Boulets sauce liégeoise maison` : + al [], al_possibles ['gluten', 'oeufs', 'lait', 'sulfites', 'celeri', 'moutarde'], al_a_verifier/al_inconnu/refiltrer:true
- `moules / Moules marinières` : + al ['mollusques'], al_possibles ['celeri', 'sulfites', 'lait', 'gluten'], al_a_verifier/al_inconnu/refiltrer:true
- `nuggets / Nuggets de poulet maison au four` : + al [], al_possibles ['gluten', 'oeufs', 'lait', 'soja'], al_a_verifier/al_inconnu/refiltrer:true
- `nuggets / Nuggets de poulet maison au air fryer` : + al [], al_possibles ['gluten', 'oeufs', 'lait', 'soja'], al_a_verifier/al_inconnu/refiltrer:true
- `nuggets / Nuggets de poulet maison à la poêle` : + al [], al_possibles ['gluten', 'oeufs', 'lait', 'soja'], al_a_verifier/al_inconnu/refiltrer:true

### prix.json (3)

- `prix_inconnus` : + liste des 45 ingrédients sans prix : ['abricots', 'cassis', 'coings', 'framboises', 'fruits de la passion', 'goyaves', 'groseilles', 'kakis', 'litchis', 'mirabelles', 'mûres', 'nectarines', 'papaye', 'pastèque', 'pamplemousses', 'raisins noirs', 'rhubarbe', 'fruits rouges mélangés', 'zeste d’orange', 'zeste de citron', 'zeste de citron vert', 'jus de grenade', 'compote de poires', 'compote de coings', 'compote d’ananas', 'cottage cheese', 'fromage blanc 0 %', 'fromage frais nature', 'tofu soyeux', 'farine d’avoine', 'poudre d’amandes', 'poudre de noisettes', 'purée de noisettes', 'purée de châtaignes', 'lait de coco léger', 'lait d’amande', 'lait d’avoine', 'graines de chia', 'noix de coco râpée', 'chocolat noir à 85 %', 'matcha', 'agar-agar', 'cardamome', 'huile de colza', 'eau de fleur d’oranger']
- `affichage_prix_inconnu` : + texte « prix inconnu » + règle budget (jamais 0 €, total = minimum partiel)
- `legende.prix_inconnus` : + entrée de légende

### tout-fait.json (9)

- `sauce_tomate` : + verifie_etiquette/texte_etiquette, allergenes_produit al [] possibles ['celeri', 'gluten', 'lait', 'soja', 'moutarde'], delta ajoutés certains [] possibles ['celeri', 'gluten', 'lait', 'soja', 'moutarde'], conseil complété
- `bearnaise` : + verifie_etiquette/texte_etiquette, allergenes_produit al ['oeufs', 'lait'] possibles ['moutarde', 'sulfites', 'celeri', 'gluten', 'soja'], delta ajoutés certains [] possibles ['moutarde', 'celeri', 'gluten', 'soja'], conseil complété
- `mayonnaise` : + verifie_etiquette/texte_etiquette, allergenes_produit al ['oeufs', 'moutarde'] possibles ['sulfites', 'soja', 'gluten'], delta ajoutés certains [] possibles ['soja', 'gluten'], conseil complété
- `bechamel` : + verifie_etiquette/texte_etiquette, allergenes_produit al ['lait', 'gluten'] possibles ['celeri', 'moutarde', 'soja', 'oeufs'], delta ajoutés certains [] possibles ['celeri', 'moutarde', 'soja', 'oeufs'], conseil complété
- `mornay` : + verifie_etiquette/texte_etiquette, allergenes_produit al ['lait', 'gluten'] possibles ['celeri', 'moutarde', 'soja', 'oeufs'], delta ajoutés certains [] possibles ['celeri', 'moutarde', 'soja', 'oeufs'], conseil complété
- `champignons` : + verifie_etiquette/texte_etiquette, allergenes_produit al ['lait'] possibles ['gluten', 'celeri', 'soja', 'oeufs', 'moutarde'], delta ajoutés certains [] possibles ['gluten', 'celeri', 'soja', 'oeufs', 'moutarde'], conseil complété
- `pesto` : + verifie_etiquette/texte_etiquette, allergenes_produit al ['lait', 'fruits_a_coque'] possibles ['gluten', 'soja', 'oeufs', 'arachides'], delta ajoutés certains [] possibles ['gluten', 'soja', 'oeufs', 'arachides'], conseil complété
- `pate_brisee_tarte` : + verifie_etiquette/texte_etiquette, allergenes_produit al ['gluten'] possibles ['lait', 'oeufs', 'soja'], delta ajoutés certains [] possibles ['oeufs', 'soja'], conseil complété
- `pate_brisee_quiche` : + verifie_etiquette/texte_etiquette, allergenes_produit al ['gluten'] possibles ['lait', 'oeufs', 'soja'], delta ajoutés certains [] possibles ['oeufs', 'soja'], conseil complété
