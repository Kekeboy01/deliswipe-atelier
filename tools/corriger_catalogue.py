#!/usr/bin/env python3
"""Correction santé du catalogue DeliSwipe (audit recettes 17/12/2026).

À lancer par Claude sur le catalogue COMPLET (data/recettes.json), en copie :
  python3 tools/corriger_catalogue.py                 # dry-run + comptages
  python3 tools/corriger_catalogue.py --rapport rapport-corrections.md --json rapport-corrections.json
  python3 tools/corriger_catalogue.py --apply --out data/recettes-corrige.json --ingredients-out data/ingredients-corrige.json --rapport rapport-corrections.md --json rapport-corrections.json

Ce que fait le script (recettes actives uniquement) :
  - nutrition recalculée depuis ingredients.json (champs 7-10) ;
  - tags régime + santé RECALCULÉS, multi-tags par recette : vegetarien,
    vegan, leger, diabete, prediabete, sans-gluten, coeliaque (distinct,
    plus strict), sans-lactose, grossesse, hta, cholesterol, reflux,
    crohn, rch, sii, goutte, ulcere, dyspepsie, endometriose.
    Un plat peut correspondre à plusieurs maladies. Tag présent mais faux
    = retiré ; critères OK = ajouté. Fail-closed : allergène inconnu /
    possible / placeholder / nutrition non calculable = pas de tag concerné.
    Un tag signifie « compatible avec les critères documentés », jamais une
    promesse médicale (voir doc-sante-pour-claude.md pour les seuils) ;
  - diabète : seuils glucides/portion par type (plat 60, petit_dejeuner 45,
    entree 25, dessert 30, collation 20 et 200 kcal, boisson 15,
    sauce/brique/base 20, accompagnement 45) + exclusion sucrants/jus
    (citron autorisé), chocolat noir 85 % ≤ 20 g/portion, fruits secs
    ≤ 15 g/portion, alcool exclu ;
  - méta.sante compacte par recette (allergènes certains/possibles/inconnus,
    alcool, prix inconnu, tags) pour que l'app exclue en fail-closed sans
    toucher aux scripts compactés ;
  - prix inconnu signalé par recette (jamais compté 0 €) ;
  - copie ingrédients corrigée proposée : al certaines (germes de soja,
    pignons de pin, levure maltée), al vide à valider, al_possibles des
    transformés, lait végétal générique en al_inconnu.

Sûreté : dry-run par défaut ; --apply exige --out différent de l'entrée ;
jamais de suppression, déplacement ou réordonnancement (numéro = position,
vérifié par assertion) ; quarantaine seulement si --quarantaine-placeholder.
Code de sortie : 0, 1 avec --strict s'il reste des problèmes, 2 si illisible.
"""
import argparse
import copy
import json
import os
import re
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


# ───────────────────────── corriger_catalogue ─────────────────────────

def charger_json(chemin, quoi):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        print(f"Impossible de lire {quoi} ({chemin}) : {e}", file=sys.stderr)
        sys.exit(2)


def table_ingredients(brut):
    return brut.get("ingredients", brut) if isinstance(brut, dict) else {}


def table_prix(brut):
    if not isinstance(brut, dict):
        return {}
    p = brut.get("prix", brut)
    return p if isinstance(p, dict) else {}


def corriger_ingredients(brut):
    """Copie corrigée de ingredients.json + liste des changements.

    Ne supprime rien, ne réordonne pas les clés existantes. Les ajouts sont
    marqués al_source / al_possibles_source pour relecture humaine.
    """
    copie = copy.deepcopy(brut)
    table = table_ingredients(copie)
    changements = []
    for nom, e in table.items():
        if not isinstance(e, dict):
            continue
        if nom in GENERIQUE_INCONNU and not e.get("al_inconnu"):
            e["al_inconnu"] = True
            e["al_source"] = (f"{VERSION_SANTE} : générique, allergène selon "
                              "variante — à préciser ou retirer de la table")
            changements.append(f"{nom} : al_inconnu=true (générique)")
        if nom in CORRECTIONS_AL_CERTAINES:
            al = e.get("al") if isinstance(e.get("al"), list) else []
            ajout = [a for a in CORRECTIONS_AL_CERTAINES[nom] if a not in al]
            if ajout or e.get("al") is None:
                e["al"] = sorted(set(al) | set(CORRECTIONS_AL_CERTAINES[nom]))
                e["al_source"] = f"{VERSION_SANTE} : correction certaine à valider"
                changements.append(f"{nom} : al={e['al']} (correction certaine)")
        elif e.get("al") is None and nom in AL_VIDE_A_VALIDER:
            e["al"] = []
            e["al_source"] = f"{VERSION_SANTE} : brut, al vide proposé à valider"
            changements.append(f"{nom} : al=[] proposé à valider")
        possibles = AL_POSSIBLES_TRANSFORMES.get(nom)
        if possibles:
            actuels = e.get("al_possibles") if isinstance(e.get("al_possibles"), list) else []
            nouveaux = sorted(set(actuels) | set(possibles)
                              - set(e.get("al") or []))
            if nouveaux != actuels:
                e["al_possibles"] = nouveaux
                e["al_possibles_source"] = (f"{VERSION_SANTE} : transformé, "
                                            "à trancher sur étiquettes")
                changements.append(f"{nom} : al_possibles={nouveaux}")
    return copie, changements


def corriger(cat, table, prix=None, options=None):
    """Renvoie (catalogue corrigé en mémoire, rapport dict).

    Jamais de suppression, déplacement ou réordonnancement : même nombre de
    lignes, mêmes titres aux mêmes numéros (vérifié avant écriture).
    """
    options = options or {}
    seuils = options.get("seuils_glucides")
    copie = copy.deepcopy(cat)
    rapport = {
        "version": VERSION_SANTE, "lignes": len(cat), "actives": 0,
        "changements": [], "problemes": [],
        "comptages_tags": {t: {"criteres_ok": 0, "tagues_avant": 0,
                               "tagues_apres": 0, "faux_retires": 0,
                               "ajoutes": 0} for t in TAGS_GERES},
        "multi_maladies": [], "nutrition_recalculee": 0,
        "prix_inconnu_recettes": 0, "quarantaines": [],
    }
    for i, ligne in enumerate(copie):
        if not ligne_valide(ligne) or not est_active(ligne):
            continue
        rapport["actives"] += 1
        titre = titre_de(ligne)
        analyse = analyser_recette(ligne, table, prix, seuils)
        tags_avant = [t for t in str(ligne[3]).split(",") if t]
        for t in TAGS_GERES:
            if t in tags_avant:
                rapport["comptages_tags"][t]["tagues_avant"] += 1
            if analyse["tags"][t][0]:
                rapport["comptages_tags"][t]["criteres_ok"] += 1
        # Tags gérés : retirer les faux, ajouter les vrais (multi-tags).
        geres = TAGS_GERES if options.get("tags_sante", True) else TAGS_REGIME
        tags_apres = [t for t in tags_avant if t not in geres]
        for t in geres:
            ok, raisons = analyse["tags"][t]
            if ok:
                tags_apres.append(t)
                if t not in tags_avant:
                    rapport["comptages_tags"][t]["ajoutes"] += 1
                    rapport["changements"].append(
                        {"numero": i, "titre": titre, "type": "tag_ajoute",
                         "detail": f"+{t}"})
            elif t in tags_avant:
                rapport["comptages_tags"][t]["faux_retires"] += 1
                rapport["changements"].append(
                    {"numero": i, "titre": titre, "type": "tag_faux_retire",
                     "detail": f"-{t} : {'; '.join(raisons)}"})
        # Ordre : tags non gérés d'origine, puis régime, puis santé (canonique).
        ordre = {t: n for n, t in enumerate(TAGS_GERES)}
        tete = [t for t in tags_apres if t not in geres]
        queue = sorted([t for t in tags_apres if t in geres],
                       key=lambda t: ordre[t])
        ligne[3] = ",".join(tete + queue)
        for t in TAGS_GERES:
            if t in queue:
                rapport["comptages_tags"][t]["tagues_apres"] += 1
        if len(analyse["tags_sante_ok"]) >= 3:
            rapport["multi_maladies"].append(
                {"numero": i, "titre": titre,
                 "tags_sante": analyse["tags_sante_ok"]})
        # Nutrition recalculée depuis ingredients.json.
        calc = analyse["nutrition_calculee"]
        if calc is not None and [ligne[7], ligne[8], ligne[9], ligne[10]] != calc:
            rapport["changements"].append(
                {"numero": i, "titre": titre, "type": "nutrition",
                 "detail": f"{ligne[7:11]} -> {calc}"})
            ligne[7], ligne[8], ligne[9], ligne[10] = calc
            rapport["nutrition_recalculee"] += 1
        if calc is None:
            rapport["problemes"].append(
                {"numero": i, "titre": titre, "type": "nutrition_impossible",
                 "detail": "; ".join(analyse["problemes_nutrition"])})
        if analyse["allergenes_inconnus"]:
            rapport["problemes"].append(
                {"numero": i, "titre": titre, "type": "allergene_inconnu",
                 "detail": ("exclue des profils stricts, aucun tag sans-*/"
                            f"coeliaque/vegan : {', '.join(analyse['allergenes_inconnus'])}")})
        if analyse["allergenes_possibles"]:
            rapport["problemes"].append(
                {"numero": i, "titre": titre, "type": "allergene_possible",
                 "detail": (f"{', '.join(analyse['allergenes_possibles'])} "
                           "(transformé/traces : exclue des profils stricts "
                           "concernés, étiquette à vérifier)")})
        if analyse["quantites_absurdes"]:
            rapport["problemes"].append(
                {"numero": i, "titre": titre, "type": "quantite_absurde",
                 "detail": "; ".join(analyse["quantites_absurdes"])})
        if analyse["prix_inconnu"]:
            rapport["prix_inconnu_recettes"] += 1
            rapport["problemes"].append(
                {"numero": i, "titre": titre, "type": "prix_inconnu",
                 "detail": ("prix inconnu (ne pas compter 0 €) : "
                            + ", ".join(analyse["prix_inconnu"]))})
        if options.get("meta_sante", "tout") == "tout":
            ligne[11]["sante"] = meta_sante(analyse)
        elif options.get("meta_sante") == "signale" and (
                analyse["allergenes_inconnus"]
                or analyse["allergenes_possibles"] or analyse["alcool"]
                or analyse["prix_inconnu"]):
            ligne[11]["sante"] = meta_sante(analyse)
        if options.get("quarantaine_placeholder") and analyse["placeholder"]:
            ligne[11]["quarantaine"] = (f"{VERSION_SANTE} : placeholder, "
                                        "composition inconnue")
            rapport["quarantaines"].append({"numero": i, "titre": titre})
    # Garde-fou numéros : aucune ligne perdue/déplacée.
    assert len(copie) == len(cat)
    assert all(titre_de(a) == titre_de(b) for a, b in zip(cat, copie)), \
        "titres/numéros modifiés : refus"
    rapport["changements"].sort(key=lambda c: (c["numero"], c["type"]))
    rapport["problemes"].sort(key=lambda c: (c["numero"], c["type"]))
    return copie, rapport


def ecrire_rapport_md(chemin, rapport, changements_ingredients):
    L = ["# Corrections catalogue — santé / tags (audit 17/12)", "",
         f"- Lignes : {rapport['lignes']} ({rapport['actives']} actives), "
         "aucune supprimée/déplacée/réordonnée",
         f"- Nutrition recalculée : {rapport['nutrition_recalculee']} recette(s)",
         f"- Recettes avec prix inconnu : {rapport['prix_inconnu_recettes']}",
         f"- Quarantaines posées : {len(rapport['quarantaines'])}", "",
         "Un tag santé = compatible avec les critères ingrédients / nutrition / "
         "allergènes documentés (fail-closed : inconnu = pas de tag). "
         "Aucune promesse médicale. Vérifiez toujours les étiquettes.", "",
         "## Comptages par tag (maladies / régimes)", "",
         "| Tag | Critères OK | Taguées avant | Taguées après | Faux retirés | Ajoutés |",
         "|---|---|---|---|---|---|"]
    for t in TAGS_GERES:
        c = rapport["comptages_tags"][t]
        L.append(f"| {t} | {c['criteres_ok']} | {c['tagues_avant']} | "
                 f"{c['tagues_apres']} | {c['faux_retires']} | {c['ajoutes']} |")
    L += ["", f"## Recettes multi-maladies (≥ 3 tags santé) : "
          f"{len(rapport['multi_maladies'])}", ""]
    for m in rapport["multi_maladies"]:
        L.append(f"- n° {m['numero']} « {m['titre']} » : "
                 + ", ".join(m["tags_sante"]))
    if changements_ingredients:
        L += ["", "## Ingrédients : corrections proposées", ""]
        L += [f"- {c}" for c in changements_ingredients]
    for cle, titre in (("changements", "Changements (classés par numéro)"),
                       ("problemes", "Problèmes restants (classés par numéro)")):
        L += ["", f"## {titre} : {len(rapport[cle])}", "",
              "| N° | Recette | Type | Détail |", "|---|---|---|---|"]
        for c in rapport[cle]:
            L.append(f"| {c['numero']} | {c['titre'].replace('|', '/')} | "
                     f"{c['type']} | {c['detail'].replace('|', chr(92) + '|')} |")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def main(argv=None):
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(
        description="Corrige nutrition + tags régime/santé (fail-closed), "
                    "dry-run par défaut.")
    p.add_argument("--catalogue", default="data/recettes.json")
    p.add_argument("--ingredients", default="data/ingredients.json")
    p.add_argument("--prix", default=None,
                   help="défaut : data/prix.json à côté du catalogue, si présent")
    p.add_argument("--apply", action="store_true",
                   help="écrit la copie corrigée (sinon dry-run, rien d'écrit "
                        "sauf rapports demandés)")
    p.add_argument("--out", default=None,
                   help="copie corrigée du catalogue (obligatoire avec "
                        "--apply, doit différer de --catalogue)")
    p.add_argument("--ingredients-out", default=None,
                   help="copie corrigée de ingredients.json (avec --apply, "
                        "doit différer de --ingredients)")
    p.add_argument("--rapport", default=None)
    p.add_argument("--json", default=None)
    p.add_argument("--meta-sante", choices=("tout", "signale", "aucun"),
                   default="tout")
    p.add_argument("--sans-tags-sante", action="store_true",
                   help="ne gérer que vegetarien/vegan/leger")
    p.add_argument("--quarantaine-placeholder", action="store_true",
                   help="mettre en quarantaine les recettes à placeholder "
                        "(jamais de suppression)")
    p.add_argument("--seuil-glucides", action="append", default=[],
                   metavar="TYPE=GRAMMES",
                   help="ex. --seuil-glucides dessert=25 (répétable)")
    p.add_argument("--strict", action="store_true",
                   help="code de sortie 1 s'il reste des problèmes")
    a = p.parse_args(argv)

    seuils = {}
    for s in a.seuil_glucides:
        try:
            typ, val = s.split("=", 1)
            seuils[typ.strip()] = float(val)
        except ValueError:
            print(f"--seuil-glucides illisible : {s!r} (attendu type=grammes)",
                  file=sys.stderr)
            return 2
    if a.apply:
        if not a.out:
            print("--apply exige --out CHEMIN (copie, jamais l'original).",
                  file=sys.stderr)
            return 2
        for src, dst, nom in ((a.catalogue, a.out, "catalogue"),
                              (a.ingredients, a.ingredients_out, "ingrédients")):
            if dst and os.path.abspath(src) == os.path.abspath(dst):
                print(f"Refus : --out {nom} = fichier d'entrée. Écrivez une copie.",
                      file=sys.stderr)
                return 2

    cat = charger_json(a.catalogue, "le catalogue")
    if not isinstance(cat, list):
        print("Le catalogue n'est pas un tableau JSON.", file=sys.stderr)
        return 2
    brut_ing = charger_json(a.ingredients, "la table des ingrédients")
    table = table_ingredients(brut_ing)
    chemin_prix = a.prix or os.path.join(
        os.path.dirname(os.path.abspath(a.catalogue)), "prix.json")
    prix = None
    if os.path.exists(chemin_prix):
        prix = table_prix(charger_json(chemin_prix, "la table des prix"))
    else:
        print(f"Prix non vérifiés : {chemin_prix} absent.")

    copie, rapport = corriger(cat, table, prix, {
        "seuils_glucides": seuils, "meta_sante": a.meta_sante,
        "tags_sante": not a.sans_tags_sante,
        "quarantaine_placeholder": a.quarantaine_placeholder,
    })
    copie_ing, changements_ing = corriger_ingredients(brut_ing)
    rapport["ingredients_changements"] = changements_ing

    print(f"Catalogue : {rapport['lignes']} lignes, {rapport['actives']} actives "
          f"({'APPLY' if a.apply else 'DRY-RUN, rien écrit'})")
    print(f"Nutrition recalculée : {rapport['nutrition_recalculee']} ; "
          f"changements : {len(rapport['changements'])} ; "
          f"problèmes restants : {len(rapport['problemes'])} ; "
          f"prix inconnu : {rapport['prix_inconnu_recettes']} recette(s)")
    print("Comptages tags (critères OK / taguées après) :")
    for t in TAGS_GERES:
        c = rapport["comptages_tags"][t]
        print(f"  {t} : {c['criteres_ok']} / {c['tagues_apres']} "
              f"(faux retirés {c['faux_retires']}, ajoutés {c['ajoutes']})")
    print(f"Multi-maladies (≥3 tags santé) : {len(rapport['multi_maladies'])}")
    for m in rapport["multi_maladies"][:20]:
        print(f"  n° {m['numero']} « {m['titre']} » : {', '.join(m['tags_sante'])}")
    print(f"Ingrédients : {len(changements_ing)} correction(s) proposée(s)")

    if a.rapport:
        ecrire_rapport_md(a.rapport, rapport, changements_ing)
        print(f"Rapport : {a.rapport}")
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(rapport, f, ensure_ascii=False, indent=1)
        print(f"JSON : {a.json}")
    if a.apply:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(copie, f, ensure_ascii=False)
        print(f"Copie corrigée écrite : {a.out} "
              f"({len(copie)} lignes, numéros inchangés)")
        if a.ingredients_out:
            with open(a.ingredients_out, "w", encoding="utf-8") as f:
                json.dump(copie_ing, f, ensure_ascii=False)
            print(f"Ingrédients corrigés écrits : {a.ingredients_out}")
    return 1 if (a.strict and rapport["problemes"]) else 0


if __name__ == "__main__":
    sys.exit(main())
