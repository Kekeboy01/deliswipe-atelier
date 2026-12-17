#!/usr/bin/env python3
"""DeliSwipe : aliment = source de vérité, hashtags dérivés (tous aliments).

Adaptation du prototype du 17 déc. 2026
(``prototype-aliments-hashtags-17-dec/tools/prototype_hashtags.py``) à la
table complète, avec la règle grossesse de Jérémy :

- **Cuisson non marquée ≠ refus grossesse.** Poulet, dinde, porc, œufs,
  poisson, bœuf haché, bœuf entier… sans mention de cuisson : le tag
  ``#grossesse`` est **accordé**, accompagné d'un
  ``avertissements_grossesse`` disant de cuire **absolument à cœur**
  (à afficher quand le profil grossesse est activé). Même avertissement
  si la cuisson à cœur est déjà écrite : on signale, on ne suppose pas.
- **Interdits stricts grossesse (refus, même sans mention contraire)** :
  tartares, carpaccios et plats crus par nature (ceviche, sashimi,
  sushi/maki/poke au poisson cru…), cuisson saignante/rosée/à point/
  mi-cuite explicite, œuf cru/mollet/coque/jaune coulant, mayonnaise
  maison, alcool, lait cru et fromages au lait cru (et fromages mous /
  persillés non qualifiés pasteurisés et non cuits à cœur), poisson ou
  viande crus, poisson fumé, charcuterie crue (jambon cru, saucisson,
  chorizo…), huîtres.
- Le reste ne change pas : allergènes du plat = **union** des ingrédients
  (certains / possibles / inconnus, jamais de soustraction), inconnu ou
  possible = pas de hashtag santé concerné (**fail-closed**), nutrition
  et prix par portion recalculés depuis les ingrédients, prix inconnu =
  ``None`` (jamais 0 €), aucune promesse médicale.

Table acceptée, dans l'ordre de recherche par défaut :
1. ``../data/aliments-tous.json`` (à côté de ``tools/``), puis
   ``./data/aliments-tous.json``, ``./aliments-tous.json`` ;
2. repli : ``ingredients.json`` corrigé
   (``../../corrections-audit-17-dec/pr-final/data/ingredients.json``,
   ou ``../data/ingredients.json``).
Si la fiche porte des ``classes`` (table tous aliments : ``alcool``,
``cru_risque``, ``cuisson_a_coeur_requise``, ``chair``,
``produit_animal``, ``sucrant`` + ``classes_a_verifier``), elles font foi :
``cru_risque`` sans cuisson requise = interdit strict prêt-à-manger,
``cru_risque`` avec cuisson requise = accordé + avertissement cuisson à
cœur, classe ``a_verifier`` = traitée comme vraie en filtrage strict
(fail-closed). Sans ``classes`` (ancien format), motifs sur les noms.
Statut grossesse renvoyé : ``accorde`` / ``accorde_avertissement`` /
``limiter`` (thon…, proposable sans hashtag) / ``refuse`` /
``inconnu_refuse``.

Formats lus indifféremment : ``{"aliments": {...}}`` (champs longs :
``allergenes_certains``/``al``, ``al_possibles``, ``al_inconnu``,
``al_a_verifier``, ``nutrition_100g``, ``prix_eur_kg``),
``{"ingredients": {...}}`` (format compact corrigé : ``al``,
``al_possibles``, ``n`` = [kcal, protéines, glucides, lipides]/100 g,
``u`` = grammes par unité, ``a`` = achat), dict direct, ou liste
d'objets avec ``nom``.

Entrée recette JSON : ``{"titre":..., "type":"plat", "portions":4,
"ingredients":[{"nom":"riz","quantite_g":300}, ...], "etapes":"..."}``
(``etapes`` peut être une liste ; ``ingredients`` peut être un dict
``{nom: grammes}`` ; quantité aussi via ``quantite`` + ``unite``).
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

# --------------------------------------------------------------------------
# Normalisation et motifs (sur noms normalisés : sans accents, œ -> oe)
# --------------------------------------------------------------------------

def norm(s):
    s = str(s).lower().replace("’", "'").replace("œ", "oe").replace("æ", "ae")
    return "".join(c for c in unicodedata.normalize("NFKD", s)
                   if not unicodedata.combining(c)).strip()


def _motifs(*mots):
    """Regex de mots/expressions entiers sur texte normalisé."""
    return re.compile(r"\b(?:" + "|".join(re.escape(norm(m)) for m in mots) + r")\b")


VIANDE = _motifs(
    "poulet", "dinde", "porc", "veau", "agneau", "mouton", "boeuf", "steak",
    "escalope", "filet mignon", "cote de porc", "jambon", "lardons", "bacon",
    "saucisse", "saucisses", "merguez", "chipolata", "canard", "lapin",
    "gibier", "chevreau", "viande", "volaille", "pintade", "caille",
    "foie gras", "foie", "rognons", "tripes", "andouillette", "boudin",
    "paupiette", "gelatine", "boulettes de viande", "hache de boeuf", "boeuf hache",
    "porc hache", "veau hache", "poulet hache", "dinde hachee")
POISSON = _motifs(
    "poisson", "saumon", "thon", "cabillaud", "colin", "merlu", "lieu",
    "truite", "sardine", "sardines", "maquereau", "hareng", "anchois",
    "dorade", "bar", "sole", "turbot", "lotte", "espadon", "flétan",
    "crevette", "crevettes", "gambas", "moules", "huitres", "coquilles saint-jacques",
    "saint-jacques", "calamar", "calamars", "poulpe", "seiche", "crabe",
    "homard", "langoustine", "palourdes", "coques", "bulots", "fruits de mer",
    "surimi", "tarama", "oeufs de poisson", "caviar")
OEUF = _motifs("oeuf", "oeufs")
# Produits animaux non-chair (vegan) ; exceptions végétales gérées à part.
LAITIER = _motifs(
    "lait", "creme", "beurre", "fromage", "yaourt", "yogourt", "feta",
    "mozzarella", "parmesan", "gruyere", "emmental", "cheddar", "camembert",
    "brie", "roquefort", "gorgonzola", "mascarpone", "ricotta", "burrata",
    "chevre", "comte", "reblochon", "raclette", "petit-suisse", "fromage blanc",
    "lait concentre", "creme fraiche", "kefir")
AUTRE_ANIMAL = _motifs("miel", "gelatine", "cire d'abeille")
EXCEPTIONS_VEGETALES = _motifs(
    "lait vegetal", "lait de coco", "lait d'amande", "lait de soja",
    "lait d'avoine", "lait de riz", "lait de noisette", "lait de cajou",
    "creme de coco", "creme vegetale", "creme de soja", "creme d'avoine",
    "beurre de cacahuete", "beurre de cacao", "beurre d'amande",
    "beurre de cajou", "yaourt vegetal", "yaourt de soja", "yaourt de coco",
    "fromage vegetal", "chantilly vegetale")

ALCOOL = _motifs(
    "vin blanc", "vin rouge", "vin rose", "vin", "biere", "champagne",
    "prosecco", "cava", "rhum", "cognac", "armagnac", "porto", "madere",
    "marsala", "whisky", "vodka", "gin", "tequila", "liqueur", "pastis",
    "cidre", "sake", "mirin", "amaretto", "grand marnier", "cointreau",
    "kirsch", "eau-de-vie", "alcool")
ALCOOL_EXCEPTIONS = _motifs(
    "vinaigre", "sans alcool", "levure de biere", "biere sans alcool",
    "vin sans alcool", "alcool a bruler")

# Crus par nature : ingrédient ou titre du plat.
CRU_PAR_NATURE = _motifs(
    "tartare", "carpaccio", "ceviche", "sashimi", "gravlax", "tataki cru",
    "steak tartare", "tartare de boeuf", "tartare de saumon",
    "tartare de thon", "carpaccio de boeuf", "carpaccio de saumon",
    "huitres", "huitre", "oeuf cru", "oeufs crus", "jaune d'oeuf cru",
    "mayonnaise maison", "mayo maison", "aioli maison",
    "poisson cru", "viande crue", "boeuf cru", "saumon cru", "thon cru",
    "poulet cru", "porc cru", "crevettes crues")
# Sushi/maki/poke : poisson cru sauf mention contraire dans le titre.
CRU_PRESUME = _motifs("sushi", "sushis", "maki", "makis", "poke", "chirashi")
CRU_PRESUME_OK = _motifs("vegetarien", "vegan", "legumes", "cuit", "cuite",
                         "avocat", "concombre")
LAIT_CRU = _motifs("lait cru", "au lait cru", "fromage au lait cru",
                   "camembert au lait cru", "brie au lait cru")
FROMAGE_MOU = _motifs(  # mous/persillés : refus sauf pasteurisé ou cuit à cœur
    "camembert", "brie", "coulommiers", "munster", "roquefort",
    "gorgonzola", "stilton", "bleu d'auvergne", "fromage bleu",
    "fourme d'ambert", "epoisses", "livarot", "pont-l'eveque", "morbier")
CHARCUTERIE_CRUE = _motifs(
    "jambon cru", "jambon de parme", "prosciutto", "serrano", "coppa",
    "bresaola", "saucisson", "salami", "chorizo", "pepperoni", "pancetta",
    "speck", "viande des grisons", "filet de saxe")
POISSON_FUME = _motifs("saumon fume", "truite fumee", "hareng fume",
                       "maquereau fume", "anguille fumee", "poisson fume")
# Cuisson explicitement incomplète (étapes ou titre).
CUISSON_INCOMPLETE = _motifs(
    "saignant", "saignante", "saignants", "rose", "rosee", "a point",
    "mi-cuit", "mi cuit", "mollet", "oeuf a la coque", "a la coque",
    "jaune coulant", "cuisson bleue", "bleu (cuisson)", "juste saisi",
    "aller-retour", "cru au centre", "rose au centre")
# « rosé » seul ne vise la cuisson que s'il n'est pas un vin (déjà alcool).
CUISSON_A_COEUR = ("a coeur", "bien cuit", "bien cuite", "cuisson complete",
                   "a 75", "75 °c", "75°c", "75 degres", "sans trace rose",
                   "plus aucune trace rose", "chair opaque", "oeufs durs",
                   "oeuf dur")

SUCRANTS = _motifs(
    "sucre", "sucre glace", "sucre roux", "cassonade", "miel", "confiture",
    "sirop d'erable", "sirop d'agave", "sirop de glucose", "sirop de mais",
    "melasse", "caramel", "lait concentre sucre", "ketchup", "speculoos",
    "biscuits", "bonbons", "chocolat au lait", "chocolat blanc",
    "pate a tartiner", "nutella", "edulcorant", "stevia", "aspartame",
    "sucralose", "xylitol", "erythritol", "jus de pomme", "jus d'orange",
    "jus de raisin", "jus d'ananas", "jus de fruits", "nectar")
CHOCOLAT_NOIR = _motifs("chocolat noir")
FRUITS_SECS = _motifs("raisins secs", "abricots secs", "figues seches",
                      "dattes", "pruneaux", "cranberries sechees",
                      "mangue sechee", "fruits secs")
SEUILS_GLUCIDES = {"plat": 60, "petit_dejeuner": 45, "collation": 20,
                   "entree": 25, "dessert": 35, "boisson": 20, "potage": 25}

TAGS_SANS_DONNEES = ("hta", "cholesterol", "reflux", "crohn", "rch", "sii",
                     "endometriose")

# --------------------------------------------------------------------------
# Chargement de la table (aliments-tous.json, repli ingredients corrigé)
# --------------------------------------------------------------------------

def chemins_table_par_defaut():
    ici = Path(__file__).resolve().parent
    return [
        ici.parent / "data" / "aliments-tous.json",
        ici / "data" / "aliments-tous.json",
        ici / "aliments-tous.json",
        Path.cwd() / "data" / "aliments-tous.json",
        # Repli : ingredients.json corrigé (audit 17 déc., PR finale).
        ici.parent.parent / "corrections-audit-17-dec" / "pr-final" / "data" / "ingredients.json",
        ici.parent / "data" / "ingredients.json",
        ici / "ingredients.json",
    ]


def charger_table(chemin=None):
    """Renvoie {nom_normalisé: (nom_original, fiche)}.

    Sans chemin : premier fichier existant de ``chemins_table_par_defaut``
    (``data/aliments-tous.json`` d'abord, repli ``ingredients`` corrigé).
    """
    if chemin is None:
        for candidat in chemins_table_par_defaut():
            if candidat.is_file():
                chemin = candidat
                break
        else:
            raise FileNotFoundError(
                "Aucune table trouvée (data/aliments-tous.json ni repli "
                "ingredients.json corrigé) ; passer --table.")
    data = json.loads(Path(chemin).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        aliments = data.get("aliments") or data.get("ingredients") or data
    else:
        aliments = data
    if isinstance(aliments, list):
        aliments = {(a.get("nom") or a.get("name")): a for a in aliments
                    if isinstance(a, dict) and (a.get("nom") or a.get("name"))}
    return {norm(k): (k, v) for k, v in aliments.items() if isinstance(v, dict)}


def _allergenes(fiche, *cles):
    for cle in cles:
        valeur = fiche.get(cle)
        if valeur:
            return set(valeur)
    return set()


def _nutrition(fiche):
    n = fiche.get("nutrition_100g") or fiche.get("n") or fiche.get("nutrition")
    if isinstance(n, dict):
        n = [n.get("kcal"), n.get("proteines_g", n.get("proteines")),
             n.get("glucides_g", n.get("glucides")),
             n.get("lipides_g", n.get("lipides"))]
    if isinstance(n, (list, tuple)) and len(n) >= 4 and all(
            isinstance(x, (int, float)) for x in n[:4]):
        return [float(x) for x in n[:4]]
    return None


def _prix_kg(fiche):
    for cle in ("prix_eur_kg", "prix_kg", "prix_euro_kg"):
        if isinstance(fiche.get(cle), (int, float)):
            return float(fiche[cle])
    prix = fiche.get("prix")
    if isinstance(prix, dict):
        for cle in ("k", "kg", "eur_kg", "prix_eur_kg"):
            if isinstance(prix.get(cle), (int, float)):
                return float(prix[cle])
    return None


def _quantite_g(ing, fiche):
    """Grammes d'un ingrédient, via quantite_g ou quantite+unite (table u/a)."""
    if isinstance(ing, (int, float)):
        return float(ing)
    for cle in ("quantite_g", "grammes", "g"):
        if isinstance(ing.get(cle), (int, float)):
            return float(ing[cle])
    q = ing.get("quantite")
    if not isinstance(q, (int, float)):
        return 0.0
    unite = norm(ing.get("unite") or "g")
    if unite in ("g", "gramme", "grammes", ""):
        return float(q)
    if unite in ("kg",):
        return float(q) * 1000
    if unite in ("ml", "cl", "l"):  # approximation eau, signalée par l'appelant
        return float(q) * {"ml": 1, "cl": 10, "l": 1000}[unite]
    if fiche:
        unites = fiche.get("u") or {}
        for nom_unite, grammes in unites.items():
            if norm(nom_unite) == unite and isinstance(grammes, (int, float)):
                return float(q) * float(grammes)
        achat = fiche.get("a")  # [type, libellé, grammes de la pièce/paquet]
        if (unite in ("piece", "pce", "unite") and isinstance(achat, list)
                and len(achat) >= 3 and isinstance(achat[2], (int, float))):
            return float(q) * float(achat[2])
    return 0.0


def _ingredients_recette(recette):
    ings = recette.get("ingredients") or []
    if isinstance(ings, dict):
        return [{"nom": nom, "quantite_g": q} for nom, q in ings.items()]
    sortie = []
    for ing in ings:
        if isinstance(ing, str):
            sortie.append({"nom": ing, "quantite_g": 0})
        elif isinstance(ing, dict):
            nom = (ing.get("nom") or ing.get("name") or ing.get("aliment")
                   or ing.get("ingredient"))
            if nom:
                sortie.append({**ing, "nom": nom})
    return sortie


def _etapes(recette):
    etapes = recette.get("etapes") or recette.get("instructions") or ""
    if isinstance(etapes, list):
        etapes = " ".join(str(e) for e in etapes)
    return norm(etapes)


# --------------------------------------------------------------------------
# Analyse
# --------------------------------------------------------------------------

def analyser(recette, table):
    portions = recette.get("portions") or recette.get("nb_portions") or 4
    type_plat = norm(recette.get("type") or recette.get("categorie") or "plat")
    type_plat = type_plat.replace(" ", "_").replace("-", "_")
    titre = recette.get("titre") or recette.get("title") or ""
    titre_n = norm(titre)
    etapes = _etapes(recette)

    certains, possibles, inconnus, a_verifier, manquants = set(), set(), set(), set(), []
    nutrition = [0.0] * 4
    nutrition_inconnue = []
    prix_total, prix_inconnus = 0.0, []
    noms, noms_n, fiches = [], [], []
    quantites = {}  # nom normalisé -> grammes (pour seuils chocolat/fruits secs)

    for ing in _ingredients_recette(recette):
        nom, nom_n = ing["nom"], norm(ing["nom"])
        noms.append(nom)
        noms_n.append(nom_n)
        fiche = table[nom_n][1] if nom_n in table else None
        fiches.append(fiche)
        q = _quantite_g(ing, fiche)
        quantites[nom_n] = quantites.get(nom_n, 0.0) + q
        if fiche is None:
            manquants.append(nom)
            inconnus.add(nom)
            prix_inconnus.append(nom)
            nutrition_inconnue.append(nom)
            continue
        certains |= _allergenes(fiche, "al", "allergenes_certains", "allergenes")
        possibles |= _allergenes(fiche, "al_possibles", "allergenes_possibles")
        if fiche.get("al_inconnu") or fiche.get("allergenes_inconnus"):
            inconnus.add(nom)
        if fiche.get("al_a_verifier") or fiche.get("a_verifier"):
            a_verifier.add(nom)
        n = _nutrition(fiche)
        if n is None:
            inconnus.add(nom)
            nutrition_inconnue.append(nom)
        else:
            for i in range(4):
                nutrition[i] += n[i] * q / 100
        p = _prix_kg(fiche)
        if p is None:
            prix_inconnus.append(nom)
        else:
            prix_total += p * q / 1000

    possibles -= certains
    par_portion = [round(x / portions, 1) for x in nutrition]
    texte_ingredients = " ; ".join(noms_n)

    def ingredients_matching(motif, exceptions=None):
        return [nom for nom, nom_n in zip(noms, noms_n)
                if motif.search(nom_n)
                and not (exceptions and exceptions.search(nom_n))]

    def classe(nom, nom_n, fiche, cle, motif=None, exceptions=None):
        """Classe de la table si présente, sinon motif sur le nom."""
        classes = (fiche or {}).get("classes")
        if isinstance(classes, dict) and cle in classes:
            return bool(classes[cle])
        return bool(motif and motif.search(nom_n)
                    and not (exceptions and exceptions.search(nom_n)))

    def classe_a_verifier(fiche, cle):
        return cle in ((fiche or {}).get("classes_a_verifier") or [])

    def noms_classe(cle, motif=None, exceptions=None):
        return [nom for nom, nom_n, fiche in zip(noms, noms_n, fiches)
                if classe(nom, nom_n, fiche, cle, motif, exceptions)]

    def noms_classe_a_verifier(cle):
        return [nom for nom, fiche in zip(noms, fiches)
                if classe_a_verifier(fiche, cle)]

    accordes, refuses = [], {}

    def accorder(tag):
        if tag not in accordes:
            accordes.append(tag)

    def refuser(tag, raison):
        refuses.setdefault(tag, raison)

    def allergene_bloque(al):
        if al in certains:
            return f"{al} certain"
        if al in possibles:
            return f"{al} possible (étiquette à vérifier)"
        return None

    non_qualifie = sorted(inconnus | set(manquants))

    # --- sans-gluten / coeliaque / sans-lactose (union, fail-closed) ---
    b = allergene_bloque("gluten")
    if b or non_qualifie:
        refuser("sans-gluten", b or f"composition non qualifiée: {non_qualifie}")
    else:
        accorder("sans-gluten")
    if b or non_qualifie or a_verifier:
        refuser("coeliaque", b or "composition non entièrement qualifiée: "
                f"{sorted(inconnus | a_verifier | set(manquants))}")
    else:
        accorder("coeliaque")
    b = allergene_bloque("lait")
    if b or non_qualifie:
        refuser("sans-lactose", b or f"composition non qualifiée: {non_qualifie}")
    else:
        accorder("sans-lactose")

    # --- diabète : aucun sucrant/édulcorant/jus sucré + seuil glucides ---
    seuil = SEUILS_GLUCIDES.get(type_plat, 60)
    sucrants = [n for n in noms_classe("sucrant", SUCRANTS)
                if not CHOCOLAT_NOIR.search(norm(n))
                and not FRUITS_SECS.search(norm(n))]
    sucrants_a_verifier = noms_classe_a_verifier("sucrant")
    chocolat = [n for n in noms_n if CHOCOLAT_NOIR.search(n)]
    chocolat_g = sum(quantites[n] for n in chocolat) / portions
    fruits_secs_g = sum(quantites[n] for n in noms_n
                         if FRUITS_SECS.search(n)) / portions
    if sucrants:
        refuser("diabete", f"produit sucrant: {sorted(sucrants)}")
    elif sucrants_a_verifier:
        refuser("diabete", f"sucrant à vérifier (fail-closed): {sorted(sucrants_a_verifier)}")
    elif chocolat_g > 20:
        refuser("diabete", f"chocolat noir {round(chocolat_g, 1)} g/portion > 20 g")
    elif fruits_secs_g > 15:
        refuser("diabete", f"fruits secs {round(fruits_secs_g, 1)} g/portion > 15 g")
    elif nutrition_inconnue or non_qualifie:
        refuser("diabete", f"ingrédient inconnu: {non_qualifie}")
    elif par_portion[2] > seuil:
        refuser("diabete", f"glucides {par_portion[2]} g/portion > seuil {seuil} g")
    else:
        accorder("diabete")

    # --- grossesse : règle Jérémy (voir docstring) ---
    avertissements_grossesse = []
    motif_a_cuires = re.compile(
        VIANDE.pattern + "|" + POISSON.pattern + "|" + OEUF.pattern)
    a_cuires = sorted(set(noms_classe("cuisson_a_coeur_requise",
                                      motif_a_cuires)))
    cuisson_a_coeur_ecrite = any(m in etapes or m in titre_n
                                 for m in CUISSON_A_COEUR)

    interdits, inconnus_grossesse = [], []
    alcool = noms_classe("alcool", ALCOOL, ALCOOL_EXCEPTIONS)
    alcool_a_verifier = noms_classe_a_verifier("alcool")
    if alcool_a_verifier:
        inconnus_grossesse.append(
            f"alcool à vérifier (fail-closed): {sorted(alcool_a_verifier)}")
    # cru_risque sans cuisson requise = prêt-à-manger cru/fumé/salaison ;
    # avec cuisson requise = accordé + avertissement (règle Jérémy).
    cru_pret_a_manger = [
        nom for nom, nom_n, fiche in zip(noms, noms_n, fiches)
        if classe(nom, nom_n, fiche, "cru_risque")
        and not classe(nom, nom_n, fiche, "cuisson_a_coeur_requise")]
    if cru_pret_a_manger:
        interdits.append("produit cru/fumé/en salaison prêt à manger "
                         f"(charcuterie, poisson fumé…): {sorted(cru_pret_a_manger)}")
    cru_a_verifier = noms_classe_a_verifier("cru_risque")
    if cru_a_verifier:
        inconnus_grossesse.append(
            "à vérifier pour la grossesse (pasteurisation / œuf cru "
            f"non établis): {sorted(cru_a_verifier)}")
    if alcool or (ALCOOL.search(titre_n) and not ALCOOL_EXCEPTIONS.search(titre_n)):
        interdits.append(f"alcool: {sorted(alcool) or [titre]}")
    cru_nature = ingredients_matching(CRU_PAR_NATURE)
    if cru_nature or CRU_PAR_NATURE.search(titre_n):
        interdits.append("plat/produit cru par nature (tartare, carpaccio, "
                         f"huîtres, œuf cru, mayonnaise maison…): "
                         f"{sorted(cru_nature) or [titre]}")
    if CRU_PRESUME.search(titre_n) and not CRU_PRESUME_OK.search(titre_n):
        interdits.append(f"plat au poisson cru présumé: {titre}")
    lait_cru = ingredients_matching(LAIT_CRU)
    if lait_cru or LAIT_CRU.search(titre_n):
        interdits.append(f"lait cru / fromage au lait cru: {sorted(lait_cru) or [titre]}")
    charcuterie = ingredients_matching(CHARCUTERIE_CRUE)
    if charcuterie:
        interdits.append(f"charcuterie crue: {sorted(charcuterie)}")
    fume = ingredients_matching(POISSON_FUME)
    if fume:
        interdits.append(f"poisson fumé (cru): {sorted(fume)}")
    fromage_mou = [n for n in ingredients_matching(FROMAGE_MOU)
                   if "pasteurise" not in norm(n)]
    if fromage_mou and not cuisson_a_coeur_ecrite:
        interdits.append("fromage mou/persillé non qualifié pasteurisé et "
                         f"non cuit à cœur: {sorted(fromage_mou)}")
    # Cuisson incomplète explicite : seulement si chair/œuf à cuire présent
    # (évite « fromage bleu » ou « vin rosé » pris pour une cuisson).
    texte_cuisson = re.sub(
        r"\b(sans|aucune?|plus de|non)\b[^.;]{0,20}\brosee?s?\b", " ",
        f"{titre_n} ; {etapes}")
    # « rose pâle et opaque, s'effeuille » = signe de cuisson du poisson,
    # pas une cuisson rosée.
    texte_cuisson = re.sub(r"\brose pale\b[^.;]{0,30}\bopaque\b", " ", texte_cuisson)
    if a_cuires and CUISSON_INCOMPLETE.search(texte_cuisson):
        # « rosé » d'un vin déjà refusé pour alcool ; sinon c'est la cuisson.
        if not (alcool and set(CUISSON_INCOMPLETE.findall(texte_cuisson)) <= {"rose"}):
            interdits.append("cuisson saignante/rosée/à point/mi-cuite "
                             "explicite (interdit grossesse)")

    if a_cuires:
        # Signalé absolument dès que le profil grossesse est activé,
        # cuisson écrite ou non : l'absence de mention ne refuse pas.
        avertissements_grossesse.append(
            "⚠️ Grossesse : cuire absolument à cœur "
            f"({', '.join(a_cuires)}) — aucune chair saignante/rosée, "
            "œufs durs (jaune pris), poisson opaque qui s'effeuille, "
            "volaille/porc/bœuf haché sans trace rosée"
            + (" ; cuisson à cœur déjà indiquée, la vérifier quand même."
               if cuisson_a_coeur_ecrite else
               " ; la recette ne le précise pas, c'est à faire systématiquement."))
    mayo_generique = [nom for nom, nom_n, fiche in zip(noms, noms_n, fiches)
                      if "mayonnaise" in nom_n and "maison" not in nom_n
                      and "industrielle" not in nom_n
                      and not (fiche or {}).get("classes")]
    if mayo_generique:
        inconnus_grossesse.append(
            f"mayonnaise non qualifiée (industrielle pasteurisée ou maison ?): {mayo_generique}")
    if any("mayonnaise industrielle" in n for n in noms_n):
        avertissements_grossesse.append(
            "⚠️ Grossesse : mayonnaise seulement industrielle aux œufs "
            "pasteurisés — jamais maison (œuf cru).")
    if any(re.search(r"\bfeta\b|\bmozzarella\b|\bburrata\b|\bricotta\b", n)
           and "pasteurise" not in n for n in noms_n):
        avertissements_grossesse.append(
            "⚠️ Grossesse : vérifier que feta/mozzarella/burrata/ricotta "
            "sont au lait pasteurisé.")
    if any("germes" in n or "graines germees" in n for n in noms_n):
        avertissements_grossesse.append(
            "⚠️ Grossesse : germes de graines à cuire à cœur, pas crus.")
    a_limiter = [nom for nom, nom_n in zip(noms, noms_n)
                 if re.search(r"\b(thon|dorade|bar|lotte|raie|anguille)\b", nom_n)]
    if a_limiter:
        avertissements_grossesse.append(
            "⚠️ Grossesse : poisson à limiter (polluants) : "
            f"{sorted(a_limiter)} — pas tous les jours, varie les poissons.")
    if any(re.search(r"\b(espadon|marlin|siki|requin|lamproie)\b", n)
           for n in noms_n):
        interdits.append("poisson à éviter pendant la grossesse (polluants)")
    crudites = [nom for nom, nom_n in zip(noms, noms_n)
                if re.search(r"\b(salade|laitue|romaine|crudites|herbes fraiches)\b", nom_n)]
    if crudites:
        avertissements_grossesse.append(
            f"⚠️ Grossesse : laver soigneusement {', '.join(sorted(set(crudites)))} avant de servir.")
    if any(re.search(r"sauce yaourt|creme legere|creme fraiche", n) for n in noms_n):
        avertissements_grossesse.append(
            "⚠️ Grossesse : vérifier sur l'étiquette que sauce yaourt / "
            "crème sont au lait pasteurisé.")

    if interdits:
        refuser("grossesse", " ; ".join(interdits + inconnus_grossesse))
        statut_grossesse = "refuse"
    elif inconnus_grossesse or non_qualifie:
        refuser("grossesse", " ; ".join(
            inconnus_grossesse +
            ([f"ingrédient inconnu: {non_qualifie}"] if non_qualifie else [])))
        statut_grossesse = "inconnu_refuse"
    elif a_limiter:
        # Proposable avec avertissement, mais pas de hashtag (à confirmer).
        refuser("grossesse", f"à limiter (polluants), pas de hashtag: {sorted(a_limiter)}")
        statut_grossesse = "limiter"
    else:
        accorder("grossesse")
        statut_grossesse = ("accorde_avertissement" if avertissements_grossesse
                            else "accorde")

    # --- végétarien / vegan / léger ---
    motif_chair = re.compile(VIANDE.pattern + "|" + POISSON.pattern)
    chair = sorted(set(noms_classe("chair", motif_chair)))
    chair_a_verifier = noms_classe_a_verifier("chair")
    if chair:
        refuser("vegetarien", f"chair animale: {chair}")
    elif chair_a_verifier:
        refuser("vegetarien", f"chair à vérifier (fail-closed): {sorted(chair_a_verifier)}")
    elif non_qualifie:
        refuser("vegetarien", f"ingrédient inconnu: {non_qualifie}")
    else:
        accorder("vegetarien")
    motif_animal = re.compile(
        motif_chair.pattern + "|" + OEUF.pattern + "|" + LAITIER.pattern
        + "|" + AUTRE_ANIMAL.pattern)
    animal_total = sorted(set(noms_classe("produit_animal", motif_animal,
                                          EXCEPTIONS_VEGETALES)))
    animal_a_verifier = noms_classe_a_verifier("produit_animal")
    if animal_total:
        refuser("vegan", f"produit animal: {animal_total}")
    elif animal_a_verifier:
        refuser("vegan", f"produit animal à vérifier (fail-closed): {sorted(animal_a_verifier)}")
    elif non_qualifie:
        refuser("vegan", f"ingrédient inconnu: {non_qualifie}")
    else:
        accorder("vegan")
    limite = 300 if type_plat in ("potage", "entree") else 550
    if nutrition_inconnue:
        refuser("leger", f"nutrition inconnue: {sorted(set(nutrition_inconnue))}")
    elif par_portion[0] <= limite:
        accorder("leger")
    else:
        refuser("leger", f"{par_portion[0]} kcal/portion > {limite}")

    # Maladies sans données suffisantes : jamais accordées sans critère.
    for tag in TAGS_SANS_DONNEES:
        refuser(tag, "données insuffisantes dans la table (sel/saturés/"
                     "fibres/preuve) : pas de hashtag sans critère vérifiable")

    return {
        "titre": titre or None,
        "type": type_plat,
        "portions": portions,
        "allergenes_certains": sorted(certains),
        "allergenes_possibles": sorted(possibles),
        "composition_a_verifier": sorted(inconnus | a_verifier),
        "composition_inconnue": sorted(inconnus),
        "ingredients_inconnus": manquants,
        "nutrition_par_portion": {
            "kcal": par_portion[0], "proteines_g": par_portion[1],
            "glucides_g": par_portion[2], "lipides_g": par_portion[3]},
        "prix_par_portion_eur": (round(prix_total / portions, 2)
                                 if not prix_inconnus else None),
        "prix_minimum_partiel_eur": round(prix_total / portions, 2),
        "prix_inconnus": prix_inconnus,
        "hashtags": ["#" + t for t in accordes],
        "hashtags_refuses": refuses,
        "avertissements_grossesse": avertissements_grossesse,
        "grossesse": {
            "statut": statut_grossesse,
            "accorde": "grossesse" in accordes,
            "refus": refuses.get("grossesse"),
            "avertissements": avertissements_grossesse,
        },
        "avertissement": ("Allergènes calculés par union des ingrédients "
                          "connus ; vérifie toujours les étiquettes, "
                          "l'application n'est pas infaillible."),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("recette", help="fichier JSON recette, ou - pour stdin")
    ap.add_argument("--table", default=None,
                    help="table aliments (défaut : data/aliments-tous.json, "
                         "repli ingredients.json corrigé)")
    a = ap.parse_args(argv)
    texte = sys.stdin.read() if a.recette == "-" else Path(a.recette).read_text(encoding="utf-8")
    recette = json.loads(texte)
    table = charger_table(a.table)
    recettes = recette if isinstance(recette, list) else [recette]
    print(json.dumps([analyser(r, table) for r in recettes],
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
