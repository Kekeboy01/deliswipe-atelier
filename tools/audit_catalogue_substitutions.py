"""Audit contextuel des substitutions automatiques sur des recettes réelles.

Prototype d'atelier (PR #14) : rien n'est branché à l'app ni à la production.
Le moteur de texture décide seul des paires « accepte » ; cet audit rejoue
ces décisions plat par plat et signale celles qui semblent bizarres dans le
contexte (type de plat, titre, tags, quantité, ingrédients déjà présents).

Usage :
    python tools/audit_catalogue_substitutions.py chemin/recettes.csv [...] \
        [--json sortie.json] [--md rapport.md]

Format CSV attendu : titre,type,ingredients,tags,notes avec des ingrédients
« nom;quantité;unité » séparés par « | » (format des lots de l'atelier).
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import similarite_texture as st  # noqa: E402


def norm(texte: str) -> str:
    texte = str(texte or "").casefold().replace("’", "'").replace("œ", "oe")
    texte = unicodedata.normalize("NFKD", texte)
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", texte).strip(" .")


TABLE_NORM = {norm(nom): nom for nom in st.A}

# Alias recette -> nom exact de la table 448. Approximations assumées et
# bornées : elles servent à auditer, pas à décider une substitution réelle.
ALIAS = {
    "huile neutre": "huile de tournesol", "huile": "huile de tournesol",
    "oignons": "oignon", "oignon rouge": "oignons rouges",
    "echalotes": "échalote", "menthe fraiche": "menthe",
    "skyr": "skyr nature", "farine complete": "farine",
    "parmesan rape": "parmesan", "paprika doux": "paprika",
    "oeuf": "œufs", "oeufs": "œufs", "gingembre frais": "gingembre",
    "gingembre frais rape": "gingembre", "glacons": "eau",
    "pois chiches cuits": "pois chiches", "yaourt nature": "yaourt",
    "yaourt grec 0 %": "yaourt grec", "epinards frais": "épinards",
    "epinards surgeles": "épinards", "coriandre": "coriandre fraîche",
    "basilic frais": "basilic", "cannelle moulue": "cannelle",
    "cannelle en poudre": "cannelle", "persil plat": "persil",
    "cacao en poudre non sucre": "cacao", "cacao amer en poudre": "cacao",
    "eau petillante bien froide": "eau", "tomates cerises": "tomates",
    "vanille en poudre": "vanille", "extrait de vanille sans sucre": "vanille",
    "amandes effilees": "amandes", "thym frais": "thym",
    "riz complet": "riz", "blanc de poulet": "filets de poulet",
    "blanc de dinde": "escalope de dinde",
    "jus de citron vert": "jus de citron",
    "compote de pommes sans sucre ajoute": "compote de pommes",
    "fromage blanc nature": "fromage blanc",
    "petits pois surgeles": "petits pois", "romarin frais": "romarin",
    "poivron rouge": "poivrons", "poivron vert": "poivrons",
    "poivron jaune": "poivrons", "noisettes concassees": "noisettes",
    "crevettes decortiquees": "crevettes", "haricots blancs cuits": "haricots blancs",
    "haricots noirs cuits": "haricots noirs", "orange": "oranges",
    "champignons": "champignons de Paris", "cumin moulu": "cumin",
    "thon au naturel egoutte": "thon en conserve",
    "thon au naturel": "thon en conserve", "betteraves cuites": "betterave rouge",
    "noix concassees": "noix", "ananas frais": "ananas",
    "oignons nouveaux": "oignon", "gelatine en feuilles": "gélatine",
    "tofu fume": "tofu ferme", "jus d'orange pressee": "jus d’orange",
    "origan seche": "origan", "ail rape": "ail",
    "olives vertes denoyautees": "olives vertes",
    "lentilles vertes cuites": "lentilles vertes",
    "dattes denoyautees": "pruneaux dénoyautés",
    "aneth frais": "aneth", "cardamome moulue": "cardamome",
    "farine d'amande": "poudre d’amandes", "beurre mou": "beurre",
    "beurre fondu": "beurre", "chevre frais": "fromage de chèvre frais",
    "fromage frais": "fromage frais nature", "curry doux": "curry",
    "mangue bien mure": "mangue", "banane": "bananes",
    "pomme": "pommes", "poire": "poires", "citrons jaunes": "citrons",
    "spaghetti": "pâtes", "spaghettis": "pâtes", "penne": "pâtes",
    "fusilli": "pâtes", "tagliatelles": "pâtes",
    "lait entier": "lait", "creme fraiche legere": "crème légère",
    "creme liquide legere": "crème légère",
    "viande hachee": "bœuf haché", "steak hache": "bœuf haché",
    "escalopes de poulet": "filets de poulet",
    "cuisses de poulet desossees": "cuisses de poulet",
    "filet de saumon": "pavés de saumon", "paves de saumon": "pavés de saumon",
    "cabillaud en filets": "cabillaud",
}

QUALIFICATIFS = (
    " frais", " fraiche", " fraiches", " surgeles", " surgelees", " surgele",
    " cuits", " cuites", " cuit", " nature", " rape", " rapee", " moulu",
    " moulue", " en poudre", " concassees", " concasses", " effilees",
    " decortiquees", " egoutte", " egouttes", " bien mure", " bien mur",
    " complet", " complete", " doux", " douce", " seche", " seches",
    " denoyautees", " denoyautes", " hachee", " hache", " emince",
    " emincee", " en des", " en rondelles", " en lamelles",
)


def mapper(nom_recette: str) -> str | None:
    """Nom d'ingrédient de recette -> nom exact de la table, ou None."""
    n = norm(nom_recette)
    if n in TABLE_NORM:
        return TABLE_NORM[n]
    if n in ALIAS:
        return ALIAS[n]
    candidat = n
    for suffixe in QUALIFICATIFS:
        if candidat.endswith(suffixe):
            candidat = candidat[: -len(suffixe)].strip()
            break
    for essai in (candidat, candidat + "s", candidat.rstrip("s"),
                  candidat.rstrip("x"), candidat.replace("aux", "al")):
        if essai in TABLE_NORM:
            return TABLE_NORM[essai]
        if essai in ALIAS:
            return ALIAS[essai]
    return None


ALCOOLS = {"vin blanc", "vin rouge", "bière brune", "rhum", "champagne", "cidre"}
LIQUIDES = {
    "lait": "lait", "lait demi-écrémé": "lait", "lait végétal": "lait",
    "lait d’amande": "lait", "lait d’avoine": "lait",
    "bouillon de bœuf": "bouillon", "bouillon de légumes": "bouillon",
    "bouillon de poisson": "bouillon", "bouillon de poulet": "bouillon",
    "bouillon de volaille": "bouillon", "eau": "eau",
    "jus d’orange": "jus", "jus de citron": "jus", "jus de grenade": "jus",
    "jus de pomme": "jus", "vinaigre balsamique": "vinaigre",
    "vinaigre de cidre": "vinaigre", "vinaigre de vin": "vinaigre",
    "café": "infusion", "eau de fleur d’oranger": "aromatique",
    **{a: "alcool" for a in ALCOOLS},
}
FRUITS_ACIDES = {"citron", "citron vert", "citrons", "citrons confits",
                 "pamplemousses", "rhubarbe", "coings", "avocat",
                 "bananes plantain mûres"}
FEUILLES_CRUES = {"laitue", "salade", "salade romaine", "mesclun", "roquette",
                  "cresson", "oseille", "chicorée frisée"}  # épinards/blettes/pak choï se cuisent
SAUCES = {
    "mayonnaise": "mayonnaise", "mayonnaise en pot": "mayonnaise",
    "ketchup": "tomate", "concentré de tomate": "tomate",
    "coulis de tomate": "tomate", "sauce tomate cuisinée": "tomate",
    "moutarde": "moutarde", "pesto en pot": "pesto", "houmous": "houmous",
    "tahini": "tahini", "sauce soja": "soja", "sauce poisson": "poisson",
    "sauce nuoc-mâm": "poisson", "lait concentré sucré": "sucre",
    "sauce béarnaise toute prête": "bearnaise",
    "sauce aux champignons toute prête": "champignon",
}
PREPARES = ("toute prête", "en pot", "wontons", "blanquette", "gâteaux de riz",
            "tortellini")
ANIMAUX = ("poulet", "dinde", "bœuf", "porc", "veau", "agneau", "canard",
           "lapin", "jambon", "lardons", "bacon", "chorizo", "saucisse",
           "merguez", "boudin", "thon", "saumon", "cabillaud", "crevette",
           "moule", "poisson", "anchois", "sardine", "maquereau", "truite",
           "dorade", "colin", "merlu", "sole", "sanglier", "chevreuil",
           "biche", "pintade", "chapon", "charcuterie")
LAITIERS = ("lait", "crème", "beurre", "fromage", "yaourt", "mascarpone",
            "ricotta", "mozzarella", "parmesan", "cheddar", "feta", "skyr",
            "kéfir", "raclette", "reblochon", "beaufort", "maroilles")
GLUTEN = ("farine de blé", "pâtes", "pain", "tortillas", "feuilles de brick",
          "pâte brisée", "pâte feuilletée", "pâte à pizza", "chapelure",
          "biscuits", "semoule", "boulgour", "orge", "seitan", "nouilles de blé",
          "nouilles ramen", "vermicelles de blé", "feuilles de lasagne")
SUCRANTS = {"sucre", "sucre glace", "sucre roux", "sucre vanillé", "miel",
            "confiture", "sirop d’érable", "lait concentré sucré"}
GRAVITES = {"critique": 4, "haute": 3, "moyenne": 2, "basse": 1}


def _contient(nom: str, motifs) -> bool:
    # Par jetons, jamais par sous-chaîne : semoule ne contient pas de moule.
    jetons = re.split(r"[^a-z0-9]+", norm(nom))
    for motif in motifs:
        morceaux = re.split(r"[^a-z0-9]+", norm(motif))
        morceaux = [m for m in morceaux if m]
        if len(morceaux) == 1:
            if any(j == morceaux[0] or (len(morceaux[0]) >= 5 and j.startswith(morceaux[0]))
                   for j in jetons):
                return True
        elif any(jetons[i:i + len(morceaux)] == morceaux
                 for i in range(len(jetons) - len(morceaux) + 1)):
            return True
    return False


def _est_laitier(nom: str) -> bool:
    n = norm(nom)
    if n.startswith(("lait d'", "lait de coco", "lait vegetal",
                     "beurre de cacahuete", "creme de marrons")):
        return False
    return _contient(nom, LAITIERS)


def classer_contexte(recette, source, candidat, evaluation, presents,
                     quantite=None, unite=""):
    """Signaux « bizarre dans ce plat » pour une paire déjà acceptée auto."""
    signaux = []
    titre = norm(recette.get("titre", ""))
    type_plat = norm(recette.get("type", ""))
    tags = norm(recette.get("tags", ""))
    notes = norm(recette.get("notes", ""))
    contexte = f"{titre} {type_plat} {tags}"
    sucre_plat = type_plat in {"dessert", "collation", "petit_dejeuner", "boisson"}
    enfants = "enfant" in contexte or "enfant" in notes
    fonction_source = evaluation["fonction_source"]
    fonction_candidat = evaluation["fonction_candidat"]

    def ajouter(gravite, code, raison):
        signaux.append({"gravite": gravite, "code": code, "raison": raison})

    if candidat in ALCOOLS and source not in ALCOOLS:
        ajouter("critique" if (enfants or sucre_plat or "sans alcool" in contexte)
                else "haute", "alcool_automatique",
                "un alcool remplace un ingrédient non alcoolisé en automatique")
    if candidat == "café" and (enfants or type_plat in {"dessert", "collation"}):
        ajouter("haute", "cafeine_contexte", "café automatique dans un contexte enfant/dessert")

    type_source, type_candidat = LIQUIDES.get(source), LIQUIDES.get(candidat)
    if type_source and type_candidat and type_source != type_candidat:
        if {type_source, type_candidat} == {"eau", "bouillon"} and not sucre_plat:
            ajouter("basse", "liquide_fonction",
                    "eau et bouillon interchangeables seulement si l'assaisonnement suit")
        else:
            ajouter("haute", "liquide_fonction",
                    f"liquide de fonction {type_source} remplacé par {type_candidat} "
                    "au même volume (goût, acidité, sel ou alcool non recalculés)")

    if {fonction_source, fonction_candidat} == {"gras", "chocolat"}:
        ajouter("haute", "gras_chocolat",
                "matière grasse de cuisson et chocolat interchangeables en automatique")
    if fonction_source in {"aromate", "epice", "herbe", "aromate_agrume",
                           "aromate_poudre"} and fonction_candidat in {
            "legume", "legume_racine", "legume_cru", "algue", "poudre_oleagineuse"}:
        ajouter("haute", "aromate_principal",
                "un aromate en petite quantité devient un ingrédient principal")
    if fonction_candidat in {"aromate", "epice", "herbe", "aromate_agrume"} and \
            fonction_source in {"legume", "legume_racine", "legume_cru", "algue"}:
        ajouter("haute", "principal_aromate",
                "un ingrédient principal devient un aromate en automatique")
    if {fonction_source, fonction_candidat} == {"epice", "poudre_oleagineuse"} or \
            {fonction_source, fonction_candidat} == {"aromate_poudre", "poudre_oleagineuse"}:
        ajouter("haute", "epice_poudre",
                "épice/aromate en poudre et poudre d'oléagineux interchangeables")
    if {fonction_source, fonction_candidat} == {"fromage_rape", "garniture"}:
        ajouter("haute", "fromage_garniture",
                "fromage râpé et garniture sucrée interchangeables (cheddar/coco)")

    sauce_source, sauce_candidat = SAUCES.get(source), SAUCES.get(candidat)
    if sauce_source and sauce_candidat and sauce_source != sauce_candidat:
        ajouter("haute" if {sauce_source, sauce_candidat} & {"sucre", "mayonnaise", "moutarde"}
                else "moyenne", "sauce_saveur",
                f"sauce {sauce_source} remplacée par une sauce {sauce_candidat} "
                "en automatique (saveur dominante changée)")
    if candidat == "lait concentré sucré" and not sucre_plat:
        ajouter("critique", "sucre_dans_sale", "lait concentré sucré automatique dans un plat salé")

    if sucre_plat and fonction_source == "fruit" and candidat in FRUITS_ACIDES and source not in FRUITS_ACIDES:
        ajouter("haute", "fruit_acide_dessert",
                "fruit doux remplacé par un fruit acide/amer/salé en automatique")
    if candidat in FEUILLES_CRUES and fonction_source == "legume" and \
            type_plat in {"plat", "potage"}:
        ajouter("haute", "feuille_crue_cuit",
                "légume à cuire remplacé par une feuille de salade crue en automatique")
    if candidat == "maïs à popcorn" and source != candidat:
        ajouter("haute", "mais_popcorn", "maïs à popcorn automatique comme légume")
    if candidat == "tomates" and fonction_source == "legume" and type_plat == "potage":
        ajouter("moyenne", "tomate_potage",
                "légume de potage remplacé par des tomates (acidité/eau changées)")

    profil_source = st.A[source]["profil_texture"]
    profil_candidat = st.A[candidat]["profil_texture"]
    if profil_source == "saucisse" and profil_candidat in {"fruit_mer", "mollusque", "tofu_ferme"}:
        ajouter("haute", "saucisse_mer_tofu",
                "saucisse remplacée par fruits de mer/tofu en automatique")
    if profil_candidat == "saucisse" and profil_source in {"fruit_mer", "mollusque", "tofu_ferme"}:
        ajouter("haute", "mer_tofu_saucisse",
                "fruits de mer/tofu remplacés par une saucisse en automatique")
    if profil_source in {"fruit_mer", "mollusque"} and candidat in {"halloumi", "paneer"}:
        ajouter("moyenne", "mer_fromage",
                "fruits de mer remplacés par un fromage à griller en automatique")
    if candidat in {"anchois", "sardines", "maquereau", "saumon fumé"} and \
            profil_source == "poisson_floconneux" and source not in {
                "anchois", "sardines", "maquereau", "saumon fumé", "thon", "saumon"}:
        ajouter("moyenne", "poisson_fort",
                "poisson blanc remplacé par un poisson gras/fumé/salé en automatique")

    if "vegan" in contexte or "vegetalien" in contexte:
        candidat_animal = _contient(candidat, ANIMAUX + ("œuf", "miel")) or _est_laitier(candidat)
        source_animale = _contient(source, ANIMAUX + ("œuf", "miel")) or _est_laitier(source)
        if candidat_animal and not source_animale:
            ajouter("critique", "vegan_casse", "candidat animal automatique dans un plat vegan")
    elif "vegetarien" in contexte:
        if _contient(candidat, ANIMAUX) and not _contient(source, ANIMAUX):
            ajouter("critique", "vegetarien_casse",
                    "candidat carné/poisson automatique dans un plat végétarien")
    if "sans gluten" in contexte and _contient(candidat, GLUTEN) and \
            not _contient(source, GLUTEN):
        ajouter("critique", "sans_gluten_casse",
                "candidat avec gluten automatique dans un plat sans gluten")
    if ("diabete" in contexte or "diabetique" in contexte) and \
            candidat in SUCRANTS and source not in SUCRANTS:
        ajouter("critique", "diabete_sucrant",
                "produit sucrant automatique dans un contexte diabète")
    if candidat in SUCRANTS and source in {"compote de pommes", "compote de poires",
                                           "compote de coings", "compote d’ananas"}:
        ajouter("moyenne", "compote_sucrant",
                "compote remplacée par un sucrant concentré (sucre non recalculé)")

    if _contient(candidat, PREPARES) and not _contient(source, PREPARES):
        ajouter("moyenne", "plat_prepare",
                "un produit préparé/plat fini sert d'ingrédient de remplacement")
    if candidat.endswith(" cuit") or candidat.endswith(" cuites") or \
            candidat in {"riz cuit", "quinoa cuit", "pâtes cuites", "lentilles cuites"}:
        if not (source.endswith(" cuit") or source.endswith(" cuites")):
            ajouter("moyenne", "cuit_pour_cru",
                    "forme déjà cuite automatique : quantités et étapes fausses")
    if candidat in {"galettes de riz", "quinoa soufflé", "polenta"} and \
            fonction_source == "feculent_grain" and source not in {
                "flocons de sarrasin", "avoine", "quinoa soufflé"}:
        ajouter("haute", "feculent_forme",
                "féculent en grain remplacé par une forme flocon/galette/polenta")
    if candidat in {"gâteaux de riz coréens", "tortellini au fromage"} and \
            fonction_source == "pates":
        ajouter("moyenne", "pates_forme",
                "pâtes remplacées par une forme farcie/de riz très différente")
    if candidat == "marrons cuits" and fonction_source == "legumineuse":
        ajouter("moyenne", "legumineuse_marron",
                "légumineuse remplacée par des marrons (protéines/goût changés)")
    if source in {"tortillas", "pains burger complets", "pains hot-dog complets",
                  "pains bao", "pains naan", "pains pita"} and candidat in {
            "baguettes", "pain de campagne", "pain de mie", "petits pains"}:
        ajouter("moyenne", "pain_forme",
                "pain de forme fonctionnelle (wrap/burger) remplacé par un pain ordinaire")
    if source == "feuilles de brick" and candidat in {
            "pâte à pizza", "feuilles de lasagne", "pâte brisée", "pâte brisée allégée"}:
        ajouter("haute", "brick_pate",
                "feuille de brick remplacée par une pâte épaisse en automatique")
    if candidat in {"maroilles", "raclette", "reblochon", "parmesan"} and \
            source in {"mozzarella", "cheddar"}:
        ajouter("moyenne", "fromage_fort",
                "fromage doux/fondant remplacé par un fromage fort ou râpé")
    if candidat in {"mascarpone", "sauce yaourt", "fromage de chèvre frais",
                    "kéfir nature"} and source in {"yaourt", "yaourt grec", "fromage blanc"}:
        ajouter("moyenne", "laitier_fonction",
                "yaourt/fromage blanc remplacé par un laitier de fonction différente")

    if candidat in presents and norm(candidat) != norm(source):
        ajouter("moyenne", "deja_present",
                "le remplaçant est déjà dans la recette : doublon, perte d'un rôle")
    if quantite is not None and unite in {"cc", "cs", "piece", "pce"} and \
            quantite <= 2 and fonction_candidat in {"legume", "legume_racine", "proteine"} and \
            fonction_source in {"aromate", "epice", "herbe"}:
        ajouter("haute", "quantite_aromate",
                "quantité d'aromate remplacée par un ingrédient principal")
    # Titre devenu faux seulement quand un autre signal fort existe déjà :
    # changer le titre est normal en reconstitution, pas un défaut en soi.
    if signaux and norm(source).split()[0] in titre and \
            max(GRAVITES[s["gravite"]] for s in signaux) >= 3:
        ajouter("moyenne", "titre_faux",
                "l'ingrédient du titre est remplacé par un candidat signalé bizarre")
    return signaux


def charger_recettes(chemins):
    recettes = []
    for chemin in chemins:
        for fichier in sorted(glob.glob(chemin)):
            with open(fichier, encoding="utf-8-sig", newline="") as flux:
                premiere = flux.readline()
                flux.seek(0)
                delimiteur = ";" if premiere.count(";") > premiere.count(",") else ","
                for ligne in csv.DictReader(flux, delimiter=delimiteur):
                    if ligne.get("titre") and ligne.get("ingredients"):
                        ligne["_fichier"] = fichier
                        recettes.append(ligne)
    return recettes


def parser_ingredients(recette):
    ingredients = []
    for morceau in (recette.get("ingredients") or "").split("|"):
        champs = [c.strip() for c in morceau.split(";")]
        if not champs or not champs[0]:
            continue
        quantite = None
        if len(champs) > 1:
            try:
                quantite = float(champs[1].replace(",", "."))
            except ValueError:
                quantite = None
        ingredients.append({
            "nom_recette": champs[0], "quantite": quantite,
            "unite": norm(champs[2]) if len(champs) > 2 else "",
            "table": mapper(champs[0]),
        })
    return ingredients


def automatiques(source, cache):
    if source not in cache:
        trouves = []
        for candidat in st.A:
            if candidat == source or st.score(source, candidat) < st.SEUIL_ACCEPTE:
                continue
            evaluation = st.evaluer_substitution(source, candidat)
            if evaluation["statut"] == "accepte":
                trouves.append((candidat, evaluation))
        cache[source] = trouves
    return cache[source]


def auditer(recettes):
    cache, constats = {}, []
    occurrences = mappees = 0
    non_mappes = Counter()
    paires_auto = Counter()
    for recette in recettes:
        ingredients = parser_ingredients(recette)
        presents = {i["table"] for i in ingredients if i["table"]}
        for ingredient in ingredients:
            occurrences += 1
            source = ingredient["table"]
            if not source:
                non_mappes[ingredient["nom_recette"]] += 1
                continue
            mappees += 1
            for candidat, evaluation in automatiques(source, cache):
                paires_auto[(source, candidat)] += 1
                signaux = classer_contexte(
                    recette, source, candidat, evaluation, presents,
                    ingredient["quantite"], ingredient["unite"])
                if signaux:
                    constats.append({
                        "titre": recette.get("titre", ""),
                        "type": recette.get("type", ""),
                        "fichier": recette.get("_fichier", ""),
                        "ingredient_recette": ingredient["nom_recette"],
                        "source": source, "candidat": candidat,
                        "score": evaluation["score"],
                        "gravite_max": max(signaux, key=lambda s: GRAVITES[s["gravite"]])["gravite"],
                        "signaux": signaux,
                    })
    return {
        "recettes": len(recettes), "occurrences": occurrences,
        "occurrences_mappees": mappees,
        "couverture_pct": round(100 * mappees / occurrences, 1) if occurrences else 0,
        "ingredients_non_mappes": non_mappes.most_common(30),
        "paires_automatiques_distinctes": len(paires_auto),
        "decisions_automatiques_plat_par_plat": sum(paires_auto.values()),
        "constats": constats,
    }


def agreger(constats):
    par_code, par_paire = {}, {}
    for constat in constats:
        for signal in constat["signaux"]:
            entree = par_code.setdefault(signal["code"], {
                "code": signal["code"], "gravite": signal["gravite"],
                "raison": signal["raison"], "occurrences": 0, "gravites": Counter(),
                "recettes": set(), "exemples": []})
            entree["occurrences"] += 1
            entree["gravites"][signal["gravite"]] += 1
            entree["recettes"].add(constat["titre"])
            if len(entree["exemples"]) < 3:
                entree["exemples"].append(
                    f"{constat['titre']} : {constat['source']} -> {constat['candidat']}")
            if GRAVITES[signal["gravite"]] > GRAVITES[entree["gravite"]]:
                entree["gravite"] = signal["gravite"]
        cle = (constat["source"], constat["candidat"])
        paire = par_paire.setdefault(cle, {
            "source": cle[0], "candidat": cle[1], "score": constat["score"],
            "occurrences": 0, "recettes": set(), "codes": {},
            "gravite_max": constat["gravite_max"], "exemples": []})
        paire["occurrences"] += 1
        paire["recettes"].add(constat["titre"])
        for signal in constat["signaux"]:
            detail = paire["codes"].setdefault(signal["code"], {"occurrences": 0, "recettes": set()})
            detail["occurrences"] += 1
            detail["recettes"].add(constat["titre"])
        if GRAVITES[constat["gravite_max"]] > GRAVITES[paire["gravite_max"]]:
            paire["gravite_max"] = constat["gravite_max"]
        if len(paire["exemples"]) < 3 and constat["titre"] not in paire["exemples"]:
            paire["exemples"].append(constat["titre"])
    codes = sorted(par_code.values(),
                   key=lambda e: (-GRAVITES[e["gravite"]], -len(e["recettes"])))
    paires = sorted(par_paire.values(),
                    key=lambda e: (-GRAVITES[e["gravite_max"]], -len(e["recettes"])))
    for entree in codes + paires:
        entree["nb_recettes"] = len(entree.pop("recettes"))
    for entree in codes:
        entree["gravites"] = dict(entree["gravites"])
    for paire in paires:
        paire["codes"] = {code: {"occurrences": d["occurrences"],
                                 "nb_recettes": len(d["recettes"])}
                          for code, d in paire["codes"].items()}
    return codes, paires


def rapport_md(resultat, codes, paires, limite_paires=60):
    lignes = [
        "# Audit catalogue : substitutions automatiques bizarres en contexte",
        "",
        f"- Recettes auditées plat par plat : **{resultat['recettes']}**",
        f"- Occurrences d'ingrédients : {resultat['occurrences']}, "
        f"mappées sur la table 448 : {resultat['occurrences_mappees']} "
        f"({resultat['couverture_pct']} %)",
        f"- Décisions automatiques rejouées : "
        f"{resultat['decisions_automatiques_plat_par_plat']} "
        f"({resultat['paires_automatiques_distinctes']} paires distinctes)",
        f"- Constats signalés : {len(resultat['constats'])}",
        "",
        "## Classes de bizarrerie, par gravité puis recettes touchées",
        "",
        "| Gravité | Code | Recettes | Occurrences | Raison | Exemples |",
        "|---|---|---:|---:|---|---|",
    ]
    for entree in codes:
        exemples = "<br>".join(entree["exemples"])
        lignes.append(
            f"| {entree['gravite']} | `{entree['code']}` | {entree['nb_recettes']} "
            f"| {entree['occurrences']} | {entree['raison']} | {exemples} |")
    lignes += ["", "## Paires représentatives par classe", "",
               "| Classe | Gravité | Remplacement automatique | Score | Recettes (classe) | Exemples |",
               "|---|---|---|---:|---:|---|"]
    vues = set()
    for entree in codes:
        candidates = [p for p in paires if entree["code"] in p["codes"]]
        candidates.sort(key=lambda p: -p["codes"][entree["code"]]["nb_recettes"])
        for paire in candidates[:4]:
            cle = (entree["code"], paire["source"], paire["candidat"])
            if cle in vues:
                continue
            vues.add(cle)
            lignes.append(
                f"| `{entree['code']}` | {paire['gravite_max']} "
                f"| {paire['source']} -> {paire['candidat']} | {paire['score']:.3f} "
                f"| {paire['codes'][entree['code']]['nb_recettes']} "
                f"| {'; '.join(paire['exemples'])} |")
    lignes += ["", "## Ingrédients non mappés les plus fréquents", ""]
    lignes += [f"- {nom} : {nb}" for nom, nb in resultat["ingredients_non_mappes"]]
    return "\n".join(lignes) + "\n"


def ecrire_csv_plat_par_plat(constats, chemin):
    """Pire constat de chaque recette : la liste plat par plat, bornée."""
    pires = {}
    for constat in constats:
        actuel = pires.get(constat["titre"])
        if actuel is None or GRAVITES[constat["gravite_max"]] > GRAVITES[actuel["gravite_max"]]:
            pires[constat["titre"]] = constat
    with open(chemin, "w", encoding="utf-8", newline="") as flux:
        auteur = csv.writer(flux)
        auteur.writerow(["titre", "type", "gravite_max", "ingredient_recette",
                         "source_table", "candidat_automatique", "score", "codes"])
        for titre in sorted(pires):
            c = pires[titre]
            auteur.writerow([titre, c["type"], c["gravite_max"],
                             c["ingredient_recette"], c["source"], c["candidat"],
                             c["score"], ",".join(s["code"] for s in c["signaux"])])


def main(argv=None):
    parseur = argparse.ArgumentParser(description=__doc__)
    parseur.add_argument("csv", nargs="+", help="fichiers ou motifs glob de recettes CSV")
    parseur.add_argument("--json", help="écrire le résultat complet en JSON")
    parseur.add_argument("--md", help="écrire le rapport Markdown")
    parseur.add_argument("--csv-plat-par-plat",
                         help="écrire le pire constat de chaque recette en CSV")
    parseur.add_argument("--resume-json",
                         help="écrire classes et paires sans les constats bruts")
    args = parseur.parse_args(argv)
    resultat = auditer(charger_recettes(args.csv))
    codes, paires = agreger(resultat["constats"])
    resume = {k: v for k, v in resultat.items() if k != "constats"}
    resume["classes"] = codes
    resume["paires_signalees"] = paires
    print(json.dumps({k: resume[k] for k in (
        "recettes", "occurrences", "occurrences_mappees", "couverture_pct",
        "paires_automatiques_distinctes", "decisions_automatiques_plat_par_plat")},
        ensure_ascii=False, indent=2))
    print(f"constats={len(resultat['constats'])} classes={len(codes)} paires={len(paires)}")
    if args.json:
        Path(args.json).write_text(json.dumps(
            {**resume, "constats": resultat["constats"]},
            ensure_ascii=False, indent=2), encoding="utf-8")
    if args.md:
        Path(args.md).write_text(rapport_md(resultat, codes, paires), encoding="utf-8")
    if args.csv_plat_par_plat:
        ecrire_csv_plat_par_plat(resultat["constats"], args.csv_plat_par_plat)
    if args.resume_json:
        Path(args.resume_json).write_text(json.dumps(resume, ensure_ascii=False, indent=2),
                                          encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
