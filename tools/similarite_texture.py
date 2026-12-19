"""Similarité de texture + garde-fous de sécurité (prototype PR #12, rien branché).

Ordre non négociable : filtre dur fail-closed (allergènes certain/possible/
traces/inconnu, régimes, grossesse, familles exclues, favoris conservés)
AVANT tout score de texture. La texture ne ressuscite jamais un interdit.
Après substitution : recalcul d'union des allergènes depuis zéro et mention
« possiblement présent, vérifier l'étiquette » dès qu'un possible/traces/
inconnu subsiste. Seuils : >=0,70 accepté ; 0,55-0,70 confirmation ; <0,55 refus.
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
    return {"score": s, "statut": statut,
            "motif": "texture_denaturee" if statut == "refuse" else "similarite_texture"}

if __name__ == "__main__":
    cas = [("thon", "poulet émincé"), ("thon", "champignons de Paris"), ("thon en conserve", "émincé de poulet"),
           ("bœuf haché", "poulet haché"), ("crème fraîche", "lait de coco"), ("saumon", "champignons de Paris"),
           ("moules", "cabillaud"), ("endive", "poireaux"), ("haricots rouges", "pois chiches"),
           ("tortillas", "pains pita"), ("chapelure", "flocons d’avoine"), ("tofu ferme", "filets de poulet"),
           ("crevettes", "poulet émincé"), ("fromage de chèvre frais", "mozzarella")]
    for a, b in cas:
        s = score(a, b); print(f"{a} -> {b} : {s:.2f} {verdict(s)} (texture cos {cos(a, b):.2f})")
