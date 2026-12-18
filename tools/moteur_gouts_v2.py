#!/usr/bin/env python3
"""Moteur de goûts DeliSwipe v2 — approfondissement PR #9 (prototype).

Étend `algorithme_gouts.py` sans le modifier :
- foyer multi-profils (adultes/enfants, présents/absents, équité) ;
- contexte réel : budget, temps, équipements, saison, météo, frigo,
  restes, nombre de personnes ;
- semaine + liste de courses (anti-répétition, budget total) ;
- exploration/exploitation (UCB + quota d'exploration décroissant) ;
- signaux implicites (ouverture fiche, cuisson, abandon, refaire…) ;
- cold start : questions minimales + plats de calibration diversifiés ;
- explication Daily en phrase douce ;
- simulations d'utilisateurs synthétiques (précision, diversité, sécurité).

Règles inchangées, jamais négociables :
1. Santé = filtre dur fail-closed (PR #4) : certain exclusion, possible
   présence avertissement fort/exclusion selon niveau, traces pictogramme,
   inconnu exclusion profil strict, « possiblement » obligatoire,
   étiquette prime. Aucun score ne ressuscite un plat exclu.
2. Le goût appris score, il n'exclut jamais (sauf « jamais » explicite).
3. Le contexte score ; seuls budget/temps/équipement déclarés *stricts*
   par l'utilisateur excluent, avec une raison pratique distincte de la
   santé — jamais présentée comme un danger.
Rien en production, moteur compacté intouché : relecture Claude,
feu vert Jérémy.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from algorithme_gouts import Plat, Profil, PROTEINES

# --------------------------------------------------------------- signaux v2
# Implicites : plus faibles que l'explicite, jamais interprétés comme
# un rejet d'ingrédient quand la cause probable est l'effort/le temps.
POIDS_IMPLICITE = {
    "ouvre_fiche": 0.15,
    "lecture_longue": 0.25,
    "ajoute_semaine": 0.8,
    "ajoute_courses": 0.6,
    "commence_cuisson": 1.0,
    "termine_cuisson": 1.3,
    "refait_plat": 1.8,          # le signal implicite le plus fiable
    "partage_recette": 0.5,
    "ignore_proposition": -0.08,  # très faible, plafonné par la confiance
}
# Abandon en cuisson : pénalise l'effort, PAS les ingrédients.
PENALITE_ABANDON_EFFORT = -0.7
# Note smiley 1..5 -> poids (3 = neutre, n'apprend presque rien)
POIDS_NOTE = {1: -1.4, 2: -0.7, 3: 0.0, 4: 0.9, 5: 1.6}


@dataclass
class PlatV2(Plat):
    prix_eur: float | None = None        # par portion ; None = prix inconnu
    temps_min: int | None = None
    equipements: set = field(default_factory=set)   # four, airfryer, mixeur…
    saisons: set = field(default_factory=set)       # printemps, ete, automne, hiver
    meteo: set = field(default_factory=set)         # froid, pluie, canicule…
    quantites: dict = field(default_factory=dict)   # ingrédient -> g par portion
    reste_de: str = ""                   # ingrédient de reste qu'il valorise
    effort: int = 2                      # 1 facile .. 3 exigeant
    vaisselle: int = 2                   # 1 peu .. 3 beaucoup


@dataclass
class Membre:
    nom: str
    profil: Profil
    poids: float = 1.0
    enfant: bool = False
    present: bool = True   # absent ce soir = ni filtre, ni goût comptés


@dataclass
class Contexte:
    budget_max_portion: float | None = None
    budget_strict: bool = False
    temps_max_min: int | None = None
    temps_strict: bool = False
    equipements_dispo: set | None = None   # None = inconnu, ne pas exclure
    saison: str = ""
    meteo: str = ""
    frigo: dict = field(default_factory=dict)    # ingrédient -> grammes dispo
    restes: list = field(default_factory=list)   # ingrédients à écouler
    envies: dict = field(default_factory=dict)   # tag -> bonus session
    nb_personnes: int = 1
    fatigue: bool = False                        # soir fatigué : effort/vaisselle


# ------------------------------------------------------------------- foyer
class Foyer:
    """Agrégation familiale : sécurité = union des présents, goût =
    moyenne pondérée + équité (le membre le plus malheureux compte)."""

    def __init__(self, membres: list[Membre]):
        self.membres = membres

    @property
    def presents(self) -> list[Membre]:
        return [m for m in self.membres if m.present]

    def exclusion(self, plat: Plat) -> str | None:
        for m in self.presents:
            raison = m.profil.exclusion(plat)
            if raison:
                return f"{m.nom} : {raison}"
        return None

    def scorer(self, plat: PlatV2, contexte: Contexte | None = None,
               deja_choisis: list | None = None,
               historique: list | None = None) -> dict:
        raison = self.exclusion(plat)
        if raison:
            return {"plat": plat.titre, "score": None, "exclu": raison,
                    "pourquoi": [], "avertissements": []}
        contexte = contexte or Contexte()
        # contraintes pratiques strictes déclarées (≠ santé)
        pratique = exclusion_pratique(plat, contexte)
        if pratique:
            return {"plat": plat.titre, "score": None, "exclu": pratique,
                    "pourquoi": [], "avertissements": []}

        scores, pourquoi, avert = {}, [], []
        for m in self.presents:
            r = m.profil.scorer(plat, contexte.envies, deja_choisis or [])
            scores[m.nom] = r["score"]
            avert += r.get("avertissements", [])
            if m.enfant and "enfants" in plat.tags:
                scores[m.nom] += 0.6
                pourquoi.append(f"adapté aux enfants pour {m.nom} (+0.6)")
        poids_total = sum(m.poids for m in self.presents) or 1.0
        moyenne = sum(scores[m.nom] * m.poids for m in self.presents) / poids_total
        pire = min(scores.values()) if scores else 0.0
        # Équité « least misery » douce : un plat adoré par un adulte mais
        # détesté par un enfant présent ne doit pas gagner tout seul.
        penalite_equite = 0.45 * min(0.0, pire)
        score = moyenne + penalite_equite
        if penalite_equite < -0.2:
            nom_pire = min(scores, key=scores.get)
            pourquoi.append(f"{nom_pire} aime moins ce plat ({penalite_equite:+.1f})")
        for nom, s in scores.items():
            pourquoi.append(f"goût {nom} ({s:+.1f})")

        points_ctx, raisons_ctx = score_contexte(plat, contexte)
        score += points_ctx
        pourquoi += raisons_ctx
        points_rep, raisons_rep = penalite_anti_repetition(plat, historique or [])
        score += points_rep
        pourquoi += raisons_rep
        return {"plat": plat.titre, "score": round(score, 2), "exclu": None,
                "pourquoi": pourquoi, "avertissements": sorted(set(avert)),
                "scores_membres": {k: round(v, 2) for k, v in scores.items()}}

    def classer(self, plats, contexte=None, deja_choisis=None, historique=None):
        res = [self.scorer(p, contexte, deja_choisis, historique) for p in plats]
        return {"proposes": sorted((r for r in res if r["score"] is not None),
                                   key=lambda r: -r["score"]),
                "exclus": [r for r in res if r["score"] is None]}


def exclusion_pratique(plat: PlatV2, ctx: Contexte) -> str | None:
    if ctx.equipements_dispo is not None:
        manquants = plat.equipements - ctx.equipements_dispo
        if manquants:
            return f"équipement manquant : {', '.join(sorted(manquants))}"
    if ctx.budget_strict and ctx.budget_max_portion is not None:
        if plat.prix_eur is None:
            return "prix inconnu (budget strict : on ne devine pas)"
        if plat.prix_eur > ctx.budget_max_portion:
            return f"hors budget strict ({plat.prix_eur:.2f} €/portion)"
    if ctx.temps_strict and ctx.temps_max_min is not None:
        if plat.temps_min is None:
            return "temps inconnu (temps strict)"
        if plat.temps_min > ctx.temps_max_min:
            return f"trop long ce soir ({plat.temps_min} min)"
    return None


def score_contexte(plat: PlatV2, ctx: Contexte) -> tuple[float, list]:
    score, pourquoi = 0.0, []
    # frigo : couverture des quantités -> bonus, manque -> courses
    if ctx.frigo and plat.quantites:
        besoin = sum(plat.quantites.values()) or 1.0
        couvert = sum(min(ctx.frigo.get(i, 0), q * ctx.nb_personnes)
                      for i, q in plat.quantites.items())
        part = couvert / (besoin * ctx.nb_personnes)
        if part > 0.15:
            points = 1.6 * part
            score += points
            pourquoi.append(f"tu as déjà {part:.0%} des ingrédients ({points:+.1f})")
    for reste in ctx.restes:
        if plat.reste_de == reste or reste in plat.ingredients:
            score += 1.2
            pourquoi.append(f"utilise ton reste de {reste} (+1.2)")
            break
    if ctx.budget_max_portion and plat.prix_eur is not None:
        ratio = plat.prix_eur / ctx.budget_max_portion
        points = 0.8 * (1.0 - ratio) if ratio <= 1 else -1.5 * (ratio - 1)
        score += points
        pourquoi.append(f"budget {plat.prix_eur:.2f} €/portion ({points:+.1f})")
    if ctx.temps_max_min and plat.temps_min is not None:
        if plat.temps_min <= ctx.temps_max_min:
            points = 0.5 * (1 - plat.temps_min / ctx.temps_max_min)
            score += points
            pourquoi.append(f"prêt en {plat.temps_min} min ({points:+.1f})")
        else:
            points = -0.04 * (plat.temps_min - ctx.temps_max_min)
            score += points
            pourquoi.append(f"{plat.temps_min} min, plus que ton temps ({points:+.1f})")
    if ctx.saison and ctx.saison in plat.saisons:
        score += 0.4
        pourquoi.append(f"de saison ({ctx.saison}) (+0.4)")
    if ctx.meteo and ctx.meteo in plat.meteo:
        score += 0.5
        pourquoi.append(f"parfait par ce temps ({ctx.meteo}) (+0.5)")
    if ctx.fatigue:
        points = -0.45 * (plat.effort - 1) - 0.3 * (plat.vaisselle - 1)
        if points:
            score += points
            pourquoi.append(f"soir fatigué : effort/vaisselle ({points:+.1f})")
    return score, pourquoi


def penalite_anti_repetition(plat: Plat, historique: list) -> tuple[float, list]:
    """historique : [(Plat, jours_depuis)]. Décroît avec le temps."""
    score, pourquoi = 0.0, []
    for autre, jours in historique:
        decay = 0.5 ** (jours / 4.0)      # demi-vie 4 jours
        if autre.id == plat.id:
            points = -2.2 * decay
            score += points
            pourquoi.append(f"déjà mangé il y a {jours} j ({points:+.1f})")
            continue
        proteines = (set(plat.ingredients) & set(autre.ingredients)) & PROTEINES
        if proteines:
            points = -0.7 * decay
            score += points
            pourquoi.append(f"{sorted(proteines)[0]} récent ({points:+.1f})")
        if plat.cuisine and plat.cuisine == autre.cuisine:
            score -= 0.35 * decay
    return score, pourquoi


# ------------------------------------------------------- signaux implicites
def apprendre_implicite(profil: Profil, plat: PlatV2, signal: str,
                        note: int | None = None):
    if signal == "note_smiley":
        poids = POIDS_NOTE[note]
        if poids:
            _nourrir_plat(profil, plat, poids)
        return
    if signal == "abandon_cuisson":
        # cause probable effort/temps : ne pas accuser les ingrédients
        profil._nourrir("tag:effort", PENALITE_ABANDON_EFFORT)
        profil._nourrir(f"type:{plat.type_plat}", PENALITE_ABANDON_EFFORT / 2)
        profil.nb_signaux += 1
        return
    if signal == "remplace_ingredient":
        raise ValueError("utiliser apprendre_remplacement()")
    _nourrir_plat(profil, plat, POIDS_IMPLICITE[signal])


def _nourrir_plat(profil: Profil, plat: Plat, poids: float):
    """Même répartition que v1, poids libre (signaux implicites)."""
    profil.plats_vus.add(plat.id)
    if poids == 0:
        return
    profil.nb_signaux += 1
    masse = sum(plat.ingredients.values()) or 1.0
    for nom, part in plat.ingredients.items():
        centralite = 0.35 + 0.65 * (part / masse) * len(plat.ingredients) / 2
        profil._nourrir(f"ing:{nom}", poids * 0.62 * min(centralite, 1.4))
    for tag in plat.tags:
        profil._nourrir(f"tag:{tag}", poids * 0.23 / max(len(plat.tags), 1) * 3)
    if plat.cuisine:
        profil._nourrir(f"cuisine:{plat.cuisine}", poids * 0.15)
    if plat.type_plat:
        profil._nourrir(f"type:{plat.type_plat}", poids * 0.15)


def apprendre_remplacement(profil: Profil, retire: str, substitut: str):
    """Remplacer X par Y : petit signal négatif X, positif Y. Pas un
    « jamais » : l'allergie éventuelle reste gérée par le filtre dur."""
    profil._nourrir(f"ing:{retire}", -0.8)
    profil._nourrir(f"ing:{substitut}", 0.8)
    profil.nb_signaux += 1


# ---------------------------------------------- exploration / exploitation
def quota_exploration(nb_signaux: int) -> float:
    """Part de nouveauté dans le deck : 40 % au début -> 10 % profil riche."""
    return max(0.10, 0.40 * math.exp(-nb_signaux / 45.0))


def bonus_ucb(vues_plat: int, total_propositions: int, c: float = 0.55) -> float:
    return c * math.sqrt(math.log(total_propositions + 2) / (vues_plat + 1))


def composer_deck(classement: list, plats_par_titre: dict, nb_signaux: int,
                  vues: dict, taille: int = 10, graine: int = 7) -> list:
    """Mélange exploitation (meilleurs scores) et exploration (UCB sur
    les moins vus), jamais un plat exclu, ordre déterministe à graine fixe."""
    rng = random.Random(graine)
    proposes = [r for r in classement if r["score"] is not None]
    total = sum(vues.values())
    for r in proposes:
        plat = plats_par_titre[r["plat"]]
        r = dict(r)
        r["score_deck"] = r["score"] + bonus_ucb(vues.get(plat.id, 0), total)
    tries = sorted(proposes, key=lambda r: -(
        r["score"] + bonus_ucb(vues.get(plats_par_titre[r["plat"]].id, 0), total)))
    n_explore = round(taille * quota_exploration(nb_signaux))
    deck, explore = [], 0
    for r in tries:
        if len(deck) >= taille:
            break
        plat = plats_par_titre[r["plat"]]
        est_nouveau = vues.get(plat.id, 0) == 0
        # on réserve les places d'exploration aux plats peu vus
        if not est_nouveau and len(deck) >= taille - (n_explore - explore):
            continue
        deck.append(r)
        explore += 1 if est_nouveau else 0
    rng.shuffle(deck[:0])  # déterministe : aucun mélange caché
    return deck


# ---------------------------------------------------------------- cold start
QUESTIONS_MINIMALES = [
    ("allergies_jamais", "Allergies ou ingrédients jamais ? (filtre dur, séparé du goût)"),
    ("temps_budget", "En semaine : plutôt 20 min / budget serré, ou tranquille ?"),
    ("equipements", "Four, airfryer, mixeur : tu as quoi ?"),
]


def plats_calibration(plats: list, n: int = 5) -> list:
    """5 plats maximalement différents (glouton maximin ingrédients+tags)
    pour amorcer le profil en 5 swipes, pas un questionnaire de 40 cases."""
    def signature(p):
        return set(p.ingredients) | set(p.tags) | {p.cuisine, p.type_plat}
    choisis, restants = [], list(plats)
    while restants and len(choisis) < n:
        if not choisis:
            meilleur = max(restants, key=lambda p: len(signature(p)))
        else:
            meilleur = max(restants, key=lambda p: min(
                1 - len(signature(p) & signature(c)) /
                max(len(signature(p) | signature(c)), 1) for c in choisis))
        choisis.append(meilleur)
        restants.remove(meilleur)
    return choisis


def profil_assez_connu(profil: Profil) -> bool:
    return profil.nb_signaux >= 18 and len(profil.aliments_aimes()) >= 3


# ------------------------------------------------------------------- semaine
def composer_semaine(foyer: Foyer, plats: list, contexte: Contexte,
                     nb_jours: int = 5, budget_semaine: float | None = None,
                     historique: list | None = None) -> dict:
    """Glouton : chaque jour, meilleur plat compte tenu des déjà-choisis,
    de l'historique et du budget semaine restant. Courses agrégées
    moins le frigo. Prix inconnu = signalé, jamais 0 €."""
    choisis, total = [], 0.0
    for jour in range(nb_jours):
        ctx = Contexte(**{**contexte.__dict__})
        if budget_semaine is not None:
            restant = budget_semaine - total
            jours_restants = nb_jours - jour
            ctx.budget_max_portion = restant / max(jours_restants, 1) / ctx.nb_personnes
        classement = foyer.classer(plats, ctx, choisis, historique)
        candidats = [r for r in classement["proposes"]
                      if all(r["plat"] != c.titre for c in choisis)]
        if not candidats:
            break
        titre = candidats[0]["plat"]
        plat = next(p for p in plats if p.titre == titre)
        choisis.append(plat)
        if plat.prix_eur is not None:
            total += plat.prix_eur * ctx.nb_personnes
    courses, prix_inconnus = {}, []
    for plat in choisis:
        if plat.prix_eur is None:
            prix_inconnus.append(plat.titre)
        for ing, q in plat.quantites.items():
            courses[ing] = courses.get(ing, 0) + q * contexte.nb_personnes
    for ing in list(courses):
        courses[ing] = max(0, courses[ing] - contexte.frigo.get(ing, 0))
        if courses[ing] == 0:
            del courses[ing]
    return {"plats": [p.titre for p in choisis],
            "cout_estime": round(total, 2), "prix_inconnus": prix_inconnus,
            "courses_g": dict(sorted(courses.items()))}


# ------------------------------------------------------------- explication
def phrase_daily(resultat: dict) -> str:
    """Phrase douce Daily : 2 raisons max + avertissement si présent."""
    if resultat["score"] is None:
        return f"Je te propose autre chose : {resultat['exclu']}."
    raisons = [r.split(" (")[0] for r in resultat["pourquoi"]
               if not r.startswith("goût ")][:2]
    phrase = f"Je te propose {resultat['plat']}"
    if raisons:
        phrase += " parce que " + " et ".join(raisons)
    phrase += "."
    for av in resultat.get("avertissements", []):
        phrase += f" Attention, {av}."
    return phrase


# --------------------------------------------------------------- simulations
def simuler_utilisateur(plats: list, gouts_caches: dict, allergies: dict,
                        tours: int = 30, graine: int = 3) -> dict:
    """Utilisateur synthétique : utilité cachée par ingrédient/tag, swipe
    selon le classement du moteur. Mesure précision, diversité, sécurité.
    Aucune donnée réelle, aucun testeur : juste un banc d'essai."""
    rng = random.Random(graine)
    profil = Profil(allergies=allergies)
    foyer = Foyer([Membre("simulé", profil)])
    par_titre = {p.titre: p for p in plats}

    def utilite(plat):
        u = sum(gouts_caches.get(i, 0) * part for i, part in plat.ingredients.items())
        u += 0.4 * sum(gouts_caches.get(t, 0) for t in plat.tags)
        return u

    oracle = sorted((p for p in plats if not profil.exclusion(p)),
                    key=lambda p: -utilite(p))[:5]
    violations, choisis = 0, []
    for tour in range(tours):
        classement = foyer.classer(plats, Contexte())
        deck = composer_deck(classement["proposes"], par_titre,
                             profil.nb_signaux, {}, taille=5, graine=graine + tour)
        for r in deck:
            plat = par_titre[r["plat"]]
            if profil.exclusion(plat):
                violations += 1
            aime = utilite(plat) + rng.gauss(0, 0.25) > 0.15
            profil.apprendre_plat(plat, "swipe_droite" if aime else "swipe_gauche")
            if aime and plat.titre not in choisis:
                choisis.append(plat.titre)
    final = foyer.classer(plats, Contexte())["proposes"][:5]
    precision = len({r["plat"] for r in final} &
                    {p.titre for p in oracle}) / 5
    cuisines = {par_titre[r["plat"]].cuisine for r in final}
    return {"precision_top5": round(precision, 2),
            "violations_allergie": violations,
            "cuisines_top5": len(cuisines),
            "aimés_appris": [a[0] for a in profil.aliments_aimes()[:5]],
            "top5": [r["plat"] for r in final]}


def catalogue_demo_v2() -> list:
    from algorithme_gouts import catalogue_demo
    meta = {  # prix €/portion, min, équipements, saisons, météo, quantités g
        "p1": (3.2, 25, {"plaques"}, {"automne", "hiver"}, {"froid", "pluie"},
               {"pates": 90, "poulet": 120, "creme": 60, "champignons": 80}),
        "p2": (3.8, 35, {"plaques"}, {"automne", "hiver"}, {"froid"},
               {"poulet": 140, "riz": 80, "lait_coco": 100, "oignon": 50}),
        "p3": (2.9, 15, set(), {"printemps", "ete"}, {"canicule"},
               {"thon": 100, "salade": 80, "tomate": 100, "mais": 60}),
        "p4": (4.1, 50, {"four", "plaques"}, {"automne", "hiver"}, {"froid"},
               {"boeuf": 150, "tomate": 120, "pommes_terre": 200}),
        "p5": (1.6, 30, {"plaques", "mixeur"}, {"automne", "hiver"}, {"pluie"},
               {"lentilles": 90, "lait_coco": 80, "carotte": 100, "oignon": 50}),
        "p6": (3.0, 20, {"plaques"}, {"printemps", "ete"}, set(),
               {"tortilla": 60, "poulet": 120, "salade": 50, "yaourt": 60}),
        "p7": (5.6, 25, {"four"}, {"printemps", "ete"}, set(),
               {"saumon": 150, "courgette": 150, "riz": 80}),
        "p8": (1.9, 40, {"plaques"}, {"automne", "hiver"}, {"froid"},
               {"haricots_rouges": 150, "tomate": 120, "riz": 80}),
        "p9": (1.8, 15, {"plaques"}, set(), set(),
               {"oeuf": 120, "champignons": 100, "fromage": 50}),
        "p10": (4.4, 25, {"plaques"}, {"automne", "hiver"}, {"pluie"},
                {"pates": 90, "saumon": 110, "creme": 70}),
    }
    plats = []
    for p in catalogue_demo():
        prix, temps, equip, saisons, meteo, quantites = meta[p.id]
        plats.append(PlatV2(**{**p.__dict__}, prix_eur=prix, temps_min=temps,
                            equipements=equip, saisons=saisons, meteo=meteo,
                            quantites=quantites,
                            reste_de="poulet" if p.id in ("p2", "p6") else "",
                            effort=1 if temps <= 20 else 2))
    return plats


def demo():
    plats = catalogue_demo_v2()
    adulte = Profil(allergies={"gluten": "intermediaire"})
    enfant = Profil()
    par_id = {p.id: p for p in plats}
    adulte.apprendre_plat(par_id["p2"], "cuisine_note_bien")
    adulte.apprendre_ingredient("champignons", "ingredient_aime")
    enfant.apprendre_plat(par_id["p4"], "swipe_droite")
    enfant.apprendre_ingredient("thon", "ingredient_aime_pas")
    foyer = Foyer([Membre("adulte", adulte), Membre("enfant", enfant, 0.8, True),
                   Membre("absent", Profil(allergies={"lait": "strict"}), 1, False, False)])
    ctx = Contexte(budget_max_portion=4.0, temps_max_min=40,
                   equipements_dispo={"plaques", "four"}, saison="hiver",
                   meteo="pluie", frigo={"poulet": 300, "riz": 200},
                   restes=["poulet"], nb_personnes=3, fatigue=True)
    classement = foyer.classer(plats, ctx, historique=[(par_id["p8"], 1)])
    for r in classement["proposes"]:
        print(f"{r['score']:+6.2f}  {r['plat']}  {r['scores_membres']}")
        print("        ", phrase_daily(r))
    print("Exclus :", [(r["plat"], r["exclu"]) for r in classement["exclus"]])
    print("\nSemaine :", composer_semaine(foyer, plats, ctx, 4, 45.0))
    print("Calibration :", [p.titre for p in plats_calibration(plats)])
    print("Simulation :", simuler_utilisateur(
        plats, {"poulet": 1.2, "champignons": 1.0, "thon": -1.5,
                "cremeux": 0.8, "frais": -0.6}, {"gluten": "intermediaire"}))


if __name__ == "__main__":
    demo()
