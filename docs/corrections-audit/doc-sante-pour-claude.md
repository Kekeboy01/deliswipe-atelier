# Santé / vérificateur / tags maladies — instructions pour Claude (audit 17/12/2026)

Claude, partie santé des corrections d'audit. Rien n'a été poussé, rien en
production. Les scripts ci-dessous sont prêts à copier dans `tools/` du dépôt
atelier, à relire, puis à lancer sur le **catalogue complet** (ici, seul
l'échantillon `recettes-app.json` de 30 recettes était accessible).

Règles inchangées : numéro = position, jamais retirer/déplacer/réordonner,
quarantaine si retrait, avertissement allergènes **non affaibli** (l'app fait
attention mais n'est pas infaillible, vérification des étiquettes par
l'utilisateur prime), aucune promesse médicale, aucun tag ne vaut avis médical.

## 1. Scripts compactés : ne pas modifier les copies atelier

Vérifié sur les fichiers audités : `js/health.js` (37 841 octets, **0 saut de
ligne**) et `js/health-templates.js` (25 696 octets, **0 saut de ligne**) sont
compactés sur une ligne. Le LISEZ-MOI de l'atelier dit que les scripts
compactés sont intouchés et que tout changement y est ignoré à la reprise.
**Je ne les ai donc pas modifiés.** Toutes les corrections JS ci-dessous sont
à faire dans tes sources lisibles (celles qui génèrent ces deux fichiers),
avec les identifiants exacts relevés dans le compacté pour que tu retrouves
chaque endroit. Vérifie les noms de fichiers sources dans le code principal ;
côté atelier, le compacté expose :

- `window.SRHealthData` (templates) : `{version, checked, verification,
  sources, templates, info}` ; `checked = "2026-11-26"`,
  `verification = "Recherche documentaire sur sources officielles et études
  scientifiques (26-27/11/2026). Relecture par un professionnel de santé
  recommandée."` ; chaque template `templates.<id> = {label, sources[],
  note, evidence?, cook?, foods: [[aliment, statut, pourquoi, fréquence?]]}`.
- `window.SRHealth` (logique + UI) : `CONDITIONS` (21 conditions),
  `TEMPLATES`, `STATUSES = [UNKNOWN, TOLERATED, FAVOR, LIMIT, AVOID,
  STRICT_EXCLUSION]`, `ORIGINS`, `TEMPLATE_STATES = [VERIFIED_TEMPLATE,
  REVIEW_TEMPLATE, MANUAL_ONLY]`, `STATUS_LABEL`, `COOK_SWAPS`,
  `recipeFoods`, `matches`, `decide`, `applyPool`, `strictHit`,
  `loadTemplate`, `templateMissing`, `gentleCount`, `applyGentle`,
  `suggestionOf`, `cookAdapt`, `cookActive`, `ensure`, `ruleOf`, etc.
- Raccords app : `allergyHit` (sauvegardé en `allergyHit0h`, remplacé par
  `ancien || SRHealth.strictHit(recette, santé)`), `phasePool`
  (`phasePool0h` + `applyPool`), `swipe` (`swipe0h` + avertissement
  `warningBeforeSelection`), `adaptAll` (`adaptAll0h` + `cookAdapt`).

## 2. Ce qui est livré ici

| Fichier | Rôle |
|---|---|
| `tools/corriger_catalogue.py` | Correction en copie : nutrition recalculée, tags régime + santé multi-tags recalculés, `méta.sante`, prix inconnu, copie ingrédients corrigée proposée. Dry-run par défaut. |
| `tools/verifier_catalogue.py` | Vérificateur étendu (remplace l'actuel) : base d'origine + allergènes, tags, diabète, méta, quantités, prix, photos slug, comptages par maladie, multi-maladies. |
| `tests/test_sante.py` | 19 tests unitaires (fail-closed, diabète, tags, aller-retour corriger→vérifier sur les 30 recettes-app). |
| `rapports-test/` | Rapports de test sur les 30 recettes-app + copies corrigées de démonstration. |

Les deux scripts sont autonomes (cœur santé dupliqué à l'identique dans
chacun, pour pouvoir copier un seul fichier dans `tools/`) ;
`tests/test_sante.py` vérifie que leurs constantes restent égales.

Ordre d'exécution demandé sur le catalogue complet :

```bash
python3 tools/verifier_catalogue.py --git origin/main --rapport rapport-avant.md --json rapport-avant.json
python3 tools/corriger_catalogue.py --rapport rapport-corrections.md --json rapport-corrections.json   # dry-run, relire
python3 tools/corriger_catalogue.py --apply --out data/recettes-corrige.json --ingredients-out data/ingredients-corrige.json --rapport rapport-corrections.md --json rapport-corrections.json
python3 tools/verifier_catalogue.py --catalogue data/recettes-corrige.json --ingredients data/ingredients-corrige.json --reference data/recettes.json --rapport rapport-apres.md --json rapport-apres.json
```

Puis relecture humaine du rapport (surtout `al_possibles`, quantités
absurdes, prix inconnus, comptages par maladie), remplacement des fichiers
seulement après feu vert de Jérémy, rien en production sans ses tests.

## 3. Tags maladies / régimes : règles et seuils (multi-tags)

Demande de Jérémy (17/12, 09:11) : ajouter les # selon les maladies, un plat
peut correspondre à plusieurs maladies. Implémenté ainsi : le champ 3
(tags) reçoit **tous** les tags dont les critères stricts ingrédients /
nutrition / allergènes sont remplis, et seulement ceux-là. **Fail-closed :
inconnu = pas de tag.** Un tag présent mais faux est retiré par
`corriger_catalogue.py` et signalé en **ERREUR** par le vérificateur.
Affichage conseillé : hashtag + libellé encadré, ex. `#diabete` =
« compatible avec les repères diabète de l'app », jamais « bon pour les
diabétiques », jamais de promesse.

Tags émis, dans l'ordre canonique : `vegetarien, vegan, leger` (régime),
puis `diabete, prediabete, sans-gluten, coeliaque, sans-lactose, grossesse,
hta, cholesterol, reflux, crohn, rch, sii, goutte, ulcere, dyspepsie,
endometriose` (santé). Pas de tag pour `irc` (sel/protéines selon stade,
individuel), `allergie_alim` (par allergène, voir `méta.sante.allergenes`),
`intol_fructose` / `intol_autre` (diagnostic individuel), `mici_autre`
(couvert par `crohn`/`rch`), `diabete_1`/`diabete_2` (couverts par
`diabete` + `prediabete` émis ensemble).

| Tag | Critère strict (tous requis) |
|---|---|
| `vegetarien` | Aucune viande/poisson/fruit de mer/gélatine/bouillon de viande ou poisson/sauce poisson, aucun allergène poissons/crustacés/mollusques, pas de placeholder. (Les 5 veloutés au saumon tagués vegetarien de l'échantillon sont retirés.) |
| `vegan` | `vegetarien` + aucun lait/œuf certain **ou possible**, ni miel/gélatine, ni incertain vegan (bouillon de légumes, falafels, lait végétal générique…), aucun allergène inconnu. |
| `leger` | Kcal/portion recalculées ≤ seuil par type : plat 450, petit_dejeuner 400, entree/dessert/collation 200, boisson 100, accompagnement 250 ; pas de leger pour sauce/brique/base. 450 ≈ plat classique ~650 allégé de 30 % (moteur alléger existant). L'audit trouvait des leger à 481–692 kcal : retirés. |
| `diabete`, `prediabete` | Glucides/portion ≤ seuil par type (table §4) **et** aucun produit sucrant ni jus de fruit (citron autorisé), aucun édulcorant, chocolat noir 85 % ≤ 20 g/portion, fruits secs ≤ 15 g/portion au total, pas d'alcool, nutrition calculable, pas de placeholder. |
| `sans-gluten` | Aucun allergène gluten certain, **possible** (transformés/traces) ou inconnu ; pas de placeholder. |
| `coeliaque` | `sans-gluten` **plus** aucun transformé à risque de contamination (bouillons, charcuteries, sauces toutes prêtes, falafels, ketchup, mayonnaise, pesto, choucroute, cornichons, kimchi, pâte de curry) ni avoine sous aucune forme. Distinct de `sans-gluten`, les deux tags sont émis quand coeliaque passe. |
| `sans-lactose` | Aucun allergène lait certain, possible ou inconnu. Signifie « sans ingrédient laitier déclaré » ; l'intolérance au lactose individuelle reste gérée par le profil `intol_lactose`. |
| `grossesse` | Aucun alcool (vin blanc/rouge, bière brune, champagne, **cidre, rhum** — absents du template actuel), aucun aliment AVOID du template grossesse (roquefort, reblochon, gruyère/emmental râpés industriels, saumon fumé, jambon cru, chorizo, jambon blanc, tofu ferme + tofu soyeux/edamame), ni poisson LIMIT du template (thon, dorade, bar, crevettes) : tag strict « ni à éviter ni à limiter ». |
| `hta` | Aucun aliment LIMIT du template hypertension élargi : sel, bouillons, sauce soja/poisson/nuoc-mâm, ketchup, moutarde, olives, câpres, cornichons, kimchi, miso, toutes charcuteries, tous fromages, pains/tortillas. Pas de sodium dans `ingredients.json` (n = kcal/P/G/L) : critère ingrédients seulement, à dire dans l'UI. |
| `cholesterol` | Template cholestérol élargi : beurre, crèmes, lait de coco, charcuteries, fromages, viandes rouges. Œufs non exclus (silence du template, à confirmer). |
| `reflux` | Template reflux élargi : tomate sous toutes formes, agrumes/jus, vinaigres, chocolat, piment/curry, charcuteries grasses du template, crème fraîche, beurre, pâte à pizza, alcool. |
| `crohn`, `rch` | Aucun aliment LIMIT du template MICI (légumineuses, crudités du template, avoine). Repère « poussée » du template actuel : l'UI doit le dire, la rémission est individuelle. |
| `sii` | Template SII/FODMAP élargi : oignon/ail/échalote/poireaux, champignons, avocat, légumineuses, pommes/poires/cerises, miel, laitages du template, pains/pâtes de blé, jus, fruits secs. |
| `goutte` | Template goutte élargi : alcool, jus, viandes rouges, charcuteries, anchois/thon/saumon/truite/cabillaud/filets de poisson. |
| `ulcere`, `dyspepsie` | Templates respectifs élargis (alcool, agrumes, vinaigres, piment/curry ; + charcuteries/crème/légumineuses pour dyspepsie). |
| `endometriose` | **Encadré, preuve limitée** (§7) : aucun AVOID du template élargi (viande rouge, charcuterie, beurre/crèmes, sucres, alcool, huile de tournesol) **et au moins 2 aliments FAVOR** du template. Jamais affiché seul sans l'encadrement. |

Comptages : les deux scripts affichent, par tag, critères OK / taguées /
fausses / manquantes, plus la liste **multi-maladies** (≥ 3 tags santé,
numéro + titre + tags). Sur les 30 recettes-app : les 30 sont
multi-maladies ; ex. n° 1 « Wrap poulet avocat » → diabete, prediabete,
sans-lactose, grossesse, cholesterol, crohn, rch, goutte, ulcere,
dyspepsie. `hta` et `sii` sont à 0/30 sur l'échantillon (tortillas, sel,
bouillons, oignon…) : critères volontairement stricts, à regarder sur le
catalogue complet avant d'assouplir quoi que ce soit.

## 4. Diabète : seuils glucides/portion

| Type | Seuil glucides/portion | Justification |
|---|---|---|
| plat | ≤ 60 g | Règle des lots diabète. |
| petit_dejeuner | ≤ 45 g | Règle des lots diabète. |
| entree | ≤ 25 g | Règle des lots diabète. |
| collation | ≤ 20 g **et** ≤ 200 kcal | Règle des lots diabète. |
| dessert | ≤ 30 g | **Nouveau, à valider** : un dessert est un extra après le repas, entre la collation (20 g) et le petit-déjeuner (45 g) ; 30 g laisse un dessert fruité/lacté sans sucre ajouté, exclut pâtisserie et glace sucrées. Ajustable : `--seuil-glucides dessert=25`. |
| boisson | ≤ 15 g | Composant, pas un repas ; les jus sont de toute façon exclus. |
| sauce / brique / base | ≤ 20 g | Composant servi en petite quantité. |
| accompagnement | ≤ 45 g | Féculent d'accompagnement d'un plat ≤ 60 g. |

Liste sucrée exclue (présente dans la table + génériques futurs) : sucre,
sucre roux/vanillé/glace, miel, sirop d'érable et tout `sirop*`, confiture,
lait concentré sucré, crème de marrons, chocolat / chocolat noir / chocolat
au lait, biscuits secs/à la cuillère/à l'avoine, spéculoos, nougat, jus
d'orange/de pomme/de grenade et tout `jus de…` sauf `jus de citron`,
compotes (sucre ajouté inconnu dans la table), édulcorants sous tout nom
(aspartame, stévia, sucralose, érythritol, xylitol, maltitol, sorbitol).
Tolérés sous plafond : chocolat noir à 85 % ≤ 20 g/portion, fruits secs
≤ 15 g/portion. Ketchup non exclu d'office (quantité faible, le seuil
glucides tranche) — à confirmer.

Côté app, le template diabète actuel ne contient que 7 aliments
(`sucre, sucre roux, sucre vanillé, miel, chocolat, chocolat noir` en LIMIT,
`jus d’orange` en AVOID pour diabete_2/prediabete, LIMIT pour diabete_1) et
**aucun seuil glucides**. À corriger dans la source : `decide()` /
`matches()` doivent appliquer seuils par `méta.type` + liste sucrée ci-dessus
(glucides = champ 9 recalculé, pas seulement enregistré), ou consommer les
tags/`méta.sante.tags_sante` générés par le script. Garder la note
hypoglycémie du template diabete_1 (« le sucre reste indispensable pour
corriger une hypoglycémie ») : le tag filtre les recettes proposées, il ne
supprime pas le sucre de la vie de la personne.

## 5. Allergènes fail-closed (gravité 1)

Constats vérifiés dans `ingredients.json` (448 ingrédients) : 14 sans champ
`al` (bœuf émincé, dinde émincée, haricots rouges, maïs, poulet émincé,
salade, champignons de Paris, muscade, pignons de pin, blanquette de veau,
lentilles corail, oignons rouges, olives noires, poireaux), lupin absent de
toute la table, `germes de soja` en `al: []` sans soja, `pignons de pin`
sans fruits à coque, `levure maltée` sans gluten, `lait végétal` générique
en `al: []` non fondé, transformés en `al: []` (bouillons, saucisses,
jambons, lardons, bacon, chorizo, merguez, falafels, ketchup, sauces,
choucroute, cornichons…) sans céleri/moutarde/sulfites possibles.

`corriger_catalogue.py --ingredients-out` propose, marqués
`al_source`/`al_possibles_source` pour relecture : corrections certaines
(germes de soja → soja, pignons de pin → fruits_a_coque, levure maltée →
gluten), `al: []` à valider pour les bruts, `al_possibles` pour ~45
transformés, `al_inconnu: true` pour `lait végétal`. **À trancher par toi /
Jérémy sur étiquettes** avant de figer `al_possibles` : ce sont des
possibles prudents, pas des certitudes.

Côté app (source lisible, pas le compacté) :

1. `recipeFoods()` ne lit que les noms exacts du champ 4 (+ `méta.allege.ings`)
   et marque `unresolved` pour les placeholders
   `["légumes", "protéine principale", "féculent", "fruits"]` — mais
   `matches()`/`decide()`/`strictHit()` **ignorent `unresolved`** : une
   recette placeholder passe les exclusions strictes. Corriger : si
   `unresolved` et profil strict actif (allergie, cœliaque, grossesse,
   STRICT_EXCLUSION), `decide()` renvoie `exclude` avec raison affichable.
2. Matching par nom exact seulement : ni titre, ni étapes, ni
   `méta.sauces`, ni composants `plat_type`, ni tout-fait. Étendre
   `recipeFoods()` (ou un nouvel extracteur) aux sauces citées, composants
   de substitution et produits tout-fait, avec la même règle fail-closed.
3. Allergènes : l'app doit lire `al` **et** `al_possibles` **et**
   `al_inconnu` de `ingredients.json` (ou `méta.sante` générée) : inconnu
   ou possible = exclu des profils stricts concernés, avec raison
   (« allergène inconnu pour X — vérifie l'étiquette »), jamais traité
   comme absent. Idem pour un ingrédient absent de la table.
4. Cœliaque généré depuis `al` : le template actuel ne liste que 11
   STRICT_EXCLUSION (pâtes, pain, pain de mie, farine, semoule, tortillas,
   pâte à pizza, feuilles de lasagne, chapelure, sauce soja, bière brune)
   + 4 UNKNOWN (avoine, flocons d'avoine, bouillon de légumes, bouillon de
   volaille), alors que **51 ingrédients portent `gluten` dans `al`**.
   Générer la liste du template depuis `ingredients.json` (`al` contient
   gluten → STRICT_EXCLUSION), plus la liste contamination du tag
   `coeliaque` (§3) en UNKNOWN/exclusion stricte selon choix Jérémy.
5. Prix : 45 ingrédients sans prix (fruits régime/diabète surtout). Si
   absent = 0 €, le budget est sous-estimé en silence. Afficher « prix
   inconnu » et exclure ces recettes des filtres budget stricts ou les
   marquer ; `méta.sante.prix_inconnu` les liste par recette.
6. Nutrition absente (`n`) : haricots rouges, maïs, salade. À compléter ;
   en attendant, nutrition non calculable = pas de tag leger/diabete
   (déjà le comportement des scripts).

## 6. « Appliquer d'un coup » : appliquer tout, afficher le non-appliqué

Bug vérifié par simulation Node sur les compactés (profil vierge,
`addCondition` + `loadTemplate` + `gentleCount`/`applyGentle`) : le bouton
`data-hfavall` (« 🌿 Appliquer d’un coup ») ne compte/applique que FAVOR et
LIMIT (et AVOID **avec fréquence**). La fonction interne de classement
(`b` dans le compacté) renvoie `less` pour `LIMIT`, ou pour `AVOID` seulement
si `freq` est un entier ; sinon `null` = ignoré en silence. Résultats :

- grossesse : 29 aliments chargés, appliqués 11 FAVOR + 5 LIMIT,
  **13 AVOID laissés en UNKNOWN** (dont les 4 alcools) ;
- coeliaque : 15 chargés, **0 appliqué** (11 STRICT_EXCLUSION + 4 UNKNOWN) ;
- diabete_2 : 6 LIMIT appliqués, `jus d’orange` AVOID laissé en UNKNOWN ;
- endometriose : 44 FAVOR + 27 AVOID appliqués (les AVOID ont une
  fréquence 1–2, donc ils passent).

Corrections demandées dans la source (`gentleCount`, `applyGentle`, rendu du
bouton `data-hfavall`, toast du gestionnaire `hfavall`) :

1. Classer aussi `AVOID` sans fréquence et `STRICT_EXCLUSION` : soit les
   appliquer (grossesse/alcool et cœliaque : oui, en exclusion stricte,
   §8), soit les compter et les afficher comme non appliqués avec la raison
   et un bouton pour les appliquer. Jamais de silence.
2. Le bouton affiche les comptes complets avant clic, ex. « Appliquer :
   11 à favoriser, 5 à limiter, 13 à exclure strictement » ; après clic, le
   toast et le panneau listent ce qui reste en « À vérifier pour moi »
   (UNKNOWN) et pourquoi.
3. `loadTemplate()` renvoie `skipped` (aliments absents de la table des
   ingrédients) : l'afficher aussi (« X aliments du repère ne sont pas
   encore dans la base ») au lieu de le perdre.
4. Même discipline pour `data-htpl` (« Ajouter ces N aliments à vérifier ») :
   dire combien sont déjà dans la liste, combien arrivent en UNKNOWN.

## 7. Endométriose : encadrer « anti-inflammatoire », niveau de preuve

Le template est déjà honnête : `evidence: "limité"`, note citant la HAS
(2017, données insuffisantes pour recommander un régime, aucune alimentation
ne soigne), panneau affichant « Niveau de preuve : limité » et sous-titre de
condition « Recommandations générales disponibles (niveau de preuve
limité) ». **Garder tout cela.** Ce qui manque, c'est l'encadrement là où
l'utilisateur agit :

- interrupteur `data-hcook` : « Adapter mes recettes (cuisine
  anti-inflammatoire) » → « Adapter mes recettes (repères type
  méditerranéen, dits anti-inflammatoires — niveau de preuve limité, ce
  n'est pas un traitement) » ;
- toast d'activation : « Recettes adaptées (cuisine anti-inflammatoire) » →
  même encadrement court ;
- bandeau recette `méta.inflam` : « Version cuisine anti-inflammatoire » →
  « Version adaptée (repères anti-inflammatoires, preuve limitée) » ;
- tag `endometriose` (§3) : affiché seulement avec l'encadrement
  « repères endométriose (preuve limitée) », jamais en hashtag seul dans un
  contexte qui promettrait un effet.
- Les AVOID endométriose gardent leur fréquence 1–2×/semaine (downrank,
  pas exclusion stricte) : conforme à la note du template, ne pas durcir.

## 8. Grossesse / alcool : exclusion stricte

Dans le template grossesse, l'alcool (vin blanc, vin rouge, bière brune,
champagne) et les autres AVOID sont en `AVOID`, que `decide()` ne fait que
rétrograder (poids 0,15) : la recette reste proposable. Et §6 montre qu'ils
ne sont même pas appliqués par « Appliquer d'un coup ». Corrections :

1. Template grossesse : passer les AVOID en `STRICT_EXCLUSION`, ajouter
   `cidre` et `rhum` (alcools présents dans la table, absents du template).
   Si Jérémy préfère un choix éclairé plutôt que strict pour certains
   aliments (ex. jambon blanc), l'afficher comme choix explicite dans l'UI,
   pas comme rétrogradation silencieuse. L'alcool, lui, reste strict :
   la note du template dit « pas d'alcool, même dans un plat cuisiné ».
2. `decide()` : STRICT_EXCLUSION = `exclude` (déjà le cas) ; vérifier que
   `applyPool`/`swipe`/`phasePool` ne réintroduisent pas une recette exclue.
3. Tag `grossesse` (§3) cohérent avec ce template durci.

## 9. « Vérifié » → « sourcé, non relu médicalement »

Aujourd'hui, tout template présent devient `VERIFIED_TEMPLATE`
(`templateStatus: template ? "VERIFIED_TEMPLATE" : "MANUAL_ONLY"` dans la
construction de `CONDITIONS`, et `TEMPLATES[id].status = "VERIFIED_TEMPLATE"`
pour chaque template), alors que `SRHealthData.verification` dit elle-même
« Relecture par un professionnel de santé recommandée ». Renommer
l'affichage, sans casser les profils déjà stockés :

- sous-titre condition : « Recommandations générales disponibles (sources
  officielles) » → « Repères sourcés (sources officielles), non relus
  médicalement » ;
- panneau sources : « Sources (vérifiées le …) » → « Sources consultées
  le … — sourcées, non relues médicalement » ; garder la phrase
  `verification` affichée en dessous ;
- « Profil en cours de vérification : pas encore proposé »
  (`REVIEW_TEMPLATE`) → « Repères en cours de préparation : pas encore
  proposés » ;
- interne : ajouter un statut explicite dans les données templates
  (ex. `status: "SOURCED_NOT_MEDICALLY_REVIEWED"`) au lieu de déduire
  « vérifié » de la simple présence, migrer `VERIFIED_TEMPLATE` stocké vers
  ce statut à la lecture, et renommer la raison `REVIEW:profil_non_verifie`
  de `loadTemplate()`. `MANUAL_ONLY` (allergie_alim, intol_fructose,
  intol_autre, irc) reste affiché comme « pas de liste préétablie ».

## 10. Substitutions : refiltrer chaque option

Risque actuel : une substitution peut réintroduire un allergène ou un
aliment exclu. `cookAdapt()` (COOK_SWAPS beurre→huile d'olive, etc.)
vérifie seulement que la cible n'est pas en STRICT_EXCLUSION/AVOID dans les
règles de la personne ; il ne regarde ni `al`/`al_possibles`, ni grossesse,
ni diabète, ni les tags. Les groupes `data/substitutions.json`
(`groupes.<nom>.options[]`, `méta.plat_type.places[]`) et le tout-fait
(`data/tout-fait.json`) n'ont aucun garde-fou santé, et le tout-fait n'a pas
la règle « vérifie l'étiquette » dans l'UI (ex. pâte brisée au beurre = lait
non signalé ; nos `al_possibles` la couvrent côté données).

Demandé, pour **chaque** voie de substitution (composants, ⇄ ingrédient de
la fiche recette, COOK_SWAPS, tout-fait) :

1. Refiltrer chaque option proposée par le même chemin que les recettes :
   `allergyHit` + `strictHit` + `decide()` + allergènes
   certains/possibles/inconnus (§5). Option incompatible = masquée ou
   désactivée avec la raison, jamais proposée en silence.
2. Après substitution acceptée : recalculer nutrition, prix, tags
   régime/santé et `méta.sante` de la recette résultante, et réafficher
   l'avertissement allergènes.
3. Tout-fait : afficher « vérifie l'étiquette » + delta allergènes
   (ce que le produit tout fait ajoute par rapport au fait maison).

## 11. Vérificateur étendu : ce qu'il contrôle en plus

Base d'origine conservée (structure 12 champs, numéros/référence, champs,
ingrédients connus, nutrition, doublons de titre, sauces, substitutions,
quarantaine). Ajouts : `al` obligatoire/codes UE14/corrections
certaines/générique/lupin dans la table ; tags régime/santé présents mais
faux en ERREUR (avec raisons) ; placeholder en ERREUR ; méta
source/type/statut (absent = avertissement, type inconnu = erreur) ;
quantités absurdes par portion (ex. houmous/falafels/thon/œufs > 100 g,
fromage > 60 g, viande > 220 g, générique > 300 g hors bouillons) en
avertissement, jamais corrigées d'office ; prix absent par ingrédient et par
recette ; diabète via les tags (seuils + sucrants) ; photos par slug
(collisions à 70 caractères en ERREUR, slug > 70 en avertissement, index
optionnel `--photos-index` pour absentes/orphelines — exporte les slugs OVH
`photos_plats` pour la recherche photo de Jérémy) ; comptages par maladie et
liste multi-maladies dans le rapport et le JSON. `--strict-tags` avertit en
plus des tags mérités absents (sinon seulement comptés, pour ne pas noyer le
rapport legacy).

Résultat sur l'échantillon 30 recettes-app, avant correction : **47 erreurs**
(19 nutrition wraps/burritos, 11 tags faux = 5 vegetarien + 6 leger,
17 allergènes de table) et 156 avertissements (60 méta, 45 prix,
44 allergènes possibles, 4 quantités, 3 nutrition absente). Après
`corriger_catalogue.py --apply` sur copie + ingrédients corrigés :
**0 erreur**, 112 avertissements restants (méta absente des 20 wraps, prix,
quantités, nutrition absente) — voir `rapports-test/`.

## 12. Décisions à valider (Jérémy / Claude)

1. Seuils nouveaux : dessert diabète 30 g, boisson 15 g, sauce/brique/base
   20 g, accompagnement 45 g ; leger plat 450 kcal et seuils par type.
2. Tag `grossesse` strict (poissons LIMIT exclus, tofu/soja exclu comme le
   template, sauce soja tolérée comme le template) et durcissement
   AVOID → STRICT_EXCLUSION dans le template (§8).
3. `al_possibles` des transformés et `al: []` à valider : liste proposée
   dans le rapport de correction, à trancher sur étiquettes.
4. Nom des tags avec tiret (`sans-gluten`, `sans-lactose`) vs convention
   actuelle sans tiret : vérifier qu'aucun filtre existant ne casse.
5. `méta.sante` sur toutes les recettes (défaut `--meta-sante tout`) vs
   seulement signalées (`--meta-sante signale`) : poids du catalogue.
6. `hta`/`sii` très stricts (0/30 sur l'échantillon) : regarder les
   comptages catalogue complet avant tout assouplissement.
7. Quantités absurdes : corriger les recettes concernées à la main
   (protéine principale 600 g systématique des wraps), le script ne touche
   pas aux quantités.

## 13. Tests à lancer de ton côté

```bash
python3 -m py_compile tools/corriger_catalogue.py tools/verifier_catalogue.py
python3 tests/test_sante.py -v   # 19 tests, chemins à adapter si copié ailleurs
```

Plus, sur le catalogue complet : vérificateur avant/après (§2), contrôle que
le nombre de lignes et les titres par numéro sont inchangés, échantillon
manuel de recettes multi-maladies et de tags retirés, et simulation profil
grossesse/cœliaque/diabète dans l'app après corrections §5–§9 (le bouton
« Appliquer d'un coup » doit appliquer ou afficher tout ce qu'il n'applique
pas).
