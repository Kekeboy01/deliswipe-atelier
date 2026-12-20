# 2. Test contexte : 100 recettes réelles, remplaçant automatique

Prototype atelier PR #14 : rien branché à l'app, rien en production.

## Méthode (reproductible, `script-taches-1-2.py`)

- Corpus : lots accessibles `lot-*/*-recettes.csv`, 1470
  recettes (même corpus que l'audit catalogue du 20 déc., pas le
  catalogue de production).
- Catégories par type/tags/protéine principale mappée sur la table
  448 : viande 92 classées / 92 éligibles, poisson 82 classées / 82 éligibles, vege 266 classées / 242 éligibles, desserts 252 classées / 226 éligibles, soupes 112 classées / 97 éligibles.
- 20 recettes par catégorie, pas régulier sur les titres triés
  (pas de choix à la main, pas de cherry-picking).
- Ingrédient principal : protéine (viande/poisson), protéine
  végétale/légumineuse ou légume dominant (végé), fruit/chocolat
  ou laitier dominant (desserts), légume/légumineuse dominant
  (soupes), bonus si dans le titre, aromates de base exclus.
- Remplaçant : premier candidat **automatique** du moteur
  (statut `accepte`), score maximal, égalité départagée par ordre
  alphabétique, candidat déjà présent dans la recette exclu.
  C'est le stress-test d'un tri par score seul : si le gros moteur
  classe autrement (goût, prix, saison, menu restreint), les
  remplaçants affichés différeront.
- Jugement OK / bizarre / dénaturé : relecture humaine en contexte
  (titre, type, tags, rôle de l'ingrédient), encodée dans
  `jugements_100.py`. OK = plat reconnaissable et mangeable tel
  quel ; bizarre = mangeable mais rôle/goût/formes décalés,
  confirmation souhaitable ; dénaturé = plat cassé, titre faux ou
  fonction perdue.

## Résultats

| Catégorie | OK | Bizarre | Dénaturé |
|---|---:|---:|---:|
| viande | 15 | 3 | 2 |
| poisson | 5 | 10 | 5 |
| vege | 1 | 12 | 7 |
| desserts | 4 | 11 | 5 |
| soupes | 4 | 14 | 2 |
| **total** | **29** | **50** | **21** |

Détail ligne par ligne : `02-test-100-recettes.csv`.

## Lecture des résultats (29 OK / 50 bizarre / 21 dénaturé)

Le score ne prédit pas le jugement : 98 des 100 remplaçants sont au score
maximal 1,000 (exceptions : paella 0,78, bourguignon 0,743), y compris les
21 dénaturés. La table 448 met des profils entiers à égalité parfaite ;
sans classement secondaire (goût, saison, prix, forme, régime), le premier
candidat alphabétique gagne et produit des motifs systématiques :

- **asperges blanches x15** (légume cuit tendre, premier alphabétique) :
  aloo gobi, parmigiana, tian, soupe de maïs… presque toujours bizarre ou
  dénaturé, question de saison et de fibres autant que de goût ;
- **abricots x8 et cottage cheese x6** en desserts : compote/papillote/
  tarte OK, mais gelée, sorbet diabète et mousses/pâtes au cottage
  granuleux cassent la fonction ;
- **edamame surgelés x8** à la place des légumineuses : mangeable en
  poêlée, décalé partout où la légumineuse doit fondre ou lier ;
- **anchois x3, tous dénaturés** : un poisson-aromate salé traité en
  protéine principale à quantité égale (coulibiac, croque, saumon poché) ;
- **halloumi x4** à la place du tofu, dont **2 plats tagués vegan cassés**
  (curry de tofu, stoemp) : sans profil foyer/régime dans la table, le
  moteur d'atelier ne peut pas le voir ; le filtre fail-closed du gros
  moteur doit le bloquer, c'est le cas critique du test ;
- **farine de maïs précuite x3, tous dénaturés** (brioche, pączki,
  spéculoos) : même fonction « farine », mais pas de gluten, les pâtes
  levées et sablées cassent ;
- **bar x9** à la place des poissons blancs et du thon en conserve : OK
  en filet cuit (cabillaud, sole), bizarre/dénaturé quand le thon en
  conserve devait s'émietter ou se tartiner ;
- **dinde émincée x14** en viande : la catégorie la plus saine, sauf
  quand la forme compte (roulades, schnitzel : dénaturé) ou la pièce
  (filet mignon, yakitori : bizarre).

## Ce que ça propose, par ordre d'impact

1. **Classement secondaire obligatoire** avant d'afficher un remplaçant
   automatique : à score égal, préférer même forme/préparation, même
   famille de goût, produit de saison et prix proche ; sinon le premier
   alphabétique (asperges blanches, abricots, anchois, edamame) décide.
2. **Quantité et rôle** : un candidat-aromate (anchois) ou un candidat
   granuleux (cottage) ne doit pas hériter d'une quantité de principal
   sans confirmation ; idem forme (émincé vs escalope à rouler/paner).
3. **Régime du plat** : tofu -> halloumi dans un plat vegan doit être
   bloqué par le profil, pas seulement confirmé ; la table 448 seule ne
   porte pas cette information (PR #4).
4. **Fonction technique** : farine levée/sablée, gelée (pectine), mousse
   lisse, galettes liées : la fonction culinaire doit distinguer
   « farine à gluten », « fruit gélifiant », « laitier lisse » avant
   l'auto, ou passer en confirmation.
5. Les OK se concentrent là où le candidat est un vrai équivalent de
   famille et de forme : volaille émincée, poisson blanc en filet,
   feuille cuite en soupe, fruit de même famille en tarte/compote.
   C'est le périmètre où l'auto actuel est défendable.

## Limites

- Corpus lots 13-21 accessibles (1 470 recettes), pas le catalogue de
  production ; catégories viande/poisson resserrées par protéine
  principale mappée >= 150 g, donc volaille surreprésentée en viande.
- Ingrédient principal parfois approximatif quand le vrai principal
  n'est pas mappé (homard, lotte, champignons portobello : signalé dans
  la remarque de la ligne) ou quand un alias écrase une nuance
  (dattes -> pruneaux).
- Remplaçant = premier automatique à score max, égalité alphabétique :
  si le gros moteur restreint le menu de candidats ou classe autrement,
  les lignes bizarres peuvent ne jamais s'afficher ; le test mesure le
  moteur d'atelier + tri par score seul, pas l'écran testeur.
- Jugement d'une seule relecture, sans le chef ; les « bizarre » sont
  précisément les cas à lui soumettre en confirmation.
