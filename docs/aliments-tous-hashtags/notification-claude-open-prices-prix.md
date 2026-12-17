# Notification à Claude — prix Open Prices : séparer relevé, repère et inconnu (2026-12-17)

Demandé par Jérémy : les prix DeliSwipe viennent du programme de recherche
de prix **Open Prices / Open Food Facts** ; **rien inventer** ; notifier
Claude des adaptations à apporter à ce programme (le « veilleur ») et
vérifier l'état réel avant tout nouvel affichage ou comblement.

**Aucun prix nouveau n'est proposé dans ce document.** Aucun prix `r` ou
inconnu n'est comblé ici, aucun prix bio n'est estimé. Rien en production :
à Claude de localiser le veilleur, d'appliquer ou d'adapter cette
spécification, de relancer en dry-run, puis feu vert de Jérémy.

## 1. État vérifié le 2026-12-17 (données locales)

Sources relues : `data/prix.json` version **6.16.0**, date **2026-12-09**,
unité « € par kg (ou par litre), prix moyen indicatif », source déclarée
« Open Prices / Open Food Facts (ODbL), veilleur DeliSwipe du 09/12/2026 ;
repères estimés quand le prix manque ou sort de la fourchette plausible » ;
et `data/aliments-tous.json` (448 aliments, profil
`generique_supermarche_be_fr`, champs `prix_bio_*` séparés).

| État | Nombre | Part des 448 | Signification actuelle |
|---|---:|---:|---|
| `s: "v"` veilleur | **166** | 37,1 % | médiane Open Prices déclarée, `n` relevés |
| `s: "r"` repère estimé | **237** | 52,9 % | estimation, `n: 0` — **pas un relevé** |
| prix inconnu | **45** | 10,0 % | listés dans `prix_inconnus`, affichés « prix inconnu », jamais 0 € |
| total avec valeur | **403** | 90,0 % | 166 + 237 |

Contrôles effectués :

- Cohérence `prix.json` ↔ `aliments-tous.json` : **zéro écart** sur les
  403 valeurs (`k`/`prix_eur_kg`, `s`/`prix_source`, `n`/`prix_releves`),
  les 45 inconnus correspondent un pour un, aucune clé orpheline.
- Les 237 `r` ont tous `n: 0`. Les 166 `v` ont `n` de 3 à 498,
  **médiane `n` = 27** ; **36 `v` ont `n < 10`** (21,7 % des `v`),
  11 ont `n < 5`, 23 ont `n ≥ 100`. Un `v` à `n = 3` n'a pas la même
  solidité qu'un `v` à `n = 498` : `n` doit rester visible et un seuil
  de confiance doit être défini (voir §5).
- Deux paires d'alias partagent exactement la même médiane et le même
  `n` : `banane`/`bananes` (1,99 €, n = 303) et `citron`/`citrons`
  (3,87 €, n = 100). C'est cohérent si le veilleur mappe les deux noms
  sur la même requête, mais alors ce sont **164 requêtes distinctes au
  plus**, pas 166 relevés indépendants : le rapport du veilleur doit le
  dire au lieu de gonfler la couverture.
- **Aucun prix bio sourcé** : les 448 `prix_bio_eur_kg` sont `null`,
  `prix_bio_inconnu: true`. L'option bio reste donc « prix bio inconnu »
  partout tant qu'un relevé bio séparé n'existe pas (voir
  `niveaux-allergenes-prix-profil.md`).
- Le fichier actuel ne conserve, par prix, que `k`, `s`, `n` : **ni dates
  des relevés, ni pays, ni magasins, ni dispersion, ni requête utilisée**
  (catégorie/produit, labels, fenêtre). Impossible donc de vérifier après
  coup qu'un `v` est bien générique BE/FR non bio, récent et homogène.
  C'est le principal manque à corriger dans le veilleur.
- Côté dépôt `Kekeboy01/deliswipe-atelier` : dans `tools/`, seul
  `verifier_catalogue.py` a été vu, et une recherche de code
  « veilleur »/« prix » n'a rien retourné de concluant (recherche
  incomplète, scripts moteur compactés non lus). **On ne peut donc pas
  affirmer que le veilleur est absent du dépôt** : il peut vivre hors
  dépôt ou dans le code compacté. Première tâche de Claude : dire où il
  vit, quelle requête exacte il envoie à Open Prices, et verser ce
  programme (ou sa spécification exécutable) dans `tools/` en clair,
  hors moteur, pour qu'il soit relisible et testable. Sans cela, aucun
  `v` n'est auditable.

## 2. Règle d'or : trois états, jamais fusionnés

Même discipline que les niveaux allergènes : chaque état a son champ, son
affichage et son usage budget. Aucun état ne « complète » l'autre en
silence.

| État | Champ | Affichage utilisateur | Usage budget |
|---|---|---|---|
| **Relevé** (`v`) | `s: "v"`, `n ≥ seuil` | « prix indicatif relevé (Open Prices, médiane de n prix, BE/FR, dates) » | compté, avec `n` et dates consultables |
| **Repère estimé** (`r`) | `s: "r"`, `n: 0` | « repère estimé, pas un prix relevé » — jamais « prix Open Prices », jamais présenté comme relevé, dans l'app, les exports, la com ou Daily | compté seulement si l'utilisateur voit que le total contient des estimations (part estimée affichée) ; exclu d'un filtre « prix relevés uniquement » |
| **Inconnu** | absent de `prix`, présent dans `prix_inconnus` / `prix_inconnu: true`, valeur `null` | « prix inconnu », jamais 0 € | total = minimum partiel « dès X € (prix inconnu pour : …) » + couverture ; exclu des filtres budget stricts |

Conséquences pour le veilleur et l'app :

- Un `r` ne devient `v` que par un relevé Open Prices qui passe les
  seuils du §5 ; un `v` qui ne passe plus les seuils (trop vieux, trop
  peu de relevés, dispersion anormale) **redescend** en « relevé
  insuffisant » puis inconnu ou `r` explicite — jamais maintenu en `v`
  par inertie, jamais remplacé en silence par l'ancien chiffre.
- Chaque `r` conservé doit porter sa provenance : qui l'a estimé, quand,
  sur quelle base (ancien relevé ? prix d'un aliment proche ? ordre de
  grandeur ?). Un `r` sans provenance documentée s'affiche « repère
  estimé non sourcé ». Le veilleur ne doit **jamais** fabriquer un `r`
  automatiquement (moyenne de catégorie parente, prix d'un autre pays,
  conversion d'un produit préparé…) sans le marquer `r` avec sa méthode.
- Le total prix d'une recette affiche sa composition : par exemple
  « ≈ 6,40 € indicatif — 5 ingrédients relevés, 2 repères estimés,
  1 prix inconnu ». Un total 100 % `r` ne doit pas ressembler à un total
  relevé.

## 3. Deux profils, deux relevés séparés : générique BE/FR vs bio

Profil de référence inchangé : **produit générique de supermarché
Belgique/France, brut nature sauf indication, pas bio certifié**
(`prix_profil: generique_supermarche_be_fr`). Le bio est un profil
séparé (`prix_bio_*`), relevé séparément, jamais mélangé : un prix bio
n'alimente jamais `prix_eur_kg` générique, et inversement. L'exemple de
Jérémy (bœuf générique ~10 €/kg vs bœuf bio ~25 €/kg) est un ordre de
grandeur, pas un relevé : ne pas l'inscrire dans la table.

Adaptation du veilleur, côté Open Prices :

- Open Prices distingue les prix **par produit** (`type: PRODUCT`,
  `product_code` = code-barres, produit Open Food Facts joint avec
  `categories_tags`, `labels_tags`, quantité) et les prix **par
  catégorie** (`type: CATEGORY`, `category_tag`, `labels_tags`,
  `origins_tags`, `price_per` = `KILOGRAM`/`LITER`/`UNIT`) — ce second
  type est celui des produits sans code-barres (vrac, fruits/légumes),
  prix déjà au kg ou au litre. Pour un ingrédient générique DeliSwipe,
  préférer les prix `CATEGORY` au kg/litre ; n'utiliser les prix
  `PRODUCT` qu'avec conversion par la quantité du produit
  (`product_quantity` + unité) et contrôle de catégorie, sinon écarter.
- **Filtre bio par les labels** : un relevé est « bio » si ses labels
  contiennent un label bio de la taxonomie Open Food Facts — au minimum
  `en:organic`, ses enfants (dont `en:eu-organic`) et
  `fr:ab-agriculture-biologique` ; résoudre la liste complète via la
  taxonomie des labels (enfants de `en:organic`) plutôt que coder un seul
  tag en dur, et journaliser la liste utilisée à chaque run. Pour un prix
  `CATEGORY`, les labels sont ceux du prix (`labels_tags`) ; pour un prix
  `PRODUCT`, ceux du produit joint (`product.labels_tags`).
- **Générique = aucun label bio** sur le relevé. Attention, piège connu :
  l'absence de label n'est pas une preuve « non bio » si la fiche produit
  est incomplète. Le rapport du veilleur doit donc distinguer, par
  aliment : relevés bio confirmés (label présent), relevés sans label
  bio, et part de fiches produit sans aucun label (statut incertain).
  Décision à valider par Claude/Jérémy : par défaut, générique = sans
  label bio, mais si la part incertaine domine, marquer la confiance
  « faible » plutôt qu'affirmer « non bio ». Le bio, lui, exige toujours
  un label positif : jamais déduit d'un prix élevé ou d'un nom de marque.
- Même logique pour les autres écarts de profil qui faussent un prix
  générique : forme (frais / surgelé / conserve / sec), préparé vs brut
  (ex. « tomates » ≠ sauce tomate, « poulet » ≠ nuggets), AOP/premium si
  le mapping les laisse entrer. Le mapping par aliment (§4) doit exclure
  explicitement ces catégories voisines, et la dispersion (§5) sert
  d'alarme quand un mélange a quand même eu lieu.

## 4. Mapping aliment → requête Open Prices, versionné et relisible

Le veilleur doit s'appuyer sur une table de correspondance explicite,
versionnée dans le dépôt (pas enfouie dans le code), une ligne par
aliment DeliSwipe (448 lignes, alias regroupés) :

- `category_tag` Open Food Facts visé (et catégories exclues), ou liste
  de `product_code` si le relevé passe par produits ;
- forme attendue (frais/sec/conserve/surgelé, brut/préparé) et
  `price_per` attendu (`KILOGRAM`, `LITER`, ou `UNIT` avec poids unitaire
  sourcé pour convertir — jamais un poids inventé) ;
- profil(s) à relever : générique, bio, ou les deux ;
- alias DeliSwipe couverts par la même requête (ex. `banane`/`bananes`),
  pour que la couverture compte les requêtes, pas les alias.

Sans mapping validé pour un aliment, le veilleur ne relève rien pour lui :
il reste `r` ou inconnu, et le rapport dit « pas de mapping ». Aucune
requête par mot-clé libre non relue : un nom proche n'est pas le même
aliment (ex. « lait de coco » ≠ « lait », « chocolat noir à 85 % » ≠
« chocolat »).

## 5. Filtres, fenêtre, seuils : ce qu'un `v` doit prouver

Filtres systématiques sur `GET /api/v1/prices` (ou équivalent du
programme actuel) :

- `currency=EUR` ; pays du magasin Belgique ou France
  (`location.osm_address_country_code` = `BE`/`FR` ; le filtre par code
  pays existe côté API) — calculer **BE, FR et BE+FR séparément** et
  journaliser les trois, ne publier le BE+FR que si l'écart BE/FR est
  documenté ; un prix d'un autre pays n'entre jamais dans le profil
  BE/FR, même « pour compléter » ;
- `duplicate_of__isnull=true` (écarter les doublons marqués par Open
  Prices) ;
- promotions écartées du prix générique : `price_is_discounted=false`,
  ou utiliser `price_without_discount` quand il est renseigné — jamais
  mélanger prix promo et prix rayon dans la même médiane sans le dire ;
- dates : fenêtre glissante par défaut **12 mois**, resserrée à
  **6 mois** si `n` suffit ; si `n` insuffisant, élargir par paliers
  (6 → 12 → 24 mois) en marquant l'ancienneté, jamais en silence. Pour
  les fruits/légumes de saison (une bonne part des 45 inconnus),
  comparer à saison comparable ou signaler « hors saison » plutôt que
  moyenner l'année entière sans le dire ;
- aberrations : écarter et compter les prix hors fourchette plausible par
  aliment (le fichier actuel mentionne déjà une « fourchette plausible »
  sans la documenter : la publier par aliment ou par famille). Open
  Prices signale de son côté des outliers (prix > 3× ou < 1/3 de la
  médiane du groupe produit/catégorie + pays + `price_per` + devise,
  groupes d'au moins 3) : reprendre au minimum cette règle, après
  regroupement par aliment + profil + pays.

Statistiques à conserver par aliment et par profil (en plus de `k`/`s`/`n`
actuels, sans casser les consommateurs existants) :

- `n` brut, `n` retenu après filtres, nombre de magasins distincts,
  nombre de produits distincts (si `PRODUCT`), répartition BE/FR ;
- date min, date max et date médiane des relevés retenus, date du run ;
- médiane €/kg (ou €/L), quartiles Q1/Q3 (ou p10/p90) : la dispersion
  fait partie du résultat, pas seulement la médiane ;
- compteurs d'exclusion : doublons, promos, outliers, hors pays, hors
  fenêtre, quantité produit manquante, label bio (pour le générique) ;
- requête exacte (mapping + filtres + fenêtre) pour pouvoir rejouer.

Seuils proposés (à valider par Claude/Jérémy, puis figés dans le
programme et les tests — pas ajustés aliment par aliment pour « faire
passer » un prix) :

| Confiance | Condition minimale | Traitement |
|---|---|---|
| `v` solide | `n` retenu ≥ 20, ≥ 3 magasins, date médiane ≤ 12 mois, IQR/médiane ≤ 0,5 | publié en `v` |
| `v` faible | `n` retenu 5–19, ou 1–2 magasins, ou date médiane 12–24 mois | publié en `v` **avec mention « relevé faible (n = …) »**, exclu des filtres budget stricts si Jérémy le décide |
| insuffisant | `n` retenu < 5, ou dispersion anormale (IQR/médiane > 0,5 ou p90/p10 > 2 : suspecter un mélange de formes/profils) | **pas de `v`** : retour en inconnu (ou `r` documenté), cause journalisée, mapping à relire |

Application rétrospective à titre d'information : avec le seul critère
`n ≥ 5`, 11 des 166 `v` actuels passeraient en insuffisant et 36 sont à
`n < 10` ; on ne sait rien de leurs dates/magasins/dispersion faute de
métadonnées. Le premier run du veilleur adapté doit donc produire un
**rapport de reclassification en dry-run** (combien de `v` tiennent,
combien descendent, combien de `r`/inconnus montent) avant tout
changement publié. Aucune descente silencieuse non plus : la liste des
changements d'état fait partie du rapport relu par Jérémy.

## 6. Les manques : 45 inconnus + 237 repères, file de travail du veilleur

Priorité de relevé, dans cet ordre, sans jamais combler par estimation :

1. les **45 prix inconnus** actuels (fruits de saison, zestes, compotes,
   produits régime/diabète type `tofu soyeux`, `farine d'avoine`,
   `chocolat noir à 85 %`, `huile de colza`…) ;
2. les **237 `r`**, en commençant par les ingrédients les plus fréquents
   dans les recettes et les plus lourds dans le budget (viandes,
   poissons, fromages en `r` pèsent plus qu'une épice en `r`) ;
3. les `v` faibles (`n < 10`) à renforcer ou reclasser ;
4. le profil **bio**, aliment par aliment, seulement si l'option bio est
   retenue — sinon les `prix_bio_*` restent inconnus et affichés tels.

Pour chaque aliment tenté, le rapport du run indique : requête, `n` trouvé
BE / FR / bio / générique, état avant → après, et si échec, la cause
(pas de mapping, aucune catégorie Open Prices, aucun relevé BE/FR dans la
fenêtre, quantité produit manquante, dispersion anormale, que du bio
trouvé pour le générique…). Un échec documenté vaut mieux qu'un chiffre :
l'aliment reste inconnu/`r`, affiché comme tel.

## 7. Licence ODbL et attribution

Les données Open Prices / Open Food Facts sont sous **ODbL 1.0** :
réutilisation libre, y compris commerciale, à condition de **créditer la
source** (Open Prices / Open Food Facts et ses contributeurs, avec lien)
et de **partager les bases dérivées sous la même licence**. Adaptations
demandées :

- attribution visible là où les prix relevés sont affichés (fiche recette
  ou page « sources » liée depuis le prix), pas seulement dans le JSON :
  par exemple « Prix indicatifs relevés via Open Prices / Open Food
  Facts (ODbL), médianes BE/FR du JJ/MM/AAAA » ;
- garder la provenance par champ (`v` = dérivé ODbL, `r` = estimation
  DeliSwipe, inconnu = rien) pour pouvoir publier la partie dérivée
  Open Prices sous ODbL sans y mêler des estimations maison présentées
  comme données ouvertes, et inversement sans prétendre que les `r`
  viennent d'Open Prices ;
- ne pas réutiliser les images de preuves (tickets/étiquettes, licence
  CC BY-SA distincte) sans traiter cette licence séparément ;
- signaler la réutilisation à Open Food Facts (`reuse@openfoodfacts.org`)
  est apprécié par le projet, non obligatoire : décision de Jérémy.

## 8. Tests attendus (avant tout run publié)

- Aucun `r` ne peut être affiché/exporté comme relevé : test sur les
  libellés (app + export + Daily) cherchant « relevé/Open Prices » sur un
  aliment `r` ou inconnu → échec.
- Aucun inconnu compté 0 € : recette avec un des 45 inconnus → total
  partiel marqué, couverture affichée, exclusion du filtre budget strict.
- Bio et générique étanches : un relevé avec label `en:organic` (ou
  enfant, ou `fr:ab-agriculture-biologique`) n'entre jamais dans la
  médiane générique ; un relevé sans label bio n'entre jamais dans la
  médiane bio ; `prix_bio_eur_kg` reste `null` sans relevé bio.
- Filtres : doublon (`duplicate_of` non nul), promo, prix hors BE/FR,
  prix hors fenêtre, outlier > 3× médiane → exclus et comptés.
- Seuils : `n` retenu < 5 → pas de `v` ; dispersion anormale → pas de
  `v` sans relecture du mapping ; alias (`banane`/`bananes`) comptés
  comme une requête.
- Reproductibilité : même mapping + mêmes filtres + même fenêtre rejoués
  sur les mêmes données → mêmes médianes ; le rapport du run (requêtes,
  compteurs, changements d'état) est archivé avec la version publiée de
  `prix.json`.
- Cohérence `prix.json` ↔ `aliments-tous.json` après run : mêmes états,
  mêmes valeurs, 448 aliments couverts (403 + 45 aujourd'hui, ou nouveau
  partage documenté), zéro clé orpheline.

## 9. Reste pour Claude

1. Localiser le veilleur actuel (dépôt, code compacté ou hors dépôt),
   décrire sa requête exacte et le verser en clair dans `tools/` avec sa
   table de mapping aliment → catégorie/produit.
2. Adapter filtres (BE/FR séparés, doublons, promos, fenêtre, outliers),
   séparation générique/bio par labels, métadonnées par prix (dates, `n`
   retenu, magasins, dispersion, requête) et seuils de confiance.
3. Lancer en **dry-run** : rapport de reclassification des 166 `v`,
   tentatives sur les 45 inconnus puis les `r` prioritaires, causes
   d'échec — **aucun prix publié, aucun état changé** avant relecture.
4. Brancher les affichages (composition du total, « repère estimé »,
   « prix inconnu », attribution ODbL) et les tests du §8.
5. Feu vert de Jérémy, puis seulement publication d'une nouvelle version
   de `prix.json` (version incrémentée, date du run, rapport archivé).

Sources API/licence consultées le 2026-12-17 : documentation Open Prices
(types `PRODUCT`/`CATEGORY`, `price_per`, labels, doublons
`duplicate_of__isnull`, outliers 3×/⅓, filtre pays), taxonomie des labels
Open Food Facts (`en:organic`, `fr:ab-agriculture-biologique`), licence
ODbL 1.0 des données Open Prices / Open Food Facts.
