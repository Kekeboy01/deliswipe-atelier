"""Adaptateur de test PR #14 vers les exports Python réels.

Le dépôt atelier n'a ni Vitest ni module TypeScript de substitution : le
contrat fourni est donc traduit ici, côté tests uniquement, au-dessus de
``similarite_texture`` (table 448 fusionnée dans main) et des données du
jeu d'essai. Rien n'est branché à l'app ni à la production.

Décisions encodées, à valider par Jérémy et le chef avant branchement :
- normalisation vers les clés réelles de la table (pluriels conservés :
  ``tomates``, ``poireaux`` ; ``tofu`` -> ``tofu ferme`` par défaut ;
  ``champignons`` -> ``champignons de Paris``) ;
- garde-fou directionnel : introduire un poisson à la place d'un aliment
  qui n'en est pas un (filets de poulet -> thon, score brut 0,82 mais
  jugé mauvais au jeu d'essai) n'est jamais accepté automatiquement,
  alors que thon -> poulet émincé reste accepté ;
- exclusion utilisateur par famille (``poisson``) bloque sans modifier
  le score brut ;
- favoris (endives aimées, haricots rouges adorés) conservés tels quels.
"""
import json
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import similarite_texture as st

ROOT = Path(__file__).resolve().parents[1]

_ALIAS = {
    "tomate": "tomates",
    "tomates": "tomates",
    "pomme de terre": "pommes de terre",
    "pommes de terre": "pommes de terre",
    "poireau": "poireaux",
    "poireaux": "poireaux",
    "champignon": "champignons de Paris",
    "champignons": "champignons de Paris",
    "champignons de paris": "champignons de Paris",
    "laitue": "laitue",
    "tofu": "tofu ferme",
    "tofu ferme": "tofu ferme",
    "beurre": "beurre",
    "beurre doux": "beurre",
    "beurre de cacahuete": "beurre de cacahuète",
    "chocolat": "chocolat",
    "chocolat noir": "chocolat noir",
    "thon": "thon",
    "saumon": "saumon",
    "poulet": "poulet émincé",
    "filets de poulet": "filets de poulet",
    "endive": "endive",
    "endives": "endive",
    "haricots rouges": "haricots rouges",
}

# Profils manifestement faux (relecture 39 profils) : corrigés le 19 déc. 2026
# par l'audit profils (18 profils, gate audit_profils_ingredients.py à 0 erreur).
# Le dict reste comme garde-fou : si un de ces couples réapparaît, le gate
# benchmark repasse en échec.
_ANOMALIES_CRITIQUES = {
    "tomates": "conserve_tomate",
    "pommes de terre": "fruit_juteux",
    "beurre": "fromage_fondant",
    "chocolat": "fromage_fondant",
    "poireaux": "liquide",
    "laitue": "liquide",
    "chocolat au lait": "liquide",
    "pruneaux": "liquide",
    "groseilles": "legume_feuille",
}


def _plier(texte):
    texte = unicodedata.normalize("NFKD", str(texte).casefold())
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return " ".join(texte.replace("-", " ").replace("'", " ").split())


def normalize_ingredient_key(raw):
    """Clé canonique = clé réelle de la table 448 quand elle existe."""
    plie = _plier(raw)
    if plie in _ALIAS:
        return _ALIAS[plie]
    for cle in st.A:
        if _plier(cle) == plie:
            return cle
    return plie


def _famille(cle):
    profil = st.A.get(cle, {}).get("profil_texture", "")
    if profil.startswith("poisson") or cle in {"thon", "saumon"}:
        return "poisson"
    if profil.startswith("volaille"):
        return "volaille"
    return profil


def evaluate_substitution(source, candidat, context=None):
    """Vue de compatibilité des tests ; délègue toutes les décisions au moteur."""
    context = context or {}
    cle_source = normalize_ingredient_key(source)
    cle_candidat = normalize_ingredient_key(candidat)
    if cle_source not in st.A or cle_candidat not in st.A:
        return {
            "score": None, "autoAccepted": False, "group": None,
            "groupGuardTriggered": False, "blockedByUserFilter": False,
            "rejectedAsBad": True, "conserveOriginal": False,
            "reason": "unknown_key",
        }
    profil = {
        "aliments_aimes": [normalize_ingredient_key(x) for x in context.get("aliments_aimes", [])],
        "familles_exclues": list(context.get("excludedGroups", [])),
    }
    decision = st.evaluer_substitution(cle_source, cle_candidat, profil)
    score = decision.get("score")
    motif = decision.get("motif", "")
    return {
        "score": score,
        "autoAccepted": decision.get("statut") == "accepte",
        "group": st.A[cle_candidat].get("profil_texture"),
        "groupGuardTriggered": motif == "garde_fou_groupe_poisson_directionnel",
        "blockedByUserFilter": motif == "famille_exclue",
        "rejectedAsBad": decision.get("statut") == "refuse",
        "conserveOriginal": decision.get("statut") == "conserve_original",
        "reason": motif,
    }


def evaluate_benchmark():
    """Recalcule chaque score depuis la table/moteur courant ; aucun score JSON
    n'est utilisé pour décider si un candidat serait accepté aujourd'hui."""
    jeu = json.loads((ROOT / "data/jeu-essai-substitutions.json").read_text(encoding="utf-8"))
    prep = json.loads((ROOT / "data/vecteurs-preparation-40.json").read_text(encoding="utf-8"))
    bons = [ (x["ingredient"], y) for x in jeu["entrees"] for y in x["bons"] ]
    mauvais = [ (x["ingredient"], y) for x in jeu["entrees"] for y in x["mauvais"] ]
    score_drift = 0
    bon_sous_confirmation = 0
    mauvais_acceptes = 0
    mauvais_confirmation = 0
    bons_acceptes = 0
    for source, item in bons + mauvais:
        candidat = item["remplacant"]
        score_calcule = st.score(normalize_ingredient_key(source), normalize_ingredient_key(candidat))
        if abs(float(item["score_actuel"]) - score_calcule) > 0.001:
            score_drift += 1
        decision = st.evaluer_substitution(
            normalize_ingredient_key(source), normalize_ingredient_key(candidat), {}
        )
        if (source, item) in bons and decision.get("statut") == "refuse":
            bon_sous_confirmation += 1
        if (source, item) in bons and decision.get("statut") == "accepte":
            bons_acceptes += 1
        if (source, item) in mauvais and decision.get("statut") == "accepte":
            mauvais_acceptes += 1
        if (source, item) in mauvais and decision.get("statut") == "confirmation_requise":
            mauvais_confirmation += 1
    return {
        "goodCount": len(bons),
        "badCount": len(mauvais),
        "badAutoAccepted": mauvais_acceptes,
        "badConfirmation": mauvais_confirmation,
        "goodAccepted": bons_acceptes,
        "goodBelowConfirmation": bon_sous_confirmation,
        "scoreDrift": score_drift,
        "profilesCount": len({v.get("profil_texture") for v in st.A.values()}),
        "prepItemsCount": len(prep["aliments"]),
        "vectorsCount": sum(len(x["preparations"]) for x in prep["aliments"]),
        "criticalProfileAnomalies": sum(
            1 for cle, profil in _ANOMALIES_CRITIQUES.items()
            if st.A.get(cle, {}).get("profil_texture") == profil
        ),
    }
