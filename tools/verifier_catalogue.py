#!/usr/bin/env python3
"""Vérificateur du catalogue data/recettes.json — version étendue santé/tags
(audit recettes 17/12/2026). Remplace tools/verifier_catalogue.py.

Usage (Windows : « py » à la place de « python3 ») :
  python3 tools/verifier_catalogue.py
  python3 tools/verifier_catalogue.py --reference sauvegarde.json
  python3 tools/verifier_catalogue.py --git origin/main --rapport rapport.md --json rapport.json
  python3 tools/verifier_catalogue.py --photos-index slugs-ovh.json --strict-tags

Options :
  --catalogue CHEMIN    catalogue à vérifier (défaut : data/recettes.json)
  --ingredients CHEMIN  table nutrition/allergènes (défaut : data/ingredients.json)
  --prix CHEMIN         défaut : data/prix.json à côté du catalogue, si présent
  --photos-index CHEMIN JSON liste/objet de slugs photo (export OVH/assets)
  --strict-tags         avertir aussi des tags santé/régime mérités absents
  --reference / --git   ancien catalogue (lignes, numéros jamais décalés)
  --rapport / --json    rapports Markdown / JSON classés par numéro

Code de sortie : 0 si aucune ERREUR, 1 sinon, 2 si un fichier est illisible.

Règles bloquantes (ERREUR), en plus de l'original (structure 12 champs,
numéros, champs, ingrédients connus, nutrition, doublons de titre, sauces) :
  - ingredients.json : champ al obligatoire et codes UE14 valides,
    corrections certaines présentes, générique « lait végétal » non fondé,
    lupin dans le nom sans allergène lupin ;
  - tags régime/santé présents mais faux (vegetarien avec saumon, leger
    au-dessus du seuil, diabete avec sucrant/glucides au-dessus du seuil,
    sans-gluten/coeliaque/sans-lactose avec allergène certain, possible ou
    inconnu, grossesse avec alcool/aliment AVOID, etc.) — fail-closed ;
  - placeholder (légumes/protéine principale/féculent/fruits) ;
  - méta.type inconnu ; collision de slug photo (70 caractères).

Avertissements : méta source/type/statut absent, quantités absurdes par
portion, prix absent (ingrédient et recette), allergène inconnu/possible,
transformé sans al_possibles, nutrition absente, photo absente/orpheline
(si index fourni), slug > 70 caractères, bornes kcal/temps, quasi-doublons.

Le rapport donne les comptages par maladie/régime (critères OK / taguées /
fausses / manquantes) et la liste des recettes multi-maladies (≥ 3 tags
santé). Un tag = critères ingrédients/nutrition/allergènes, aucune promesse
médicale. Avertissement allergènes non affaibli : étiquettes à vérifier.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import unicodedata
from collections import defaultdict

# ── Cœur santé partagé (dupliqué à l'identique dans corriger_catalogue.py et
# verifier_catalogue.py pour que chaque script reste autonome dans tools/.
# Si vous modifiez une constante ici, modifiez-la dans l'autre script :
# tests/test_sante.py vérifie que les constantes des deux scripts sont égales.)
#
# Principe fail-closed : allergène inconnu / possible / ingrédient générique
# ou placeholder => exclu des profils stricts et AUCUN tag santé/régime.
# Un tag santé signifie seulement « compatible avec les critères ingrédients /
# nutrition / allergènes documentés », jamais une promesse médicale.
# L'avertissement allergènes n'est pas affaibli : l'utilisateur vérifie
# toujours les étiquettes, l'application n'est pas infaillible.

VERSION_SANTE = "corrections-audit-17-dec"

# Les 14 allergènes à déclaration obligatoire (UE). Codes déjà utilisés
# dans data/ingredients.json, plus "lupin" (absent de la table au 17/12).
ALLERGENES_UE14 = (
    "gluten", "crustaces", "oeufs", "poissons", "arachides", "soja", "lait",
    "fruits_a_coque", "celeri", "moutarde", "sesame", "sulfites", "lupin",
    "mollusques",
)

# Ingrédients génériques / placeholders : composition inconnue par définition.
PLACEHOLDERS = {"légumes", "protéine principale", "féculent", "fruits",
                "protéine", "légume", "garniture", "sauce"}
# Génériques présents dans ingredients.json dont l'allergène dépend de la
# variante réelle : « lait végétal » peut être soja, amande (fruits à coque)
# ou avoine (gluten). al: [] y est non fondé => inconnu total.
GENERIQUE_INCONNU = {"lait végétal"}

# Corrections certaines proposées pour ingredients.json (audit 17/12).
# Appliquées dans l'analyse (et écrites dans la copie --ingredients-out),
# pour que les tags générés dans le même passage soient cohérents.
CORRECTIONS_AL_CERTAINES = {
    "germes de soja": ["soja"],            # comme « pousses de soja »
    "pignons de pin": ["fruits_a_coque"],  # champ al absent
    "levure maltée": ["gluten"],           # levure de bière / orge malté
}
# Ingrédients bruts sans champ al : al: [] proposé, à valider par Claude /
# Jérémy (marqué al_source dans la copie). Sans cette validation, le
# vérificateur signale toujours l'absence de champ al dans le fichier réel.
AL_VIDE_A_VALIDER = {
    "bœuf émincé", "dinde émincée", "poulet émincé", "blanquette de veau",
    "champignons de Paris", "muscade", "lentilles corail", "oignons rouges",
    "poireaux", "haricots rouges", "maïs", "salade", "olives noires",
}
# Allergènes POSSIBLES (transformés industriels, traces, recettes variables
# selon marque) : champ al_possibles proposé. Un possible exclut des
# profils stricts et empêche les tags sans-gluten / sans-lactose / coeliaque
# / vegan concernés, sans être présenté comme certain. À trancher sur
# étiquettes par Claude / Jérémy, ingrédient par ingrédient.
AL_POSSIBLES_TRANSFORMES = {
    "bouillon de légumes": ["celeri", "gluten"],
    "bouillon de volaille": ["celeri", "gluten"],
    "bouillon de poulet": ["celeri", "gluten"],
    "bouillon de bœuf": ["celeri", "gluten"],
    "bouillon de poisson": ["celeri", "gluten"],
    "saucisses de bœuf": ["gluten", "lait", "celeri", "moutarde", "sulfites"],
    "saucisses de dinde": ["gluten", "lait", "celeri", "moutarde", "sulfites"],
    "saucisses de poulet": ["gluten", "lait", "celeri", "moutarde", "sulfites"],
    "saucisses de sanglier": ["gluten", "lait", "celeri", "moutarde", "sulfites"],
    "saucisses fumées de porc": ["gluten", "lait", "celeri", "moutarde", "sulfites"],
    "saucisses de Strasbourg": ["gluten", "lait", "celeri", "moutarde", "sulfites"],
    "saucisses de Toulouse": ["gluten", "lait", "celeri", "moutarde", "sulfites"],
    "merguez": ["gluten", "lait", "celeri", "moutarde", "sulfites"],
    "chipolatas de porc": ["gluten", "lait", "celeri", "moutarde", "sulfites"],
    "chorizo": ["lait", "sulfites"],
    "jambon blanc": ["lait", "sulfites"],
    "jambon de dinde": ["lait", "sulfites"],
    "jambon cru": ["sulfites"],
    "lardons": ["sulfites"],
    "bacon": ["sulfites"],
    "falafels": ["gluten", "sesame", "oeufs"],
    "ketchup": ["celeri", "moutarde", "sulfites"],
    "sauce tomate cuisinée": ["celeri"],
    "choucroute crue": ["sulfites"],
    "cornichons": ["celeri", "moutarde", "sulfites"],
    "pâte brisée": ["lait", "oeufs"],
    "pâte brisée allégée": ["lait", "oeufs"],
    "pâte feuilletée": ["lait"],
    "biscuits secs": ["oeufs", "soja", "fruits_a_coque"],
    "biscuits à l’avoine": ["oeufs", "soja", "fruits_a_coque"],
    "spéculoos": ["lait", "oeufs", "soja"],
    "chocolat noir à 85 %": ["lait", "fruits_a_coque"],
    "vinaigre de cidre": ["sulfites"],
    "bière brune": ["sulfites"],
    "kimchi": ["crustaces", "soja", "sesame"],
    "pâte de curry rouge": ["crustaces", "poissons", "soja"],
    "gnocchis": ["oeufs", "lait"],
    "cannelloni": ["oeufs", "lait"],
    "muffins anglais": ["oeufs", "soja"],
    "olives noires": ["sulfites"],
    "olives vertes": ["sulfites"],
    "raisins secs": ["sulfites"],
    "sauce aux champignons toute prête": ["gluten", "celeri"],
    "sauce béarnaise toute prête": ["sulfites"],
}

ALCOOL = {"vin blanc", "vin rouge", "bière brune", "champagne", "rhum",
          "cidre"}
ALCOOL_MOTS = ("vin ", "bière", "champagne", "rhum", "cidre", "liqueur",
               "porto", "whisky", "vodka", "cognac", "armagnac", "pastis",
               "apéritif", "alcool")  # « vinaigre » ne contient pas « vin »

# Produits sucrants : exclusion stricte du tag diabete/prediabete
# (règles des lots diabète : aucun produit sucrant, aucun jus de fruit
# sauf citron, aucun édulcorant même optionnel).
SUCRANTS = {
    "sucre", "sucre roux", "sucre vanillé", "sucre glace", "miel",
    "sirop d’érable", "confiture", "lait concentré sucré",
    "crème de marrons", "chocolat", "chocolat noir", "chocolat au lait",
    "biscuits secs", "biscuits à la cuillère", "biscuits à l’avoine",
    "spéculoos", "nougat", "jus d’orange", "jus de pomme", "jus de grenade",
    # compotes : sucre ajouté inconnu dans la table => strict = exclu
    "compote de pommes", "compote de poires", "compote de coings",
    "compote d’ananas",
}
SUCRANT_MOTS = ("sucre", "sirop", "édulcorant", "aspartame", "stévia",
                "stevia", "sucralose", "érythritol", "xylitol", "maltitol",
                "sorbitol", "confiture", "miel")
JUS_AUTORISE = {"jus de citron"}  # citron autorisé par les règles diabète
# Chocolat noir 85 % : toléré seulement ≤ 20 g par portion (règle lots).
CHOCOLAT_85 = {"chocolat noir à 85 %"}
CHOCOLAT_85_MAX_G_PORTION = 20
# Fruits secs : tolérés seulement ≤ 15 g par portion au total (règle lots).
FRUITS_SECS = {"raisin sec", "raisins secs", "pruneaux",
               "pruneaux dénoyautés", "figues séchées", "abricots secs",
               "dattes"}
FRUITS_SECS_MAX_G_PORTION = 15

# Seuils glucides par portion, par type (règles lots diabète + dessert).
# dessert ≤ 30 g : un dessert est un extra après le repas, entre la
# collation (20 g) et le petit-déjeuner (45 g) ; 30 g laisse un dessert
# fruité / lacté sans sucre ajouté, exclut pâtisserie et glace sucrées.
# boisson ≤ 15 g et sauce/brique/base ≤ 20 g : composants, pas un repas.
# accompagnement ≤ 45 g : féculent d'accompagnement d'un plat ≤ 60 g.
SEUILS_GLUCIDES = {
    "plat": 60, "petit_dejeuner": 45, "collation": 20, "entree": 25,
    "dessert": 30, "boisson": 15, "sauce": 20, "brique": 20, "base": 20,
    "accompagnement": 45,
}
COLLATION_KCAL_MAX = 200
# Tag leger : recalculé, jamais à la main. Plat ≤ 450 kcal ≈ plat classique
# ~650 kcal allégé de 30 % (moteur alléger existant) ; l'audit trouvait des
# « leger » à 481-692 kcal. Pas de leger pour sauce/brique/base.
SEUILS_LEGER_KCAL = {
    "plat": 450, "petit_dejeuner": 400, "entree": 200, "dessert": 200,
    "collation": 200, "boisson": 100, "accompagnement": 250,
}
TYPES_CONNUS = {"plat", "dessert", "entree", "collation", "petit_dejeuner",
                "boisson", "sauce", "brique", "base", "accompagnement"}
STATUTS_CONNUS = {"propose", "valide_personne", "valide", "actif", "archive"}

# Viandes / poissons / fruits de mer (tag vegetarien). Liste explicite +
# allergènes poissons/crustaces/mollusques ; faux positifs évités :
# lait de coco, laitue, beurre de cacahuète, noix de coco ne sont pas ici.
VIANDES_POISSONS = {
    "anchois", "bacon", "bar", "blanquette de veau", "boudin blanc",
    "boudin noir", "bouillon de bœuf", "bouillon de poisson",
    "bouillon de poulet", "bouillon de volaille", "bœuf haché",
    "bœuf à braiser", "bœuf émincé", "cabillaud", "chapon", "chipolatas de porc",
    "chorizo", "colin", "côte de porc", "crevettes", "cuisses de canard",
    "cuisses de canard confites", "cuisses de dinde", "cuisses de pintade",
    "cuisses de poulet", "dinde hachée", "dinde émincée", "dorade",
    "escalope de dinde", "escalopes de dinde", "filet mignon de porc",
    "filets de poisson", "filets de poulet", "filets de sole", "gélatine",
    "haché de sanglier", "jambon blanc", "jambon cru", "jambon de dinde",
    "jarret de veau", "kimchi", "lapin", "lardons", "lieu noir", "magret de canard",
    "maquereau", "merguez", "merlu", "morceaux de porc", "moules",
    "noix de Saint-Jacques", "pavé de biche", "pavé de chevreuil",
    "pavés de saumon", "poitrine de porc demi-sel", "porc haché",
    "poulet haché", "poulet émincé", "rôti de dinde", "rôti de porc",
    "sardines", "sauce nuoc-mâm", "sauce poisson", "saucisses de Strasbourg",
    "saucisses de Toulouse", "saucisses de bœuf", "saucisses de dinde",
    "saucisses de poulet", "saucisses de sanglier", "saucisses fumées de porc",
    "saumon", "saumon fumé", "sauté de chevreuil", "sauté de sanglier",
    "steak de bœuf", "steak de veau", "thon", "thon en conserve", "truite",
    "wontons aux crevettes surgelés", "églefin", "émincé de bœuf",
    "émincé de dinde", "émincé de poulet", "épaule d’agneau",
}
# Produits animaux hors viande/poisson (tag vegan), en plus des allergènes
# lait/oeufs certains ou possibles.
PRODUITS_ANIMAUX = {"miel", "gélatine"}
# Incertain vegan (transformé / générique) : pas de tag vegan, vegetarien
# possible si aucun produit animal certain.
INCERTAIN_VEGAN = {"bouillon de légumes", "falafels", "lait végétal",
                   "pâte de curry rouge", "kimchi"}

FROMAGES = {
    "beaufort", "cheddar", "cheddar râpé", "comté râpé", "cottage cheese",
    "emmental râpé", "feta", "fromage blanc", "fromage blanc 0 %",
    "fromage de chèvre frais", "fromage frais nature",
    "fromage frais à tartiner", "fromage râpé allégé", "gruyère râpé",
    "halloumi", "maroilles", "mascarpone", "mozzarella",
    "mozzarella allégée râpée", "paneer", "parmesan", "raclette",
    "reblochon", "ricotta", "roquefort", "skyr nature", "tomme fraîche",
}
CHARCUTERIES = {
    "bacon", "boudin blanc", "boudin noir", "chipolatas de porc", "chorizo",
    "jambon blanc", "jambon cru", "jambon de dinde", "lardons", "merguez",
    "saucisses de Strasbourg", "saucisses de Toulouse", "saucisses de bœuf",
    "saucisses de dinde", "saucisses de poulet", "saucisses de sanglier",
    "saucisses fumées de porc",
}
VIANDES_ROUGES = {
    "blanquette de veau", "bœuf haché", "bœuf à braiser", "bœuf émincé",
    "côte de porc", "filet mignon de porc", "haché de sanglier",
    "jarret de veau", "morceaux de porc", "pavé de biche",
    "pavé de chevreuil", "poitrine de porc demi-sel", "porc haché",
    "rôti de porc", "saucisses de bœuf", "sauté de chevreuil",
    "sauté de sanglier", "steak de bœuf", "steak de veau", "épaule d’agneau",
}
PAINS_PATES_BLE = {
    "baguettes", "biscuits secs", "biscuits à la cuillère",
    "biscuits à l’avoine", "boulgour", "cannelloni", "chapelure",
    "farine", "feuilles de brick", "feuilles de lasagne", "gnocchis",
    "muffins anglais", "nouilles aux œufs", "nouilles de blé",
    "nouilles ramen", "orge perlé", "pain", "pain complet",
    "pain de campagne", "pain de mie", "pains bao",
    "pains burger complets", "pains ciabatta complets",
    "pains hot-dog complets", "pains naan", "pains pita", "petits pains",
    "piadina", "pâte brisée", "pâte brisée allégée", "pâte feuilletée",
    "pâte filo", "pâte kadaïf", "pâte à gyoza", "pâte à pizza", "pâtes",
    "pâtes cuites", "semoule", "spéculoos", "tortellini au fromage",
    "tortillas", "vermicelles",
}
# Transformés à risque de contamination gluten : excluent du tag coeliaque
# (plus strict que sans-gluten), même sans gluten certain/possible déclaré.
RISQUE_CONTAMINATION_GLUTEN = (
    {"bouillon de légumes", "bouillon de volaille", "bouillon de poulet",
     "bouillon de bœuf", "bouillon de poisson", "falafels", "ketchup",
     "mayonnaise", "mayonnaise en pot", "pesto en pot",
     "béchamel toute prête", "sauce aux champignons toute prête",
     "sauce béarnaise toute prête", "sauce tomate cuisinée", "choucroute crue",
     "cornichons", "kimchi", "pâte de curry rouge", "avoine",
     "flocons d’avoine", "farine d’avoine", "lait d’avoine"}
    | CHARCUTERIES
)

# Exclusions par tag santé, reprises des templates health-templates.js
# (foods LIMIT/AVOID/STRICT_EXCLUSION au 17/12) et élargies aux variantes
# évidentes de la table (ex. tous les pains pour sii, toutes les
# charcuteries pour hta). Un ingrédient exclu présent => pas de tag.
# Ce n'est pas un avis médical : voir doc-sante-pour-claude.md.
EXCLUSIONS_TAGS = {
    "reflux": {
        "tomates", "tomates concassées", "concentré de tomate",
        "coulis de tomate", "ketchup", "jus d’orange", "citron", "citrons",
        "citron vert", "jus de citron", "vinaigre de vin", "vinaigre de cidre",
        "vinaigre balsamique", "chocolat", "chocolat noir",
        "chocolat noir à 85 %", "chocolat au lait", "piment",
        "piment d’Espelette", "curry", "lardons", "chorizo", "merguez",
        "chipolatas de porc", "crème fraîche", "crème fraîche épaisse",
        "beurre", "pâte à pizza",
    },
    "hta": (
        {"sel", "bouillon de légumes", "bouillon de volaille",
         "bouillon de poulet", "bouillon de bœuf", "bouillon de poisson",
         "sauce soja", "sauce poisson", "sauce nuoc-mâm", "ketchup",
         "moutarde", "olives noires", "olives vertes", "câpres",
         "cornichons", "kimchi", "pâte miso"}
        | CHARCUTERIES | FROMAGES
        | {"pain", "pain complet", "pain de campagne", "pain de mie",
           "baguettes", "petits pains", "pains bao", "pains burger complets",
           "pains ciabatta complets", "pains hot-dog complets", "pains naan",
           "pains pita", "muffins anglais", "piadina", "tortillas"}
    ),
    "cholesterol": (
        {"beurre", "crème fraîche", "crème fraîche épaisse", "crème liquide",
         "crème légère", "lait de coco", "lait de coco léger"}
        | CHARCUTERIES | FROMAGES | VIANDES_ROUGES
    ),
    "crohn": {
        "lentilles corail", "lentilles cuites", "lentilles vertes",
        "pois chiches", "haricots rouges", "haricots rouges en boîte",
        "haricots blancs", "haricots noirs", "pois cassés", "petits pois",
        "salade", "laitue", "mesclun", "salade romaine", "concombre",
        "flocons d’avoine", "avoine", "farine d’avoine",
    },
    "sii": (
        {"oignon", "oignons rouges", "échalote", "ail", "poireaux",
         "champignons de Paris", "avocat", "lentilles corail",
         "lentilles cuites", "lentilles vertes", "pois chiches",
         "haricots rouges", "haricots rouges en boîte", "haricots blancs",
         "haricots noirs", "pois cassés", "pommes", "poires", "cerises",
         "miel", "lait", "lait demi-écrémé", "crème fraîche",
         "crème fraîche épaisse", "crème liquide", "crème légère",
         "yaourt", "yaourt grec", "fromage blanc", "fromage blanc 0 %",
         "jus d’orange", "jus de pomme", "jus de grenade"}
        | PAINS_PATES_BLE | FRUITS_SECS
    ),
    "goutte": (
        {"jus d’orange", "jus de pomme", "jus de grenade", "anchois", "thon",
         "thon en conserve", "saumon", "pavés de saumon", "saumon fumé",
         "truite", "cabillaud", "filets de poisson"}
        | VIANDES_ROUGES | CHARCUTERIES
    ),
    "ulcere": {
        "citron", "citrons", "citron vert", "jus de citron", "jus d’orange",
        "vinaigre de vin", "vinaigre de cidre", "vinaigre balsamique",
        "piment", "piment d’Espelette", "curry",
    },
    "dyspepsie": {
        "lardons", "chorizo", "merguez", "chipolatas de porc",
        "crème fraîche", "crème fraîche épaisse", "piment",
        "piment d’Espelette", "curry", "citron", "citrons", "jus d’orange",
        "vinaigre de vin", "lentilles cuites", "lentilles vertes",
        "pois chiches", "haricots rouges", "haricots rouges en boîte",
    },
    # Grossesse : foods AVOID du template + alcool complet (cidre, rhum
    # absents du template) + foods LIMIT poisson (tag strict : ni à éviter
    # ni à limiter). Tofu ferme AVOID du template (soja) repris tel quel,
    # élargi à tofu soyeux / edamame ; sauce soja non exclue (template :
    # « possible de temps en temps ») — à confirmer par Jérémy / Claude.
    "grossesse": {
        "roquefort", "reblochon", "gruyère râpé", "emmental râpé",
        "saumon fumé", "jambon cru", "chorizo", "jambon blanc",
        "tofu ferme", "tofu soyeux", "edamame surgelés",
        "crevettes", "thon", "thon en conserve", "dorade", "bar",
    },
    # Endométriose : foods AVOID du template élargis (viande rouge,
    # charcuterie, beurre/crèmes, sucres, alcool, huile de tournesol).
    # Tag seulement si au moins 2 aliments FAVOR du template sont présents
    # (1 seul, ex. tomates, serait trop banal pour signifier quoi que ce soit).
    # Niveau de preuve « limité » (evidence du template) : affichage
    # encadré obligatoire, jamais présenté comme traitement.
    "endometriose": (
        {"beurre", "crème fraîche", "crème fraîche épaisse", "crème liquide",
         "huile de tournesol", "sucre", "sucre roux", "sucre vanillé",
         "sucre glace"}
        | VIANDES_ROUGES | CHARCUTERIES
    ),
}
EXCLUSIONS_TAGS["rch"] = set(EXCLUSIONS_TAGS["crohn"])
# Tags qui excluent aussi tout alcool.
TAGS_SANS_ALCOOL = {"reflux", "grossesse", "goutte", "ulcere",
                    "endometriose", "diabete", "prediabete"}
ENDOMETRIOSE_FAVOR = {
    "saumon", "pavés de saumon", "truite", "anchois", "thon",
    "huile d’olive", "noix", "amandes", "pignons de pin", "épinards",
    "courgettes", "carottes", "poivrons", "aubergine", "aubergines",
    "haricots verts", "tomates", "betterave rouge", "potiron", "endive",
    "fruits rouges", "fraises", "cerises", "oranges", "clémentine",
    "pommes", "poires", "lentilles corail", "lentilles vertes",
    "lentilles cuites", "pois chiches", "haricots rouges",
    "flocons d’avoine", "avoine", "quinoa", "gingembre", "gingembre moulu",
    "curry", "cannelle", "persil", "basilic", "thym", "origan",
    "coriandre fraîche", "herbes de Provence",
}
# Ordre canonique d'émission des tags santé/régime (multi-tags par recette).
TAGS_SANTE = ("diabete", "prediabete", "sans-gluten", "coeliaque",
              "sans-lactose", "grossesse", "hta", "cholesterol", "reflux",
              "crohn", "rch", "sii", "goutte", "ulcere", "dyspepsie",
              "endometriose")
TAGS_REGIME = ("vegetarien", "vegan", "leger")
TAGS_GERES = TAGS_REGIME + TAGS_SANTE
# Pas de tag : irc (sel/protéines selon stade, individuel), allergie_alim
# (par allergène, voir méta.sante.allergenes), intol_fructose / intol_autre
# (diagnostic individuel), mici_autre (= crohn/rch), diabete_1/2 (= diabete).

# Quantités absurdes par portion (avertissement, jamais corrigées d'office).
QTE_MAX_G_PORTION = {
    "houmous": 100, "falafels": 100, "thon en conserve": 100, "œufs": 100,
    "lentilles cuites": 150, "feta": 60, "sel": 5, "sucre": 30,
    "huile d’olive": 30, "huile de tournesol": 30, "huile de colza": 30,
    "beurre": 40, "moutarde": 20, "ketchup": 40, "mayonnaise": 40,
    "mayonnaise en pot": 40,
}
QTE_MAX_FROMAGE_G_PORTION = 60
QTE_MAX_VIANDE_G_PORTION = 220
QTE_MAX_GENERIQUE_G_PORTION = 300  # hors eau/bouillons (soupe)
QTE_SANS_LIMITE = {"eau", "bouillon de légumes", "bouillon de volaille",
                   "bouillon de poulet", "bouillon de bœuf",
                   "bouillon de poisson"}


def normaliser(texte):
    t = unicodedata.normalize("NFD", str(texte).lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = t.replace("œ", "oe").replace("æ", "ae")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def slug_photo(titre, longueur=70):
    """Slug photo OVH : titre normalisé, tronqué à 70 caractères."""
    s = re.sub(r"[^a-z0-9]+", "-", normaliser(titre)).strip("-")
    return s[:longueur].strip("-")


def est_nombre(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def meta_de(ligne):
    if isinstance(ligne, list) and len(ligne) == 12 and isinstance(ligne[11], dict):
        return ligne[11]
    return {}


def ligne_valide(ligne):
    return isinstance(ligne, list) and len(ligne) == 12 and isinstance(ligne[11], dict)


def est_active(ligne):
    return not meta_de(ligne).get("quarantaine")


def titre_de(ligne):
    if isinstance(ligne, list) and len(ligne) > 1 and isinstance(ligne[1], str):
        return ligne[1]
    return ""


def type_recette(ligne):
    """Type méta, sinon déduit des tags, sinon « plat » (seuil le plus large
    documenté ; le vérificateur signale le type absent)."""
    t = meta_de(ligne).get("type")
    if t in TYPES_CONNUS:
        return t, True
    tags = set(str(ligne[3]).split(",")) if len(ligne) > 3 else set()
    for candidat in ("dessert", "entree", "collation", "petit_dejeuner",
                     "boisson", "sauce", "brique", "base", "accompagnement"):
        if candidat in tags:
            return candidat, False
    return "plat", False


def lire_ingredients(texte):
    """Renvoie (liste de (nom, qte, unite, drapeau), problèmes de format)."""
    liste, problemes = [], []
    for morceau in str(texte).split("|"):
        if not morceau:
            continue
        a = morceau.split(";")
        if len(a) != 4:
            problemes.append(f"ingrédient mal formé « {morceau} » (attendu nom;quantité;unité;E|F)")
            continue
        nom, qte, unite, drapeau = a
        try:
            q = float(qte)
        except ValueError:
            problemes.append(f"quantité illisible « {qte} » pour « {nom} »")
            continue
        if q <= 0:
            problemes.append(f"quantité nulle ou négative pour « {nom} »")
        if drapeau not in ("E", "F"):
            problemes.append(f"drapeau « {drapeau} » pour « {nom} » (attendu E ou F)")
        liste.append((nom, q, unite, drapeau))
    return liste, problemes


def grammes_par_portion(ligne, table):
    """{nom: grammes par portion} + problèmes (inconnu, unité, nutrition)."""
    m = meta_de(ligne)
    liste, problemes = lire_ingredients(ligne[4])
    diviseur = float(m.get("portions") or 4) if m.get("entier") else 4.0
    grammes = {}
    for nom, q, unite, _ in liste:
        e = table.get(nom)
        if nom in PLACEHOLDERS:
            problemes.append(f"placeholder « {nom} » : composition inconnue")
            continue
        if not e:
            problemes.append(f"ingrédient inconnu « {nom} » (absent de ingredients.json)")
            continue
        if unite in ("g", "ml"):
            g = q
        else:
            poids = (e.get("u") or {}).get(unite)
            if poids is None:
                problemes.append(f"unité « {unite} » inconnue pour « {nom} »")
                continue
            g = q * poids
        grammes[nom] = grammes.get(nom, 0.0) + g / diviseur
    return liste, grammes, problemes


def calculer_nutrition(ligne, table):
    """Nutrition par portion [kcal, P, G, L] comme l'app, ou (None, problèmes)."""
    liste, grammes, problemes = grammes_par_portion(ligne, table)
    total = [0.0] * 4
    for nom, g_portion in grammes.items():
        e = table[nom]
        if not e.get("n"):
            problemes.append(f"nutrition absente (champ n) pour « {nom} »")
            continue
        for i in range(4):
            total[i] += e["n"][i] * g_portion / 100
    if problemes or not liste:
        if not liste:
            problemes.append("aucun ingrédient")
        return None, problemes
    return [round(t) for t in total], []


def etat_allergenes(nom, table):
    """(certains, possibles, inconnu, raisons) pour un ingrédient.

    Fail-closed : champ al absent, générique, placeholder ou ingrédient
    inconnu => inconnu=True (jamais traité comme « sans allergène »).
    Les corrections certaines / al vide à valider / possibles transformés
    ci-dessus sont appliqués pour l'analyse.
    """
    raisons = []
    if nom in PLACEHOLDERS:
        return set(), set(), True, [f"placeholder « {nom} »"]
    e = table.get(nom)
    if e is None:
        return set(), set(), True, [f"ingrédient inconnu « {nom} »"]
    if nom in GENERIQUE_INCONNU or e.get("al_inconnu"):
        return set(), set(), True, [f"générique « {nom} » : allergène selon variante"]
    certains, possibles, inconnu = set(), set(), False
    al = e.get("al")
    if al is None:
        if nom in CORRECTIONS_AL_CERTAINES:
            certains |= set(CORRECTIONS_AL_CERTAINES[nom])
            raisons.append(f"al absent, correction certaine proposée : {sorted(certains)}")
        elif nom in AL_VIDE_A_VALIDER:
            raisons.append("al absent, al: [] proposé à valider")
        else:
            inconnu = True
            raisons.append("champ al absent : allergène inconnu")
    elif not isinstance(al, list):
        inconnu = True
        raisons.append("champ al mal formé : allergène inconnu")
    else:
        certains |= {a for a in al if a in ALLERGENES_UE14}
        inconnus_codes = {a for a in al if a not in ALLERGENES_UE14}
        if inconnus_codes:
            inconnu = True
            raisons.append(f"code(s) allergène inconnu(s) : {sorted(inconnus_codes)}")
        if nom in CORRECTIONS_AL_CERTAINES:
            ajout = set(CORRECTIONS_AL_CERTAINES[nom]) - certains
            if ajout:
                raisons.append(f"correction certaine proposée : +{sorted(ajout)}")
            certains |= set(CORRECTIONS_AL_CERTAINES[nom])
    for champ in ("al_possibles", "al_may_contain"):
        v = e.get(champ)
        if isinstance(v, list):
            possibles |= {a for a in v if a in ALLERGENES_UE14}
    possibles |= set(AL_POSSIBLES_TRANSFORMES.get(nom, ()))
    possibles -= certains
    if "lupin" in normaliser(nom) and "lupin" not in certains:
        inconnu = True
        raisons.append("nom contenant « lupin » sans allergène lupin déclaré")
    return certains, possibles, inconnu, raisons


def est_alcool(nom):
    n = normaliser(nom)
    return nom in ALCOOL or any(mot in n for mot in ALCOOL_MOTS)


def est_sucrant(nom):
    if nom in JUS_AUTORISE:
        return False
    if nom in SUCRANTS:
        return True
    n = normaliser(nom)
    if n.startswith("jus de ") or n.startswith("jus d "):
        return True
    return any(mot in n for mot in SUCRANT_MOTS)


def analyser_recette(ligne, table, prix=None, seuils_glucides=None):
    """Analyse santé complète d'une recette active.

    Renvoie un dict : nutrition calculée, allergènes certains/possibles/
    inconnus, alcool, prix inconnu, quantités absurdes, et pour chaque tag
    géré (régime + santé) (compatible: bool, raisons d'échec: [str]).
    """
    seuils = dict(SEUILS_GLUCIDES)
    if seuils_glucides:
        seuils.update(seuils_glucides)
    typ, type_explicite = type_recette(ligne)
    liste, grammes, problemes = grammes_par_portion(ligne, table)
    noms = [n for n, *_ in liste]
    calc, problemes_nutrition = calculer_nutrition(ligne, table)
    certains, possibles, inconnus, raisons_al = set(), set(), [], []
    for nom in dict.fromkeys(noms):
        c, p, inc, r = etat_allergenes(nom, table)
        certains |= c
        possibles |= p
        if inc:
            inconnus.append(nom)
        raisons_al += [f"{nom} : {x}" for x in r]
    possibles -= certains
    placeholder = any(n in PLACEHOLDERS for n in noms)
    ingredient_inconnu = any(n not in table and n not in PLACEHOLDERS for n in noms)
    alcool = [n for n in dict.fromkeys(noms) if est_alcool(n)]
    prix_inconnu = []
    if prix is not None:
        prix_inconnu = [n for n in dict.fromkeys(noms)
                        if n in table and n not in prix]
    absurdes = []
    for nom, g in grammes.items():
        limite = QTE_MAX_G_PORTION.get(nom)
        if limite is None and nom in FROMAGES:
            limite = QTE_MAX_FROMAGE_G_PORTION
        if limite is None and nom in VIANDES_POISSONS:
            limite = QTE_MAX_VIANDE_G_PORTION
        if limite is None and nom not in QTE_SANS_LIMITE:
            limite = QTE_MAX_GENERIQUE_G_PORTION
        if limite is not None and g > limite:
            absurdes.append(f"{nom} : {g:.0f} g/portion (repère max {limite} g)")

    tags = {}

    def verdict(tag, raisons):
        tags[tag] = (not raisons, raisons)

    # --- régime ---
    viande = [n for n in noms if n in VIANDES_POISSONS]
    al_animal = sorted(certains & {"poissons", "crustaces", "mollusques"})
    r = ([f"viande/poisson : {', '.join(sorted(set(viande)))}"] if viande else [])
    r += [f"allergène animal : {a}" for a in al_animal]
    if placeholder or ingredient_inconnu:
        r.append("composition inconnue (placeholder/ingrédient inconnu)")
    verdict("vegetarien", r)

    r = list(tags["vegetarien"][1])
    al_vegan = sorted((certains | possibles) & {"lait", "oeufs"})
    r += [f"lait/œuf certain ou possible : {a}" for a in al_vegan]
    r += [f"produit animal : {n}" for n in noms if n in PRODUITS_ANIMAUX]
    r += [f"incertain vegan : {n}" for n in noms if n in INCERTAIN_VEGAN]
    if inconnus:
        r.append(f"allergène inconnu : {', '.join(inconnus)}")
    verdict("vegan", r)

    seuil_leger = SEUILS_LEGER_KCAL.get(typ)
    if seuil_leger is None:
        verdict("leger", [f"type {typ} : pas de tag leger"])
    elif calc is None:
        verdict("leger", ["nutrition non calculable"])
    elif calc[0] > seuil_leger:
        verdict("leger", [f"{calc[0]} kcal/portion > seuil leger {typ} {seuil_leger}"])
    else:
        verdict("leger", [])

    # --- diabète / prédiabète ---
    r = []
    if calc is None:
        r.append("nutrition non calculable")
    else:
        seuil = seuils.get(typ, seuils["plat"])
        if calc[2] > seuil:
            r.append(f"glucides {calc[2]} g/portion > seuil {typ} {seuil} g")
        if typ == "collation" and calc[0] > COLLATION_KCAL_MAX:
            r.append(f"collation {calc[0]} kcal > {COLLATION_KCAL_MAX} kcal")
    r += [f"produit sucrant/jus : {n}" for n in dict.fromkeys(noms)
          if est_sucrant(n)]
    for n in CHOCOLAT_85 & set(noms):
        if grammes.get(n, 0) > CHOCOLAT_85_MAX_G_PORTION:
            r.append(f"{n} : {grammes[n]:.0f} g/portion > {CHOCOLAT_85_MAX_G_PORTION} g")
    g_fruits_secs = sum(grammes.get(n, 0) for n in FRUITS_SECS)
    if g_fruits_secs > FRUITS_SECS_MAX_G_PORTION:
        r.append(f"fruits secs {g_fruits_secs:.0f} g/portion > {FRUITS_SECS_MAX_G_PORTION} g")
    if alcool:
        r.append(f"alcool : {', '.join(alcool)}")
    if placeholder or ingredient_inconnu:
        r.append("composition inconnue (placeholder/ingrédient inconnu)")
    verdict("diabete", r)
    verdict("prediabete", list(r))

    # --- sans-gluten / coeliaque / sans-lactose (fail-closed allergène) ---
    def sans_allergene(allergene):
        rr = []
        if allergene in certains:
            rr.append(f"allergène {allergene} certain")
        if allergene in possibles:
            rr.append(f"allergène {allergene} possible (transformé/traces)")
        if inconnus:
            rr.append(f"allergène inconnu : {', '.join(inconnus)}")
        if placeholder or ingredient_inconnu:
            rr.append("composition inconnue (placeholder/ingrédient inconnu)")
        return rr

    verdict("sans-gluten", sans_allergene("gluten"))
    r = sans_allergene("gluten")
    risque = [n for n in dict.fromkeys(noms) if n in RISQUE_CONTAMINATION_GLUTEN]
    if risque:
        r.append(f"risque contamination gluten (transformé/avoine) : {', '.join(risque)}")
    verdict("coeliaque", r)
    verdict("sans-lactose", sans_allergene("lait"))

    # --- tags par exclusions de template ---
    for tag, exclus in EXCLUSIONS_TAGS.items():
        r = [f"aliment exclu du repère {tag} : {n}"
             for n in dict.fromkeys(noms) if n in exclus]
        if tag in TAGS_SANS_ALCOOL and alcool:
            r.append(f"alcool : {', '.join(alcool)}")
        if placeholder or ingredient_inconnu:
            r.append("composition inconnue (placeholder/ingrédient inconnu)")
        if tag == "endometriose" and len(set(noms) & ENDOMETRIOSE_FAVOR) < 2:
            r.append("moins de 2 aliments FAVOR du template endométriose")
        verdict(tag, r)

    return {
        "type": typ, "type_explicite": type_explicite,
        "ingredients": noms, "grammes_portion": grammes,
        "nutrition_calculee": calc, "problemes_nutrition": problemes_nutrition,
        "problemes_ingredients": problemes,
        "allergenes": sorted(certains), "allergenes_possibles": sorted(possibles),
        "allergenes_inconnus": inconnus, "raisons_allergenes": raisons_al,
        "placeholder": placeholder, "ingredient_inconnu": ingredient_inconnu,
        "alcool": alcool, "prix_inconnu": prix_inconnu,
        "quantites_absurdes": absurdes, "tags": tags,
        "tags_sante_ok": [t for t in TAGS_SANTE if tags[t][0]],
        "tags_regime_ok": [t for t in TAGS_REGIME if tags[t][0]],
    }


def meta_sante(analyse):
    """Méta compacte à écrire dans la copie corrigée (fail-closed lisible
    par l'app / Claude sans toucher aux scripts compactés)."""
    return {
        "version": VERSION_SANTE,
        "allergenes": analyse["allergenes"],
        "allergenes_possibles": analyse["allergenes_possibles"],
        "allergenes_inconnus": analyse["allergenes_inconnus"],
        "alcool": bool(analyse["alcool"]),
        "prix_inconnu": analyse["prix_inconnu"],
        "tags_sante": analyse["tags_sante_ok"],
        "tags_regime": analyse["tags_regime_ok"],
    }


# ───────────────────────── verifier_catalogue (étendu) ─────────────────────────
# Base : verifier_catalogue.py d'origine (structure, champs, nutrition,
# doublons, sauces, substitutions, référence/numéros). Ajouts audit 17/12 :
# allergènes al obligatoire/inconnu/possibles, tags régime/santé validés
# (présent mais faux = ERREUR), comptages par maladie + multi-maladies,
# méta source/type/statut, quantités absurdes, prix absent, diabète
# (seuils glucides/portion + sucrants), photos par slug (collisions 70 car.,
# index optionnel). Fail-closed : inconnu != absent.

TOL_KCAL = (15, 0.08)
TOL_MACRO = (3, 0.15)
KCAL_MIN, KCAL_MAX = 60, 1100
TEMPS_MIN, TEMPS_MAX = 3, 300
TYPES_SANS_BORNES_KCAL = {"sauce", "brique", "base", "accompagnement",
                          "dessert", "entree", "boisson"}
NOMS_NUTRITION = ("kcal", "protéines", "glucides", "lipides")


class Rapport:
    def __init__(self):
        self.remarques = []

    def ajouter(self, niveau, regle, message, numero=None, titre=""):
        self.remarques.append({"niveau": niveau, "regle": regle,
                               "numero": numero, "titre": titre,
                               "message": message})

    def erreur(self, regle, message, numero=None, titre=""):
        self.ajouter("ERREUR", regle, message, numero, titre)

    def avert(self, regle, message, numero=None, titre=""):
        self.ajouter("AVERTISSEMENT", regle, message, numero, titre)

    def nb(self, niveau):
        return sum(1 for r in self.remarques if r["niveau"] == niveau)


def hors_tolerance(attendu, enregistre, tol):
    absolu, relatif = tol
    return abs(attendu - enregistre) > max(absolu, relatif * abs(attendu))


def verifier_structure(cat, rap):
    if not isinstance(cat, list):
        rap.erreur("structure", "le catalogue n'est pas un tableau JSON")
        return False
    for i, ligne in enumerate(cat):
        if not isinstance(ligne, list) or len(ligne) != 12:
            n = len(ligne) if isinstance(ligne, list) else type(ligne).__name__
            rap.erreur("structure",
                       f"la ligne doit être une liste de 12 champs (trouvé : {n})",
                       i, titre_de(ligne))
        elif not isinstance(ligne[11], dict):
            rap.erreur("structure", "le 12e champ (méta) doit être un objet",
                       i, titre_de(ligne))
    return True


def verifier_champs(i, ligne, rap):
    t, m, ok = ligne[1] if isinstance(ligne[1], str) else "", ligne[11], True

    def manque(msg):
        nonlocal ok
        ok = False
        rap.erreur("champs", msg, i, t)

    if not isinstance(ligne[0], str) or not ligne[0].strip():
        manque("emoji (champ 0) vide")
    if not isinstance(ligne[1], str) or not ligne[1].strip():
        manque("titre (champ 1) vide")
    elif ligne[1] != ligne[1].strip() or "  " in ligne[1]:
        rap.avert("champs", "titre avec espaces en trop", i, t)
    if not est_nombre(ligne[2]) or ligne[2] <= 0:
        manque(f"temps (champ 2) invalide : {ligne[2]!r}")
    elif not TEMPS_MIN <= ligne[2] <= TEMPS_MAX:
        rap.avert("bornes", f"temps inhabituel : {ligne[2]} min", i, t)
    if not isinstance(ligne[3], str) or not ligne[3].strip():
        manque("tags (champ 3) vides")
    if not isinstance(ligne[4], str) or not ligne[4].strip():
        manque("ingrédients (champ 4) vides")
    etapes_meta = m.get("steps")
    if etapes_meta is not None:
        if not isinstance(etapes_meta, list) or not etapes_meta or not all(
                isinstance(s, dict) and str(s.get("text", "")).strip()
                for s in etapes_meta):
            manque("méta.steps vide ou mal formé (chaque étape : {text, timer})")
    elif isinstance(ligne[5], str) and ligne[5].strip():
        rap.avert("meta", "méta.steps absent (étapes seulement en champ 5)", i, t)
    if not isinstance(ligne[5], str) or not ligne[5].strip():
        if not etapes_meta:
            manque("étapes (champ 5) vides et pas de méta.steps")
    elif len(ligne[5]) < 60 and not etapes_meta:
        rap.avert("etapes", f"étapes très courtes ({len(ligne[5])} caractères)", i, t)
    if not isinstance(ligne[6], str):
        manque(f"champ 6 doit être un texte (trouvé {type(ligne[6]).__name__})")
    for k, nom in zip(range(7, 11), NOMS_NUTRITION):
        if not est_nombre(ligne[k]) or ligne[k] < 0:
            manque(f"{nom} (champ {k}) invalide : {ligne[k]!r}")
    if "portions" in m and (not est_nombre(m["portions"]) or m["portions"] <= 0):
        manque(f"méta.portions invalide : {m['portions']!r}")
    # Méta source/type/statut (LISEZ-MOI : au minimum source, type, statut,
    # steps). Absent = avertissement (legacy), valeur inconnue = erreur
    # pour type, avertissement pour statut (vocabulaire à confirmer).
    if not m.get("source"):
        rap.avert("meta", "méta.source absent", i, t)
    if not m.get("type"):
        rap.avert("meta", "méta.type absent (seuil diabète/leger par défaut plat)",
                  i, t)
    elif m["type"] not in TYPES_CONNUS:
        manque(f"méta.type inconnu : {m['type']!r} (attendu {sorted(TYPES_CONNUS)})")
    if not m.get("statut"):
        rap.avert("meta", "méta.statut absent", i, t)
    elif m["statut"] not in STATUTS_CONNUS:
        rap.avert("meta", f"méta.statut inhabituel : {m['statut']!r}", i, t)
    return ok


def verifier_ingredients_table(table, rap, prix=None):
    """Contrôles sur ingredients.json lui-même : al obligatoire, codes,
    nutrition, prix. Une remarque par ingrédient (numero=None)."""
    for nom, e in sorted(table.items()):
        if not isinstance(e, dict):
            rap.erreur("ingredients", f"« {nom} » : entrée non-objet")
            continue
        if "al" not in e:
            rap.erreur("allergenes",
                       f"« {nom} » : champ al absent (fail-closed : inconnu, "
                       "pas « sans allergène »)")
        elif not isinstance(e["al"], list):
            rap.erreur("allergenes", f"« {nom} » : al doit être une liste")
        else:
            for a in e["al"]:
                if a not in ALLERGENES_UE14:
                    rap.erreur("allergenes",
                               f"« {nom} » : code allergène inconnu « {a} »")
            if nom in CORRECTIONS_AL_CERTAINES:
                manquants = set(CORRECTIONS_AL_CERTAINES[nom]) - set(e["al"])
                if manquants:
                    rap.erreur("allergenes",
                               f"« {nom} » : allergène(s) certain(s) absent(s) "
                               f"de al : {sorted(manquants)}")
            if nom in GENERIQUE_INCONNU and not e.get("al_inconnu"):
                rap.erreur("allergenes",
                           f"« {nom} » : générique avec al={e['al']} non fondé "
                           "(variante inconnue : al_inconnu ou préciser)")
            if "lupin" in normaliser(nom) and "lupin" not in e["al"]:
                rap.erreur("allergenes",
                           f"« {nom} » : lupin dans le nom, absent de al")
        for champ in ("al_possibles", "al_may_contain"):
            v = e.get(champ)
            if v is not None and (not isinstance(v, list)
                                  or any(a not in ALLERGENES_UE14 for a in v)):
                rap.erreur("allergenes",
                           f"« {nom} » : {champ} mal formé ou code inconnu")
        if nom in AL_POSSIBLES_TRANSFORMES and not (
                e.get("al_possibles") or e.get("al_may_contain")):
            rap.avert("allergenes",
                      f"« {nom} » : transformé sans al_possibles "
                      f"(possibles proposés : {AL_POSSIBLES_TRANSFORMES[nom]}, "
                      "à trancher sur étiquette)")
        if not e.get("n"):
            rap.avert("ingredients",
                      f"« {nom} » : nutrition absente (champ n), recettes "
                      "utilisatrices non calculables")
        if prix is not None and nom not in prix:
            rap.avert("prix", f"« {nom} » : prix absent (afficher « prix "
                              "inconnu », jamais 0 €)")


def verifier_recette_sante(i, ligne, table, rap, prix=None, strict_tags=False):
    """Tags, diabète, allergènes, quantités, prix pour une recette.
    Renvoie l'analyse (pour comptages)."""
    t = titre_de(ligne)
    analyse = analyser_recette(ligne, table, prix)
    tags = [x for x in str(ligne[3]).split(",") if x]
    for tag in TAGS_GERES:
        ok, raisons = analyse["tags"][tag]
        if tag in tags and not ok:
            rap.erreur("tags-sante" if tag in TAGS_SANTE else "tags",
                       f"tag « {tag} » faux : {'; '.join(raisons)}", i, t)
        elif strict_tags and ok and tag not in tags:
            rap.avert("tags-sante" if tag in TAGS_SANTE else "tags",
                      f"tag « {tag} » manquant (critères OK, généré par "
                      "corriger_catalogue.py)", i, t)
    # Doublons de tags / casse.
    if len(tags) != len(set(tags)):
        rap.avert("tags", "tag en double dans le champ 3", i, t)
    for tag in tags:
        if tag != tag.strip() or tag != tag.lower():
            rap.avert("tags", f"tag « {tag} » : espaces/majuscules", i, t)
    if analyse["placeholder"]:
        rap.erreur("sante", "placeholder : composition inconnue, exclue des "
                            "profils stricts, aucun tag santé/régime", i, t)
    if analyse["allergenes_inconnus"] and not analyse["placeholder"]:
        rap.avert("allergenes",
                  "allergène inconnu (fail-closed, exclue des profils "
                  f"stricts) : {', '.join(analyse['allergenes_inconnus'])}", i, t)
    if analyse["quantites_absurdes"]:
        rap.avert("quantites", "quantité(s) absurde(s) : "
                  + "; ".join(analyse["quantites_absurdes"]), i, t)
    if analyse["prix_inconnu"]:
        rap.avert("prix", "prix inconnu (ne pas compter 0 €) : "
                  + ", ".join(analyse["prix_inconnu"]), i, t)
    return analyse


def verifier_nutrition(i, ligne, table, rap, champs_ok):
    t = ligne[1]
    calc, problemes = calculer_nutrition(ligne, table)
    for p in problemes:
        rap.erreur("ingredients", p, i, t)
    if calc is None or not champs_ok:
        return
    m = ligne[11]
    ecarts = []
    for k, nom in enumerate(NOMS_NUTRITION):
        tol = TOL_KCAL if k == 0 else TOL_MACRO
        if hors_tolerance(calc[k], ligne[7 + k], tol):
            ecarts.append(f"{nom} {ligne[7 + k]} enregistré, {calc[k]} calculé")
    if ecarts:
        cause = ""
        if not m.get("entier") and m.get("portions") not in (None, 4):
            cause = (f" — méta.portions vaut {m['portions']} sans « entier » : "
                     "l'app lit les quantités comme pour 4 personnes")
        rap.erreur("nutrition", "nutrition incohérente avec ingredients.json : "
                   + " ; ".join(ecarts) + cause, i, t)
    elif not m.get("entier") and m.get("portions") not in (None, 4):
        rap.avert("portions", f"méta.portions vaut {m['portions']} sans "
                              "« entier » : l'app lit les quantités comme "
                              "pour 4 personnes", i, t)
    typ = m.get("type")
    tags = set(str(ligne[3]).split(","))
    if typ not in TYPES_SANS_BORNES_KCAL and not tags & TYPES_SANS_BORNES_KCAL:
        if not KCAL_MIN <= calc[0] <= KCAL_MAX:
            rap.avert("bornes", f"{calc[0]} kcal par portion, inhabituel "
                                "pour un plat", i, t)


def verifier_photos(cat, rap, index_photos=None):
    """Slug photo (70 car.) : collisions entre actives, titres tronqués,
    et si un index de slugs est fourni : absentes / orphelines."""
    slugs = defaultdict(list)
    for i, ligne in enumerate(cat):
        if not ligne_valide(ligne) or not est_active(ligne):
            continue
        s = slug_photo(titre_de(ligne))
        slugs[s].append(i)
        if len(re.sub(r"[^a-z0-9]+", "-",
                      normaliser(titre_de(ligne))).strip("-")) > 70:
            rap.avert("photos", "slug titre > 70 caractères (tronqué côté "
                                "OVH, risque de collision/variante)", i,
                      titre_de(ligne))
        photo_meta = meta_de(ligne).get("photo") or meta_de(ligne).get("image")
        if photo_meta and slug_photo(str(photo_meta)) != s:
            rap.avert("photos", f"méta.photo « {photo_meta} » != slug du "
                                f"titre « {s} »", i, titre_de(ligne))
    for s, nums in slugs.items():
        if len(nums) > 1:
            for i in nums:
                autres = ", ".join(f"n° {j}" for j in nums if j != i)
                rap.erreur("photos", f"collision slug photo « {s} » avec "
                                     f"{autres} (même photo servie)", i,
                           titre_de(cat[i]))
    if index_photos is not None:
        index = set(index_photos)
        for i, ligne in enumerate(cat):
            if not ligne_valide(ligne) or not est_active(ligne):
                continue
            if slug_photo(titre_de(ligne)) not in index:
                rap.avert("photos", "photo absente de l'index fourni "
                                    "(slug introuvable)", i, titre_de(ligne))
        for s in sorted(index - set(slugs)):
            rap.avert("photos", f"photo orpheline dans l'index : « {s} »")


def verifier_actives(cat, table, rap, groupe_de=None, prix=None,
                     strict_tags=False):
    groupe_de = groupe_de or {}
    titres, signatures, titres_actifs = defaultdict(list), defaultdict(list), set()
    comptages = {t: {"criteres_ok": 0, "tagues": 0, "faux": 0, "manquants": 0}
                 for t in TAGS_GERES}
    multi = []
    for i, ligne in enumerate(cat):
        if not ligne_valide(ligne) or not est_active(ligne):
            continue
        champs_ok = verifier_champs(i, ligne, rap)
        if isinstance(ligne[4], str) and ligne[4].strip():
            verifier_nutrition(i, ligne, table, rap, champs_ok)
            analyse = verifier_recette_sante(i, ligne, table, rap, prix,
                                             strict_tags)
            tags = [x for x in str(ligne[3]).split(",") if x]
            for tag in TAGS_GERES:
                ok = analyse["tags"][tag][0]
                comptages[tag]["criteres_ok"] += bool(ok)
                comptages[tag]["tagues"] += tag in tags
                comptages[tag]["faux"] += tag in tags and not ok
                comptages[tag]["manquants"] += ok and tag not in tags
            if len(analyse["tags_sante_ok"]) >= 3:
                multi.append({"numero": i, "titre": titre_de(ligne),
                              "tags_sante": analyse["tags_sante_ok"]})
            liste, _ = lire_ingredients(ligne[4])
            if not ligne[11].get("variante_de"):
                signatures[frozenset(n for n, *_ in liste)].append(i)
        if isinstance(ligne[1], str) and ligne[1].strip():
            titres[normaliser(ligne[1])].append(i)
            titres_actifs.add(ligne[1])
    for nums in titres.values():
        if len(nums) > 1:
            for i in nums:
                autres = ", ".join(f"n° {j}" for j in nums if j != i)
                rap.erreur("doublon", f"même titre qu'une autre recette "
                                      f"active ({autres})", i, cat[i][1])
    for nums in signatures.values():
        if len({groupe_de.get(cat[i][1]) for i in nums}) == 1 and \
                groupe_de.get(cat[nums[0]][1]):
            continue
        if len(nums) > 1:
            for i in nums:
                autres = ", ".join(f"n° {j}" for j in nums if j != i)
                rap.avert("quasi-doublon", f"mêmes ingrédients que {autres}",
                          i, cat[i][1])
    for i, ligne in enumerate(cat):
        if not ligne_valide(ligne) or not est_active(ligne):
            continue
        sauces = meta_de(ligne).get("sauces") or []
        if not isinstance(sauces, list):
            rap.erreur("sauces", "méta.sauces doit être une liste de titres",
                       i, ligne[1])
            continue
        for s in sauces:
            if s not in titres_actifs:
                rap.erreur("sauces", f"sauce « {s} » introuvable parmi les "
                                     "recettes actives", i, ligne[1])
    return comptages, multi


def verifier_quarantaine(cat, rap):
    for i, ligne in enumerate(cat):
        if ligne_valide(ligne) and not est_active(ligne) \
                and not titre_de(ligne).strip():
            rap.avert("quarantaine", "recette en quarantaine sans titre", i)


def comparer_reference(cat, ref, rap):
    resume = {"reference": len(ref), "actuel": len(cat),
              "ajoutees": max(0, len(cat) - len(ref)), "titres_changes": 0,
              "mises_en_quarantaine": 0, "sorties_de_quarantaine": 0,
              "modifiees": 0}
    if len(cat) < len(ref):
        rap.erreur("lignes", f"le catalogue a perdu {len(ref) - len(cat)} "
                             f"ligne(s) : {len(ref)} avant, {len(cat)} "
                             "maintenant. Ne jamais supprimer une ligne : "
                             "mettre la recette en quarantaine (méta.quarantaine).")
    places = defaultdict(set)
    for j, ligne in enumerate(ref):
        places[normaliser(titre_de(ligne))].add(j)
    deplacees = []
    for i in range(min(len(cat), len(ref))):
        a, n = ref[i], cat[i]
        if a != n:
            resume["modifiees"] += 1
        ta, tn = normaliser(titre_de(a)), normaliser(titre_de(n))
        if ta != tn:
            resume["titres_changes"] += 1
            ailleurs = [j for j in places.get(tn, ()) if j != i and (
                j >= len(cat)
                or normaliser(titre_de(cat[j])) != normaliser(titre_de(ref[j])))]
            if ailleurs:
                deplacees.append((i, ailleurs[0]))
        if est_active(a) and not est_active(n):
            resume["mises_en_quarantaine"] += 1
        if not est_active(a) and est_active(n):
            resume["sorties_de_quarantaine"] += 1
            rap.avert("quarantaine", "recette sortie de quarantaine : "
                                     "vérifier que c'est voulu", i, titre_de(n))
    for i, j in deplacees:
        rap.erreur("numeros", f"cette recette était au n° {j} : les numéros "
                              "ont été décalés (ligne supprimée ou insérée "
                              "au milieu ?)", i, titre_de(cat[i]))
    resume["deplacees"] = len(deplacees)
    return resume


def verifier_substitutions(cat, subs, rap, table=None):
    groupes = (subs or {}).get("groupes") or {}
    actives = {l[1]: l for l in cat if ligne_valide(l) and est_active(l)}
    for nom, g in groupes.items():
        opts = g.get("options") or []
        if not opts:
            rap.erreur("substitutions", f"groupe « {nom} » sans option")
        for o in opts:
            if o.get("titre") not in actives:
                rap.erreur("substitutions",
                           f"groupe « {nom} » : composant « {o.get('titre')} » "
                           "introuvable parmi les recettes actives")
            if not isinstance(o.get("equip", []), list):
                rap.erreur("substitutions",
                           f"groupe « {nom} » : « equip » doit être une liste "
                           f"({o.get('titre')})")
    for i, ligne in enumerate(cat):
        if not ligne_valide(ligne) or not est_active(ligne):
            continue
        pt = meta_de(ligne).get("plat_type")
        if pt is None:
            continue
        places = pt.get("places") if isinstance(pt, dict) else None
        if not places:
            rap.erreur("substitutions", "méta.plat_type sans places", i, ligne[1])
            continue
        roles = {p.get("role") for p in places}
        for p in places:
            if p.get("groupe") not in groupes:
                rap.erreur("substitutions",
                           f"place « {p.get('role')} » : groupe "
                           f"« {p.get('groupe')} » absent de substitutions.json",
                           i, ligne[1])
        for champ in ("titre", "service"):
            for r in re.findall(r"\{(\w+)\}", str(pt.get(champ, ""))):
                if r not in roles:
                    rap.erreur("substitutions",
                               f"plat_type.{champ} cite « {{{r}}} », qui n'est "
                               "pas une place", i, ligne[1])


def charger_json(chemin, quoi):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        print(f"Impossible de lire {quoi} ({chemin}) : {e}", file=sys.stderr)
        sys.exit(2)


def charger_git(ref, chemin):
    try:
        sortie = subprocess.run(["git", "show", f"{ref}:{chemin}"],
                                capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError) as e:
        msg = e.stderr.decode("utf-8", "replace").strip() \
            if hasattr(e, "stderr") and e.stderr else e
        print(f"Impossible de lire {chemin} dans git ({ref}) : {msg}",
              file=sys.stderr)
        sys.exit(2)
    return json.loads(sortie.stdout.decode("utf-8"))


def ecrire_markdown(chemin, rap, stats, resume, comptages=None, multi=None):
    lignes = ["# Vérification du catalogue", ""]
    lignes.append(f"- Lignes : {stats['lignes']} ({stats['actives']} actives, "
                  f"{stats['quarantaine']} en quarantaine)")
    if resume:
        lignes.append(f"- Référence : {resume['reference']} lignes ; "
                      f"{resume['ajoutees']} ajoutée(s), {resume['modifiees']} "
                      f"modifiée(s), {resume['titres_changes']} titre(s) "
                      f"changé(s), {resume['mises_en_quarantaine']} mise(s) en "
                      f"quarantaine, {resume['sorties_de_quarantaine']} "
                      "sortie(s) de quarantaine")
    lignes.append(f"- **{rap.nb('ERREUR')} erreur(s)**, "
                  f"{rap.nb('AVERTISSEMENT')} avertissement(s)")
    if comptages:
        lignes += ["", "## Comptages par maladie / régime (tags santé)", "",
                   "Un tag = critères ingrédients/nutrition/allergènes OK "
                   "(fail-closed). Aucune promesse médicale.", "",
                   "| Tag | Critères OK | Taguées | Fausses (erreur) | Manquantes |",
                   "|---|---|---|---|---|"]
        for t in TAGS_GERES:
            c = comptages[t]
            lignes.append(f"| {t} | {c['criteres_ok']} | {c['tagues']} | "
                          f"{c['faux']} | {c['manquants']} |")
    if multi is not None:
        lignes += ["", f"## Recettes multi-maladies (≥ 3 tags santé) : {len(multi)}", ""]
        for m in multi:
            lignes.append(f"- n° {m['numero']} « {m['titre']} » : "
                          + ", ".join(m["tags_sante"]))
    for niveau, titre in (("ERREUR", "Erreurs (bloquantes)"),
                          ("AVERTISSEMENT", "Avertissements (à relire)")):
        liste = [r for r in rap.remarques if r["niveau"] == niveau]
        if not liste:
            continue
        lignes += ["", f"## {titre}", "", "| N° | Recette | Règle | Détail |",
                   "|---|---|---|---|"]
        for r in liste:
            num = "" if r["numero"] is None else r["numero"]
            det = r["message"].replace("|", "\\|")
            lignes.append(f"| {num} | {r['titre'].replace('|', '/')} | "
                          f"{r['regle']} | {det} |")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes) + "\n")


def verifier(cat, table, ref=None, subs=None, prix=None, strict_tags=False,
             index_photos=None):
    rap, resume, comptages, multi = Rapport(), None, None, []
    if verifier_structure(cat, rap):
        verifier_ingredients_table(table, rap, prix)
        groupe_de = {o.get("titre"): nom
                     for nom, g in ((subs or {}).get("groupes") or {}).items()
                     for o in g.get("options") or []}
        comptages, multi = verifier_actives(cat, table, rap, groupe_de, prix,
                                            strict_tags)
        if subs is not None:
            verifier_substitutions(cat, subs, rap, table)
        verifier_photos(cat, rap, index_photos)
        verifier_quarantaine(cat, rap)
        if ref is not None:
            resume = comparer_reference(cat, ref, rap)
    return rap, resume, comptages, multi


def main(argv=None):
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Vérifie data/recettes.json "
                                            "(étendu santé/tags).")
    p.add_argument("--catalogue", default="data/recettes.json")
    p.add_argument("--ingredients", default="data/ingredients.json")
    p.add_argument("--substitutions", default=None,
                   help="défaut : data/substitutions.json à côté du catalogue, "
                        "si elle existe")
    p.add_argument("--prix", default=None,
                   help="défaut : data/prix.json à côté du catalogue, si présent")
    p.add_argument("--photos-index", default=None,
                   help="JSON : liste de slugs photo ou objet {slug: ...} "
                        "(export OVH photos_plats / assets/photos)")
    p.add_argument("--strict-tags", action="store_true",
                   help="avertir aussi quand un tag santé/régime mérité est "
                        "absent (sinon seulement compté)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--reference")
    g.add_argument("--git")
    p.add_argument("--rapport")
    p.add_argument("--json")
    p.add_argument("--max", type=int, default=40)
    a = p.parse_args(argv)

    cat = charger_json(a.catalogue, "le catalogue")
    brut = charger_json(a.ingredients, "la table des ingrédients")
    table = brut.get("ingredients", brut) if isinstance(brut, dict) else {}
    ref = None
    if a.reference:
        ref = charger_json(a.reference, "la référence")
    elif a.git:
        ref = charger_git(a.git, "data/recettes.json"
                          if a.catalogue == "data/recettes.json" else a.catalogue)
    if ref is not None and not isinstance(ref, list):
        print("La référence n'est pas un tableau JSON.", file=sys.stderr)
        return 2
    dossier = os.path.dirname(os.path.abspath(a.catalogue))
    chemin_subs = a.substitutions or os.path.join(dossier, "substitutions.json")
    subs = charger_json(chemin_subs, "la table de substitution") \
        if os.path.exists(chemin_subs) else None
    chemin_prix = a.prix or os.path.join(dossier, "prix.json")
    prix = None
    if os.path.exists(chemin_prix):
        brut_prix = charger_json(chemin_prix, "la table des prix")
        prix = brut_prix.get("prix", brut_prix) if isinstance(brut_prix, dict) else {}
    else:
        print(f"Prix non vérifiés : {chemin_prix} absent.")
    index_photos = None
    if a.photos_index:
        brut_idx = charger_json(a.photos_index, "l'index photos")
        index_photos = list(brut_idx) if isinstance(brut_idx, (list, dict)) else []

    rap, resume, comptages, multi = verifier(
        cat, table, ref, subs, prix, a.strict_tags, index_photos)
    lignes = cat if isinstance(cat, list) else []
    actives = sum(1 for l in lignes if ligne_valide(l) and est_active(l))
    stats = {"lignes": len(lignes), "actives": actives,
             "quarantaine": len(lignes) - actives}
    print(f"Catalogue : {stats['lignes']} lignes ({stats['actives']} actives, "
          f"{stats['quarantaine']} en quarantaine)")
    if resume:
        print(f"Référence : {resume['reference']} lignes → "
              f"{resume['ajoutees']} ajoutée(s), {resume['modifiees']} "
              f"modifiée(s), {resume['titres_changes']} titre(s) changé(s), "
              f"{resume['mises_en_quarantaine']} mise(s) en quarantaine")
    else:
        print("Pas de référence : le contrôle « lignes et numéros » n'a pas "
              "été fait (--reference ou --git).")
    if comptages:
        print("Comptages tags (critères OK / taguées / fausses / manquantes) :")
        for t in TAGS_GERES:
            c = comptages[t]
            print(f"  {t} : {c['criteres_ok']} / {c['tagues']} / "
                  f"{c['faux']} / {c['manquants']}")
        print(f"Multi-maladies (≥3 tags santé) : {len(multi)}")
        for m in multi[:20]:
            print(f"  n° {m['numero']} « {m['titre']} » : "
                  + ", ".join(m["tags_sante"]))
    for niveau in ("ERREUR", "AVERTISSEMENT"):
        liste = [r for r in rap.remarques if r["niveau"] == niveau]
        for r in liste[:a.max]:
            num = "" if r["numero"] is None else f"n° {r['numero']} "
            tit = f"« {r['titre']} » " if r["titre"] else ""
            print(f"{niveau} [{r['regle']}] {num}{tit}: {r['message']}")
        if len(liste) > a.max:
            print(f"… et {len(liste) - a.max} autre(s) {niveau.lower()}(s) "
                  "(voir --rapport).")
    print(f"Bilan : {rap.nb('ERREUR')} erreur(s), "
          f"{rap.nb('AVERTISSEMENT')} avertissement(s).")
    if a.rapport:
        ecrire_markdown(a.rapport, rap, stats, resume, comptages, multi)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"stats": stats, "reference": resume,
                       "comptages_tags": comptages, "multi_maladies": multi,
                       "remarques": rap.remarques}, f, ensure_ascii=False,
                      indent=1)
    return 1 if rap.nb("ERREUR") else 0


if __name__ == "__main__":
    sys.exit(main())
