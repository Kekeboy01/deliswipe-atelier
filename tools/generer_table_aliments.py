#!/usr/bin/env python3
"""Génère la table source de vérité des 448 aliments DeliSwipe.

Sources locales uniquement (aucun prix ni allergène certain inventé) :
  - corrections-audit-17-dec/pr-final/data/ingredients.json (448, corrigé PR #4)
  - corrections-audit-17-dec/pr-final/data/prix.json
  - corrections-audit-17-dec/pr-final/data/substitutions.json
  - corrections-audit-17-dec/pr-final/data/tout-fait.json
  - prototype-aliments-hashtags-17-dec/tools/aliments-20.json (prototype, 40 entrées)

Sorties :
  - data/aliments-tous.json
  - docs/rapport-table.md

Usage : python3 tools/generer_table_aliments.py [--racine-proactivity CHEMIN]
Reproductible : tri déterministe, aucune date d'exécution dans les sorties.
"""
import argparse
import collections
import json
import pathlib
import re
import sys
import unicodedata

DATE_TABLE = "2026-12-17"
REGLE = ("allergènes du plat = union ; jamais soustraction ; "
         "remplacement/retrait = recalcul depuis zéro")
AVERTISSEMENT = ("DeliSwipe fait attention mais n'est pas infaillible : "
                 "vérifie toujours les étiquettes.")
CLASSES = ["alcool", "cru_risque", "cuisson_a_coeur_requise",
           "chair", "produit_animal", "sucrant"]
ALLERGENES_ANIMAUX = {"lait", "oeufs", "poissons", "crustaces", "mollusques"}
ALLERGENES_CHAIR = {"poissons", "crustaces", "mollusques"}

# ---------------------------------------------------------------- lexiques
# Dérivation prudente par nom / catégorie source uniquement. En cas de doute :
# la classe reste False et son nom va dans classes_a_verifier (fail-closed :
# un consommateur strict doit traiter classes_a_verifier comme un True
# jusqu'à qualification du produit précis).

ALCOOL = {"bière brune", "champagne", "cidre", "rhum", "vin blanc", "vin rouge"}
# cidre : peut être doux ; classé alcool par prudence (grossesse).
ALCOOL_A_VERIFIER = {"kéfir nature", "sauce béarnaise toute prête"}

# Catégorie source "p" (protéines) moins les non-chairs qu'elle contient.
NON_CHAIR_DANS_P = {
    "falafels", "fèves cuites", "haricots blancs", "haricots noirs",
    "haricots rouges", "haricots rouges en boîte", "lentilles corail",
    "lentilles cuites", "pois chiches", "tofu ferme", "halloumi",
}

# Chair déjà cuite / salaison / conserve : pas de cuisson à cœur requise,
# mais risque si consommée telle quelle par un profil vulnérable (cru_risque).
CHAIR_PRETE_A_MANGER = {
    "jambon blanc", "jambon cru", "jambon de dinde", "chorizo",
    "saumon fumé", "boudin blanc", "boudin noir",
    "cuisses de canard confites", "saucisses de Strasbourg",
    "saucisses fumées de porc", "poitrine de porc demi-sel",
}
CHAIR_CONSERVE = {"thon en conserve", "sardines", "anchois"}

OEUFS = {"œufs", "blancs d’œufs", "jaune d’œuf"}
GERMES_CRUS = {"germes de soja", "pousses de soja"}
# Légumineuses dont le nom ne dit pas « cuites / en boîte » : cuisson
# complète requise par prudence (lectines des haricots secs notamment).
LEGUMINEUSES_A_CUIRE = {"haricots blancs", "haricots noirs", "haricots rouges"}
CUISSON_A_VERIFIER = {"pois chiches"}  # sec ou conserve : nom ambigu

# Fromages frais / pâte molle / laitages : pasteurisation inconnue au nom seul.
CRU_A_VERIFIER = {
    "fromage de chèvre frais", "fromage frais nature",
    "fromage frais à tartiner", "cottage cheese", "feta", "mozzarella",
    "mozzarella allégée râpée", "mascarpone", "ricotta", "tomme fraîche",
    "maroilles", "reblochon", "raclette", "roquefort",
    "lait", "lait demi-écrémé", "kéfir nature",
    "mayonnaise", "mayonnaise en pot", "sauce béarnaise toute prête",
    "anchois", "sardines",
}

# Produit animal certain par le nom (hors chair et allergènes certains).
PRODUIT_ANIMAL_NOM = {
    "miel", "gélatine", "bouillon de bœuf", "bouillon de poulet",
    "bouillon de volaille", "bouillon de poisson", "sauce poisson",
    "sauce nuoc-mâm", "nougat",  # miel + blanc d'œuf traditionnels
}
# Mots-clés nom -> produit animal, avec exclusions explicites.
PRODUIT_ANIMAL_MOTS = [
    "fromage", "yaourt", "skyr", "kéfir", "mozzarella", "cheddar", "comté",
    "emmental", "gruyère", "parmesan", "raclette", "reblochon", "roquefort",
    "maroilles", "beaufort", "feta", "halloumi", "paneer", "mascarpone",
    "ricotta", "cottage", "tomme", "crème fraîche", "crème liquide",
    "crème légère", "beurre", "lait concentré", "lait demi-écrémé",
    "chocolat au lait", "mayonnaise", "béchamel", "béarnaise",
]
PRODUIT_ANIMAL_EXCLUSIONS = {"beurre de cacahuète", "crème de marrons"}

SUCRANT = {
    "sucre", "sucre glace", "sucre roux", "sucre vanillé", "miel",
    "sirop d’érable", "confiture", "lait concentré sucré",
    "crème de marrons", "nougat", "spéculoos", "biscuits à la cuillère",
    "biscuits secs", "biscuits à l’avoine", "chocolat", "chocolat au lait",
    "chocolat noir", "chocolat noir à 85 %", "ketchup",
    # jus de fruits : sucres libres (règle diabète stricte)
    "jus de pomme", "jus d’orange", "jus de grenade",
    # fruits secs : sucres concentrés
    "abricots secs", "figues séchées", "pruneaux", "pruneaux dénoyautés",
    "raisin sec", "raisins secs",
}
SUCRANT_A_VERIFIER = {
    "pâte de pistache", "purée de châtaignes", "compote de pommes",
    "compote de poires", "compote de coings", "compote d’ananas",
    "sauce tomate cuisinée", "coulis de tomate", "concentré de tomate",
    "vinaigre balsamique", "cornichons", "kimchi", "pâte de curry rouge",
    "lait végétal", "lait d’amande", "lait d’avoine", "lait de coco",
    "lait de coco léger", "pain de mie", "pains burger complets",
    "pains hot-dog complets", "pains bao", "muffins anglais",
    "sauce aux champignons toute prête",
}

# Correspondance manuelle substitutions.json (composants de recettes,
# pas des équivalents d'ingrédient) : aliment central -> groupe.
SUBSTITUTIONS_COMPOSANTS = {
    "steak de bœuf": "steak_boeuf",
    "pommes de terre": "frites",
    "salade": "salade_verte",
    "salade romaine": "salade_verte",
    # burger_cheddar et moules : groupes à option unique, pas d'alternative.
    "compote de pommes": "poulet_compote",
    "filets de poulet": "nuggets",
}

DEFINITIONS_CLASSES = {
    "alcool": "contient de l'alcool comme ingrédient (cidre classé par prudence) ; vinaigres exclus",
    "cru_risque": "risque spécifique si servi cru, peu cuit, fumé, en salaison ou prêt-à-manger réfrigéré (grossesse / immunodéprimé) ; ne couvre pas le lavage des légumes crus",
    "cuisson_a_coeur_requise": "doit être cuit à cœur / complètement avant consommation (chair crue, œufs, germes, haricots secs) ; False pour conserve, salaison et prêt-à-manger déjà cuits",
    "chair": "viande, volaille, gibier, poisson, crustacé, mollusque ou charcuterie ; exclut œufs, laitages, bouillons et sauces de poisson",
    "produit_animal": "d'origine animale : chair, lait, œufs, miel, gélatine, bouillons animaux, sauce poisson…",
    "sucrant": "sucre ajouté, miel, sirop, jus de fruits, produit sucré ou fruits secs concentrés ; fruits frais entiers exclus",
    "classes_a_verifier": "classe incertaine au nom seul (pasteurisation, composition de marque, sec/conserve…) : à traiter comme True en filtrage strict jusqu'à qualification du produit précis",
}


def norm(s):
    s = s.lower().replace("œ", "oe").replace("’", "'")
    s = "".join(c for c in unicodedata.normalize("NFD", s)
                if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def tri_fr(noms):
    return sorted(noms, key=norm)


def classes_pour(nom, entree):
    al = set(entree.get("al", []))
    possibles = set(entree.get("al_possibles", []))
    chair = entree.get("c") == "p" and nom not in NON_CHAIR_DANS_P
    produit_animal = (
        chair
        or bool(al & ALLERGENES_ANIMAUX)
        or nom in PRODUIT_ANIMAL_NOM
        or nom in OEUFS
        or (nom not in PRODUIT_ANIMAL_EXCLUSIONS
            and any(m in nom for m in PRODUIT_ANIMAL_MOTS))
        or nom == "lait"
    )
    cuisson = (
        (chair and nom not in CHAIR_PRETE_A_MANGER and nom not in CHAIR_CONSERVE)
        or nom in OEUFS or nom in GERMES_CRUS or nom in LEGUMINEUSES_A_CUIRE
        or nom == "falafels"
    )
    cru = cuisson or nom in CHAIR_PRETE_A_MANGER
    classes = {
        "alcool": nom in ALCOOL,
        "cru_risque": cru,
        "cuisson_a_coeur_requise": cuisson,
        "chair": chair,
        "produit_animal": produit_animal,
        "sucrant": nom in SUCRANT,
    }
    a_verifier = set()
    if nom in ALCOOL_A_VERIFIER and not classes["alcool"]:
        a_verifier.add("alcool")
    if nom in CRU_A_VERIFIER and not classes["cru_risque"]:
        a_verifier.add("cru_risque")
    if nom in CUISSON_A_VERIFIER and not classes["cuisson_a_coeur_requise"]:
        a_verifier.add("cuisson_a_coeur_requise")
    if nom in SUCRANT_A_VERIFIER and not classes["sucrant"]:
        a_verifier.add("sucrant")
    # Allergènes animaux seulement possibles : origine animale non tranchée.
    if not produit_animal and possibles & ALLERGENES_ANIMAUX:
        a_verifier.add("produit_animal")
    # Dérivés animaux connus non-chair (bouillon, sauce, gélatine) et
    # algues (contact croisé) : pas de chair à vérifier.
    non_chair_connus = {"bouillon de poisson", "sauce poisson",
                        "sauce nuoc-mâm", "gélatine",
                        "algues wakamé séchées", "feuilles de nori"}
    if not chair and nom not in non_chair_connus \
            and possibles & ALLERGENES_CHAIR:
        a_verifier.add("chair")
    return classes, [c for c in CLASSES if c in a_verifier]


def substitutions_pour(nom, prototype, groupes, produits_tf):
    """Candidats à refiltrer, chacun étiqueté par source et contexte.

    Aucune substitution n'est affirmée sûre : refiltrer=True partout,
    le refiltrage se fait sur la recette réelle (union des allergènes).
    """
    out = []
    proto = prototype.get(nom)
    if proto:
        for cible in proto.get("substitutions_a_refiltrer", []):
            out.append({"cible": cible, "source": "prototype_20",
                        "type": "suggestion_prototype", "refiltrer": True})
    groupe_id = SUBSTITUTIONS_COMPOSANTS.get(nom)
    if groupe_id and groupe_id in groupes:
        groupe = groupes[groupe_id]
        for opt in groupe["options"]:
            out.append({
                "cible": opt["titre"], "source": "substitutions.json",
                "type": "composant_recette", "groupe": groupe_id,
                "label_groupe": groupe.get("label"),
                "al": opt.get("al", []),
                "al_possibles": opt.get("al_possibles", []),
                "al_inconnu": opt.get("al_inconnu", True),
                "al_a_verifier": opt.get("al_a_verifier", True),
                "refiltrer": True,
                "note": "option de composant déduite du titre, pas un équivalent d'ingrédient",
            })
    for prod in produits_tf:
        achat = prod.get("allergenes_produit", {}).get("ingredient_achat")
        if achat == nom:
            out.append({
                "cible": prod["produit"], "source": "tout-fait.json",
                "type": "produit_tout_fait", "produit_id": prod["id"],
                "remplace_recettes": prod.get("titres", []),
                "al": prod["allergenes_produit"].get("al", []),
                "al_possibles": prod["allergenes_produit"].get("al_possibles", []),
                "al_a_verifier": True, "refiltrer": True,
                "note": "vérifier l'étiquette : composition variable selon la marque",
            })
        retires = [r[0] for r in prod.get("retire", [])]
        if nom in retires and achat:
            out.append({
                "cible": achat, "source": "tout-fait.json",
                "type": "tout_fait_recette", "produit_id": prod["id"],
                "contexte_recettes": prod.get("titres", []),
                "refiltrer": True,
                "note": "retrait dans le contexte de cette recette uniquement, pas une substitution générique",
            })
    return out


def main():
    ap = argparse.ArgumentParser()
    ici = pathlib.Path(__file__).resolve().parent.parent  # aliments-tous-.../
    ap.add_argument("--racine-proactivity", type=pathlib.Path,
                    default=ici.parent)
    args = ap.parse_args()
    racine = args.racine_proactivity
    data_src = racine / "corrections-audit-17-dec" / "pr-final" / "data"
    ingredients_doc = json.loads((data_src / "ingredients.json").read_text("utf-8"))
    prix_doc = json.loads((data_src / "prix.json").read_text("utf-8"))
    subs_doc = json.loads((data_src / "substitutions.json").read_text("utf-8"))
    tf_doc = json.loads((data_src / "tout-fait.json").read_text("utf-8"))
    proto_doc = json.loads(
        (racine / "prototype-aliments-hashtags-17-dec" / "tools"
         / "aliments-20.json").read_text("utf-8"))

    ingredients = ingredients_doc["ingredients"]
    prix = prix_doc["prix"]
    prix_inconnus = prix_doc["prix_inconnus"]
    prototype = proto_doc["aliments"]
    vocabulaire = ingredients_doc["allergenes"]["vocabulaire"]

    aliments = {}
    for nom in tri_fr(ingredients):
        e = ingredients[nom]
        al = list(e.get("al", []))
        possibles = list(e.get("al_possibles", []))
        al_inconnu = bool(e.get("al_inconnu", False))
        # al_a_verifier : champ source s'il existe, sinon dérivé de la
        # présence d'al_possibles ou d'al_inconnu (règle du fichier source).
        al_a_verifier = bool(e.get("al_a_verifier", bool(possibles) or al_inconnu))
        if nom in prix:
            prix_eur_kg = prix[nom]["k"]
            prix_source = prix[nom]["s"]  # v = veilleur, r = repère estimé
            prix_releves = prix[nom].get("n")
            prix_inconnu = False
        else:
            prix_eur_kg, prix_source, prix_releves = None, None, None
            prix_inconnu = True
        classes, classes_a_verifier = classes_pour(nom, e)
        entree = {
            "allergenes_certains": al,
            "al": al,
            "al_possibles": possibles,
            "al_inconnu": al_inconnu,
            "al_a_verifier": al_a_verifier,
            "nutrition_100g": list(e["n"]),
            "nutrition_unite": "kcal, protéines g, glucides g, lipides g /100 g",
            "nutrition_source": e.get("src"),
            "prix_eur_kg": prix_eur_kg,
            "prix_inconnu": prix_inconnu,
            "prix_source": prix_source,
            "prix_releves": prix_releves,
            "substitutions_a_refiltrer": substitutions_pour(
                nom, prototype, subs_doc["groupes"], tf_doc["produits"]),
            "classes": classes,
            "classes_a_verifier": classes_a_verifier,
            "categorie_source": e.get("c"),
            "achat_source": e.get("a"),
            "unites_source": e.get("u"),
            "regle": REGLE,
        }
        if e.get("tout_fait"):
            entree["tout_fait"] = True
            entree["nova"] = e.get("nova")
        if e.get("note"):
            entree["note_source"] = e["note"]
        if nom in prototype:
            entree["prototype_20"] = {
                "rang_frequence_echantillon":
                    prototype[nom].get("rang_frequence_echantillon"),
                "occurrences_echantillon_30":
                    prototype[nom].get("occurrences_echantillon_30"),
            }
        aliments[nom] = entree

    # ------------------------------------------------------------ couverture
    def compte(pred):
        return sum(1 for v in aliments.values() if pred(v))

    couverture = {
        "total_aliments": len(aliments),
        "allergenes_certains_non_vides": compte(lambda v: bool(v["al"])),
        "avec_al_possibles": compte(lambda v: bool(v["al_possibles"])),
        "al_inconnu": compte(lambda v: v["al_inconnu"]),
        "al_a_verifier": compte(lambda v: v["al_a_verifier"]),
        "sans_allergene_certain_ni_possible_ni_inconnu": compte(
            lambda v: not v["al"] and not v["al_possibles"]
            and not v["al_inconnu"]),
        "nutrition_100g_presente": compte(
            lambda v: len(v["nutrition_100g"]) == 4),
        "prix_connus": compte(lambda v: not v["prix_inconnu"]),
        "prix_source_v_veilleur": compte(lambda v: v["prix_source"] == "v"),
        "prix_source_r_repere_estime": compte(lambda v: v["prix_source"] == "r"),
        "prix_inconnus": compte(lambda v: v["prix_inconnu"]),
        "avec_substitutions_a_refiltrer": compte(
            lambda v: bool(v["substitutions_a_refiltrer"])),
        "classes_true": {c: compte(lambda v, c=c: v["classes"][c])
                         for c in CLASSES},
        "classes_a_verifier": {
            c: compte(lambda v, c=c: c in v["classes_a_verifier"])
            for c in CLASSES},
        "avec_au_moins_une_classe_a_verifier": compte(
            lambda v: bool(v["classes_a_verifier"])),
        "allergenes_certains_par_type": dict(collections.Counter(
            a for v in aliments.values() for a in v["al"])),
        "al_possibles_par_type": dict(collections.Counter(
            a for v in aliments.values() for a in v["al_possibles"])),
    }

    table = {
        "version": f"aliments-tous {DATE_TABLE}",
        "date": DATE_TABLE,
        "description": ("Table source de vérité par aliment, étendue du "
                        "prototype 20 aux 448 ingrédients DeliSwipe. "
                        "Aucun prix ni allergène certain inventé."),
        "sources": {
            "ingredients.json": {
                "version": ingredients_doc.get("version"),
                "source": ingredients_doc.get("source"),
                "nb_ingredients": len(ingredients),
            },
            "prix.json": {
                "version": prix_doc.get("version"),
                "date": prix_doc.get("date"),
                "unite": prix_doc.get("unite"),
                "source": prix_doc.get("source"),
                "legende": prix_doc.get("legende"),
            },
            "substitutions.json": {"version": subs_doc.get("version")},
            "tout-fait.json": {"version": tf_doc.get("version")},
            "aliments-20.json": {
                "version": proto_doc.get("version"),
                "source": proto_doc.get("source"),
                "nb_entrees": len(prototype),
            },
        },
        "allergenes": {
            "vocabulaire": vocabulaire,
            "regle_fail_closed": ingredients_doc["allergenes"]["regle_fail_closed"],
            "champs": ingredients_doc["allergenes"]["champs"],
        },
        "avertissement": AVERTISSEMENT,
        "regle": REGLE,
        "prix": {
            "unite": "€ par kg (ou par litre), prix moyen indicatif",
            "prix_inconnu": "prix_eur_kg=null et prix_inconnu=true : afficher « prix inconnu », jamais 0 €",
            "prix_source": "v = veilleur (médiane Open Prices), r = repère estimé",
        },
        "definitions_classes": DEFINITIONS_CLASSES,
        "couverture": couverture,
        "aliments": aliments,
    }

    # ------------------------------------------------------------ validation
    erreurs = []
    if set(aliments) != set(ingredients):
        erreurs.append("clés aliments != clés ingredients.json")
    if len(aliments) != 448:
        erreurs.append(f"total {len(aliments)} != 448")
    for nom, v in aliments.items():
        e = ingredients[nom]
        if v["al"] != e.get("al", []) or v["allergenes_certains"] != v["al"]:
            erreurs.append(f"{nom}: al divergent")
        if v["al_possibles"] != e.get("al_possibles", []):
            erreurs.append(f"{nom}: al_possibles divergent")
        if v["al_inconnu"] != bool(e.get("al_inconnu", False)):
            erreurs.append(f"{nom}: al_inconnu divergent")
        if v["nutrition_100g"] != list(e["n"]):
            erreurs.append(f"{nom}: nutrition divergente")
        if not (set(v["al"]) | set(v["al_possibles"])) <= set(vocabulaire):
            erreurs.append(f"{nom}: allergène hors vocabulaire")
        if nom in prix:
            if v["prix_eur_kg"] != prix[nom]["k"] or v["prix_inconnu"]:
                erreurs.append(f"{nom}: prix divergent")
        elif not v["prix_inconnu"] or v["prix_eur_kg"] is not None:
            erreurs.append(f"{nom}: prix inconnu mal marqué")
        if set(v["classes"]) != set(CLASSES):
            erreurs.append(f"{nom}: classes incomplètes")
        if any(not s.get("refiltrer") for s in v["substitutions_a_refiltrer"]):
            erreurs.append(f"{nom}: substitution sans refiltrer")
    inconnus_table = tri_fr(n for n, v in aliments.items() if v["prix_inconnu"])
    if set(inconnus_table) != set(prix_inconnus):
        erreurs.append("prix inconnus != liste prix.json")
    for nom, p in prototype.items():
        v = aliments.get(nom)
        if v is None:
            erreurs.append(f"prototype absent de la table : {nom}")
            continue
        for champ in ("al", "al_possibles", "al_inconnu", "al_a_verifier",
                      "nutrition_100g", "prix_eur_kg", "prix_source"):
            if v[champ] != p[champ]:
                erreurs.append(f"prototype {nom}: {champ} divergent")
    if erreurs:
        print("VALIDATION ÉCHOUÉE :", file=sys.stderr)
        for err in erreurs:
            print(" -", err, file=sys.stderr)
        return 1

    sortie_data = ici / "data" / "aliments-tous.json"
    sortie_data.parent.mkdir(parents=True, exist_ok=True)
    sortie_data.write_text(
        json.dumps(table, ensure_ascii=False, indent=2) + "\n", "utf-8")

    # ------------------------------------------------------------ rapport
    def liste_classe(c):
        return tri_fr(n for n, v in aliments.items() if v["classes"][c])

    def liste_a_verifier(c):
        return tri_fr(n for n, v in aliments.items()
                      if c in v["classes_a_verifier"])

    lignes = []
    lignes.append("# Table des aliments — extension aux 448 ingrédients")
    lignes.append("")
    lignes.append(f"Générée le {DATE_TABLE} par `tools/generer_table_aliments.py` "
                  "(reproductible, sources locales uniquement). "
                  "Sortie : `data/aliments-tous.json`.")
    lignes.append("")
    lignes.append("## Sources")
    lignes.append("")
    lignes.append("- `corrections-audit-17-dec/pr-final/data/ingredients.json` "
                  f"({ingredients_doc.get('version')}, 448 ingrédients, corrigé PR #4) : "
                  "allergènes certains `al`, `al_possibles`, `al_inconnu`, "
                  "`al_a_verifier`, nutrition `n`, catégorie `c`, achat `a`, unités `u`.")
    lignes.append("- `prix.json` "
                  f"({prix_doc.get('version')}, {prix_doc.get('date')}) : prix €/kg, "
                  "source `v` (veilleur) ou `r` (repère estimé), liste explicite des prix inconnus.")
    lignes.append("- `substitutions.json` "
                  f"({subs_doc.get('version')}) et `tout-fait.json` "
                  f"({tf_doc.get('version')}) : candidats à refiltrer uniquement.")
    lignes.append("- `prototype-aliments-hashtags-17-dec/tools/aliments-20.json` : "
                  f"prototype ({len(prototype)} entrées dont les 20 classées par fréquence "
                  "et les pièges) ; ses champs sont repris et vérifiés à l'identique.")
    lignes.append("")
    lignes.append("Aucun prix ni allergène certain n'a été inventé : `al` et les prix "
                  "sont copiés tels quels des sources ; un prix absent donne "
                  "`prix_eur_kg: null` + `prix_inconnu: true` (jamais 0 €).")
    lignes.append("")
    lignes.append("## Règles")
    lignes.append("")
    lignes.append(f"- {REGLE}.")
    lignes.append(f"- Fail-closed : {ingredients_doc['allergenes']['regle_fail_closed']}")
    lignes.append(f"- {AVERTISSEMENT}")
    lignes.append("- Toute substitution porte `refiltrer: true` : elle n'est jamais "
                  "affirmée sûre, le refiltrage se fait sur la recette réelle.")
    lignes.append("- Classes dérivées prudemment du nom et de la catégorie source ; "
                  "en cas de doute, la classe reste `false` et figure dans "
                  "`classes_a_verifier`, à traiter comme `true` en filtrage strict "
                  "jusqu'à qualification du produit précis.")
    lignes.append("")
    lignes.append("### Définitions des classes")
    lignes.append("")
    for c in CLASSES + ["classes_a_verifier"]:
        lignes.append(f"- `{c}` : {DEFINITIONS_CLASSES[c]}.")
    lignes.append("")
    lignes.append("## Couverture")
    lignes.append("")
    lignes.append("| Mesure | Nombre |")
    lignes.append("|---|---:|")
    mesures = [
        ("Aliments (total)", couverture["total_aliments"]),
        ("Avec allergène(s) certain(s) `al` non vide",
         couverture["allergenes_certains_non_vides"]),
        ("Avec `al_possibles`", couverture["avec_al_possibles"]),
        ("`al_inconnu`", couverture["al_inconnu"]),
        ("`al_a_verifier`", couverture["al_a_verifier"]),
        ("Sans certain, ni possible, ni inconnu",
         couverture["sans_allergene_certain_ni_possible_ni_inconnu"]),
        ("Nutrition /100 g présente", couverture["nutrition_100g_presente"]),
        ("Prix connus", couverture["prix_connus"]),
        ("— dont source `v` (veilleur)", couverture["prix_source_v_veilleur"]),
        ("— dont source `r` (repère estimé)",
         couverture["prix_source_r_repere_estime"]),
        ("Prix inconnus", couverture["prix_inconnus"]),
        ("Avec au moins une substitution à refiltrer",
         couverture["avec_substitutions_a_refiltrer"]),
        ("Avec au moins une classe à vérifier",
         couverture["avec_au_moins_une_classe_a_verifier"]),
    ]
    for label, n in mesures:
        lignes.append(f"| {label} | {n} |")
    lignes.append("")
    lignes.append("| Classe | `true` | à vérifier |")
    lignes.append("|---|---:|---:|")
    for c in CLASSES:
        lignes.append(f"| `{c}` | {couverture['classes_true'][c]} | "
                      f"{couverture['classes_a_verifier'][c]} |")
    lignes.append("")
    lignes.append("Allergènes certains par type : "
                  + ", ".join(f"{k} {v}" for k, v in sorted(
                      couverture["allergenes_certains_par_type"].items(),
                      key=lambda kv: -kv[1])) + ".")
    lignes.append("")
    lignes.append("`al_possibles` par type : "
                  + ", ".join(f"{k} {v}" for k, v in sorted(
                      couverture["al_possibles_par_type"].items(),
                      key=lambda kv: -kv[1])) + ".")
    lignes.append("")
    lignes.append("## Listes à connaître")
    lignes.append("")
    lignes.append("### `al_inconnu` (exclu de tout profil allergie strict)")
    lignes.append("")
    inconnus_al = tri_fr(n for n, v in aliments.items() if v["al_inconnu"])
    lignes.append(", ".join(inconnus_al) if inconnus_al else "aucun")
    lignes.append("")
    lignes.append(f"### Prix inconnus ({len(inconnus_table)}) — afficher « prix inconnu »")
    lignes.append("")
    lignes.append(", ".join(inconnus_table))
    lignes.append("")
    for c in ("alcool", "sucrant"):
        lst = liste_classe(c)
        lignes.append(f"### Classe `{c}` = true ({len(lst)})")
        lignes.append("")
        lignes.append(", ".join(lst))
        lignes.append("")
        av = liste_a_verifier(c)
        lignes.append(f"`{c}` à vérifier ({len(av)}) : " + ", ".join(av) + ".")
        lignes.append("")
    lignes.append("### Classes `chair`, `produit_animal`, `cru_risque`, "
                  "`cuisson_a_coeur_requise`")
    lignes.append("")
    lignes.append("Listes complètes dans `data/aliments-tous.json` (filtrer sur "
                  "`classes`). Points de vigilance de la dérivation :")
    lignes.append("")
    lignes.append("- `chair` = catégorie source `p` moins "
                  + ", ".join(tri_fr(NON_CHAIR_DANS_P)) + ".")
    lignes.append("- `cuisson_a_coeur_requise` inclut œufs, germes/pousses de soja, "
                  "haricots blancs/noirs/rouges (nom ambigu sec/conserve, prudence) "
                  "et falafels ; exclut conserves, salaisons et prêt-à-manger déjà "
                  "cuits, qui restent `cru_risque` quand ils se consomment tels quels "
                  "(jambon cru/blanc, chorizo, saumon fumé, boudins…).")
    lignes.append("- `produit_animal` = true aussi quand un allergène animal "
                  "est certain dans la source (ex. biscuits secs et chocolat noir "
                  "au lait certain, kimchi au poisson certain, feuilles de "
                  "lasagne aux œufs certains) : c'est la source qui tranche, "
                  "pas le nom.")
    lignes.append("- `produit_animal` à vérifier dès qu'un allergène animal "
                  "(lait, œufs, poissons, crustacés, mollusques) est seulement "
                  "possible : contamination croisée et composition de marque ne "
                  "sont pas tranchées au nom seul.")
    lignes.append("- `cru_risque` à vérifier pour fromages frais/à pâte molle, "
                  "lait, kéfir, mayonnaises et béarnaise : pasteurisation et "
                  "fabrication inconnues au nom seul.")
    lignes.append("- `cru_risque` ne couvre pas le lavage des légumes et salades "
                  "crus, ni la chaîne du froid : ce sont des règles de recette, "
                  "pas d'aliment.")
    lignes.append("")
    lignes.append("## Substitutions")
    lignes.append("")
    lignes.append("Trois sources, jamais affirmées sûres (`refiltrer: true`) :")
    lignes.append("")
    lignes.append("1. `prototype_20` : suggestions du prototype, reprises verbatim.")
    lignes.append("2. `substitutions.json` : options de composants de recettes, "
                  "rattachées seulement à l'aliment central évident "
                  "(" + ", ".join(tri_fr(SUBSTITUTIONS_COMPOSANTS)) + ") ; "
                  "ce ne sont pas des équivalents d'ingrédient et leurs "
                  "`al`/`al_possibles` sont déduits du titre (`al_inconnu: true`).")
    lignes.append("3. `tout-fait.json` : produit tout-fait acheté, et retraits "
                  "dans le contexte d'une recette précise (pas de substitution "
                  "générique).")
    lignes.append("")
    lignes.append("Les autres aliments ont une liste vide : aucune substitution "
                  "n'a été inventée pour remplir la table.")
    lignes.append("")
    lignes.append("## Validation")
    lignes.append("")
    lignes.append("Le script échoue (code 1, rien d'écrit) si : clés ≠ "
                  "`ingredients.json`, total ≠ 448, `al`/`al_possibles`/"
                  "`al_inconnu`/nutrition divergents de la source, allergène hors "
                  "vocabulaire, prix divergent ou inconnu mal marqué, liste des "
                  "prix inconnus ≠ `prix.json`, champ du prototype divergent, "
                  "substitution sans `refiltrer`.")
    lignes.append("")
    lignes.append("Régénérer : `python3 tools/generer_table_aliments.py` "
                  "(depuis ce dossier ; `--racine-proactivity` si les sources "
                  "changent de place).")
    lignes.append("")
    lignes.append("## Limites")
    lignes.append("")
    lignes.append("- Nutrition : valeurs sources, dont une partie « approchées "
                  "Ciqual, à vérifier » (`nutrition_source` par aliment quand "
                  "elle est renseignée).")
    lignes.append("- Prix `r` = repères estimés de la source, pas des relevés ; "
                  "`prix_releves` donne le nombre de relevés pour les `v`.")
    lignes.append("- Classes : dérivation par nom/catégorie, à relire avant tout "
                  "usage grossesse/santé en production ; `classes_a_verifier` "
                  "est le filet fail-closed, pas une qualification.")
    lignes.append("- Rien n'est poussé sur GitHub ni intégré à l'app par ce "
                  "générateur.")
    lignes.append("")

    sortie_rapport = ici / "docs" / "rapport-table.md"
    sortie_rapport.parent.mkdir(parents=True, exist_ok=True)
    sortie_rapport.write_text("\n".join(lignes), "utf-8")

    print(f"OK {len(aliments)} aliments -> {sortie_data}")
    print(f"OK rapport -> {sortie_rapport}")
    print(json.dumps(couverture, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
