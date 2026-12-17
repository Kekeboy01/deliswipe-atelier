#!/usr/bin/env python3
"""DeliSwipe — étiquetage maximal aliments + recettes (entonnoir de propositions).

Principe (demande Jérémy, 17 déc. 2026) : « maximum d'étiquetage, si tu sais
rajouter rajoute ; moteur entonnoir : plus d'étiquettes = mieux ; un aliment
peut appartenir à plusieurs catégories = plus de propositions ». Donc chaque
aliment et chaque recette reçoivent le maximum de tags *vrais et dérivables*
de la table ``aliments-tous.json`` (448 aliments : allergènes certains /
possibles / traces / inconnus, classes, nutrition /100 g, prix €/kg), du nom,
du titre, des étapes et des champs explicites de la recette (temps,
équipements, portions…).

Trois garde-fous non négociables :

1. **Santé fail-closed.** Un tag santé/allergie (``sans_gluten``,
   ``coeliaque``, ``diabete``, ``grossesse``, ``vegan``…) n'est accordé que
   si *tout* est qualifié : allergène certain, possible **ou traces**,
   composition inconnue, classe à vérifier, ingrédient absent de la table
   ou nutrition inconnue ⇒ tag refusé, avec la raison dans ``refuses``.
   Aucune promesse médicale ; les maladies sans données dans la table
   (sel, graisses saturées, fibres absents : HTA, cholestérol, reflux,
   Crohn, RCH, SII, endométriose, FODMAP, goutte, rénal…) sont refusées
   explicitement, jamais devinées. Halal/casher/bio : certification non
   vérifiable dans la table ⇒ pas de tag (seuls ``sans_porc`` etc.
   dérivables prudemment sont émis).
2. **Objectif ≠ envie.** Les tags de recette/aliment sont objectifs ou
   dérivés avec preuve (``details[tag] = {categorie, confiance, preuves}``,
   confiance ``certain`` ou ``derive``). L'envie, l'humeur, la météo, les
   restes du frigo, le temps dispo ce soir… sont des **signaux
   utilisateur/session** (``SIGNAUX_SESSION``) : ils ne sont jamais stockés
   sur la recette, ils servent à **scorer/classer** (``scorer_recette``,
   ``entonnoir``), jamais à exclure. Seules les allergies et les profils
   santé validés excluent (``compatible_profil``, filtre dur).
3. **Inconnu = pas de tag.** Prix inconnu ⇒ aucun tag budget (jamais 0 €) ;
   temps/équipements absents de la recette ⇒ aucun tag temps/équipement
   (l'absence dans les étapes ne prouve rien : ``sans_four`` seulement si
   le champ ``equipements`` exhaustif est fourni).

Un aliment appartient à autant de catégories que vrai : famille(s),
allergènes, régimes, nutrition, prix, cuisines du monde, usages/moments,
texture/goût, saison, conservation/préparation, enfants/familial.
Une recette hérite par agrégation pondérée (quantités) + titre/étapes :
type de plat, cuisines, santé/régimes, nutrition/portion, budget/portion,
temps, effort/vaisselle, équipements, occasion, envie/texture/goût,
saison/météo, enfants/familial, satiété/plaisir, familiarité/nouveauté.

CLI :
    python3 etiquetage_maximal.py --rapport [--table chemin]
    python3 etiquetage_maximal.py --aliment "lentilles corail"
    python3 etiquetage_maximal.py recette.json [--signaux '{"envie_cremeux":2}']
"""
import argparse
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

# ---------------------------------------------------------------------------
# Normalisation
# ---------------------------------------------------------------------------

def norm(s):
    s = str(s).lower().replace("’", "'").replace("œ", "oe").replace("æ", "ae")
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c)).strip()


def _mots(*mots):
    return re.compile(r"\b(?:" + "|".join(re.escape(norm(m)) for m in mots) + r")\b")


ALLERGENES_14 = ["gluten", "crustaces", "oeufs", "poissons", "arachides",
                 "soja", "lait", "fruits_a_coque", "celeri", "moutarde",
                 "sesame", "sulfites", "lupin", "mollusques"]

# Maladies/profils refusés faute de données vérifiables dans la table.
SANTE_SANS_DONNEES = {
    "hta": "sel/sodium absent de la table",
    "cholesterol": "graisses saturées/cholestérol absents de la table",
    "reflux": "critère individuel, aucune donnée dans la table",
    "crohn": "critère médical individuel, aucune donnée dans la table",
    "rch": "critère médical individuel, aucune donnée dans la table",
    "sii": "FODMAP/fibres absents de la table",
    "fodmap": "FODMAP absents de la table",
    "endometriose": "aucun critère vérifiable dans la table",
    "goutte": "purines absentes de la table",
    "renal": "potassium/phosphore/protéines cibles absents de la table",
    "histamine": "histamine absente de la table",
    "halal": "certification non vérifiable dans la table",
    "casher": "certification non vérifiable dans la table",
    "bio": "certification non vérifiable dans la table (prix bio séparé, jamais mélangé)",
}

# ---------------------------------------------------------------------------
# Référentiels curatés (noms exacts de la table ; vérifiés par
# verifier_references() : toute référence absente de la table est signalée)
# ---------------------------------------------------------------------------

LEGUMES = {
    "ail", "asperges blanches", "asperges vertes", "aubergine", "aubergines",
    "avocat", "betterave rouge", "blettes", "brocoli", "carottes",
    "céleri branche", "céleri-rave", "champignons de Paris", "chicorée frisée",
    "chou blanc", "chou frisé", "chou kale", "chou romanesco", "chou rouge",
    "chou vert", "chou-fleur", "choucroute crue", "choux de Bruxelles",
    "ciboule", "concombre", "courge butternut", "courgettes",
    "cœurs d’artichauts surgelés", "endive", "fenouil", "haricots verts",
    "laitue", "légumes surgelés mélangés", "maïs", "maïs doux", "mesclun",
    "navet", "oignon", "oignons rouges", "pak choï", "panais", "patates douces",
    "petits pois", "poireaux", "pois cassés", "poivrons", "pommes de terre",
    "potiron", "radis", "roquette", "rutabaga", "salade", "salade romaine",
    "salsifis", "tomates", "tomates concassées", "épinards", "épis de maïs",
    "échalote", "germes de soja", "pousses de soja", "edamame surgelés", "cresson", "oseille",
    "olives noires", "olives vertes", "cornichons", "câpres", "kimchi",
    "concentré de tomate", "coulis de tomate", "piment", "gingembre",
}
FRUITS = {
    "abricots", "ananas", "banane", "bananes", "bananes plantain mûres",
    "cassis", "cerises", "citron", "citron vert", "citrons", "citrons confits",
    "clémentine", "coings", "figues fraîches", "fraises", "framboises",
    "fruits de la passion", "fruits rouges", "fruits rouges mélangés",
    "goyaves", "grenade", "groseilles", "kakis", "kiwis", "litchis", "mangue",
    "melon", "mirabelles", "myrtilles", "mûres", "nectarines", "oranges",
    "pamplemousses", "papaye", "pastèque", "poires", "pommes", "prunes",
    "raisins noirs", "rhubarbe", "pêches", "compote d’ananas",
    "compote de coings", "compote de poires", "compote de pommes",
    "zeste d’orange", "zeste de citron", "zeste de citron vert",
}
FRUITS_SECS = {"abricots secs", "figues séchées", "pruneaux",
               "pruneaux dénoyautés", "raisin sec", "raisins secs"}
LEGUMINEUSES = {
    "lentilles corail", "lentilles cuites", "lentilles vertes",
    "haricots blancs", "haricots noirs", "haricots rouges",
    "haricots rouges en boîte", "pois chiches", "fèves cuites", "edamame surgelés",
    "tofu ferme", "tofu soyeux", "houmous", "falafels",
}
NOIX_GRAINES = {
    "amandes", "cacahuètes", "graines de chia", "graines de courge",
    "graines de lin", "graines de pavot", "graines de sésame",
    "graines de tournesol", "noisettes", "noix", "pignons de pin",
    "pistaches", "poudre d’amandes", "poudre de noisettes",
    "purée de noisettes", "beurre de cacahuète", "tahini", "pâte de pistache",
    "noix de coco râpée", "marrons cuits", "purée de châtaignes",
}
FECULENTS = {
    "avoine", "boulgour", "farine", "farine de maïs précuite",
    "farine de pois chiches", "farine de riz", "farine de sarrasin",
    "farine d’avoine", "fécule de maïs", "flocons d’avoine",
    "flocons de sarrasin", "galettes de riz", "gâteaux de riz coréens",
    "gnocchis", "millet", "nouilles aux œufs", "nouilles de blé",
    "nouilles de riz", "nouilles ramen", "orge perlé", "polenta", "quinoa",
    "quinoa cuit", "quinoa soufflé", "riz", "riz cuit", "riz rond",
    "sarrasin décortiqué", "semoule", "vermicelles", "vermicelles de riz",
    "chapelure", "pommes de terre", "patates douces", "maïs à popcorn",
    "pétales de maïs nature", "pâtes", "pâtes cuites", "cannelloni",
    "feuilles de lasagne", "tortellini au fromage",
}
PAINS_PATES = {
    "baguettes", "feuilles de brick", "muffins anglais", "pain",
    "pain complet", "pain de campagne", "pain de mie", "pains bao",
    "pains burger complets", "pains ciabatta complets",
    "pains hot-dog complets", "pains naan", "pains pita", "petits pains",
    "piadina", "pâte brisée", "pâte brisée allégée", "pâte feuilletée",
    "pâte filo", "pâte kadaïf", "pâte à gyoza", "pâte à pizza", "tortillas",
}
FROMAGES = {
    "beaufort", "cheddar", "cheddar râpé", "comté râpé", "cottage cheese",
    "emmental râpé", "feta", "fromage blanc", "fromage blanc 0 %",
    "fromage de chèvre frais", "fromage frais nature",
    "fromage frais à tartiner", "fromage râpé allégé", "gruyère râpé",
    "halloumi", "maroilles", "mascarpone", "mozzarella",
    "mozzarella allégée râpée", "paneer", "parmesan", "raclette",
    "reblochon", "ricotta", "roquefort", "tomme fraîche",
}
LAITAGES = FROMAGES | {
    "beurre", "crème fraîche", "crème fraîche épaisse", "crème liquide",
    "crème légère", "kéfir nature", "lait", "lait concentré sucré",
    "lait demi-écrémé", "sauce yaourt", "skyr nature", "yaourt",
    "yaourt grec", "béchamel toute prête",
}
VIANDES = {
    "blanquette de veau", "bœuf à braiser", "bœuf émincé", "bœuf haché",
    "côte de porc", "filet mignon de porc", "haché de sanglier", "jarret de veau",
    "lapin", "magret de canard", "cuisses de canard", "cuisses de canard confites",
    "morceaux de porc", "pavé de biche", "pavé de chevreuil", "porc haché",
    "rôti de porc", "sauté de chevreuil", "sauté de sanglier",
    "steak de bœuf", "steak de veau", "épaule d’agneau", "émincé de bœuf",
    "poitrine de porc demi-sel",
}
VOLAILLES = {
    "chapon", "cuisses de dinde", "cuisses de pintade", "cuisses de poulet",
    "dinde émincée", "dinde hachée", "escalope de dinde", "escalopes de dinde",
    "filets de poulet", "poulet haché", "poulet émincé", "rôti de dinde",
    "émincé de dinde", "émincé de poulet",
}
POISSONS = {
    "anchois", "bar", "cabillaud", "colin", "dorade", "filets de poisson",
    "filets de sole", "lieu noir", "maquereau", "merlu", "pavés de saumon",
    "sardines", "saumon", "saumon fumé", "thon", "thon en conserve",
    "truite", "églefin", "bouillon de poisson", "sauce poisson",
    "sauce nuoc-mâm",
}
FRUITS_DE_MER = {"crevettes", "moules", "noix de Saint-Jacques",
                 "wontons aux crevettes surgelés"}
CHARCUTERIES = {
    "bacon", "boudin blanc", "boudin noir", "chipolatas de porc", "chorizo",
    "jambon blanc", "jambon cru", "jambon de dinde", "lardons", "merguez",
    "saucisses de Strasbourg", "saucisses de Toulouse", "saucisses de bœuf",
    "saucisses de dinde", "saucisses de poulet", "saucisses de sanglier",
    "saucisses fumées de porc",
}
OEUFS = {"blancs d’œufs", "jaune d’œuf", "œufs"}
HERBES_EPICES = {
    "ail", "aneth", "anis étoilé", "basilic", "cannelle", "cardamome",
    "cerfeuil", "ciboule", "ciboulette", "cinq épices", "citronnelle hachée",
    "clou de girofle", "coriandre fraîche", "cumin", "curcuma", "curry",
    "estragon", "garam masala", "gingembre", "gingembre moulu",
    "herbes de Provence", "laurier", "levure maltée", "matcha", "menthe",
    "muscade", "origan", "paprika", "paprika fumé", "persil", "piment",
    "piment d’Espelette", "poivre", "quatre-épices", "romarin", "safran",
    "sel", "sumac", "thym", "vanille", "zaatar", "épices tandoori",
    "eau de fleur d’oranger",
}
SAUCES_CONDIMENTS = {
    "béchamel toute prête", "bouillon de bœuf", "bouillon de légumes",
    "bouillon de poisson", "bouillon de poulet", "bouillon de volaille",
    "concentré de tomate", "coulis de tomate", "houmous", "ketchup",
    "mayonnaise", "mayonnaise en pot", "moutarde", "pesto en pot",
    "sauce aux champignons toute prête", "sauce béarnaise toute prête",
    "sauce nuoc-mâm", "sauce poisson", "sauce soja",
    "sauce tomate cuisinée", "sauce yaourt", "tahini",
    "vinaigre balsamique", "vinaigre de cidre", "vinaigre de vin",
    "huile de colza", "huile de sésame", "huile de tournesol",
    "huile d’olive", "pâte de curry rouge", "pâte miso",
}
HUILES = {"huile de colza", "huile de sésame", "huile de tournesol",
          "huile d’olive", "beurre"}
BOISSONS = {"bière brune", "café", "champagne", "cidre", "eau",
            "jus de citron", "jus de grenade", "jus de pomme",
            "jus d’orange", "kéfir nature", "lait", "lait d’amande",
            "lait d’avoine", "lait de coco", "lait de coco léger",
            "lait demi-écrémé", "lait végétal", "matcha", "rhum",
            "vin blanc", "vin rouge"}
SUCRERIES = {
    "biscuits secs", "biscuits à la cuillère", "biscuits à l’avoine",
    "chocolat", "chocolat au lait", "chocolat noir", "chocolat noir à 85 %",
    "cacao", "confiture", "crème de marrons", "miel", "nougat",
    "spéculoos", "sucre", "sucre glace", "sucre roux", "sucre vanillé",
    "sirop d’érable", "lait concentré sucré",
}
# Ingrédients « courants » (familiarité / frigo de base) : dérivé, assumé.
COURANTS = {
    "ail", "beurre", "carottes", "citron", "crème fraîche", "farine",
    "fromage râpé allégé", "huile d’olive", "lait", "oignon", "pain",
    "parmesan", "pâtes", "pommes de terre", "riz", "sel", "sucre",
    "tomates", "œufs", "filets de poulet", "bœuf haché", "jambon blanc",
    "mozzarella", "courgettes", "poivrons", "champignons de Paris",
    "yaourt", "pommes", "banane", "bananes", "concombre", "salade",
    "thon en conserve", "lentilles corail", "pois chiches", "moutarde",
    "ketchup", "mayonnaise", "vinaigre de vin", "poivre", "persil",
}
# Ingrédients « découverte » (peu courants pour un foyer BE/FR moyen).
DECOUVERTE = {
    "agar-agar", "algues wakamé séchées", "anis étoilé", "cardamome",
    "citronnelle hachée", "feuilles de nori", "gâteaux de riz coréens",
    "kimchi", "matcha", "pak choï", "pâte kadaïf", "pâte miso", "safran",
    "sumac", "zaatar", "goyaves", "kakis", "litchis", "pavé de biche",
    "haché de sanglier", "sauté de sanglier", "saucisses de sanglier",
    "bananes plantain mûres", "citrons confits", "levure maltée",
}

# Cuisines du monde : signaux ingrédient (multi-appartenance assumée).
CUISINES_ALIMENT = {
    "cuisine_italienne": {"pâtes", "pâtes cuites", "cannelloni",
        "feuilles de lasagne", "gnocchis", "polenta", "parmesan",
        "mozzarella", "mozzarella allégée râpée", "ricotta", "mascarpone",
        "pesto en pot", "pignons de pin", "basilic", "pâte à pizza",
        "tortellini au fromage", "piadina", "coulis de tomate"},
    "cuisine_mediterraneenne": {"huile d’olive", "olives noires",
        "olives vertes", "feta", "tomates", "aubergine", "aubergines",
        "courgettes", "poivrons", "pois chiches", "houmous", "tahini",
        "citron", "halloumi", "pains pita", "semoule", "zaatar", "sumac",
        "falafels", "feuilles de brick"},
    "cuisine_asiatique": {"sauce soja", "pâte miso", "feuilles de nori",
        "algues wakamé séchées", "nouilles de riz", "nouilles ramen",
        "vermicelles de riz", "riz rond", "gingembre", "citronnelle hachée",
        "lait de coco", "pâte de curry rouge", "sauce nuoc-mâm",
        "sauce poisson", "germes de soja", "pousses de soja", "pak choï",
        "tofu ferme", "tofu soyeux", "edamame surgelés", "huile de sésame",
        "pâte à gyoza", "wontons aux crevettes surgelés", "pains bao",
        "kimchi", "matcha", "gâteaux de riz coréens", "cinq épices"},
    "cuisine_japonaise": {"pâte miso", "feuilles de nori", "algues wakamé séchées",
        "riz rond", "matcha", "tofu soyeux", "sauce soja"},
    "cuisine_thaie": {"lait de coco", "pâte de curry rouge",
        "citronnelle hachée", "sauce nuoc-mâm", "sauce poisson",
        "nouilles de riz", "citron vert", "coriandre fraîche"},
    "cuisine_indienne": {"curry", "garam masala", "épices tandoori",
        "lentilles corail", "pains naan", "paneer", "curcuma", "cumin",
        "cardamome", "yaourt grec", "pois chiches"},
    "cuisine_mexicaine": {"tortillas", "maïs doux", "maïs", "avocat",
        "piment", "citron vert", "haricots rouges", "haricots noirs",
        "coriandre fraîche", "cheddar", "cheddar râpé"},
    "cuisine_francaise_belge": {"spéculoos", "maroilles", "reblochon",
        "raclette", "beaufort", "comté râpé", "endive", "chou rouge",
        "herbes de Provence", "piment d’Espelette", "cidre", "champagne",
        "boudin blanc", "boudin noir", "saucisses de Strasbourg",
        "saucisses de Toulouse", "merguez", "chipolatas de porc",
        "pommes de terre", "poireaux", "moutarde", "béchamel toute prête"},
    "cuisine_moyen_orient": {"houmous", "tahini", "falafels", "zaatar",
        "sumac", "pains pita", "pois chiches", "aubergine", "aubergines",
        "citrons confits", "pâte kadaïf", "pistaches", "dattes" },
    "cuisine_nordique": {"saumon fumé", "truite", "aneth", "betterave rouge",
        "skyr nature"},
    "street_food": {"pains burger complets", "pains hot-dog complets",
        "pains bao", "tortillas", "piadina", "feuilles de brick",
        "pâte à gyoza", "wontons aux crevettes surgelés", "falafels",
        "merguez", "chipolatas de porc", "ketchup", "mayonnaise",
        "mayonnaise en pot", "cheddar", "cheddar râpé", "maïs à popcorn",
        "saucisses de Strasbourg", "jambon blanc"},
}
CUISINES_ALIMENT["cuisine_moyen_orient"].discard("dattes")  # absent de la table

# Texture / goût (dérivé du nom et de la nature du produit).
TEXTURES_GOUTS = {
    "croustillant": {"biscuits secs", "biscuits à l’avoine", "spéculoos",
        "chapelure", "galettes de riz", "pétales de maïs nature",
        "amandes", "noisettes", "noix", "cacahuètes", "pistaches",
        "graines de courge", "graines de tournesol", "maïs à popcorn",
        "feuilles de brick", "pâte filo", "radis", "concombre", "pommes",
        "carottes", "céleri branche", "chou blanc", "chou rouge"},
    "cremeux": {"avocat", "mascarpone", "crème fraîche",
        "crème fraîche épaisse", "yaourt grec", "houmous",
        "beurre de cacahuète", "tofu soyeux", "fromage frais à tartiner",
        "ricotta", "béchamel toute prête", "purée de noisettes", "tahini",
        "cottage cheese", "skyr nature", "sauce yaourt"},
    "fondant": {"chocolat", "chocolat au lait", "mozzarella", "reblochon",
        "raclette", "maroilles", "fromage de chèvre frais", "banane",
        "bananes", "avocat", "figues fraîches", "mangue"},
    "juteux_frais": {"melon", "pastèque", "concombre", "tomates", "oranges",
        "pamplemousses", "fraises", "ananas", "kiwis", "salade", "laitue",
        "mesclun", "radis", "pommes", "poires", "pêches", "nectarines"},
    "acide": {"citron", "citrons", "citron vert", "jus de citron",
        "vinaigre balsamique", "vinaigre de cidre", "vinaigre de vin",
        "cornichons", "câpres", "rhubarbe", "groseilles", "cassis",
        "yaourt", "kéfir nature", "choucroute crue", "kimchi"},
    "sucre_gout": FRUITS_SECS | {"miel", "confiture", "sirop d’érable",
        "chocolat au lait", "chocolat", "nougat", "spéculoos",
        "crème de marrons", "lait concentré sucré", "sucre", "sucre roux",
        "sucre glace", "sucre vanillé", "bananes plantain mûres"},
    "sale_umami": {"parmesan", "sauce soja", "pâte miso", "anchois",
        "bouillon de bœuf", "bouillon de poulet", "bouillon de volaille",
        "bouillon de poisson", "bouillon de légumes", "sauce poisson",
        "sauce nuoc-mâm", "olives noires", "olives vertes", "câpres",
        "champignons de Paris", "tomates concassées", "concentré de tomate",
        "levure maltée", "jambon cru", "bacon", "lardons"},
    "piquant": {"piment", "piment d’Espelette", "kimchi", "merguez",
        "chorizo", "moutarde", "pâte de curry rouge"},
    "releve_parfume": HERBES_EPICES,
    "doux": {"banane", "bananes", "carottes", "patates douces", "potiron",
        "courge butternut", "maïs doux", "petits pois", "lait",
        "compote de pommes", "compote de poires", "riz rond", "semoule",
        "fromage blanc", "ricotta", "mozzarella"},
    "amer": {"cacao", "café", "endive", "roquette", "chicorée frisée",
        "pamplemousses", "matcha"},
    "fume": {"saumon fumé", "paprika fumé", "bacon", "lardons",
        "saucisses fumées de porc", "chorizo"},
    "texture_douce": {"banane", "bananes", "avocat", "yaourt",
        "compote de pommes", "compote de poires", "compote d’ananas",
        "compote de coings", "tofu soyeux", "fromage blanc", "skyr nature",
        "ricotta", "cottage cheese", "mascarpone", "houmous"},
}
# Risque étouffement petits enfants si servi entier (à adapter : couper/moudre).
ETOUFFEMENT_PETITS = {"amandes", "cacahuètes", "noisettes", "noix",
                      "pistaches", "raisins noirs", "tomates"}

# Saisonnalité BE/FR large (dérivé, calendrier générique ; conserve/surgelé/
# sec = toute l'année). Saisons : printemps/ete/automne/hiver.
SAISONS = {
    "asperges blanches": {"printemps"}, "asperges vertes": {"printemps"},
    "fraises": {"printemps", "ete"}, "rhubarbe": {"printemps"},
    "radis": {"printemps", "ete"}, "petits pois": {"printemps", "ete"},
    "fèves cuites": {"printemps", "ete"}, "cerises": {"ete"},
    "framboises": {"ete"}, "groseilles": {"ete"}, "cassis": {"ete"},
    "myrtilles": {"ete"}, "mûres": {"ete"}, "melon": {"ete"},
    "pastèque": {"ete"}, "pêches": {"ete"}, "nectarines": {"ete"},
    "abricots": {"ete"}, "prunes": {"ete", "automne"},
    "mirabelles": {"ete"}, "tomates": {"ete", "automne"},
    "courgettes": {"ete", "automne"}, "aubergine": {"ete", "automne"},
    "aubergines": {"ete", "automne"}, "poivrons": {"ete", "automne"},
    "concombre": {"ete"}, "maïs": {"ete", "automne"},
    "épis de maïs": {"ete", "automne"}, "haricots verts": {"ete", "automne"},
    "figues fraîches": {"ete", "automne"}, "raisins noirs": {"automne"},
    "pommes": {"automne", "hiver"}, "poires": {"automne", "hiver"},
    "coings": {"automne"}, "potiron": {"automne", "hiver"},
    "courge butternut": {"automne", "hiver"}, "champignons de Paris":
    {"automne", "hiver", "printemps"}, "panais": {"automne", "hiver"},
    "navet": {"automne", "hiver"}, "rutabaga": {"automne", "hiver"},
    "salsifis": {"automne", "hiver"}, "céleri-rave": {"automne", "hiver"},
    "betterave rouge": {"automne", "hiver"}, "poireaux": {"automne", "hiver"},
    "chou blanc": {"automne", "hiver"}, "chou rouge": {"automne", "hiver"},
    "chou vert": {"automne", "hiver"}, "chou frisé": {"automne", "hiver"},
    "chou kale": {"automne", "hiver"}, "chou-fleur": {"automne", "hiver"},
    "choux de Bruxelles": {"automne", "hiver"}, "endive": {"automne", "hiver"},
    "carottes": {"toute_annee"}, "pommes de terre": {"toute_annee"},
    "oignon": {"toute_annee"}, "ail": {"toute_annee"},
    "oranges": {"hiver"}, "clémentine": {"hiver"},
    "pamplemousses": {"hiver"}, "kiwis": {"hiver", "printemps"},
    "épinards": {"printemps", "automne", "hiver"},
    "blettes": {"printemps", "ete", "automne"},
    "laitue": {"printemps", "ete"}, "salade": {"printemps", "ete"},
    "salade romaine": {"printemps", "ete"}, "roquette": {"printemps", "ete"},
    "mesclun": {"printemps", "ete"}, "fenouil": {"ete", "automne"},
    "brocoli": {"ete", "automne", "hiver"},
    "chou romanesco": {"automne", "hiver"},
    "patates douces": {"automne", "hiver"},
    "marrons cuits": {"automne", "hiver"},
}
MOIS_SAISON = {1: "hiver", 2: "hiver", 3: "printemps", 4: "printemps",
               5: "printemps", 6: "ete", 7: "ete", 8: "ete",
               9: "automne", 10: "automne", 11: "automne", 12: "hiver"}

COULEURS = {
    "verte": {"brocoli", "courgettes", "épinards", "haricots verts",
              "petits pois", "salade", "laitue", "roquette", "mesclun",
              "avocat", "concombre", "kiwis", "chou vert", "chou kale",
              "blettes", "cresson", "oseille", "pak choï", "basilic",
              "persil", "menthe", "coriandre fraîche", "poireaux"},
    "rouge": {"tomates", "tomates concassées", "poivrons", "fraises",
              "framboises", "cerises", "betterave rouge", "chou rouge",
              "oignons rouges", "pastèque", "grenade", "cassis"},
    "orange": {"carottes", "potiron", "courge butternut", "patates douces",
               "oranges", "clémentine", "mangue", "abricots", "melon"},
    "jaune": {"maïs doux", "maïs", "citron", "citrons", "banane", "bananes",
              "ananas", "poivrons"},
    "blanche": {"chou-fleur", "chou blanc", "oignon", "ail", "riz",
                "pommes de terre", "navet", "panais", "endive", "yaourt",
                "fromage blanc", "lait"},
}
PORC = _mots("porc", "jambon", "lardons", "bacon", "chorizo", "chipolatas",
             "poitrine de porc")
BOEUF = _mots("bœuf", "boeuf")

# ---------------------------------------------------------------------------
# Chargement table + collecteur de tags avec preuves
# ---------------------------------------------------------------------------

def charger_table(chemin=None):
    """{nom_normalisé: (nom_original, fiche)} depuis aliments-tous.json."""
    if chemin is None:
        ici = Path(__file__).resolve().parent
        candidats = [
            ici.parent / "data" / "aliments-tous.json",
            ici / "data" / "aliments-tous.json",
            # Snapshot de travail du 17 déc. (table 448 auditée).
            ici.parent.parent.parent / "allergenes-niveaux-prix-17-dec"
            / "snapshot" / "data" / "aliments-tous.json",
            ici.parent.parent / "aliments-tous-hashtags-17-dec"
            / "data" / "aliments-tous.json",
        ]
        chemin = next((c for c in candidats if c.is_file()), None)
        if chemin is None:
            raise FileNotFoundError("aliments-tous.json introuvable ; --table")
    data = json.loads(Path(chemin).read_text(encoding="utf-8"))
    aliments = data.get("aliments") or data.get("ingredients") or data
    if isinstance(aliments, list):
        aliments = {(a.get("nom") or a.get("name")): a for a in aliments}
    return {norm(k): (k, v) for k, v in aliments.items() if isinstance(v, dict)}


class Tags:
    """Collecte tag -> {categorie, confiance, preuves[]} + refuses motivés."""

    def __init__(self):
        self.details = {}
        self.refuses = {}

    def add(self, tag, categorie, confiance="derive", preuve=""):
        d = self.details.setdefault(
            tag, {"categorie": categorie, "confiance": confiance,
                  "preuves": []})
        if confiance == "certain":
            d["confiance"] = "certain"
        if preuve and preuve not in d["preuves"]:
            d["preuves"].append(preuve)
        self.refuses.pop(tag, None)

    def refuser(self, tag, raison):
        if tag not in self.details:
            self.refuses.setdefault(tag, raison)

    def a(self, tag):
        return tag in self.details

    def sortie(self):
        par_cat = defaultdict(list)
        for tag, d in sorted(self.details.items()):
            par_cat[d["categorie"]].append(tag)
        return {"tags": sorted(self.details),
                "par_categorie": dict(sorted(par_cat.items())),
                "details": {t: self.details[t] for t in sorted(self.details)},
                "refuses": dict(sorted(self.refuses.items()))}


def _nutrition(fiche):
    n = fiche.get("nutrition_100g") or fiche.get("n")
    if isinstance(n, (list, tuple)) and len(n) >= 4 and all(
            isinstance(x, (int, float)) for x in n[:4]):
        return [float(x) for x in n[:4]]
    return None


def verifier_references(table):
    """Noms curatés absents de la table (doit rester vide)."""
    noms = {orig for orig, _ in table.values()}
    refs = set()
    for ens in (LEGUMES, FRUITS, FRUITS_SECS, LEGUMINEUSES, NOIX_GRAINES,
                FECULENTS, PAINS_PATES, FROMAGES, LAITAGES, VIANDES,
                VOLAILLES, POISSONS, FRUITS_DE_MER, CHARCUTERIES, OEUFS,
                HERBES_EPICES, SAUCES_CONDIMENTS, HUILES, BOISSONS,
                SUCRERIES, COURANTS, DECOUVERTE, ETOUFFEMENT_PETITS,
                set(SAISONS)):
        refs |= ens
    for ens in list(CUISINES_ALIMENT.values()) + list(TEXTURES_GOUTS.values()):
        refs |= ens
    return sorted(refs - noms)


# ---------------------------------------------------------------------------
# Étiquetage d'un ALIMENT (multi-catégories, maximum vrai)
# ---------------------------------------------------------------------------

def tags_aliment(nom, fiche, mois=None):
    t = Tags()
    classes = fiche.get("classes") or {}
    a_verifier = set(fiche.get("classes_a_verifier") or [])
    certains = set(fiche.get("al") or fiche.get("allergenes_certains") or [])
    possibles = set(fiche.get("al_possibles") or [])
    traces = set(fiche.get("al_traces_possibles") or [])
    inconnu = bool(fiche.get("al_inconnu"))
    n = _nutrition(fiche)
    prix = fiche.get("prix_eur_kg")
    nom_n = norm(nom)

    # --- familles (multi) ---
    familles = [("legume", LEGUMES), ("fruit", FRUITS),
                ("fruit_sec", FRUITS_SECS), ("legumineuse", LEGUMINEUSES),
                ("noix_graines", NOIX_GRAINES), ("feculent", FECULENTS),
                ("pain_pate", PAINS_PATES), ("fromage", FROMAGES),
                ("produit_laitier", LAITAGES), ("viande", VIANDES),
                ("volaille", VOLAILLES), ("poisson", POISSONS),
                ("fruits_de_mer", FRUITS_DE_MER),
                ("charcuterie", CHARCUTERIES), ("oeuf", OEUFS),
                ("herbe_epice", HERBES_EPICES),
                ("sauce_condiment", SAUCES_CONDIMENTS), ("huile_matiere_grasse", HUILES),
                ("boisson", BOISSONS), ("sucre_dessert", SUCRERIES)]
    for tag, ens in familles:
        if nom in ens:
            t.add(tag, "famille", "derive", f"référentiel famille : {nom}")
    if nom in {"agar-agar", "algues wakamé séchées", "feuilles de nori"}:
        t.add("algue", "famille", "derive", "algue")
    if nom in {"agar-agar", "gélatine"}:
        t.add("gelifiant", "famille", "derive", "gélifiant")
    if nom in {"levure chimique", "levure de boulanger"}:
        t.add("levure_aide_patisserie", "famille", "derive", "levure")
    # Couleur dominante (assiette colorée, enfants) : dérivé du produit.
    for couleur, ens in COULEURS.items():
        if nom in ens:
            t.add(f"couleur_{couleur}", "apparence", "derive", "couleur du produit")
    if classes.get("chair"):
        t.add("proteine_animale_chair", "famille", "certain", "classes.chair")
    if nom in LEGUMINEUSES or nom in {"tofu ferme", "tofu soyeux"}:
        t.add("proteine_vegetale", "famille", "derive", "légumineuse/soja")
    if "surgel" in nom_n:
        t.add("surgele", "conservation", "certain", "nom")
    if "conserve" in nom_n or "en boîte" in nom or "en pot" in nom:
        t.add("conserve", "conservation", "certain", "nom")
    if "toute prête" in nom or "tout prêt" in nom_n:
        t.add("tout_fait", "conservation", "certain", "nom")
    if re.search(r"\b(sec|secs|seche|sechees|deshydrate)", nom_n) or \
            nom in FRUITS_SECS or nom in HERBES_EPICES:
        t.add("se_conserve_longtemps", "conservation", "derive",
              "sec/épice : longue conservation")
    if t.a("surgele") or t.a("conserve"):
        t.add("se_conserve_longtemps", "conservation", "derive", "surgelé/conserve")
        t.add("disponible_toute_annee", "saison", "derive", "surgelé/conserve")

    # --- allergènes : contient / possible / sans (fail-closed) ---
    for al in ALLERGENES_14:
        if al in certains:
            t.add(f"contient_{al}", "allergene", "certain", "al (certain)")
        if al in possibles or al in traces:
            t.add(f"possible_{al}", "allergene", "certain",
                  "al_possibles/traces : étiquette à vérifier")
        if al not in certains and al not in possibles and al not in traces \
                and not inconnu:
            t.add(f"sans_{al}", "allergene", "certain",
                  "absent certain+possible+traces, composition qualifiée")
        else:
            raison = ("composition inconnue" if inconnu else
                      f"{al} certain/possible/traces")
            t.refuser(f"sans_{al}", raison)
    if "gluten" not in certains and not ({"gluten"} & (possibles | traces)) \
            and not inconnu:
        t.add("sans_gluten", "sante_regime", "certain", "voir sans_gluten allergène")
        if not fiche.get("al_a_verifier"):
            t.add("coeliaque", "sante_regime", "certain",
                  "gluten absent partout, rien à vérifier")
        else:
            t.refuser("coeliaque", "al_a_verifier : qualification incomplète")
    else:
        t.refuser("sans_gluten", "gluten certain/possible/traces ou inconnu")
        t.refuser("coeliaque", "gluten certain/possible/traces ou inconnu")

    # --- régimes / classes (fail-closed sur a_verifier) ---
    def regime(tag, classe, preuve):
        if classes.get(classe):
            t.refuser(tag, f"classes.{classe}=true")
        elif classe in a_verifier:
            t.refuser(tag, f"{classe} à vérifier (fail-closed)")
        elif inconnu:
            t.refuser(tag, "composition inconnue")
        else:
            t.add(tag, "sante_regime", "certain", preuve)
    regime("vegetarien", "chair", "classes.chair=false qualifié")
    regime("vegan", "produit_animal", "classes.produit_animal=false qualifié")
    regime("sans_alcool", "alcool", "classes.alcool=false qualifié")
    regime("sans_sucrant", "sucrant", "classes.sucrant=false qualifié")
    if classes.get("alcool"):
        t.add("contient_alcool", "sante_regime", "certain", "classes.alcool")
    if classes.get("sucrant"):
        t.add("sucrant", "sante_regime", "certain", "classes.sucrant")
    # Sans porc / sans bœuf : seulement si identité certaine.
    non_animal = t.a("vegan")
    if non_animal or (nom in VOLAILLES | POISSONS | FRUITS_DE_MER | OEUFS
                      and not PORC.search(nom_n)):
        t.add("sans_porc", "sante_regime", "derive",
              "non-animal qualifié ou chair explicitement non-porc")
    else:
        t.refuser("sans_porc", "origine non qualifiée au nom seul")
    if non_animal or (nom in VOLAILLES | POISSONS | FRUITS_DE_MER | OEUFS
                      or PORC.search(nom_n)):
        t.add("sans_boeuf", "sante_regime", "derive",
              "non-animal qualifié ou chair explicitement non-bœuf")
    if t.a("vegetarien") and not t.a("vegan"):
        t.add("vegetarien_non_vegan", "sante_regime", "certain", "dérivé")
    if nom in POISSONS | FRUITS_DE_MER:
        t.add("pescetarien", "sante_regime", "derive", "poisson/fruits de mer")
    # Grossesse au niveau aliment (la recette tranche au final).
    if classes.get("alcool") or (classes.get("cru_risque")
                                 and not classes.get("cuisson_a_coeur_requise")):
        t.refuser("grossesse", "alcool ou cru/fumé/salaison prêt à manger")
        t.add("a_eviter_grossesse", "sante_regime", "certain", "classes")
    elif "cru_risque" in a_verifier or "alcool" in a_verifier or inconnu:
        t.refuser("grossesse", "pasteurisation/composition à vérifier (fail-closed)")
    elif classes.get("cuisson_a_coeur_requise"):
        t.add("grossesse_si_cuit_a_coeur", "sante_regime", "certain",
              "cuisson à cœur requise : accordé avec avertissement en recette")
    else:
        t.add("grossesse", "sante_regime", "certain", "aucun risque classe")
    if classes.get("cuisson_a_coeur_requise"):
        t.add("a_cuire_a_coeur", "preparation", "certain", "classes")
    elif not classes.get("cru_risque"):
        t.add("pret_a_manger", "preparation", "derive",
              "ni cuisson requise ni cru à risque")
    if nom in LEGUMES | FRUITS and not classes.get("cuisson_a_coeur_requise"):
        t.add("cru_possible", "preparation", "derive", "fruit/légume")
        t.add("a_laver_si_cru", "preparation", "derive", "crudité : lavage")
    for tag, raison in SANTE_SANS_DONNEES.items():
        t.refuser(tag, raison)

    # --- nutrition /100 g (seuils internes explicites, pas d'allégation) ---
    if n:
        kcal, prot, gluc, lip = n
        seuils = [
            ("tres_leger_100g", kcal <= 50, f"{kcal} kcal/100g ≤ 50"),
            ("leger_100g", kcal <= 150, f"{kcal} kcal/100g ≤ 150"),
            ("calorique_100g", kcal >= 300, f"{kcal} kcal/100g ≥ 300"),
            ("tres_calorique_100g", kcal >= 500, f"{kcal} kcal/100g ≥ 500"),
            ("proteines_elevees_100g", prot >= 15, f"{prot} g prot/100g ≥ 15"),
            ("source_proteines_100g", prot >= 8, f"{prot} g prot/100g ≥ 8"),
            ("faible_glucides_100g", gluc <= 5, f"{gluc} g gluc/100g ≤ 5"),
            ("glucides_eleves_100g", gluc >= 40, f"{gluc} g gluc/100g ≥ 40"),
            ("faible_lipides_100g", lip <= 3, f"{lip} g lip/100g ≤ 3"),
            ("lipides_eleves_100g", lip >= 20, f"{lip} g lip/100g ≥ 20"),
            ("volume_leger", kcal <= 60 and nom in LEGUMES | FRUITS,
             "légume/fruit ≤ 60 kcal/100g : volume rassasiant léger"),
        ]
        for tag, ok, preuve in seuils:
            if ok:
                t.add(tag, "nutrition", "certain", preuve)
        if kcal > 0 and prot / kcal * 100 >= 10:
            t.add("rassasiant_proteique", "nutrition", "derive",
                  f"{round(prot / kcal * 100, 1)} g protéines/100 kcal ≥ 10")
        if prot >= 15 and lip <= 5:
            t.add("proteine_maigre", "nutrition", "derive",
                  "protéines ≥15 g et lipides ≤5 g /100g")

    # --- prix €/kg (objectif ; le budget recette se juge /portion) ---
    if isinstance(prix, (int, float)) and not fiche.get("prix_inconnu"):
        if prix <= 3:
            t.add("petit_prix_kg", "prix", "certain", f"{prix} €/kg ≤ 3")
            t.add("economique_kg", "prix", "certain", f"{prix} €/kg ≤ 3")
        elif prix <= 8:
            t.add("prix_abordable_kg", "prix", "certain", f"{prix} €/kg ≤ 8")
        if prix >= 25:
            t.add("premium_kg", "prix", "certain", f"{prix} €/kg ≥ 25")
        if prix >= 50:
            t.add("tres_premium_kg", "prix", "certain", f"{prix} €/kg ≥ 50")
        t.add("prix_releve" if fiche.get("prix_source") == "v"
              else "prix_repere_estime", "prix", "certain",
              f"prix_source={fiche.get('prix_source')}")
    else:
        t.add("prix_inconnu", "prix", "certain", "prix_eur_kg null, jamais 0 €")
        t.refuser("economique_kg", "prix inconnu")

    # --- cuisines, texture/goût, usages, saison, familiarité, enfants ---
    for tag, ens in CUISINES_ALIMENT.items():
        if nom in ens:
            t.add(tag, "cuisine", "derive", f"signal ingrédient : {nom}")
    for tag, ens in TEXTURES_GOUTS.items():
        if nom in ens:
            t.add(tag, "texture_gout", "derive", f"nature du produit : {nom}")
    usages = []
    if nom in FECULENTS | PAINS_PATES | {"lait", "yaourt", "yaourt grec",
            "skyr nature", "fromage blanc", "fromage blanc 0 %", "miel",
            "confiture", "flocons d’avoine", "pétales de maïs nature"} | FRUITS | OEUFS:
        usages.append("petit_dejeuner")
    if nom in FRUITS | NOIX_GRAINES | {"yaourt", "skyr nature", "fromage blanc"} \
            or t.a("sucre_dessert"):
        usages.append("collation")
    if nom in {"olives noires", "olives vertes", "houmous", "feta",
               "jambon cru", "chorizo", "saucisses de Strasbourg"} \
            or nom in NOIX_GRAINES | FROMAGES:
        usages.append("apero")
    if t.a("sucre_dessert") or nom in FRUITS:
        usages.append("dessert")
    if nom in BOISSONS:
        usages.append("boisson_usage")
    if nom in SAUCES_CONDIMENTS:
        usages.append("assaisonnement")
    if classes.get("chair") or nom in LEGUMINEUSES or t.a("proteines_elevees_100g"):
        usages.append("base_proteine_plat")
    if nom in FECULENTS | PAINS_PATES:
        usages.append("base_feculent_plat")
    if nom in LEGUMES:
        usages.append("accompagnement_legume")
    for u in usages:
        t.add(u, "usage_moment", "derive", "usage culinaire usuel")
    for saison in SAISONS.get(nom, set()):
        t.add(f"saison_{saison}", "saison", "derive",
              "calendrier BE/FR large (dérivé)")
    if mois and SAISONS.get(nom):
        if "toute_annee" in SAISONS[nom] or MOIS_SAISON[mois] in SAISONS[nom]:
            t.add("de_saison", "saison", "derive", f"mois={mois}")
    if nom in COURANTS:
        t.add("ingredient_courant", "familiarite", "derive", "frigo/placard de base")
        t.add("familier", "familiarite", "derive", "ingrédient courant")
    if nom in DECOUVERTE:
        t.add("decouverte", "familiarite", "derive", "peu courant foyer BE/FR")
        t.add("nouveaute_possible", "familiarite", "derive", "ingrédient découverte")
    if fiche.get("substitutions_a_refiltrer"):
        t.add("substitutions_possibles_a_refiltrer", "flexibilite", "certain",
              "substitutions table (refiltrer, jamais affirmées sûres)")
    if t.a("texture_douce") and not classes.get("alcool") and not t.a("piquant"):
        t.add("enfants_texture_douce", "enfants_familial", "derive",
              "texture douce, ni alcool ni piquant")
    if nom in ETOUFFEMENT_PETITS:
        t.add("a_adapter_petits_enfants", "enfants_familial", "derive",
              "servi entier : risque étouffement petits, couper/moudre")
    if t.a("doux") and not t.a("piquant") and not classes.get("alcool"):
        t.add("gout_doux_enfants", "enfants_familial", "derive", "goût doux")

    sortie = t.sortie()
    sortie.update({"nom": nom, "nutrition_100g": n, "prix_eur_kg": prix,
                   "allergenes_certains": sorted(certains),
                   "allergenes_possibles": sorted(possibles | traces),
                   "composition_inconnue": inconnu})
    return sortie

# ---------------------------------------------------------------------------
# Étiquetage d'une RECETTE (agrégation pondérée + titre/étapes/champs)
# ---------------------------------------------------------------------------

CRU_TITRE = _mots("tartare", "carpaccio", "ceviche", "sashimi", "gravlax",
                  "sushi", "sushis", "maki", "makis", "poke", "chirashi",
                  "huîtres", "huitres", "mayonnaise maison", "œuf cru",
                  "oeuf cru", "poisson cru", "viande crue")
CUISSON_INCOMPLETE = _mots("saignant", "saignante", "saignants", "rosée",
                           "rosées", "rosee", "rosees", "à point", "a point",
                           "mi-cuit", "mi-cuits", "mi cuit", "mollet",
                           "mollets", "à la coque", "a la coque",
                           "jaune coulant", "aller-retour")
FROMAGE_MOU = _mots("camembert", "brie", "roquefort", "gorgonzola",
                    "maroilles", "reblochon")
SEUILS_GLUCIDES = {"plat": 60, "petit_dejeuner": 45, "collation": 20,
                   "entree": 25, "dessert": 35, "boisson": 20, "potage": 25}
TYPES_TITRE = {
    "soupe": ("soupe", "potage", "velouté", "veloute", "bouillon"),
    "salade": ("salade", "taboulé", "taboule"),
    "sandwich_wrap": ("wrap", "sandwich", "panini", "croque", "tacos",
                      "burrito", "burger", "hot-dog", "hot dog", "pita"),
    "pizza_tarte": ("pizza", "tarte", "quiche", "tourte", "flammekueche"),
    "pates_riz": ("pâtes", "pates", "spaghetti", "lasagne", "risotto",
                  "nouilles", "ramen", "pad thaï", "pad thai", "paella",
                  "riz sauté", "riz saute"),
    "curry_mijote": ("curry", "tajine", "mijoté", "mijote", "daube",
                     "bourguignon", "blanquette", "ragoût", "ragout",
                     "chili", "dahl", "dal"),
    "gratin_four": ("gratin", "tartiflette", "lasagne", "parmentier",
                    "moussaka", "au four"),
    "grillade": ("grillade", "barbecue", "brochettes", "plancha"),
    "omelette_oeufs": ("omelette", "frittata", "œufs brouillés",
                       "oeufs brouilles", "shakshuka"),
    "dessert_type": ("gâteau", "gateau", "tarte aux", "mousse au",
                     "crème brûlée", "creme brulee", "pancakes", "crêpes",
                     "crepes", "gaufres", "salade de fruits", "compote"),
    "boisson_type": ("smoothie", "jus de", "milkshake", "mocktail"),
    "apero_type": ("apéro", "apero", "dip", "houmous", "tartinade"),
}
CUISINES_TITRE = {
    "cuisine_italienne": ("pizza", "pâtes", "pates", "lasagne", "risotto",
                          "gnocchi", "tiramisu", "carbonara", "bolognaise"),
    "cuisine_mexicaine": ("tacos", "burrito", "quesadilla", "nachos",
                          "guacamole", "fajitas", "chili con carne"),
    "cuisine_asiatique": ("ramen", "wok", "pad thaï", "pad thai", "sushi",
                          "maki", "poke", "bibimbap", "gyoza", "nems",
                          "rouleaux de printemps"),
    "cuisine_japonaise": ("ramen", "sushi", "maki", "miso", "teriyaki"),
    "cuisine_indienne": ("curry", "dahl", "dal", "tandoori", "biryani",
                         "samosa", "naan"),
    "cuisine_mediterraneenne": ("taboulé", "taboule", "ratatouille",
                                "moussaka", "falafel", "houmous", "tzatziki"),
    "cuisine_francaise_belge": ("tartiflette", "raclette", "bourguignon",
                                "blanquette", "quiche lorraine",
                                "carbonnade", "waterzooi", "croque-monsieur"),
    "cuisine_moyen_orient": ("houmous", "falafel", "taboulé", "taboule",
                             "shakshuka", "shawarma"),
    "street_food": ("burger", "tacos", "wrap", "hot-dog", "hot dog",
                    "pizza", "kebab", "sandwich", "panini", "frites"),
}
EQUIPEMENTS_TEXTE = {
    "four": ("four", "enfourner", "préchauffer"),
    "poele": ("poêle", "poele", "saisir", "faire revenir"),
    "casserole": ("casserole", "marmite", "cocotte", "faitout"),
    "mixeur": ("mixer", "mixeur", "blender", "mixeur plongeant"),
    "robot": ("robot", "pétrir", "petrir"),
    "airfryer": ("airfryer", "air fryer"),
    "barbecue": ("barbecue", "gril", "plancha"),
    "micro_ondes": ("micro-ondes", "micro ondes"),
    "autocuiseur": ("autocuiseur", "cocotte-minute", "instant pot"),
    "wok": ("wok",),
    "vapeur": ("vapeur", "cuiseur vapeur"),
    "friteuse": ("friteuse", "frire", "bain d'huile"),
    "bain_marie": ("bain-marie", "bain marie"),
    "mijoteuse": ("mijoteuse", "slow cooker"),
    "gaufrier": ("gaufrier",),
    "machine_a_pain": ("machine à pain",),
}


def _ingredients(recette):
    ings = recette.get("ingredients") or []
    if isinstance(ings, dict):
        return [{"nom": k, "quantite_g": v} for k, v in ings.items()]
    sortie = []
    for ing in ings:
        if isinstance(ing, str):
            sortie.append({"nom": ing, "quantite_g": 0})
        elif isinstance(ing, dict) and (ing.get("nom") or ing.get("name")):
            sortie.append({**ing, "nom": ing.get("nom") or ing.get("name")})
    return sortie


def tags_recette(recette, table, mois=None):
    t = Tags()
    titre = recette.get("titre") or recette.get("title") or ""
    titre_n = norm(titre)
    type_plat = norm(recette.get("type") or "plat").replace(" ", "_").replace("-", "_")
    portions = recette.get("portions") or recette.get("nb_portions") or 4
    etapes = recette.get("etapes") or recette.get("instructions") or ""
    nb_etapes = len(etapes) if isinstance(etapes, list) else None
    if isinstance(etapes, list):
        etapes = " ".join(str(e) for e in etapes)
    etapes_n = norm(etapes)
    texte = f"{titre_n} ; {etapes_n}"

    lignes, inconnus = [], []
    for ing in _ingredients(recette):
        nom = ing["nom"]
        entree = table.get(norm(nom))
        q = ing.get("quantite_g", ing.get("grammes", ing.get("g", 0)))
        q = float(q) if isinstance(q, (int, float)) else 0.0
        if entree is None:
            inconnus.append(nom)
            lignes.append((nom, None, q, None))
        else:
            lignes.append((entree[0], entree[1], q,
                           tags_aliment(entree[0], entree[1], mois=mois)))
    connus = [(n, f, q, a) for n, f, q, a in lignes if f is not None]
    total_g = sum(q for _, _, q, _ in lignes) or 1.0
    qualifie = not inconnus and all(not f.get("al_inconnu") for _, f, _, _ in connus)

    # Nutrition + prix par portion (inconnu => pas de tag, jamais 0).
    nutrition, nutrition_ok = [0.0] * 4, bool(connus) and not inconnus
    prix_total, prix_ok = 0.0, bool(connus) and not inconnus
    for nom, fiche, q, _ in connus:
        n = _nutrition(fiche)
        if n is None:
            nutrition_ok = False
        else:
            for i in range(4):
                nutrition[i] += n[i] * q / 100
        if isinstance(fiche.get("prix_eur_kg"), (int, float)) \
                and not fiche.get("prix_inconnu"):
            prix_total += fiche["prix_eur_kg"] * q / 1000
        else:
            prix_ok = False
    par_portion = [round(x / portions, 1) for x in nutrition] if nutrition_ok else None
    prix_portion = round(prix_total / portions, 2) if prix_ok else None

    def part(predicat):
        """Part en masse des ingrédients satisfaisant predicat(nom, fiche, tags)."""
        return sum(q for n, f, q, a in connus if predicat(n, f, a)) / total_g

    def noms(predicat):
        return [n for n, f, q, a in connus if predicat(n, f, a)]

    def a_tag(tag):
        return lambda n, f, a: tag in a["tags"]

    # --- allergènes union + sans-X (fail-closed, traces incluses) ---
    certains, possibles, traces = set(), set(), set()
    for _, fiche, _, _ in connus:
        certains |= set(fiche.get("al") or [])
        possibles |= set(fiche.get("al_possibles") or [])
        traces |= set(fiche.get("al_traces_possibles") or [])
    possibles_union = possibles | traces
    for al in ALLERGENES_14:
        if al in certains:
            t.add(f"contient_{al}", "allergene", "certain", "union ingrédients")
        if al in possibles_union - certains:
            t.add(f"possible_{al}", "allergene", "certain",
                  "union possibles/traces : étiquette à vérifier")
        if qualifie and al not in certains and al not in possibles_union:
            t.add(f"sans_{al}", "allergene", "certain",
                  "union vide certain+possible+traces, tout qualifié")
        else:
            t.refuser(f"sans_{al}", "certain/possible/traces/inconnu dans l'union")
    if t.a("sans_gluten"):
        t.add("sans_gluten_regime", "sante_regime", "certain", "voir sans_gluten")
        if all(not f.get("al_a_verifier") for _, f, _, _ in connus):
            t.add("coeliaque", "sante_regime", "certain",
                  "gluten absent union, rien à vérifier")
        else:
            t.refuser("coeliaque", "ingrédient al_a_verifier (fail-closed)")
    else:
        t.refuser("coeliaque", "gluten non exclu de l'union")
    if t.a("sans_lait"):
        t.add("sans_lactose", "sante_regime", "certain",
              "lait absent de l'union (plus strict que sans-lactose)")

    # --- régimes : tous ingrédients doivent porter le tag aliment ---
    for tag in ("vegetarien", "vegan", "sans_alcool", "sans_porc",
                "sans_boeuf", "sans_sucrant"):
        if connus and qualifie and all(tag in a["tags"] for _, _, _, a in connus):
            t.add(tag, "sante_regime", "certain",
                  f"tous les ingrédients {tag} qualifiés")
        else:
            bloqueurs = inconnus + [n for n, _, _, a in connus
                                    if tag not in a["tags"]]
            t.refuser(tag, f"bloqué par : {sorted(set(bloqueurs))}")
    chair = noms(lambda n, f, a: (f.get("classes") or {}).get("chair"))
    viande_volaille = noms(lambda n, f, a: n in VIANDES | VOLAILLES | CHARCUTERIES)
    if qualifie and not viande_volaille and noms(lambda n, f, a: n in POISSONS | FRUITS_DE_MER):
        t.add("pescetarien", "sante_regime", "derive",
              "poisson/fruits de mer, ni viande ni volaille ni charcuterie")
    if qualifie and chair and part(lambda n, f, a: (f.get("classes") or {}).get("chair")) <= 0.15:
        t.add("flexitarien", "sante_regime", "derive",
              "chair ≤ 15 % de la masse (dérivé, pas un régime médical)")
    rouge = noms(lambda n, f, a: bool(re.search(
        r"boeuf|agneau|veau|biche|chevreuil|sanglier", norm(n))))
    if qualifie and not rouge:
        t.add("sans_viande_rouge", "sante_regime", "derive",
              "aucune viande rouge identifiée (bœuf/agneau/veau/gibier)")

    # --- diabète (règles strictes DeliSwipe, fail-closed) ---
    sucrants = noms(lambda n, f, a: (f.get("classes") or {}).get("sucrant")
                    and "chocolat noir" not in norm(n) and n not in FRUITS_SECS)
    sucrant_av = noms(lambda n, f, a: "sucrant" in (f.get("classes_a_verifier") or []))
    choc_g = sum(q for n, _, q, _ in connus if "chocolat noir" in norm(n)) / portions
    fsec_g = sum(q for n, _, q, _ in connus if n in FRUITS_SECS) / portions
    seuil = SEUILS_GLUCIDES.get(type_plat, 60)
    if sucrants:
        t.refuser("diabete", f"produit sucrant : {sucrants}")
    elif sucrant_av:
        t.refuser("diabete", f"sucrant à vérifier (fail-closed) : {sucrant_av}")
    elif choc_g > 20:
        t.refuser("diabete", f"chocolat noir {round(choc_g,1)} g/portion > 20 g")
    elif fsec_g > 15:
        t.refuser("diabete", f"fruits secs {round(fsec_g,1)} g/portion > 15 g")
    elif not qualifie or not nutrition_ok:
        t.refuser("diabete", "ingrédient/nutrition inconnu (fail-closed)")
    elif par_portion[2] > seuil:
        t.refuser("diabete", f"glucides {par_portion[2]} g/portion > {seuil} g")
    else:
        t.add("diabete", "sante_regime", "certain",
              f"sans sucrant, glucides {par_portion[2]} g ≤ {seuil} g/portion")

    # --- grossesse (règle Jérémy : cuisson non marquée ≠ refus) ---
    avertissements = []
    a_cuires = noms(lambda n, f, a: (f.get("classes") or {}).get("cuisson_a_coeur_requise"))
    interdits, incertains = [], []
    alcool = noms(lambda n, f, a: (f.get("classes") or {}).get("alcool"))
    if alcool:
        interdits.append(f"alcool : {alcool}")
    cru_pret = noms(lambda n, f, a: (f.get("classes") or {}).get("cru_risque")
                    and not (f.get("classes") or {}).get("cuisson_a_coeur_requise"))
    if cru_pret:
        interdits.append(f"cru/fumé/salaison prêt à manger : {cru_pret}")
    if CRU_TITRE.search(titre_n) and not _mots(
            "végétarien", "vegetarien", "vegan", "légumes", "legumes",
            "cuit", "cuite").search(titre_n):
        interdits.append(f"plat cru par nature (titre) : {titre}")
    if a_cuires and CUISSON_INCOMPLETE.search(texte):
        interdits.append("cuisson saignante/rosée/mi-cuite explicite")
    if noms(lambda n, f, a: n in OEUFS) and any(
            m in titre_n for m in ("mousse", "tiramisu", "mayonnaise maison",
                                   "sabayon", "ile flottante")):
        interdits.append("œuf cru présumé (mousse/tiramisu/sabayon) : "
                         "sauf œufs pasteurisés prouvés")
    fromage_mou = [n for n, _, _, _ in connus if FROMAGE_MOU.search(norm(n))
                   and "pasteurise" not in norm(n)]
    if fromage_mou and "a coeur" not in texte and "à cœur" not in etapes:
        interdits.append(f"fromage mou non qualifié pasteurisé, non cuit à cœur : {fromage_mou}")
    incertains += noms(lambda n, f, a: bool(
        {"cru_risque", "alcool"} & set(f.get("classes_a_verifier") or [])))
    if inconnus:
        incertains += inconnus
    a_limiter = [n for n, _, _, _ in connus
                  if re.search(r"\b(thon|dorade|bar|lotte)\b", norm(n))]
    if a_cuires:
        avertissements.append(
            "⚠️ Grossesse : cuire absolument à cœur (" + ", ".join(a_cuires)
            + ") — aucune chair saignante/rosée, œufs durs, poisson opaque.")
    if interdits:
        t.refuser("grossesse", " ; ".join(interdits))
        statut_grossesse = "refuse"
    elif incertains or not qualifie:
        t.refuser("grossesse", f"à vérifier (fail-closed) : {sorted(set(incertains))}")
        statut_grossesse = "inconnu_refuse"
    elif a_limiter:
        t.refuser("grossesse", f"poisson à limiter (polluants), pas de hashtag : {a_limiter}")
        avertissements.append(f"⚠️ Grossesse : poisson à limiter : {a_limiter}")
        statut_grossesse = "limiter"
    else:
        t.add("grossesse", "sante_regime", "certain",
              "aucun interdit strict" + (" ; cuisson à cœur signalée" if a_cuires else ""))
        statut_grossesse = "accorde_avertissement" if avertissements else "accorde"
    for tag, raison in SANTE_SANS_DONNEES.items():
        t.refuser(tag, raison)

    # --- nutrition /portion, satiété, plaisir ---
    if nutrition_ok and par_portion:
        kcal, prot, gluc, lip = par_portion
        limite_leger = 300 if type_plat in ("potage", "entree", "soupe") else 550
        for tag, ok, preuve in [
            ("leger", kcal <= limite_leger, f"{kcal} kcal/portion ≤ {limite_leger}"),
            ("tres_leger", kcal <= 350, f"{kcal} kcal/portion ≤ 350"),
            ("copieux", kcal >= 700, f"{kcal} kcal/portion ≥ 700"),
            ("riche_proteines", prot >= 25, f"{prot} g protéines/portion ≥ 25"),
            ("proteines_elevees", prot >= 18, f"{prot} g protéines/portion ≥ 18"),
            ("faible_glucides", gluc <= 30, f"{gluc} g glucides/portion ≤ 30"),
            ("tres_faible_glucides", gluc <= 15, f"{gluc} g glucides/portion ≤ 15"),
            ("faible_lipides", lip <= 12, f"{lip} g lipides/portion ≤ 12"),
            ("gourmand", lip >= 25 or kcal >= 700,
             f"lipides {lip} g / {kcal} kcal par portion"),
        ]:
            if ok:
                t.add(tag, "nutrition", "certain", preuve)
        if prot >= 25 or (prot >= 18 and kcal >= 450):
            t.add("rassasiant", "satiete_plaisir", "derive",
                  "protéines/énergie par portion (proxy satiété)")
        if prot >= 35 and kcal >= 550:
            t.add("tres_rassasiant", "satiete_plaisir", "derive",
                  "protéines ≥35 g et ≥550 kcal/portion")
        if t.a("gourmand") and kcal <= limite_leger:
            t.add("gourmand_allege", "satiete_plaisir", "derive",
                  "profil gourmand mais kcal contenues : plaisir sans exploser")
        if part(a_tag("volume_leger")) >= 0.3 and kcal <= limite_leger:
            t.add("volume_leger_rassasiant", "satiete_plaisir", "derive",
                  "≥30 % légumes/fruits légers + kcal contenues")
    else:
        for tag in ("leger", "riche_proteines", "rassasiant"):
            t.refuser(tag, "nutrition inconnue (ingrédient absent de la table)")
    # Assiette complète = structure, pas allégation santé.
    legume_non_feculent = lambda n, f, a: "legume" in a["tags"] \
        and "base_feculent_plat" not in a["tags"]
    if part(lambda n, f, a: bool({"base_proteine_plat"} & set(a["tags"]))) > 0 \
            and part(legume_non_feculent) >= 0.1 \
            and part(a_tag("base_feculent_plat")) > 0:
        t.add("assiette_complete", "nutrition", "derive",
              "protéine + légume ≥10 % + féculent (structure du plat)")
    if part(legume_non_feculent) >= 0.4:
        t.add("riche_en_legumes", "nutrition", "derive",
              "légumes (hors féculents) ≥ 40 % masse")
    couleurs = {tag for _, _, _, a in connus for tag in a["tags"]
                if tag.startswith("couleur_")}
    if len(couleurs) >= 3:
        t.add("assiette_coloree", "apparence", "derive",
              f"{len(couleurs)} couleurs d'ingrédients")
    if part(a_tag("fruit")) >= 0.3:
        t.add("riche_en_fruits", "nutrition", "derive", "fruits ≥ 30 % masse")

    # --- budget /portion ---
    if prix_portion is not None:
        for tag, ok in [("economique", prix_portion <= 2),
                        ("budget_malin", prix_portion <= 3),
                        ("abordable", prix_portion <= 3.5),
                        ("premium", prix_portion >= 6)]:
            if ok:
                t.add(tag, "prix", "certain", f"{prix_portion} €/portion")
        if portions >= 4 and prix_portion <= 3:
            t.add("budget_familial", "prix", "derive",
                  f"{portions} portions à {prix_portion} €/portion")
    else:
        t.add("prix_inconnu", "prix", "certain",
              "au moins un prix ingrédient inconnu : aucun tag budget")
        t.refuser("economique", "prix/portion inconnu")

    # --- type de plat + cuisines (titre + ingrédients pondérés) ---
    for tag, mots in TYPES_TITRE.items():
        if any(norm(m) in titre_n for m in mots) or type_plat == tag:
            t.add(tag, "type_plat", "derive", f"titre/type : {titre or type_plat}")
    if type_plat not in ("plat",):
        t.add(f"type_{type_plat}", "type_plat", "certain", "champ type recette")
    for tag, mots in CUISINES_TITRE.items():
        if any(norm(m) in titre_n for m in mots):
            t.add(tag, "cuisine", "derive", f"titre : {titre}")
    for tag in CUISINES_ALIMENT:
        p = part(a_tag(tag))
        # Signal fort si ingrédients de cette cuisine ≥ 25 % masse, ou un
        # ingrédient signature présent en quantité non symbolique (>2 %).
        if p >= 0.25:
            t.add(tag, "cuisine", "derive",
                  f"ingrédients {tag} = {round(p*100)} % masse")
    if t.a("street_food"):
        t.add("a_manger_avec_les_mains", "occasion", "derive",
              "format street-food (burger/wrap/tacos/pizza…)")
        t.add("plaisir_street_food", "satiete_plaisir", "derive", "street-food")

    # --- texture/goût/envie agrégés (masse ≥ 10 % ou ingrédient signature) ---
    for tag in TEXTURES_GOUTS:
        p = part(a_tag(tag))
        if p >= 0.10:
            t.add(tag, "texture_gout", "derive",
                  f"ingrédients {tag} = {round(p*100)} % masse")
    if t.a("cremeux") or part(a_tag("fromage")) >= 0.08:
        t.add("reconfort_cremeux", "envie", "derive", "crémeux/fromage présent")
    if (t.a("soupe") or t.a("curry_mijote") or t.a("gratin_four")) \
            and (t.a("cremeux") or t.a("copieux") or t.a("rassasiant")):
        t.add("reconfort_chaud", "envie", "derive", "plat chaud mijoté/gratin/soupe")
        t.add("plat_hiver", "saison_meteo", "derive", "réconfort chaud")
    if t.a("salade") or (part(a_tag("juteux_frais")) >= 0.3
                         and not t.a("gratin_four")
                         and not t.a("pizza_tarte")
                         and not t.a("curry_mijote")):
        t.add("frais_ete", "envie", "derive", "salade / ingrédients juteux-frais")
        t.add("plat_ete", "saison_meteo", "derive", "frais d'été")
    if t.a("piquant"):
        t.add("releve", "envie", "derive", "ingrédient piquant ≥10 % ou signature")
    if t.a("dessert_type") or part(a_tag("sucre_dessert")) >= 0.15:
        t.add("envie_sucree", "envie", "derive", "dessert/sucré")
        t.add("plaisir_sucre", "satiete_plaisir", "derive", "dessert/sucré")

    # --- saison recette (majorité des produits saisonniers) ---
    for saison in ("printemps", "ete", "automne", "hiver"):
        p = part(a_tag(f"saison_{saison}"))
        if p >= 0.25:
            t.add(f"saison_{saison}", "saison_meteo", "derive",
                  f"produits de {saison} = {round(p*100)} % masse")
    if mois and t.a(f"saison_{MOIS_SAISON[mois]}"):
        t.add("de_saison", "saison_meteo", "derive", f"mois={mois}")

    # --- temps / effort / vaisselle / équipements (champs explicites) ---
    temps_total = recette.get("temps_total_min")
    if temps_total is None and recette.get("temps_preparation_min") is not None \
            and recette.get("temps_cuisson_min") is not None:
        temps_total = recette["temps_preparation_min"] + recette["temps_cuisson_min"]
    cuisson = recette.get("temps_cuisson_min")
    if isinstance(temps_total, (int, float)):
        for tag, ok in [("express", temps_total <= 15),
                        ("rapide", temps_total <= 20),
                        ("semaine_soir", temps_total <= 30),
                        ("weekend_tranquille", temps_total >= 60)]:
            if ok:
                t.add(tag, "temps_effort", "certain", f"temps total {temps_total} min")
    else:
        t.refuser("rapide", "temps_total_min absent : pas de tag temps deviné")
    if isinstance(cuisson, (int, float)):
        if cuisson == 0:
            t.add("sans_cuisson", "temps_effort", "certain", "cuisson 0 min")
            if t.a("salade") or part(a_tag("fruit")) >= 0.3:
                t.add("frais_ete", "envie", "derive", "sans cuisson, frais")
        if cuisson >= 60:
            t.add("mijote_long", "temps_effort", "certain", f"cuisson {cuisson} min")
            t.add("weekend_tranquille", "occasion", "derive", "mijoté long")
    if _mots("sans cuisson", "cru", "frais").search(titre_n) and t.a("salade"):
        t.add("sans_cuisson", "temps_effort", "derive", "salade crue (titre)")
    nb_ing = len(lignes)
    if nb_ing <= 5:
        t.add("peu_ingredients", "temps_effort", "certain", f"{nb_ing} ingrédients")
        t.add("simple", "temps_effort", "derive", f"{nb_ing} ingrédients")
    if nb_etapes is not None and nb_etapes <= 4:
        t.add("peu_etapes", "temps_effort", "certain", f"{nb_etapes} étapes")
    equip_champ = recette.get("equipements")
    equipements = set()
    if isinstance(equip_champ, list):
        equipements = {norm(e).replace(" ", "_").replace("-", "_")
                       for e in equip_champ}
        for e in equipements:
            t.add(f"equipement_{e}", "equipement", "certain", "champ equipements")
        for e in ("four", "mixeur", "robot", "airfryer", "barbecue"):
            if e not in equipements:
                t.add(f"sans_{e}", "equipement", "certain",
                      "champ equipements exhaustif fourni")
    else:
        for e, mots in EQUIPEMENTS_TEXTE.items():
            if any(norm(m) in texte for m in mots):
                equipements.add(e)
                t.add(f"equipement_{e}", "equipement", "derive",
                      "mentionné dans titre/étapes")
        t.refuser("sans_four", "équipements non exhaustifs : absence non prouvée")
    if len(equipements) == 1 and equipements & {"casserole", "poele", "wok", "cocotte"}:
        t.add("une_seule_casserole", "temps_effort", "derive",
              f"un seul équipement de cuisson : {equipements}")
        t.add("peu_vaisselle", "temps_effort", "derive", "one-pot/one-pan")
    if any(m in texte for m in ("one pot", "one-pot", "tout dans la meme",
                                "tout dans la même", "une seule casserole",
                                "une seule poele", "une seule poêle")):
        t.add("une_seule_casserole", "temps_effort", "derive", "texte explicite")
        t.add("peu_vaisselle", "temps_effort", "derive", "texte explicite")
    if recette.get("difficulte") and norm(recette["difficulte"]) in (
            "facile", "tres facile", "débutant", "debutant"):
        t.add("facile_debutant", "temps_effort", "certain", "champ difficulte")
    if portions == 1:
        t.add("pour_une_personne", "occasion", "certain", "1 portion")
    if portions == 2:
        t.add("pour_deux", "occasion", "certain", "2 portions")
    if isinstance(recette.get("temps_preparation_min"), (int, float)) \
            and recette["temps_preparation_min"] <= 10:
        t.add("preparation_rapide", "temps_effort", "certain",
              f"préparation {recette['temps_preparation_min']} min ≤ 10")
    if portions >= 6:
        t.add("batch_cooking", "occasion", "derive", f"{portions} portions")
        t.add("grande_tablee", "occasion", "derive", f"{portions} portions")
    for champ, tag in (("se_congele", "se_congele"), ("lunchbox", "lunchbox"),
                       ("se_rechauffe", "se_rechauffe_bien"),
                       ("a_preparer_avance", "a_preparer_avance")):
        if recette.get(champ) is True:
            t.add(tag, "occasion", "certain", f"champ {champ}=true")
    if t.a("sandwich_wrap") or t.a("salade") or t.a("pizza_tarte"):
        t.add("lunchbox_possible", "occasion", "derive",
              "format transportable (à confirmer conservation)")
        t.add("pique_nique_possible", "occasion", "derive", "format transportable")
    if t.a("curry_mijote") or t.a("soupe") or t.a("gratin_four"):
        t.add("compatible_restes", "occasion", "derive",
              "mijoté/soupe/gratin : se réchauffe usuellement (dérivé)")
    if part(a_tag("ingredient_courant")) >= 0.7 and qualifie:
        t.add("ingredients_courants", "familiarite", "derive",
              "≥70 % masse d'ingrédients courants : frigo de base")
        t.add("familier", "familiarite", "derive", "ingrédients courants")
    if noms(a_tag("decouverte")):
        t.add("decouverte", "familiarite", "derive",
              f"ingrédient découverte : {noms(a_tag('decouverte'))}")
        t.add("nouveaute", "familiarite", "derive", "ingrédient peu courant")
    if noms(a_tag("substitutions_possibles_a_refiltrer")):
        t.add("flexible_substitutions", "flexibilite", "derive",
              "substitutions table à refiltrer sur la recette réelle")

    # --- occasion / enfants / familial / invités ---
    if portions >= 4:
        t.add("familial", "enfants_familial", "derive", f"{portions} portions")
    piquant_fort = noms(lambda n, f, a: n in {"piment", "merguez", "kimchi",
                                              "pâte de curry rouge"})
    if qualifie and t.a("sans_alcool") and not piquant_fort \
            and statut_grossesse != "refuse":
        if t.a("doux") or t.a("familier") or t.a("street_food") \
                or t.a("sandwich_wrap") or t.a("pates_riz"):
            t.add("enfants_compatible", "enfants_familial", "derive",
                  "sans alcool, sans piquant fort, format/goût familier")
    if part(a_tag("legume")) >= 0.15 and ("mixer" in texte or t.a("soupe")
                                          or "sauce" in titre_n):
        t.add("legumes_caches", "enfants_familial", "derive",
              "légumes ≥15 % mixés/en sauce/soupe : texture cachée")
    if noms(a_tag("a_adapter_petits_enfants")):
        t.add("a_adapter_petits_enfants", "enfants_familial", "derive",
              f"couper/moudre pour les petits : {noms(a_tag('a_adapter_petits_enfants'))}")
    premium_ing = noms(lambda n, f, a: isinstance(f.get("prix_eur_kg"), (int, float))
                       and f["prix_eur_kg"] >= 25)
    if premium_ing and part(lambda n, f, a: n in premium_ing) >= 0.05:
        t.add("soigne_invites", "occasion", "derive",
              f"ingrédient premium : {premium_ing}")
    if any(m in titre_n for m in ("fete", "fête", "noel", "noël", "reveillon",
                                  "réveillon", "anniversaire", "gala")):
        t.add("occasion_festive", "occasion", "derive", "titre festif")
        t.add("soigne_invites", "occasion", "derive", "titre festif")
    if t.a("pizza_tarte") or t.a("apero_type") or t.a("sandwich_wrap"):
        t.add("convivial_partage", "occasion", "derive", "format à partager")
    if t.a("semaine_soir") or t.a("rapide"):
        t.add("semaine", "occasion", "derive", "rapide : soir de semaine")

    sortie = t.sortie()
    sortie.update({
        "titre": titre or None, "type": type_plat, "portions": portions,
        "ingredients_inconnus": inconnus,
        "allergenes_certains": sorted(certains),
        "allergenes_possibles": sorted(possibles - certains),
        "allergenes_traces": sorted(traces - certains - possibles),
        "nutrition_par_portion": ({"kcal": par_portion[0],
                                   "proteines_g": par_portion[1],
                                   "glucides_g": par_portion[2],
                                   "lipides_g": par_portion[3]}
                                  if par_portion else None),
        "prix_par_portion_eur": prix_portion,
        "grossesse_statut": statut_grossesse,
        "avertissements_grossesse": avertissements,
        "avertissement": ("Allergènes = union des ingrédients connus ; "
                          "DeliSwipe fait attention mais n'est pas "
                          "infaillible : vérifie toujours les étiquettes."),
    })
    return sortie

# ---------------------------------------------------------------------------
# Signaux utilisateur / session (jamais stockés sur la recette) + entonnoir
# ---------------------------------------------------------------------------
# signal -> {tag_recette: poids}. Un signal classe, il n'exclut jamais.
# Poids négatif = on descend dans le classement, on ne supprime pas.
SIGNAUX_SESSION = {
    # Envie / humeur / texture / goût du moment
    "envie_cremeux": {"cremeux": 3, "reconfort_cremeux": 3, "fondant": 1},
    "envie_croustillant": {"croustillant": 3, "street_food": 1},
    "envie_frais": {"frais_ete": 3, "juteux_frais": 2, "salade": 2,
                    "sans_cuisson": 1, "leger": 1},
    "envie_reconfort": {"reconfort_chaud": 3, "reconfort_cremeux": 2,
                        "gourmand": 1, "plat_hiver": 1},
    "envie_piquant": {"piquant": 3, "releve": 2},
    "envie_doux": {"doux": 2, "enfants_compatible": 1},
    "envie_sucre": {"envie_sucree": 3, "dessert_type": 2, "plaisir_sucre": 2},
    "envie_acide": {"acide": 3, "frais_ete": 1},
    "envie_umami": {"sale_umami": 3},
    "envie_fume": {"fume": 3},
    "fatigue": {"express": 3, "rapide": 2, "simple": 2, "peu_vaisselle": 2,
                "peu_ingredients": 1, "reconfort_chaud": 1},
    "grande_faim": {"tres_rassasiant": 3, "rassasiant": 2, "copieux": 1,
                    "riche_proteines": 1},
    "petite_faim": {"tres_leger": 3, "leger": 2, "volume_leger_rassasiant": 1,
                    "copieux": -3},
    "plaisir_sans_culpabilite": {"gourmand_allege": 3, "leger": 1,
                                 "volume_leger_rassasiant": 2, "gourmand": -1},
    "envie_nouveaute": {"nouveaute": 3, "decouverte": 2},
    "envie_familier": {"familier": 3, "ingredients_courants": 2,
                       "decouverte": -2},
    # Occasion / contexte
    "semaine_soir": {"semaine": 2, "rapide": 2, "semaine_soir": 3},
    "weekend": {"weekend_tranquille": 2, "mijote_long": 2,
                "soigne_invites": 1, "batch_cooking": 1},
    "invites": {"soigne_invites": 3, "convivial_partage": 2,
                "occasion_festive": 2, "grande_tablee": 1},
    "enfants_ce_soir": {"enfants_compatible": 3, "legumes_caches": 2,
                        "familial": 1, "piquant": -3},
    "lunchbox_demain": {"lunchbox": 3, "lunchbox_possible": 2,
                        "se_rechauffe_bien": 1},
    "batch_cooking": {"batch_cooking": 3, "se_congele": 2,
                      "compatible_restes": 1, "grande_tablee": 1},
    "restes_a_finir": {"compatible_restes": 2, "flexible_substitutions": 2,
                       "ingredients_courants": 1},
    "frigo_presque_vide": {"ingredients_courants": 3, "peu_ingredients": 2,
                           "flexible_substitutions": 1},
    # Effort / temps / équipement dispo ce soir
    "temps_15_min": {"express": 4, "rapide": 2, "mijote_long": -4},
    "temps_30_min": {"semaine_soir": 3, "rapide": 2, "mijote_long": -3},
    "eviter_vaisselle": {"peu_vaisselle": 3, "une_seule_casserole": 3,
                         "peu_etapes": 1},
    "pas_de_four_ce_soir": {"sans_four": 3, "equipement_four": -3},
    "barbecue_dispo": {"equipement_barbecue": 3, "grillade": 2},
    "airfryer_dispo": {"equipement_airfryer": 3, "croustillant": 1},
    # Budget / saison / météo du moment
    "budget_serre": {"economique": 3, "budget_malin": 2, "premium": -3},
    "se_faire_plaisir_budget": {"premium": 2, "soigne_invites": 2},
    "meteo_froid_pluie": {"plat_hiver": 3, "reconfort_chaud": 3, "soupe": 2,
                          "frais_ete": -2},
    "meteo_chaleur": {"plat_ete": 3, "frais_ete": 3, "sans_cuisson": 2,
                      "salade": 2, "reconfort_chaud": -2},
    "de_saison": {"de_saison": 3},
    # Objectif nutrition du moment (score, pas exclusion sauf profil santé)
    "objectif_proteines": {"riche_proteines": 3, "proteines_elevees": 2,
                           "rassasiant": 1},
    "objectif_leger": {"leger": 3, "tres_leger": 2, "copieux": -3},
    "objectif_legumes": {"riche_en_legumes": 3, "assiette_complete": 1},
}


def compatible_profil(resultat, allergies=(), sante=(), niveau="strict"):
    """Filtre DUR : seules allergies + profils santé validés excluent.

    ``allergies`` : noms d'allergènes (ex. ["gluten", "lait"]).
    ``niveau`` (choix explicite de l'utilisateur, défaut le plus sûr) :
    - ``strict`` : exige ``sans_<allergene>`` (certain, possible, traces
      et inconnu exclus — fail-closed) ;
    - ``intermediaire`` : exclut certain + possible, traces seulement
      signalées dans les raisons/avertissements ;
    - ``souple`` : exclut certain seul, possible/traces signalés.
    Les niveaux non stricts ne sont jamais un défaut : c'est l'utilisateur
    qui les choisit, l'étiquette du produit acheté prime toujours.
    ``sante`` : tags santé exigés (ex. ["diabete"], ["grossesse"],
    ["vegan"], ["coeliaque"]). Renvoie (ok, raisons_refus).
    """
    tags = set(resultat["tags"])
    raisons = []
    for al in allergies:
        if niveau == "strict":
            if f"sans_{al}" not in tags:
                raisons.append(f"allergie {al} : sans_{al} non prouvé "
                               "(certain/possible/traces/inconnu)")
        elif niveau == "intermediaire":
            if al in resultat.get("allergenes_certains", []) \
                    or al in resultat.get("allergenes_possibles", []) \
                    or resultat.get("ingredients_inconnus"):
                raisons.append(f"allergie {al} : certain/possible/inconnu "
                               "(niveau intermédiaire)")
        elif niveau == "souple":
            if al in resultat.get("allergenes_certains", []) \
                    or resultat.get("ingredients_inconnus"):
                raisons.append(f"allergie {al} : certain/inconnu "
                               "(niveau souple)")
        else:
            raise ValueError(f"niveau allergie inconnu : {niveau}")
    for tag in sante:
        if tag not in tags:
            raisons.append(f"profil {tag} : "
                           + resultat["refuses"].get(tag, "tag absent"))
    return (not raisons, raisons)


def scorer_recette(resultat, signaux):
    """Score doux d'une recette pour des signaux de session.

    ``signaux`` : {signal: intensité} (défaut 1). Renvoie (score, raisons)
    où raisons explique chaque point : c'est ce que Daily peut dire à
    l'utilisateur (« crémeux, rapide, dans ton budget »).
    """
    tags = set(resultat["tags"])
    score, raisons = 0.0, []
    for signal, intensite in (signaux or {}).items():
        for tag, poids in SIGNAUX_SESSION.get(signal, {}).items():
            if tag in tags:
                score += poids * intensite
                raisons.append(f"{signal} → #{tag} ({poids * intensite:+g})")
    # Restes du frigo : signal spécial {\"restes_frigo\": [noms d'aliments]}.
    return score, raisons


def entonnoir(resultats, allergies=(), sante=(), signaux=None, n=10,
              niveau_allergie="strict",
              diversifier=True):
    """Entonnoir de propositions : dur (santé) → doux (envie) → diversité.

    1. Filtre dur allergies/santé (fail-closed) : les exclus sont renvoyés
       avec raisons, jamais proposés.
    2. Score doux par signaux de session (envie/humeur/météo/temps…).
    3. Diversification : au plus 2 recettes par type de plat et par cuisine
       principale dans le top, pour ne pas proposer 10 fois la même chose ;
       le reste suit dans l'ordre du score.
    """
    gardes, exclus = [], []
    for r in resultats:
        ok, raisons = compatible_profil(r, allergies, sante,
                                        niveau=niveau_allergie)
        if ok:
            score, pourquoi = scorer_recette(r, signaux or {})
            gardes.append({**r, "score": score, "pourquoi": pourquoi})
        else:
            exclus.append({"titre": r.get("titre"), "raisons": raisons})
    gardes.sort(key=lambda r: -r["score"])
    if diversifier:
        top, reste = [], []
        compte_type, compte_cuisine = Counter(), Counter()
        for r in gardes:
            types = r["par_categorie"].get("type_plat", ["?"])
            cuisines = r["par_categorie"].get("cuisine", ["?"])
            if compte_type[types[0]] >= 2 or compte_cuisine[cuisines[0]] >= 3:
                reste.append(r)
            else:
                top.append(r)
                compte_type[types[0]] += 1
                compte_cuisine[cuisines[0]] += 1
        gardes = top + reste
    return {"propositions": gardes[:n], "suite": gardes[n:],
            "exclus_sante": exclus}


# ---------------------------------------------------------------------------
# Échantillon de recettes (comptages + démo entonnoir ; ingrédients exacts)
# ---------------------------------------------------------------------------

def _r(titre, ings, type="plat", portions=4, etapes=None, **kw):
    return {"titre": titre, "type": type, "portions": portions,
            "ingredients": [{"nom": n, "quantite_g": q} for n, q in ings],
            "etapes": etapes or [], **kw}


ECHANTILLON_RECETTES = [
    _r("Wrap poulet César", [("tortillas", 240), ("filets de poulet", 500),
        ("salade romaine", 200), ("sauce yaourt", 120), ("parmesan", 40)],
       etapes=["Griller le poulet à la poêle", "Garnir les tortillas"],
       temps_preparation_min=10, temps_cuisson_min=10, equipements=["poele"]),
    _r("Curry de lentilles corail", [("lentilles corail", 300),
        ("lait de coco", 400), ("curry", 10), ("oignon", 150),
        ("riz", 300), ("épinards", 200)],
       etapes=["Faire revenir l'oignon en casserole", "Mijoter", "Mixer une partie"],
       temps_preparation_min=10, temps_cuisson_min=25, equipements=["casserole"]),
    _r("Salade quinoa avocat", [("quinoa", 250), ("avocat", 200),
        ("concombre", 200), ("citron", 60), ("menthe", 10), ("tomates", 300)],
       etapes=["Cuire le quinoa", "Mélanger à froid"],
       temps_preparation_min=15, temps_cuisson_min=15, equipements=["casserole"]),
    _r("Burger de bœuf maison", [("pains burger complets", 280),
        ("bœuf haché", 600), ("cheddar", 80), ("salade", 100),
        ("tomates", 200), ("ketchup", 60)],
       etapes=["Saisir les steaks à la poêle", "Assembler"],
       temps_preparation_min=10, temps_cuisson_min=10, equipements=["poele"]),
    _r("Soupe de potiron", [("potiron", 800), ("oignon", 150),
        ("bouillon de légumes", 1000), ("crème fraîche", 100)],
       type="potage", etapes=["Cuire en casserole", "Mixer au mixeur plongeant"],
       temps_preparation_min=15, temps_cuisson_min=30,
       equipements=["casserole", "mixeur"]),
    _r("Pâtes au saumon fumé", [("pâtes", 400), ("saumon fumé", 200),
        ("crème liquide", 250), ("citron", 30)],
       etapes=["Cuire les pâtes en casserole", "Mélanger"],
       temps_preparation_min=5, temps_cuisson_min=12, equipements=["casserole"]),
    _r("Gratin de pommes de terre au reblochon",
       [("pommes de terre", 1000), ("reblochon", 300),
        ("crème fraîche", 300), ("oignon", 150)],
       etapes=["Préchauffer le four", "Enfourner 45 minutes"],
       temps_preparation_min=20, temps_cuisson_min=45, equipements=["four"]),
    _r("Tacos de cabillaud pimenté", [("tortillas", 240), ("cabillaud", 500),
        ("avocat", 200), ("piment", 10), ("maïs doux", 200), ("citron", 30)],
       etapes=["Griller le poisson à la poêle", "Assembler les tacos"],
       temps_preparation_min=15, temps_cuisson_min=10, equipements=["poele"]),
    _r("Pizza mozzarella basilic", [("pâte à pizza", 400),
        ("mozzarella", 250), ("tomates", 400), ("basilic", 10)],
       etapes=["Préchauffer le four", "Enfourner"],
       temps_preparation_min=15, temps_cuisson_min=15, equipements=["four"]),
    _r("Ramen aux œufs", [("nouilles ramen", 300), ("œufs", 240),
        ("carottes", 200), ("sauce soja", 40), ("germes de soja", 150)],
       etapes=["Cuire en casserole", "Ajouter les œufs mollets"],
       temps_preparation_min=10, temps_cuisson_min=12, equipements=["casserole"]),
    _r("Salade de fruits", [("fraises", 300), ("kiwis", 200),
        ("oranges", 300), ("menthe", 5)],
       type="dessert", etapes=["Couper", "Mélanger à froid"],
       temps_preparation_min=10, temps_cuisson_min=0, equipements=[]),
    _r("Petit-déjeuner flocons banane", [("flocons d’avoine", 160),
        ("lait", 400), ("banane", 200), ("miel", 40), ("yaourt grec", 200)],
       type="petit_dejeuner", portions=2, etapes=["Mélanger", "Laisser reposer"],
       temps_preparation_min=5, temps_cuisson_min=0, equipements=[]),
    _r("Mousse au chocolat noir", [("chocolat noir", 200), ("œufs", 180),
        ("sucre", 40), ("crème liquide", 200)],
       type="dessert", etapes=["Fondre au bain-marie", "Incorporer"],
       temps_preparation_min=20, temps_cuisson_min=0, equipements=["bain_marie"]),
    _r("Tartare de bœuf", [("steak de bœuf", 600), ("oignon", 80),
        ("jaune d’œuf", 80), ("moutarde", 20)],
       etapes=["Hacher", "Servir cru"], temps_preparation_min=15,
       temps_cuisson_min=0, equipements=[]),
]


def rapport(table, mois=12):
    """Comptages aliments (448) + échantillon recettes."""
    aliments = [tags_aliment(nom, fiche, mois=mois)
                for nom, fiche in table.values()]
    compte_tags = Counter()
    compte_cat = Counter()
    for a in aliments:
        compte_tags.update(a["tags"])
        for cat, tags in a["par_categorie"].items():
            compte_cat[cat] += len(tags)
    recettes = [tags_recette(r, table, mois=mois) for r in ECHANTILLON_RECETTES]
    compte_recettes = Counter()
    for r in recettes:
        compte_recettes.update(r["tags"])
    return {
        "aliments": {
            "total": len(aliments),
            "tags_distincts": len(compte_tags),
            "tags_par_aliment_moyen": round(
                sum(len(a["tags"]) for a in aliments) / len(aliments), 1),
            "tags_par_aliment_min": min(len(a["tags"]) for a in aliments),
            "tags_par_aliment_max": max(len(a["tags"]) for a in aliments),
            "categories_par_aliment_moyen": round(
                sum(len(a["par_categorie"]) for a in aliments) / len(aliments), 1),
            "sans_famille": [a["nom"] for a in aliments
                             if "famille" not in a["par_categorie"]],
            "comptages_par_categorie": dict(compte_cat.most_common()),
            "comptages_tags": dict(compte_tags.most_common()),
        },
        "recettes_echantillon": {
            "total": len(recettes),
            "tags_distincts": len(compte_recettes),
            "tags_par_recette_moyen": round(
                sum(len(r["tags"]) for r in recettes) / len(recettes), 1),
            "par_recette": {r["titre"]: r["tags"] for r in recettes},
            "comptages_tags": dict(compte_recettes.most_common()),
        },
        "references_absentes_table": verifier_references(table),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("recette", nargs="?", help="fichier JSON recette ou -")
    ap.add_argument("--table", default=None)
    ap.add_argument("--aliment", default=None, help="nom exact d'un aliment")
    ap.add_argument("--rapport", action="store_true",
                    help="comptages 448 aliments + échantillon recettes")
    ap.add_argument("--mois", type=int, default=12,
                    help="mois 1-12 pour le tag de_saison")
    ap.add_argument("--signaux", default=None,
                    help='JSON signaux session, ex. {"envie_cremeux":2}')
    ap.add_argument("--allergies", default="",
                    help="allergènes séparés par virgule (filtre dur)")
    ap.add_argument("--sante", default="",
                    help="tags santé exigés séparés par virgule (filtre dur)")
    a = ap.parse_args(argv)
    table = charger_table(a.table)
    if a.rapport:
        print(json.dumps(rapport(table, mois=a.mois),
                         ensure_ascii=False, indent=2))
        return
    if a.aliment:
        entree = table.get(norm(a.aliment))
        if not entree:
            sys.exit(f"aliment absent de la table : {a.aliment}")
        print(json.dumps(tags_aliment(entree[0], entree[1], mois=a.mois),
                         ensure_ascii=False, indent=2))
        return
    if not a.recette:
        ap.error("recette, --aliment ou --rapport requis")
    texte = sys.stdin.read() if a.recette == "-" else \
        Path(a.recette).read_text(encoding="utf-8")
    data = json.loads(texte)
    recettes = data if isinstance(data, list) else [data]
    resultats = [tags_recette(r, table, mois=a.mois) for r in recettes]
    if a.signaux or a.allergies or a.sante:
        sortie = entonnoir(
            resultats,
            allergies=[x for x in a.allergies.split(",") if x],
            sante=[x for x in a.sante.split(",") if x],
            signaux=json.loads(a.signaux) if a.signaux else {})
        print(json.dumps(sortie, ensure_ascii=False, indent=2))
    else:
        print(json.dumps(resultats, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
