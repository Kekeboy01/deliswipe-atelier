"""Similarité de texture + garde-fous de sécurité (prototype PR #12, rien branché).

Ordre non négociable : filtre dur fail-closed (allergènes certain/possible/
traces/inconnu, régimes, grossesse, familles exclues, favoris conservés)
AVANT tout score de texture. La texture ne ressuscite jamais un interdit.
Après substitution : recalcul d'union des allergènes depuis zéro et mention
« possiblement présent, vérifier l'étiquette » dès qu'un possible/traces/
inconnu subsiste. Seuils texture : >=0,70 accepté ; 0,55-0,70 confirmation ; <0,55 refus.
La texture ne suffit pas : un garde-fou culinaire (fonction dans la recette
et saveur dominante) peut refuser ou rétrograder en confirmation une paire
proche en texture mais non interchangeable (farine/sucre/sel/levure,
épice/épice, feta/mozzarella, herbe/légume-feuille). À l'inverse, un même
ingrédient transformé (tomates -> coulis) ou une même fonction à 0,50-0,55
passe en confirmation explicite, jamais en acceptation automatique.
Décisions cas limites de Jérémy et du chef (2026-12-20), appliquées par
famille dans le moteur réel : refus légume cuit/aromatique -> concombre/radis,
féculent/légumineuse -> autre famille féculente, liquide de fonction
différente, poisson/fruits de mer -> volaille/tofu en zone non automatique,
tomates -> autre légume ; confirmation fromage frais <-> fondant, légume
croquant/feuille -> autre profil légume et trois cas particuliers nommés.
Correctif du 2026-12-20 (signalé par Claude, vérifié dans la table) : les
crèmes et le lait de coco ne gagnent plus beurre de cacahuète ni pâte de
pistache en automatique (score texture 0,707) ; les pâtes d'oléagineux sont
une fonction distincte, refusée face aux crèmes/liquides/sauces/gras et aux
purées de fruits, dans les deux sens. La crème de marrons est une pâte
sucrée, pas une crème de cuisine ; la béchamel est une sauce.
"""
import json, math, unicodedata
from pathlib import Path
_TABLE_PATH = Path(__file__).resolve().parents[1] / "data/table-textures-448.json"
# En environnement isolé, l'absence de la table ne doit pas empêcher les tests
# purs de fail-closed de tourner. Une table présente mais illisible reste une
# erreur explicite ; une table absente donne un prototype vide, donc aucun
# aliment nommé n'est accepté par score().
TABLE_DISPONIBLE = _TABLE_PATH.is_file() and not _TABLE_PATH.is_symlink()
T = (json.loads(_TABLE_PATH.read_text(encoding="utf-8")) if TABLE_DISPONIBLE
     else {"axes": [], "aliments": {}, "metadata": {}})
AXES = T.get("axes") or ["floconneux", "filandreux", "ferme_mache", "fondant_cremeux",
                         "croustillant", "croquant", "juteux", "spongieux",
                         "granuleux", "elastique", "liquide", "poudreux"]
A = T.get("aliments", {})
SEUIL_ACCEPTE = 0.70; SEUIL_CONFIRMATION = 0.55
STATUTS_BLOQUANTS = {"certain", "possible", "traces", "inconnu"}
_SEVERITE = {"inconnu": 1, "traces": 2, "possible": 3, "certain": 4}

def _vec(x):
    if isinstance(x, str):
        if x not in A:
            raise ValueError(f"aliment absent de la table texture : {x}")
        valeurs = [A[x]["texture"][a] for a in AXES]
    elif isinstance(x, dict):
        t = x.get("texture") or x.get("vecteur_texture") or x.get("vecteur")
        if isinstance(t, dict):
            if set(t) != set(AXES):
                raise ValueError("le vecteur texture doit contenir exactement les 12 axes")
            valeurs = [t[a] for a in AXES]
        elif isinstance(t, (list, tuple)):
            valeurs = list(t)
        else:
            raise ValueError("vecteur texture absent ou invalide")
    else:
        raise TypeError("un aliment doit être un nom de la table ou un dictionnaire")
    if len(valeurs) != len(AXES):
        raise ValueError(f"12 valeurs texture attendues, {len(valeurs)} reçues")
    try:
        valeurs = [float(v) for v in valeurs]
    except (TypeError, ValueError) as exc:
        raise ValueError("les axes texture doivent être numériques") from exc
    if not all(math.isfinite(v) and 0.0 <= v <= 1.0 for v in valeurs):
        raise ValueError("chaque axe texture doit être fini et compris entre 0 et 1")
    return valeurs

def _champ(x, cle, defaut=""):
    if isinstance(x, str):
        return A.get(x, {}).get(cle, defaut)
    return x.get(cle, defaut) if isinstance(x, dict) else defaut

def _normaliser(v):
    texte = unicodedata.normalize("NFKD", str(v).casefold())
    return "".join(c for c in texte if not unicodedata.combining(c)).strip()

def _mots(v):
    if isinstance(v, (list, tuple, set)):
        return {_normaliser(m) for m in v if _normaliser(m)}
    return {_normaliser(m) for m in str(v).replace(",", " ").split() if _normaliser(m)}

def cos(a, b):
    va, vb = _vec(a), _vec(b)
    den = math.sqrt(sum(x*x for x in va) * sum(y*y for y in vb))
    return sum(x*y for x, y in zip(va, vb)) / den if den else 0.0

def calculer_similarite(a, b):
    """Score 0..1 : texture 55 %, rôle 20 %, forme 15 %, cuisson 10 %."""
    ra, rb = str(_champ(a, "role")), str(_champ(b, "role"))
    role = 1.0 if ra == rb else (0.5 if ra.split("_")[0] == rb.split("_")[0] and ra else 0.0)
    forme = 1.0 if _champ(a, "forme") == _champ(b, "forme") else 0.4
    ma, mb = _mots(_champ(a, "cuissons")), _mots(_champ(b, "cuissons"))
    cuisson = len(ma & mb) / max(1, len(ma | mb))
    return round(0.55*cos(a, b) + 0.20*role + 0.15*forme + 0.10*cuisson, 3)

def score(a, b):
    return calculer_similarite(a, b)

def verdict(s):
    return "reconstituer" if s >= SEUIL_ACCEPTE else ("confirmation seulement" if s >= SEUIL_CONFIRMATION else "refuser, plat dénaturé")

def _motif_securite(candidat, profil):
    """None si sûr, sinon motif. Fail-closed : donnée absente/inconnue = bloqué
    dès que le profil impose une contrainte correspondante."""
    if candidat is None or candidat == "" or candidat == {} or candidat == []:
        return "entree_vide_fail_closed"
    if profil is None:
        profil = {}
    if not isinstance(profil, dict):
        return "profil_invalide_fail_closed"
    exclus = {_normaliser(e) for e in profil.get("allergenes_exclus", []) if _normaliser(e)}
    if exclus:
        allergenes = candidat.get("allergenes") if isinstance(candidat, dict) else None
        if not isinstance(allergenes, dict):
            return "allergenes_inconnus_fail_closed"
        statuts = {_normaliser(nom): _normaliser(statut) for nom, statut in allergenes.items()}
        for allergene in exclus:
            statut = statuts.get(allergene)
            if statut is None:
                return "allergene_non_documente_fail_closed"
            if statut in STATUTS_BLOQUANTS:
                return f"allergene_{statut}"
            if statut not in {"absent", "aucun"}:
                return "statut_allergene_inconnu_fail_closed"
        if any(statut not in STATUTS_BLOQUANTS | {"absent", "aucun"} for statut in statuts.values()):
            return "statut_allergene_inconnu_fail_closed"
    regimes = [str(r).lower() for r in profil.get("regimes", []) if str(r).lower() != "omnivore"]
    if regimes:
        compatibles = candidat.get("regimes_compatibles") if isinstance(candidat, dict) else None
        if not isinstance(compatibles, (list, tuple, set)):
            return "regimes_inconnus_fail_closed"
        if not all(r in {str(c).lower() for c in compatibles} for r in regimes):
            return "regime_incompatible"
    if profil.get("grossesse"):
        if not (isinstance(candidat, dict) and candidat.get("grossesse_ok") is True):
            return "grossesse_non_confirmee_fail_closed"
    return None

def filtrer_candidats_securite(candidats, profil):
    """Ne garde que les candidats sûrs pour le profil (avant tout score)."""
    if not isinstance(candidats, (list, tuple, set)):
        return []
    return [c for c in candidats if _motif_securite(c, profil) is None]

def recalculer_union_allergenes(allergenes_base, substitut):
    """Union depuis zéro : sévérité max par allergène, jamais de soustraction."""
    union = {}
    sources = []
    for source in (allergenes_base, (substitut or {}).get("allergenes") if isinstance(substitut, dict) else None):
        if not isinstance(source, dict):
            # Fail-closed : une source absente/None ne prouve aucune absence.
            sources.append({"inconnu": "inconnu"})
        else:
            sources.append(source)
    for source in sources:
        for nom, statut in source.items():
            nom = _normaliser(nom) or "inconnu"
            statut = _normaliser(statut)
            if statut not in _SEVERITE and statut not in {"absent", "aucun"}:
                statut = "inconnu"
            if nom not in union or _SEVERITE.get(statut, 0) > _SEVERITE.get(union[nom], 0):
                union[nom] = statut
    verifier = any(s in {"possible", "traces", "inconnu"} for s in union.values())
    return {"allergenes": union, "verifier_etiquette": verifier,
            "mention": "possiblement présent, vérifier l'étiquette" if verifier else ""}

def _famille_texture(x):
    """Famille de garde-fou issue du champ explicite ou du profil canonique."""
    famille = _champ(x, "famille", "")
    if famille:
        return _normaliser(famille)
    nom = x if isinstance(x, str) else _champ(x, "nom", _champ(x, "id", ""))
    entree = A.get(nom, {}) if isinstance(nom, str) else {}
    profil = str(entree.get("profil_texture", "")).casefold()
    if profil.startswith("poisson"):
        return "poisson"
    if profil.startswith("volaille"):
        return "volaille"
    return profil.split("_", 1)[0] if profil else ""


# --- Garde-fou culinaire : fonction dans la recette + saveur dominante ---
# La table ne décrit que la texture : farine, sucre, sel et levure y sont
# identiques (poudreux) sans être interchangeables. Ces règles lexicales
# bornées corrigent la décision, jamais le score brut, et restent à relire
# par Jérémy et le chef avant branchement.
_FONCTIONS_POUDRE = {"farine", "sucrant", "salant", "levant", "gelifiant"}
_SAVEURS_FORTES = {
    "citron": "acide", "citron vert": "acide", "citrons": "acide",
    "vinaigre balsamique": "acide", "moutarde": "piquant",
    "piment": "piquant", "piment d’espelette": "piquant",
    "feta": "sale", "roquefort": "sale", "parmesan": "sale",
    "miel": "sucre", "sirop d’érable": "sucre", "sucre": "sucre",
    "sauce soja": "sale", "sauce poisson": "sale", "sel": "sale",
}

def _nom_aliment(x):
    if isinstance(x, str):
        return x
    if isinstance(x, dict):
        return str(x.get("nom") or x.get("id") or "")
    return ""

def fonction_culinaire(x):
    """Fonction de l'aliment dans une recette, déduite du nom puis du profil."""
    nom = _normaliser(_nom_aliment(x))
    profil = str(_champ(x, "profil_texture", "")).casefold()
    role = str(_champ(x, "role", "")).casefold()
    # Aromates frais souvent mal classés comme légumes par les mots-clés.
    # Leur proximité de texture ne doit pas les rendre interchangeables avec
    # un légume d’accompagnement (ail -> concombre, gingembre -> radis).
    # Pâtes d'oléagineux : texture crémeuse/purée, mais fonction de tartinade
    # grasse à saveur dominante. Sans cette fonction distincte, le profil
    # « puree » les rendait automatiques face aux crèmes (0,707). Le tahini
    # reste une sauce (base de sauce, bons du benchmark moutarde/sauce soja).
    if nom == "beurre de cacahuete" or nom.startswith((
            "pate de pistache", "pate de noisette", "pate d'amande",
            "pate de cajou", "pate de sesame", "puree de noisettes",
            "puree d'amandes", "puree de cajou", "puree de cacahuetes",
            "puree de pistaches")):
        return "pate_oleagineuse"
    # Crème de marrons : pâte sucrée de dessert, pas une crème de cuisine,
    # malgré le profil texture « creme » partagé avec la crème fraîche.
    if nom == "creme de marrons":
        return "pate_sucree"
    # Béchamel : sauce liée crémeuse, pas une crème, malgré le profil
    # « creme » ; fonction propre pour ne pas gagner toutes les sauces.
    if nom.startswith("bechamel"):
        return "sauce_cremeuse"
    if nom in {"ail", "gingembre", "citronnelle hachee", "echalote"}:
        return "aromate"
    if nom == "levure maltee":
        return "aromate_poudre"  # levure nutritionnelle, pas un levant
    if nom.startswith("levure"):
        return "levant"
    if nom in {"gelatine", "agar-agar"}:
        return "gelifiant"
    if nom == "sel":
        return "salant"
    if nom.startswith("sucre") or nom in {"miel", "sirop d'erable", "confiture"}:
        return "sucrant"
    if nom.startswith("farine") or nom.startswith("fecule"):
        return "farine"
    if nom.startswith("poudre d") or nom.startswith("poudre de"):
        return "aromate_poudre" if "noisette" in nom else "poudre_oleagineuse"
    if nom in {"cacao", "matcha"} or nom.startswith("poudre de noisette"):
        return "aromate_poudre"
    if nom in {"feta", "roquefort"}:
        return "fromage_sale_emiette"
    if nom == "noix de coco rapee":
        return "garniture"
    if nom.startswith("germes") or nom.startswith("pousses"):
        return "legume_cru"
    if nom.startswith("zeste"):
        return "aromate_agrume"
    if nom == "feuilles de nori":
        return "algue"
    if profil == "epice":
        return "epice"
    if profil == "herbe":
        return "herbe"
    if profil in {"fromage_fondant", "fromage_frais", "fromage_rape"}:
        return profil
    if profil == "huile" or nom == "beurre":
        return "gras"
    if profil == "creme":
        return "creme"
    if profil == "sauce":
        return "sauce"
    if profil == "liquide":
        return "liquide"
    if profil.startswith("feculent"):
        return profil
    if nom.startswith("tofu") or nom == "falafels":
        return "proteine_vegetale"
    if profil == "legumineuse":
        return "legumineuse"
    if nom in {"celeri-rave", "panais", "rutabaga", "carottes", "navets",
               "betterave rouge", "topinambours"}:
        return "legume_racine"
    if profil.startswith("legume") or profil == "champignon":
        return "legume"
    if profil.startswith("fruit") and profil != "fruit_mer":
        return "fruit"
    if role.startswith("principal") or profil in {
            "tofu_ferme", "tofu_soyeux", "oeuf", "fruit_mer", "mollusque",
            "saucisse", "charcuterie"} or profil.startswith(
            ("poisson", "volaille", "viande")):
        return "proteine"
    return profil or role or "inconnue"

def _meme_ingredient_transforme(source, candidat):
    """tomates -> coulis de tomate : même base, forme transformée."""
    stop = {"de", "des", "du", "la", "le", "les", "en", "au", "aux", "a"}
    def bases(x):
        mots = {_normaliser(m).rstrip("s") for m in _nom_aliment(x).replace("-", " ").split()}
        return {m for m in mots - stop if len(m) >= 4}
    return bool(bases(source) & bases(candidat))

def _profil_texture(x):
    profil = str(_champ(x, "profil_texture", "")).casefold()
    if profil:
        return profil
    nom = _nom_aliment(x)
    return str(A.get(nom, {}).get("profil_texture", "")).casefold()


# Trois cas particuliers explicitement tranchés en confirmation le
# 2026-12-20. Ils priment sur la règle liquide générale pour lait -> lait
# de coco, mais ne créent aucune équivalence symétrique automatique.
_CAS_PARTICULIERS_CONFIRMATION = {
    ("lait", "lait de coco"),
    ("œufs", "tofu soyeux"),
    ("oeufs", "tofu soyeux"),
    ("tofu ferme", "champignons de paris"),
}


def _garde_fou_familles_cas_limites(source, candidat, score_brut):
    """Décisions par famille de Jérémy et du chef, sans modifier le score.

    Les familles ont été tranchées sur les mauvais candidats restés en
    confirmation. Elles refusent donc ces transitions de rôle, tout en
    préservant les substitutions de même profil/fonction déjà étiquetées
    bonnes. Cas de référence conservé : poisson en filet -> volaille
    émincée reste évaluable automatiquement à score >= 0,70 (thon ->
    poulet émincé) ; crevettes/moules -> poulet, saucisses de poulet et
    tofu restent refusés.
    """
    ns = _normaliser(_nom_aliment(source))
    nc = _normaliser(_nom_aliment(candidat))
    if (ns, nc) in _CAS_PARTICULIERS_CONFIRMATION:
        return "confirmation_requise", "cas_particulier_confirmation_chef"

    ps, pc = _profil_texture(source), _profil_texture(candidat)
    fs, fc = fonction_culinaire(source), fonction_culinaire(candidat)

    # 1. Légume cuit/aromatique/champignon -> concombre ou radis : refus.
    # Un aromate ne devient pas non plus un féculent d'accompagnement.
    if nc in {"concombre", "radis"} and (
            ps in {"legume_cuit_tendre", "champignon"} or fs == "aromate"):
        return "refuse", "famille_legume_cuit_aromatique_vers_cru_refusee"
    if fs == "aromate" and fc in {
            "feculent_grain", "feculent_racine", "legumineuse"}:
        return "refuse", "famille_aromatique_vers_feculent_refusee"

    # 7. Tomates -> autre légume : refus. Les formes transformées de la
    # tomate (coulis, concentré, sauce) ne sont pas des profils légume et
    # restent gérées par la règle même ingrédient transformé.
    if ns in {"tomate", "tomates"} and (
            pc.startswith("legume") or pc == "champignon"):
        return "refuse", "famille_tomates_vers_legume_refusee"

    # 2. Féculent/légumineuse -> autre famille féculente : refus.
    feculents = {"feculent_grain", "feculent_racine", "legumineuse"}
    if fs in feculents and fc in feculents and fs != fc:
        return "refuse", "famille_feculent_autre_famille_refusee"

    # 5. Huile/sauce/crème/liquide -> autre fonction liquide : refus.
    # Même fonction (huile -> huile, sauce -> sauce, crème -> crème et
    # beurre -> huile en fonction gras) reste évaluable.
    liquides = {"gras", "sauce", "sauce_cremeuse", "creme", "liquide"}
    if fs in liquides and fc in liquides and fs != fc:
        return "refuse", "famille_liquide_fonction_differente_refusee"

    # Pâtes à tartiner face aux crèmes/liquides : refus, jamais confirmation.
    # Crème, crème de marrons et lait de coco ne deviennent ni beurre de
    # cacahuète ni pâte de pistache (et réciproquement), malgré un score
    # texture de 0,707. Même refus face aux purées de fruits : une compote
    # ne devient pas une purée de noisettes. La crème de marrons (pâte
    # sucrée) ne remplace pas non plus une crème de cuisine.
    if "pate_oleagineuse" in {fs, fc} and (
            {fs, fc} & (liquides | {"puree", "pate_sucree", "sucrant"})):
        return "refuse", "famille_pate_oleagineuse_vers_creme_liquide_refusee"
    if "pate_sucree" in {fs, fc} and ({fs, fc} & liquides):
        return "refuse", "famille_pate_sucree_vers_creme_liquide_refusee"
    # Conserve de tomate face à une crème/un liquide/une pâte : refus (la
    # crème fraîche gagnait les tomates concassées à 0,777). Face à une
    # sauce tomate, même ingrédient transformé : confirmation préservée
    # (concassées -> coulis, bon du benchmark).
    if "conserve_tomate" in {fs, fc} and ({fs, fc} & {
            "creme", "liquide", "gras", "sauce_cremeuse",
            "pate_sucree", "pate_oleagineuse"}):
        return "refuse", "famille_conserve_tomate_vers_creme_liquide_refusee"

    # 6. Poisson/fruits de mer -> volaille ou tofu : refus dans les cas
    # limites tranchés. L'exception bornée ci-dessus conserve uniquement
    # le filet de poisson -> volaille émincée déjà validé à score fort.
    source_mer = ps.startswith("poisson") or ps in {"fruit_mer", "mollusque"}
    candidat_volaille_tofu = (
        pc.startswith("volaille") or pc == "saucisse"
        or nc.startswith("tofu") or "poulet" in nc)
    if source_mer and candidat_volaille_tofu:
        filet_poisson_vers_volaille_emincee = (
            ps.startswith("poisson") and pc == "volaille_emincee"
            and score_brut >= SEUIL_ACCEPTE)
        if not filet_poisson_vers_volaille_emincee:
            return "refuse", "famille_mer_vers_volaille_tofu_refusee"

    # 3. Fromage frais <-> fromage fondant/salé/râpé : confirmation.
    fromages_non_frais = {
        "fromage_fondant", "fromage_rape", "fromage_sale_emiette"}
    if (fs == "fromage_frais" and fc in fromages_non_frais) or (
            fc == "fromage_frais" and fs in fromages_non_frais):
        return "confirmation_requise", "famille_fromage_frais_fondant_confirmation"

    # 4. Légume croquant/feuille -> autre profil légume : confirmation.
    # Même profil cru/feuille reste évaluable automatiquement.
    if ps in {"legume_cru_croquant", "legume_feuille"} and (
            pc.startswith("legume") or pc == "champignon") and pc != ps:
        return "confirmation_requise", "famille_legume_croquant_feuille_confirmation"

    return None, ""


def _garde_fou_culinaire(source, candidat, score_brut):
    """(statut_force ou None, motif). Ne modifie jamais le score brut."""
    statut_famille, motif_famille = _garde_fou_familles_cas_limites(
        source, candidat, score_brut)
    if statut_famille:
        return statut_famille, motif_famille
    fs, fc = fonction_culinaire(source), fonction_culinaire(candidat)
    noms_differents = _normaliser(_nom_aliment(source)) != _normaliser(_nom_aliment(candidat))
    # Poudres fonctionnelles : jamais interchangeables entre fonctions.
    if fs != fc and (fs in _FONCTIONS_POUDRE or fc in _FONCTIONS_POUDRE) and (
            fs in _FONCTIONS_POUDRE | {"epice", "herbe", "aromate_poudre", "poudre_oleagineuse"}
            and fc in _FONCTIONS_POUDRE | {"epice", "herbe", "aromate_poudre", "poudre_oleagineuse"}):
        return "refuse", "fonction_culinaire_incompatible"
    # Même ingrédient transformé d'abord (tomates -> coulis), confirmation.
    if noms_differents and fs != fc and _meme_ingredient_transforme(source, candidat) and score_brut >= 0.30:
        return "confirmation_requise", "meme_ingredient_transforme"
    # Assaisonnement <-> aliment principal : la confirmation ne suffit pas.
    assaisonnement = {"herbe", "epice", "aromate_agrume", "algue"}
    principaux = {"legume", "fruit", "feculent_grain", "feculent_racine",
                  "legumineuse", "proteine", "pates", "pain"}
    # Les aromates frais (ail, gingembre, citronnelle) peuvent remplacer
    # un élément aromatique d'une base, mais pas à volume égal : confirmation
    # obligatoire dans les deux sens, jamais de refus/acceptation automatique.
    if (fs == "aromate" and fc in principaux) or (fc == "aromate" and fs in principaux):
        return "confirmation_requise", "aromate_dosage_a_confirmer"
    if (fs in assaisonnement and fc in principaux) or (fc in assaisonnement and fs in principaux):
        return "refuse", "role_culinaire_incompatible"
    # Gras/sauce/liquide <-> féculent ou légume principal.
    if (fs in {"gras", "sauce", "liquide", "creme"} and fc in principaux) or (
            fc in {"gras", "sauce", "liquide", "creme"} and fs in principaux):
        return "refuse", "role_culinaire_incompatible"
    # Légume <-> féculent : mâche proche, rôle dans l'assiette différent.
    if (fs == "legume" and fc.startswith("feculent")) or (fc == "legume" and fs.startswith("feculent")):
        return "refuse", "role_culinaire_incompatible"
    if score_brut >= SEUIL_ACCEPTE and noms_differents:
        # Même famille d'assaisonnement/fromage, goût différent : confirmer.
        if fs == fc and fs in {"epice", "herbe", "aromate", "aromate_agrume", "aromate_poudre",
                                "pate_oleagineuse"}:
            # Cacahuète <-> pistache : même tartinade, saveur et allergène
            # différents, jamais automatique.
            return "confirmation_requise", "saveur_differente_a_confirmer"
        if {fs, fc} == {"aromate_poudre", "epice"}:
            return "confirmation_requise", "saveur_differente_a_confirmer"
        fromages = {"fromage_fondant", "fromage_frais", "fromage_rape", "fromage_sale_emiette"}
        if fs in fromages and fc in fromages and fs != fc:
            return "confirmation_requise", "fromage_fonction_differente"
        saveur_s = _SAVEURS_FORTES.get(_normaliser(_nom_aliment(source)))
        saveur_c = _SAVEURS_FORTES.get(_normaliser(_nom_aliment(candidat)))
        if saveur_c is None and fc == "sucrant":
            saveur_c = "sucre"
        if saveur_s and saveur_s != saveur_c:
            return "confirmation_requise", "saveur_differente_a_confirmer"
    # Zone 0,50-0,55 : même fonction = confirmation explicite, pas refus sec.
    if SEUIL_CONFIRMATION > score_brut >= 0.50 and fs == fc:
        return "confirmation_requise", "meme_fonction_confirmation"
    return None, ""


def evaluer_substitution(source, candidat, profil=None):
    """Décision complète du moteur. Tous les garde-fous précèdent le score."""
    if source is None or source == "" or source == {} or candidat is None or candidat == "" or candidat == {}:
        return {"score": None, "statut": "refuse", "motif": "entree_vide_fail_closed"}
    if profil is None:
        profil = {}
    if not isinstance(profil, dict):
        return {"score": None, "statut": "refuse", "motif": "profil_invalide_fail_closed"}

    noms_source = {_normaliser(source)} if isinstance(source, str) else {
        _normaliser(source.get(cle, "")) for cle in ("id", "nom")
        if isinstance(source, dict) and source.get(cle)
    }
    aimes = {_normaliser(x) for x in profil.get("aliments_aimes", [])}
    if noms_source & aimes:
        return {"score": None, "statut": "conserve_original", "motif": "aliment_aime_non_substitue"}

    famille_source = _famille_texture(source)
    famille_candidat = _famille_texture(candidat)
    familles_exclues = {_normaliser(f) for f in profil.get("familles_exclues", [])}
    if famille_candidat and famille_candidat in familles_exclues:
        return {"score": None, "statut": "refuse", "motif": "famille_exclue"}

    # Garde-fou directionnel explicite : ne pas introduire automatiquement
    # du poisson à la place d'un ingrédient non-poisson. La réciproque reste
    # évaluée normalement. Ce garde-fou ne remplace jamais les exclusions,
    # les données allergènes ou la validation culinaire.
    if famille_candidat == "poisson" and famille_source != "poisson":
        return {"score": None, "statut": "refuse", "motif": "garde_fou_groupe_poisson_directionnel"}

    motif = _motif_securite(candidat, profil)
    if motif:
        return {"score": None, "statut": "refuse", "motif": motif}
    s = calculer_similarite(source, candidat)
    statut = "accepte" if s >= SEUIL_ACCEPTE else ( "confirmation_requise" if s >= SEUIL_CONFIRMATION else "refuse")
    motif = "texture_denaturee" if statut == "refuse" else "similarite_texture"
    statut_force, motif_culinaire = _garde_fou_culinaire(source, candidat, s)
    if statut_force:
        # Le garde-fou ne peut que refuser/rétrograder, sauf les deux cas
        # de confirmation explicite ci-dessus (même ingrédient transformé,
        # même fonction 0,50-0,55) qui ne deviennent jamais automatiques.
        statut, motif = statut_force, motif_culinaire
    return {"score": s, "statut": statut, "motif": motif,
            "fonction_source": fonction_culinaire(source),
            "fonction_candidat": fonction_culinaire(candidat),
            "garde_fou_culinaire": bool(statut_force)}

if __name__ == "__main__":
    cas = [("thon", "poulet émincé"), ("thon", "champignons de Paris"), ("thon en conserve", "émincé de poulet"),
           ("bœuf haché", "poulet haché"), ("crème fraîche", "lait de coco"), ("saumon", "champignons de Paris"),
           ("moules", "cabillaud"), ("endive", "poireaux"), ("haricots rouges", "pois chiches"),
           ("tortillas", "pains pita"), ("chapelure", "flocons d’avoine"), ("tofu ferme", "filets de poulet"),
           ("crevettes", "poulet émincé"), ("fromage de chèvre frais", "mozzarella")]
    for a, b in cas:
        s = score(a, b); print(f"{a} -> {b} : {s:.2f} {verdict(s)} (texture cos {cos(a, b):.2f})")
