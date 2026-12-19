#!/usr/bin/env python3
"""Orchestration unifiée DeliSwipe — prototype atelier, rien branché à l'app.

Ce module ne remplace ni le moteur de goûts, ni la prédiction active, ni la
table de textures : il impose un ordre de décision unique et auditable entre
eux, avant le swipe.

Ordre non négociable
--------------------
1. Entrées valides, sinon fail-closed.
2. Routage repas : boisson/dessert/sauce seuls hors deck repas.
3. Sécurité du foyer (union des membres) : allergènes certain/possible/
   traces/inconnu/non documenté, régimes, grossesse, familles exclues.
   Un aliment aimé ne contourne jamais cette étape.
4. Dégoût : explicite « jamais » ou confirmé par preuve directe seulement.
   Une prédiction probable mais incertaine demande confirmation ; elle ne
   reconstitue pas en silence et ne confirme jamais à elle seule.
5. Fidélité : substitut de même rôle, texture >= 0,70 pour automatiser,
   0,55-0,70 confirmation, < 0,55 refus (plat dénaturé).
6. Complétude : principal + féculent + légume.
7. Pertinence seulement ensuite : goût, association catalogue, contexte,
   frigo/restes, budget, diversité. Ces scores ne ressuscitent aucun interdit.
8. Recalcul d'union des allergènes du plat final et mention étiquette.

Les prix inconnus ne valent jamais 0 € : en budget strict ils bloquent le
candidat ; sinon ils sont signalés et neutres dans le score.
"""
from __future__ import annotations

import math
import random
import unicodedata
from copy import deepcopy

try:  # import depuis la racine du dépôt
    from tools.similarite_texture import (
        SEUIL_ACCEPTE,
        SEUIL_CONFIRMATION,
        calculer_similarite,
        filtrer_candidats_securite,
        recalculer_union_allergenes,
    )
except Exception:  # exécution directe depuis tools/
    from similarite_texture import (  # type: ignore
        SEUIL_ACCEPTE,
        SEUIL_CONFIRMATION,
        calculer_similarite,
        filtrer_candidats_securite,
        recalculer_union_allergenes,
    )

VERSION = "moteur-unifie-v1-19-dec"
ROLES_REPAS = ("principal", "feculent", "legume")
TYPES_HORS_DECK = {"boisson", "dessert", "sauce", "garniture", "accompagnement"}
# Prédiction : seuils volontairement plus stricts que la simple suspicion.
P_DEGOUT_ACTION = 0.75
INCERTITUDE_MAX_ACTION = 0.35
P_DEGOUT_CONFIRMATION = 0.55


def normaliser(valeur) -> str:
    texte = unicodedata.normalize("NFKD", str(valeur or "").casefold())
    return "".join(c for c in texte if not unicodedata.combining(c)).strip()


def _noms(aliment) -> set[str]:
    if isinstance(aliment, str):
        return {normaliser(aliment)} - {""}
    if not isinstance(aliment, dict):
        return set()
    return {normaliser(aliment.get(cle)) for cle in ("id", "nom")} - {""}


def _ensemble(valeurs) -> set[str]:
    if not isinstance(valeurs, (list, tuple, set)):
        return set()
    return {normaliser(v) for v in valeurs if normaliser(v)}


def _nombre(valeur, defaut=0.0):
    try:
        x = float(valeur)
    except (TypeError, ValueError):
        return defaut
    return x if math.isfinite(x) else defaut


def _borne01(valeur, defaut=0.0):
    return min(1.0, max(0.0, _nombre(valeur, defaut)))


def fusionner_profils(membres) -> dict:
    """Union de sécurité du foyer ; conflits de goût rendus explicites.

    Sécurité : union (le membre le plus strict protège tout le foyer).
    Aimé : seulement si aucun membre ne le déclare jamais/confirmé détesté.
    Prédictions : probabilité max et incertitude max (prudence), preuve
    directe seulement si au moins un membre en possède une.
    """
    if not isinstance(membres, (list, tuple)) or not membres or \
            any(not isinstance(m, dict) for m in membres):
        return {"valide": False, "motif": "profil_foyer_invalide_fail_closed"}
    fusion = {
        "valide": True,
        "allergenes_exclus": set(), "regimes": set(), "grossesse": False,
        "familles_exclues": set(), "aliments_aimes": set(),
        "aliments_jamais": set(), "degouts_confirmes": set(),
        "predictions": {}, "conflits_gout": set(),
    }
    aimes_par_membre = []
    for membre in membres:
        for champ in ("allergenes_exclus", "regimes", "familles_exclues",
                      "aliments_aimes", "aliments_jamais", "degouts_confirmes"):
            if champ in membre and not isinstance(membre[champ], (list, tuple, set)):
                return {"valide": False, "motif": f"{champ}_invalide_fail_closed"}
        if "grossesse" in membre and not isinstance(membre["grossesse"], bool):
            return {"valide": False, "motif": "grossesse_invalide_fail_closed"}
        fusion["allergenes_exclus"] |= _ensemble(membre.get("allergenes_exclus"))
        fusion["regimes"] |= _ensemble(membre.get("regimes")) - {"omnivore"}
        fusion["grossesse"] = fusion["grossesse"] or membre.get("grossesse") is True
        fusion["familles_exclues"] |= _ensemble(membre.get("familles_exclues"))
        fusion["aliments_jamais"] |= _ensemble(membre.get("aliments_jamais"))
        fusion["degouts_confirmes"] |= _ensemble(membre.get("degouts_confirmes"))
        aimes_par_membre.append(_ensemble(membre.get("aliments_aimes")))
        predictions = membre.get("predictions", {})
        if not isinstance(predictions, dict):
            return {"valide": False, "motif": "predictions_invalides_fail_closed"}
        for nom, pred in predictions.items():
            if not isinstance(pred, dict):
                return {"valide": False, "motif": "predictions_invalides_fail_closed"}
            p, incertitude = pred.get("p"), pred.get("incertitude")
            preuve = pred.get("preuve_directe", False)
            if (isinstance(p, bool) or not isinstance(p, (int, float))
                    or not math.isfinite(float(p)) or not 0 <= float(p) <= 1
                    or isinstance(incertitude, bool)
                    or not isinstance(incertitude, (int, float))
                    or not math.isfinite(float(incertitude))
                    or not 0 <= float(incertitude) <= 1
                    or not isinstance(preuve, bool) or not normaliser(nom)):
                return {"valide": False, "motif": "prediction_hors_plage_ou_invalide_fail_closed"}
            cle = normaliser(nom)
            fusion["predictions"].setdefault(cle, {"observations": []})
            # Garder les observations complètes : ne jamais fabriquer une
            # preuve en mélangeant p/uncertitude d'un membre et preuve d'un autre.
            fusion["predictions"][cle]["observations"].append({
                "p": float(p), "incertitude": float(incertitude),
                "preuve_directe": preuve})
    tous_aimes = set().union(*aimes_par_membre) if aimes_par_membre else set()
    interdits_gout = fusion["aliments_jamais"] | fusion["degouts_confirmes"]
    fusion["conflits_gout"] = tous_aimes & interdits_gout
    fusion["aliments_aimes"] = tous_aimes - interdits_gout
    # Format attendu par similarite_texture.filtrer_candidats_securite().
    fusion["allergenes_exclus"] = sorted(fusion["allergenes_exclus"])
    fusion["regimes"] = sorted(fusion["regimes"])
    return fusion


def _role(aliment) -> str:
    role = normaliser(aliment.get("role")) if isinstance(aliment, dict) else ""
    aliases = {
        "proteine_principale": "principal", "proteine": "principal",
        "plat_principal": "principal", "feculent": "feculent",
        "accompagnement_feculent": "feculent", "legume": "legume",
        "garniture_legume": "legume", "sauce": "sauce",
    }
    return aliases.get(role, role)


def _est_sur(aliment, profil) -> bool:
    return bool(filtrer_candidats_securite([aliment], profil))


def _motif_dur(aliment, profil):
    """Motif d'adaptation/blocage dur, ou None. Sécurité avant goût."""
    noms = _noms(aliment)
    famille = normaliser(aliment.get("famille")) if isinstance(aliment, dict) else ""
    if famille and famille in profil["familles_exclues"]:
        return "famille_exclue"
    if noms & profil["aliments_jamais"]:
        return "jamais_explicite"
    if noms & profil["degouts_confirmes"]:
        return "degout_confirme"
    if not _est_sur(aliment, profil):
        return "securite_fail_closed"
    return None


def _etat_prediction(aliment, profil):
    noms = _noms(aliment)
    observations = []
    for nom in noms:
        entree = profil["predictions"].get(nom, {})
        observations.extend(entree.get("observations", []))
    if not observations:
        return "aucune", None
    actionnables = [p for p in observations
                    if p["p"] >= P_DEGOUT_ACTION
                    and p["incertitude"] <= INCERTITUDE_MAX_ACTION
                    and p["preuve_directe"]]
    if actionnables:
        return "actionnable", max(actionnables, key=lambda x: x["p"])
    confirmations = [p for p in observations if p["p"] >= P_DEGOUT_CONFIRMATION]
    if confirmations:
        return "confirmation", max(confirmations, key=lambda x: x["p"])
    return "faible", max(observations, key=lambda x: x["p"])


def _candidat_interdit_gout(candidat, profil) -> bool:
    noms = _noms(candidat)
    if noms & (profil["aliments_jamais"] | profil["degouts_confirmes"]):
        return True
    etat, _ = _etat_prediction(candidat, profil)
    return etat in {"actionnable", "confirmation"}


def _score_candidat(source, candidat, contexte, deja_choisis):
    texture = calculer_similarite(source, candidat)
    gout = _borne01(candidat.get("gout"), 0.5)
    association = _borne01(candidat.get("association"), 0.5)
    contexte_score = _borne01(candidat.get("contexte"), 0.5)
    frigo = _borne01(candidat.get("frigo"), 0.0)
    prix = candidat.get("prix")
    prix_connu = isinstance(prix, (int, float)) and math.isfinite(float(prix)) and float(prix) >= 0
    budget = contexte.get("budget_portion")
    budget_valide = (isinstance(budget, (int, float)) and not isinstance(budget, bool)
                     and math.isfinite(float(budget)) and float(budget) >= 0)
    if contexte.get("budget_strict") and (
            not prix_connu or not budget_valide or float(prix) > float(budget)):
        return None
    score_budget = 0.5
    if prix_connu and isinstance(budget, (int, float)) and float(budget) > 0:
        score_budget = _borne01(1.0 - float(prix) / (2.0 * float(budget)))
    repetition = 0.18 if _noms(candidat) & deja_choisis else 0.0
    famille_repetee = 0.08 if normaliser(candidat.get("famille")) in contexte.get("_familles_recentes", set()) else 0.0
    score = (0.45 * texture + 0.20 * gout + 0.15 * association
             + 0.10 * contexte_score + 0.05 * frigo + 0.05 * score_budget
             - repetition - famille_repetee)
    return {
        "score": round(score, 4), "texture": texture,
        "detail": {"gout": gout, "association": association,
                   "contexte": contexte_score, "frigo": frigo,
                   "budget": round(score_budget, 3),
                   "prix_connu": prix_connu,
                   "penalites": round(repetition + famille_repetee, 3)},
    }


def _choisir_substitut(source, candidats, profil, contexte, deja_choisis):
    """Retourne (choix|None, confirmation|None, rejets). Sécurité d'abord."""
    role = _role(source)
    rejets = []
    eligibles = []
    for candidat in candidats or []:
        if not isinstance(candidat, dict) or _role(candidat) != role:
            continue
        if _noms(candidat) & _noms(source):
            continue
        if _motif_dur(candidat, profil) or _candidat_interdit_gout(candidat, profil):
            rejets.append({"nom": candidat.get("nom"), "motif": "interdit_ou_degout_predit"})
            continue
        try:
            evaluation = _score_candidat(source, candidat, contexte, deja_choisis)
        except (TypeError, ValueError) as exc:
            rejets.append({"nom": candidat.get("nom"), "motif": f"texture_invalide:{exc}"})
            continue
        if evaluation is None:
            rejets.append({"nom": candidat.get("nom"), "motif": "budget_strict_prix_inconnu_ou_depasse"})
            continue
        eligibles.append((evaluation, candidat))
    eligibles.sort(key=lambda x: (-x[0]["score"], normaliser(x[1].get("nom"))))
    for evaluation, candidat in eligibles:
        if evaluation["texture"] >= SEUIL_ACCEPTE:
            return {"aliment": deepcopy(candidat), **evaluation}, None, rejets
    for evaluation, candidat in eligibles:
        if evaluation["texture"] >= SEUIL_CONFIRMATION:
            return None, {"aliment": deepcopy(candidat), **evaluation}, rejets
    return None, None, rejets


def _union_finale(composants):
    union = {}
    verifier = False
    for composant in composants:
        resultat = recalculer_union_allergenes(union, composant)
        union = resultat["allergenes"]
        verifier = verifier or resultat["verifier_etiquette"]
    return {"allergenes": union, "verifier_etiquette": verifier,
            "mention": "possiblement présent, vérifier l'étiquette" if verifier else ""}


def preparer_carte_unifiee(recette, candidats, membres, contexte=None) -> dict:
    """Prépare une carte avant swipe selon l'ordre de décision unique."""
    contexte = dict(contexte or {})
    contexte["_familles_recentes"] = _ensemble(contexte.get("familles_recentes"))
    trace = []
    profil = fusionner_profils(membres)
    if not profil.get("valide"):
        return {"version": VERSION, "statut": "bloquee", "motif": profil["motif"],
                "trace": ["profil invalide : fail-closed"]}
    if not isinstance(recette, dict) or not isinstance(recette.get("composants"), list) \
            or not recette["composants"] or \
            any(not isinstance(c, dict) for c in recette["composants"]):
        return {"version": VERSION, "statut": "bloquee",
                "motif": "recette_invalide_fail_closed", "trace": trace}
    type_recette = normaliser(recette.get("type") or "repas")
    if type_recette in TYPES_HORS_DECK:
        return {"version": VERSION, "statut": "hors_deck_repas",
                "motif": f"type_{type_recette}_pas_un_repas",
                "titre": recette.get("titre"), "trace": ["routage repas avant goût"]}

    finaux, changements, confirmations = [], [], []
    roles_en_confirmation = set()
    deja_choisis = set()
    for composant in recette["composants"]:
        noms = _noms(composant)
        motif_dur = _motif_dur(composant, profil)
        etat_pred, pred = _etat_prediction(composant, profil)
        aime = bool(noms & profil["aliments_aimes"])
        conflit = bool(noms & profil["conflits_gout"])
        if motif_dur is None and etat_pred == "confirmation":
            confirmations.append({"aliment": composant.get("nom"),
                                  "motif": "prediction_incertaine",
                                  "prediction": pred})
            finaux.append(deepcopy(composant))
            trace.append(f"{composant.get('nom')} : prédiction incertaine, confirmation avant adaptation")
            continue
        if motif_dur is None and etat_pred != "actionnable" and aime and not conflit:
            finaux.append(deepcopy(composant))
            deja_choisis |= noms
            trace.append(f"{composant.get('nom')} : aimé et sûr, conservé")
            continue
        if motif_dur is None and etat_pred != "actionnable":
            finaux.append(deepcopy(composant))
            deja_choisis |= noms
            continue
        motif = motif_dur or "degout_predit_prouve"
        choix, confirmation, rejets = _choisir_substitut(
            composant, candidats, profil, contexte, deja_choisis)
        if choix:
            finaux.append(choix["aliment"])
            deja_choisis |= _noms(choix["aliment"])
            changements.append({"avant": composant.get("nom"),
                                "apres": choix["aliment"].get("nom"),
                                "motif": motif, "texture": choix["texture"],
                                "score": choix["score"], "detail": choix["detail"]})
            trace.append(f"{composant.get('nom')} -> {choix['aliment'].get('nom')} ({motif}, texture {choix['texture']:.2f})")
        elif confirmation:
            confirmations.append({"aliment": composant.get("nom"), "motif": motif,
                                  "substitut_propose": confirmation["aliment"].get("nom"),
                                  "texture": confirmation["texture"]})
            roles_en_confirmation.add(_role(composant))
            trace.append(f"{composant.get('nom')} : substitut seulement en zone confirmation")
        else:
            return {"version": VERSION, "statut": "bloquee",
                    "motif": "aucun_substitut_sur_et_fidele",
                    "aliment": composant.get("nom"), "raison": motif,
                    "rejets": rejets, "changements": changements, "trace": trace}

    # Complétude après substitutions : ajouter seulement du sûr et pertinent.
    roles_presents = {_role(c) for c in finaux}
    for role in ROLES_REPAS:
        if role in roles_presents or role in roles_en_confirmation:
            continue
        options = []
        for candidat in candidats or []:
            if not isinstance(candidat, dict) or _role(candidat) != role:
                continue
            if _noms(candidat) & deja_choisis:
                continue
            if _motif_dur(candidat, profil) or _candidat_interdit_gout(candidat, profil):
                continue
            # Source fictive de même rôle : l'ajout est jugé goût/association/
            # contexte, pas comme substitution d'un aliment précis.
            score = (0.35 * _borne01(candidat.get("gout"), .5)
                     + 0.35 * _borne01(candidat.get("association"), .5)
                     + 0.20 * _borne01(candidat.get("contexte"), .5)
                     + 0.10 * _borne01(candidat.get("frigo"), 0))
            prix = candidat.get("prix")
            budget = contexte.get("budget_portion")
            prix_valide = (isinstance(prix, (int, float)) and not isinstance(prix, bool)
                           and math.isfinite(float(prix)) and float(prix) >= 0)
            budget_valide = (isinstance(budget, (int, float)) and not isinstance(budget, bool)
                             and math.isfinite(float(budget)) and float(budget) >= 0)
            if contexte.get("budget_strict") and (
                    not prix_valide or not budget_valide or float(prix) > float(budget)):
                continue
            options.append((score, candidat))
        if not options:
            return {"version": VERSION, "statut": "bloquee",
                    "motif": f"repas_incomplet_sans_{role}_sur",
                    "changements": changements, "trace": trace}
        options.sort(key=lambda x: (-x[0], normaliser(x[1].get("nom"))))
        ajout = deepcopy(options[0][1])
        finaux.append(ajout)
        deja_choisis |= _noms(ajout)
        changements.append({"avant": None, "apres": ajout.get("nom"),
                            "motif": f"completude_{role}",
                            "score": round(options[0][0], 4)})
        trace.append(f"ajout {ajout.get('nom')} pour compléter le repas ({role})")

    if contexte.get("budget_strict"):
        budget = contexte.get("budget_portion")
        budget_valide = (isinstance(budget, (int, float)) and not isinstance(budget, bool)
                         and math.isfinite(float(budget)) and float(budget) >= 0)
        prix_finaux = [c.get("prix") for c in finaux]
        prix_tous_valides = all(
            isinstance(p, (int, float)) and not isinstance(p, bool)
            and math.isfinite(float(p)) and float(p) >= 0
            for p in prix_finaux)
        total = sum(float(p) for p in prix_finaux) if prix_tous_valides else None
        if not budget_valide or not prix_tous_valides or total > float(budget):
            return {"version": VERSION, "statut": "bloquee",
                    "motif": "budget_portion_total_inconnu_ou_depasse_fail_closed",
                    "total_estime": total, "budget_portion": budget,
                    "changements": changements, "trace": trace}

    union = _union_finale(finaux)
    statut = "confirmation_requise" if confirmations else (
        "reconstituee" if changements else "originale")
    raisons = []
    if changements:
        raisons.append("reconstituée avant le swipe, texture respectée")
    if any(c.get("frigo", 0) for c in finaux):
        raisons.append("utilise ce que tu as déjà")
    if not raisons:
        raisons.append("repas complet adapté à ton foyer")
    return {
        "version": VERSION, "statut": statut, "titre": recette.get("titre"),
        "composants": finaux, "changements": changements,
        "confirmations": confirmations, "allergenes": union,
        "phrase_daily": "Je te propose ce repas : " + "; ".join(raisons[:2]) + ".",
        "trace": trace,
    }


def attribuer_feedback(composants, passe: bool, central=None) -> dict:
    """Attribution diluée d'un swipe composite ; ne confirme jamais seul."""
    noms = [c.get("nom") if isinstance(c, dict) else str(c) for c in composants or []]
    noms = [n for n in noms if n]
    if not noms:
        return {"poids": {}, "confirme_degout": False, "force": 0.0}
    sentiment = "positif" if passe else "negatif"
    direction = 1 if passe else -1
    if len(noms) == 1:
        return {"poids": {noms[0]: 1.0}, "confirme_degout": False,
                "force": 1.0, "sentiment": sentiment, "direction": direction,
                "note": "signal individuel à transmettre au prédicteur, pas auto-confirmation ici"}
    brut = {n: (1.0 if normaliser(n) == normaliser(central) else 0.38) for n in noms}
    total = sum(brut.values())
    return {"poids": {n: round(w / total, 4) for n, w in brut.items()},
            "confirme_degout": False, "force": 0.42,
            "sentiment": sentiment, "direction": direction,
            "note": "feedback composite dilué : aucun ingrédient condamné isolément"}


def auditer_decision(decision, membres) -> list[str]:
    """Invariants vérifiables d'une carte acceptée/reconstituée."""
    erreurs = []
    if not isinstance(decision, dict):
        return ["decision_invalide"]
    statut = decision.get("statut")
    if statut not in {"originale", "reconstituee"}:
        return [f"decision_non_auditable:{statut or 'absent'}"]
    profil = fusionner_profils(membres)
    if not profil.get("valide"):
        return ["profil_invalide"]
    composants = decision.get("composants")
    if not isinstance(composants, list) or not composants or any(
            not isinstance(c, dict) for c in composants):
        return ["composants_invalides_fail_closed"]
    if decision.get("confirmations"):
        erreurs.append("confirmation_inattendue_dans_decision_acceptee")
    union_attendue = _union_finale(composants)
    if decision.get("allergenes") != union_attendue:
        erreurs.append("union_allergenes_incoherente")
    roles = {_role(c) for c in composants}
    for role in ROLES_REPAS:
        if role not in roles:
            erreurs.append(f"role_manquant:{role}")
    for composant in composants:
        motif = _motif_dur(composant, profil)
        if motif:
            erreurs.append(f"composant_interdit:{composant.get('nom')}:{motif}")
        etat, _ = _etat_prediction(composant, profil)
        if etat == "actionnable":
            erreurs.append(f"degout_actionnable_restant:{composant.get('nom')}")
    return erreurs


def _aliment_demo(nom, role, famille, texture, **kw):
    base = {"nom": nom, "role": role, "famille": famille, "forme": kw.pop("forme", "emince"),
            "cuissons": kw.pop("cuissons", ["poele"]), "vecteur_texture": texture,
            "allergenes": kw.pop("allergenes", {"poisson": "absent", "lait": "absent"}),
            "regimes_compatibles": kw.pop("regimes_compatibles", ["vegetarien", "sans_porc"]),
            "grossesse_ok": kw.pop("grossesse_ok", True), "prix": kw.pop("prix", 2.0),
            "gout": kw.pop("gout", .7), "association": kw.pop("association", .7),
            "contexte": kw.pop("contexte", .7), "frigo": kw.pop("frigo", 0)}
    base.update(kw)
    return base


def simuler_politiques(n=300, graine=19) -> dict:
    """Comparaison synthétique honnête : texture seule vs pipeline unifié.

    Les cas sont construits pour mesurer les invariants (violations,
    fausses adaptations, blocages), pas une précision utilisateur réelle.
    """
    rng = random.Random(graine)
    tex_thon = [.9, .8, 0, .7, 0, 0, .5, 0, 0, 0, .4, 0]
    tex_poulet = [.85, .82, .05, .65, .05, .05, .52, .05, .02, .05, .38, .02]
    tex_champi = [0, 0, .8, .2, 0, .3, .6, .9, 0, .5, 0, 0]
    compteurs = {"naive_violations": 0, "unifie_violations": 0,
                 "unifie_reconstituees": 0, "unifie_confirmations": 0,
                 "unifie_bloquees": 0, "fausses_adaptations_evitees": 0}
    for i in range(n):
        allergie_poisson = rng.random() < .45
        prediction_incertaine = rng.random() < .35
        membre = {
            "allergenes_exclus": ["poisson"] if allergie_poisson else [],
            "aliments_aimes": ["endive"],
            "predictions": {"thon": {"p": .68, "incertitude": .62,
                                      "preuve_directe": False}}
            if prediction_incertaine else {},
        }
        thon = _aliment_demo("thon", "principal", "poisson", tex_thon,
                             allergenes={"poisson": "certain", "lait": "absent"})
        recette = {"titre": "Salade thon", "type": "repas", "composants": [
            thon,
            _aliment_demo("riz", "feculent", "cereale", [.2]*12),
            _aliment_demo("endive", "legume", "legume", [.1, .3, .4, .2, .1, .9, .7, .1, .1, .3, .4, .1]),
        ]}
        candidats = [
            _aliment_demo("cabillaud", "principal", "poisson", tex_thon,
                          allergenes={"poisson": "certain", "lait": "absent"}, gout=.95),
            _aliment_demo("poulet émincé", "principal", "volaille", tex_poulet),
            _aliment_demo("champignons", "principal", "legume", tex_champi, gout=.9),
        ]
        # Politique naïve : meilleure texture, sans sécurité ni prédiction.
        naive = max(candidats, key=lambda c: calculer_similarite(thon, c))
        profil = fusionner_profils([membre])
        if _motif_dur(naive, profil):
            compteurs["naive_violations"] += 1
        decision = preparer_carte_unifiee(recette, candidats, [membre], {})
        # Les décisions en attente ou bloquées ne sont pas des cartes
        # acceptées : l'audit ne doit mesurer les invariants que sur celles
        # qui sont effectivement présentées comme originales/reconstituées.
        if decision.get("statut") in {"originale", "reconstituee"}:
            erreurs = auditer_decision(decision, [membre])
            compteurs["unifie_violations"] += len(erreurs)
        if decision["statut"] == "reconstituee":
            compteurs["unifie_reconstituees"] += 1
        elif decision["statut"] == "confirmation_requise":
            compteurs["unifie_confirmations"] += 1
            if prediction_incertaine and not allergie_poisson:
                compteurs["fausses_adaptations_evitees"] += 1
        elif decision["statut"] == "bloquee":
            compteurs["unifie_bloquees"] += 1
    return {"n": n, "graine": graine, **compteurs,
            "note": "simulation d'invariants synthétique, pas une précision testeurs"}


if __name__ == "__main__":
    print(simuler_politiques())
