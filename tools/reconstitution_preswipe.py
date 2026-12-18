#!/usr/bin/env python3
"""Reconstitution avant swipe — moteur de goûts DeliSwipe v4 (prototype).

Demande Jérémy (18 déc. 2026, 20 h 46) : « Fais passer les recettes par
la reconstitution avant le swipe. J'aimerais qu'il prédise ce que tu
n'aimes pas avant. S'il tombe juste il constitue la recette avant le
swipe en respectant la texture du plat. »

Principe : la carte swipe ne montre plus un plat que le moteur sait
probablement rejeté pour un ingrédient précis. Avant présentation :

1. SÉCURITÉ d'abord (v3, inchangée) : allergie / « jamais » / régime /
   grossesse = adaptation sûre ou blocage, jamais une question de goût.
2. PRÉDICTION des dégoûts : probabilité + confiance par ingrédient,
   à partir de l'historique (rejets avec / sans l'ingrédient, attribution
   différentielle) et du profil appris v1. Un seul swipe gauche ne
   condamne rien : en dessous des seuils, on présente l'original et on
   apprend du swipe.
3. RECONSTITUTION seulement si la prédiction est forte ET qu'un
   substitut préserve rôle culinaire ET texture (seuil de similarité).
   Sinon on ne dénature pas le plat en silence : original présenté
   (prédiction inférée) ou plat écarté (dégoût explicite déclaré).
4. TRANSPARENCE : badge « reconstituée pour toi », phrase Daily au
   conditionnel (« j'ai cru comprendre… »), boutons « Voir l'original »
   et « C'est juste ». Le retour confirme ou infirme la prédiction.

Règles santé PR #4 inchangées : certain exclusion, possible présence
avertissement fort / exclusion selon niveau, traces pictogramme,
inconnu exclusion strict, « possiblement » obligatoire, étiquette
prime, aucune promesse médicale. Le goût prédit n'exclut jamais un
plat au nom de la santé, et aucun score ne ressuscite un interdit.

Rien en production, moteur compacté intouché : relecture Claude,
feu vert Jérémy.
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

from algorithme_gouts import Profil
from moteur_gouts_v2 import Contexte
from substitution_moteur import (
    Aliment, ContraintesMembre, Recette, adapter, avertissements,
    recalculer, table_demo, violations, _etapes_adaptees, _fautifs,
    AVERTISSEMENT_ETIQUETTE,
)

# --------------------------------------------------------------- seuils
# Prédiction assez forte pour reconstituer avant swipe. Volontairement
# hauts : une fausse adaptation (retirer ce que la personne aime) coûte
# plus cher qu'un swipe gauche de plus.
SEUIL_PROBABILITE = 0.75
SEUIL_CONFIANCE = 0.55
# Zone d'incertitude : on présente l'original, le swipe tranchera.
SEUIL_INCERTAIN = 0.60
# Similarité de texture minimale du substitut (0..1, voir plus bas).
SEUIL_TEXTURE = 0.70
# Le substitut lui-même ne doit pas être probablement détesté.
SEUIL_PROB_SUBSTITUT = 0.50
# Retrait sans remplacement : seulement garniture peu centrale.
PART_MAX_RETRAIT = 0.15


# ------------------------------------------------------------- textures
# Vecteurs de texture par aliment (démo). En réel : champs à ajouter à
# la table 448 (PR #4) — texture_principale, textures_secondaires,
# forme, comportement à la cuisson. Aliment absent = texture inconnue
# = pas de reconstitution de goût (incertain), jamais supposée proche.
TEXTURES = {
    "boeuf_hache": {"moelleux": .9, "juteux": .7, "granuleux": .8, "tendre": .6},
    "porc_hache": {"moelleux": .85, "juteux": .75, "granuleux": .8, "tendre": .65},
    "poulet_hache": {"moelleux": .85, "tendre": .8, "granuleux": .75, "juteux": .6},
    "dinde_hachee": {"moelleux": .8, "tendre": .8, "granuleux": .75, "juteux": .55},
    "poulet": {"tendre": .85, "fibreux": .7, "juteux": .65},
    "poulet_emince": {"tendre": .8, "fibreux": .8, "filandreux": .7, "juteux": .5},
    "dinde_emincee": {"tendre": .8, "fibreux": .8, "filandreux": .7, "juteux": .45},
    "thon": {"fibreux": .7, "floconneux": .8, "tendre": .6, "sec": .4},
    "saumon": {"fondant": .9, "gras": .8, "floconneux": .8, "tendre": .7},
    "cabillaud": {"floconneux": .9, "tendre": .8, "maigre": .7},
    "moules": {"caoutchouteux": .8, "ferme": .8, "marin": .9, "tendre": .3},
    "tofu": {"ferme": .7, "spongieux": .6, "tendre": .6},
    "champignons": {"spongieux": .9, "tendre": .7, "umami": .8, "aqueux": .5},
    "aubergine": {"spongieux": .9, "fondant": .8, "aqueux": .4, "tendre": .7},
    "courgette": {"fondant": .8, "aqueux": .7, "tendre": .7, "spongieux": .3},
    "haricots_rouges": {"farineux": .8, "ferme": .6, "fondant": .5},
    "pois_chiches": {"farineux": .85, "ferme": .7, "granuleux": .5},
    "creme": {"onctueux": .95, "gras": .8, "liquide": .6},
    "creme_coco": {"onctueux": .9, "gras": .75, "liquide": .6},
    "lait_coco": {"onctueux": .8, "gras": .6, "liquide": .8},
    "yaourt": {"onctueux": .85, "acidule": .7, "liquide": .5},
    "sauce_huile_citron": {"liquide": .9, "gras": .6, "acidule": .8},
    "cheddar": {"fondant": .9, "gras": .8, "ferme": .5},
    "fromage": {"fondant": .9, "gras": .8, "ferme": .5},
    "oeuf": {"liant": .9, "tendre": .6, "onctueux": .5},
    "fecule_mais": {"liant": .85, "poudreux": .6},
    "farine": {"liant": .8, "poudreux": .7},
    "chapelure": {"croustillant": .95, "sec": .8, "granuleux": .6},
    "panure_sans_gluten_certifiee": {"croustillant": .95, "sec": .8, "granuleux": .6},
    "tortilla": {"souple": .95, "enveloppant": .9, "moelleux": .6},
    "tortilla_mais_certifiee": {"souple": .9, "enveloppant": .9, "moelleux": .55},
    "pain_burger": {"moelleux": .9, "spongieux": .6, "sec": .3},
    "pain_burger_sans_gluten_certifie": {"moelleux": .85, "spongieux": .6, "sec": .4},
    "pate_feuilletee": {"feuillete": .95, "croustillant": .9, "gras": .8},
    "riz": {"granuleux": .8, "tendre": .6, "sec": .4},
    "pommes_terre": {"farineux": .8, "fondant": .6, "tendre": .6},
    "tomate": {"aqueux": .8, "tendre": .7, "acidule": .5},
    "salade": {"croquant": .9, "frais": .9, "aqueux": .5},
    "oignon": {"croquant": .6, "fondant": .6, "piquant": .5},
    "potiron": {"fondant": .9, "onctueux": .7, "tendre": .8},
}
FORMES = {
    "boeuf_hache": "hache", "porc_hache": "hache", "poulet_hache": "hache",
    "dinde_hachee": "hache", "thon": "emiette", "poulet_emince": "emiette",
    "dinde_emincee": "emiette", "champignons": "tranches",
    "aubergine": "tranches", "courgette": "tranches",
    "tortilla": "plat", "tortilla_mais_certifiee": "plat",
    "pain_burger": "pain", "pain_burger_sans_gluten_certifie": "pain",
    "chapelure": "panure", "panure_sans_gluten_certifiee": "panure",
    "creme": "sauce", "creme_coco": "sauce", "yaourt": "sauce",
    "lait_coco": "sauce", "sauce_huile_citron": "sauce",
    "saumon": "pave", "cabillaud": "pave", "moules": "coquille",
    "cheddar": "tranche_fromage", "fromage": "tranche_fromage",
}
CUISSON = {
    "boeuf_hache": "mijote_grille", "porc_hache": "mijote_grille",
    "poulet_hache": "mijote_grille", "dinde_hachee": "mijote_grille",
    "thon": "froid_salade", "poulet_emince": "froid_salade",
    "dinde_emincee": "froid_salade", "champignons": "poele",
    "aubergine": "poele", "courgette": "poele",
    "chapelure": "friture_four", "panure_sans_gluten_certifiee": "friture_four",
    "creme": "sauce_chaude", "creme_coco": "sauce_chaude",
    "yaourt": "sauce_froide", "sauce_huile_citron": "sauce_froide",
    "tortilla": "enveloppe", "tortilla_mais_certifiee": "enveloppe",
}


# Synonymes de texture ramenés à des axes communs : floconneux /
# filandreux / fibreux décrivent la même sensation en bouche, les
# comparer comme des dimensions étrangères sous-estimerait thon ->
# poulet émincé, le substitut canonique en salade.
GROUPES_TEXTURE = {
    "fibreux": {"fibreux", "floconneux", "filandreux"},
    "tendre_fondant": {"tendre", "fondant", "moelleux"},
    "onctueux_gras": {"onctueux", "gras"},
    "souple_enveloppant": {"souple", "enveloppant"},
    "croustillant": {"croustillant", "feuillete"},
}


def _vecteur_canonique(vecteur: dict) -> dict:
    out, utilises = {}, set()
    for axe, synonymes in GROUPES_TEXTURE.items():
        presents = [vecteur[s] for s in synonymes if s in vecteur]
        if presents:
            out[axe] = max(presents)
            utilises |= synonymes
    for cle, valeur in vecteur.items():
        if cle not in utilises:
            out[cle] = valeur
    return out


def similarite_texture(origine: str, substitut: str, table: dict) -> dict:
    """Similarité 0..1 : vecteur de texture (55 %), rôle culinaire
    principal (20 %), forme (15 %), comportement cuisson (10 %).
    Texture inconnue d'un côté = score bas et dit comme tel."""
    va = _vecteur_canonique(TEXTURES[origine]) if origine in TEXTURES else None
    vb = _vecteur_canonique(TEXTURES[substitut]) if substitut in TEXTURES else None
    if not va or not vb:
        return {"score": 0.40, "texture_connue": False,
                "raisons": ["texture inconnue : proximité non prouvée"]}
    cles = set(va) | set(vb)
    produit = sum(va.get(c, 0) * vb.get(c, 0) for c in cles)
    norme = math.sqrt(sum(v * v for v in va.values())) * \
        math.sqrt(sum(v * v for v in vb.values())) or 1.0
    cosinus = produit / norme
    score, raisons = 0.55 * cosinus, [f"textures proches ({cosinus:.2f})"]
    a, b = table.get(origine), table.get(substitut)
    if a and b and a.roles and b.roles and a.roles[0] == b.roles[0]:
        score += 0.20
        raisons.append("même rôle culinaire")
    elif a and b and set(a.roles) & set(b.roles):
        score += 0.12
        raisons.append("rôle culinaire proche")
    if FORMES.get(origine) and FORMES.get(origine) == FORMES.get(substitut):
        score += 0.15
        raisons.append("même forme")
    if CUISSON.get(origine) and CUISSON.get(origine) == CUISSON.get(substitut):
        score += 0.10
        raisons.append("même comportement à la cuisson")
    return {"score": round(min(score, 1.0), 3), "texture_connue": True,
            "raisons": raisons}


# ---------------------------------------------------- prédiction dégoûts
@dataclass
class Observation:
    ingredients: set
    verdict: str                    # "aime" | "rejette"
    poids: float = 1.0
    source: str = "swipe"           # swipe | cuisson | explicite | retour


class PredicteurDegouts:
    """Prédit, avant swipe, les ingrédients probablement détestés.

    Attribution différentielle : un ingrédient présent dans presque
    tous les rejets et presque aucun plat aimé est suspect ; un
    ingrédient présent des deux côtés (salade, tomate…) ne l'est pas,
    même s'il a souvent été swipé à gauche avec le vrai coupable.
    Beta(1,1) lisse les petits échantillons ; la confiance monte avec
    le nombre de preuves et leur séparation d'avec le taux de base.
    """

    def __init__(self):
        self.observations: list[Observation] = []
        self.explicites: dict[str, str] = {}    # nom -> aime | aime_pas
        self.corrections: set = set()           # « non, je l'aime » : bloque

    def observer(self, ingredients, verdict: str, poids: float = 1.0,
                 source: str = "swipe"):
        self.observations.append(Observation(set(ingredients), verdict,
                                             poids, source))

    def declarer(self, nom: str, verdict: str):
        """« J'aime X » / « Je n'aime pas X » explicite (pas « jamais »,
        qui reste un filtre dur séparé dans le profil)."""
        self.explicites[nom] = verdict
        if verdict == "aime":
            self.corrections.add(nom)

    def corriger(self, nom: str):
        """L'utilisateur infirme la prédiction : on ne reconstituera
        plus jamais cet ingrédient pour goût sans nouveau signal fort."""
        self.corrections.add(nom)
        self.explicites[nom] = "aime"

    def predire(self, nom: str, profil: Profil | None = None) -> dict:
        if nom in self.corrections or self.explicites.get(nom) == "aime":
            return {"ingredient": nom, "probabilite": 0.05, "confiance": 0.95,
                    "preuves": 0.0, "source": "explicite_aime",
                    "raison": f"tu m'as dit que tu aimes {nom}"}
        if self.explicites.get(nom) == "aime_pas":
            return {"ingredient": nom, "probabilite": 0.90, "confiance": 0.90,
                    "preuves": 3.0, "source": "explicite_aime_pas",
                    "raison": f"tu m'as dit que tu n'aimes pas {nom}"}
        rejet_avec = aime_avec = rejet_sans = aime_sans = 0.0
        for obs in self.observations:
            if nom in obs.ingredients:
                if obs.verdict == "rejette":
                    rejet_avec += obs.poids
                else:
                    aime_avec += obs.poids
            else:
                if obs.verdict == "rejette":
                    rejet_sans += obs.poids
                else:
                    aime_sans += obs.poids
        preuves = rejet_avec + aime_avec
        prob_avec = (1.0 + rejet_avec) / (2.0 + preuves)
        prob_sans = (1.0 + rejet_sans) / (2.0 + rejet_sans + aime_sans)
        separation = prob_avec - prob_sans
        probabilite, source = prob_avec, "historique"
        # Le profil appris v1 affine, sans écraser l'historique différentiel.
        if profil is not None and f"ing:{nom}" in profil.gouts:
            somme, n = profil.gouts[f"ing:{nom}"]
            if n > 0:
                brut = somme / n
                prob_profil = 1.0 / (1.0 + math.exp(1.8 * brut * n / (n + 2.0)))
                if preuves >= 2:
                    probabilite = 0.7 * prob_avec + 0.3 * prob_profil
                else:
                    probabilite = 0.4 * prob_avec + 0.6 * prob_profil
                    source = "profil_appris"
        confiance = preuves / (preuves + 3.0)
        confiance *= 0.6 + 0.4 * min(1.0, abs(separation) * 2.0)
        if preuves < 2:
            confiance = min(confiance, 0.35)   # un swipe ne condamne rien
        raison = (f"rejeté {rejet_avec:.0f} fois avec {nom}, "
                  f"aimé {aime_avec:.0f} fois avec"
                  if preuves else f"pas encore de preuve sur {nom}")
        return {"ingredient": nom,
                "probabilite": round(probabilite, 3),
                "confiance": round(confiance, 3),
                "preuves": round(preuves, 1), "source": source,
                "separation": round(separation, 3), "raison": raison}

    def assez_sur(self, prediction: dict) -> bool:
        return (prediction["probabilite"] >= SEUIL_PROBABILITE
                and prediction["confiance"] >= SEUIL_CONFIANCE)


# --------------------------------------------------------- table démo v4
def table_demo_v4() -> dict:
    """Table v3 + aliments des exemples goût/texture. Ordres de
    grandeur démo, vraie table = 448 aliments PR #4."""
    table = table_demo()
    def A(nom, roles, certains=(), possibles=(), traces=(), kcal=120,
          proteines=10, prix=6.0, **kw):
        return Aliment(nom, list(roles), set(certains), set(possibles),
                       set(traces), nutrition_100g={"kcal": kcal,
                       "proteines_g": proteines}, prix_eur_kg=prix, **kw)
    for aliment in [
        A("thon", ["proteine_mer", "proteine_salade"], certains=["poissons"],
          possibles=["mollusques"], kcal=130, proteines=26, prix=14.0,
          viande=True, produit_animal=True),
        A("poulet_emince", ["volaille", "proteine_salade"], kcal=165,
          proteines=31, prix=10.0, viande=True, produit_animal=True),
        A("dinde_emincee", ["volaille", "proteine_salade"], kcal=150,
          proteines=29, prix=10.5, viande=True, produit_animal=True),
        A("aubergine", ["legume"], kcal=25, proteines=1, prix=3.0),
        A("fromage", ["fromage"], certains=["lait"], kcal=380,
          proteines=24, prix=13.0, produit_animal=True),
    ]:
        table[aliment.nom] = aliment
    return table


# ------------------------------------------------------ reconstitution
def _candidats_texture(nom: str, table: dict, membres: list,
                       predicteurs: dict) -> list:
    """Substituts de goût : rôle compatible, texture préservée,
    eux-mêmes pas probablement détestés, jamais un « jamais »."""
    origine = table.get(nom)
    jamais = set().union(*(m.profil.jamais for m in membres if m.present)) \
        if membres else set()
    out = []
    for candidat in table.values():
        if candidat.nom == nom or candidat.nom in jamais:
            continue
        roles_communs = set(origine.roles) & set(candidat.roles) if origine else set()
        proteines = origine and candidat.roles and \
            origine.roles[0].startswith("proteine") and \
            candidat.roles[0].startswith("proteine")
        if not roles_communs and not proteines:
            continue
        sim = similarite_texture(nom, candidat.nom, table)
        if sim["score"] < SEUIL_TEXTURE:
            continue
        # ne pas remplacer un dégoût par un autre dégoût probable
        def _prob_sub(membre):
            pred = predicteurs[membre.nom].predire(candidat.nom, membre.profil)
            # probabilité a priori 0,5 sans aucune preuve != dégoût probable
            if pred["preuves"] == 0 and pred["source"] == "historique":
                return 0.40
            return pred["probabilite"]
        prob_sub = max((_prob_sub(m) for m in membres
                        if m.present and m.nom in predicteurs), default=0.0)
        if prob_sub >= SEUIL_PROB_SUBSTITUT:
            continue
        out.append((candidat.nom, sim, prob_sub))
    return sorted(out, key=lambda x: -x[1]["score"])


def _conflit_foyer(nom: str, membres: list, predicteurs: dict) -> str | None:
    """Un membre présent aime fort ce qu'un autre déteste : on ne
    reconstitue pas en silence pour tout le foyer."""
    for m in membres:
        if not m.present:
            continue
        pred = predicteurs.get(m.nom)
        if pred and pred.explicites.get(nom) == "aime":
            return f"{m.nom} aime {nom} (explicite)"
        aff, conf = m.profil.affinite(f"ing:{nom}")
        if aff >= 0.25 and conf >= 0.4:
            return f"{m.nom} aime {nom}"
    return None


def preparer_carte(recette: Recette, table: dict, membres: list,
                   predicteurs: dict, contexte: Contexte | None = None) -> dict:
    """Prépare la carte swipe : déjà compatible, déjà reconstituée si
    la prédiction est sûre et la texture préservée, originale sinon."""
    contexte = contexte or Contexte()
    base = {"plat_origine": recette.titre,
            "avertissement_etiquette": AVERTISSEMENT_ETIQUETTE}

    # 1) sécurité : v3 décide, le goût ne négocie pas
    if violations(recette, table, membres):
        resultat = adapter(recette, table, membres, contexte)
        if resultat["statut"] == "aucun_substitut_sur":
            return {**base, "statut": "bloquee_sante", "plat_affiche": None,
                    "changements": {}, "predictions": [],
                    "message_daily": resultat["message_daily"],
                    "bilan": resultat["bilan"],
                    "avertissements": resultat["avertissements"],
                    "violations": resultat["violations_initiales"]}
        textures = [similarite_texture(r, s, table)["score"]
                    for r, s in resultat["changements"].items()
                    if s != "retiré"]
        texture_min = min(textures) if textures else None
        if texture_min is not None and texture_min < SEUIL_TEXTURE:
            # La v3 raisonne par rôle strict (thon -> autre poisson) ;
            # avant swipe, on cherche aussi un substitut qui garde la
            # texture hors rôle strict (thon -> volaille émincée en
            # salade), toujours repassé au filtre dur complet.
            fautifs = sorted(_fautifs(recette, table, membres))
            options = {}
            for nom in fautifs:
                choix = [(c, sim) for c, sim, _p in
                         _candidats_texture(nom, table, membres,
                                            predicteurs)[:5]]
                if nom in recette.retirables:
                    choix.append((None, {"score": 0.85,
                                         "texture_connue": True,
                                         "raisons": ["retrait garniture"]}))
                options[nom] = choix
            meilleure = None
            if fautifs and all(options[n] for n in fautifs):
                for combo in itertools.product(*(options[n] for n in fautifs)):
                    changements = {n: c for n, (c, _sim)
                                   in zip(fautifs, combo)}
                    ingredients = {}
                    for nom, grammes in recette.ingredients.items():
                        cible = changements.get(nom, nom)
                        if cible is None:
                            continue
                        ingredients[cible] = ingredients.get(cible, 0) + grammes
                    candidate = Recette(recette.id + "-preswipe",
                                        recette.titre, ingredients,
                                        recette.etapes, recette.tags,
                                        recette.equipements,
                                        recette.temps_min,
                                        recette.retirables)
                    if violations(candidate, table, membres):
                        continue
                    tmin = min(sim["score"] for _c, sim in combo)
                    if meilleure is None or tmin > meilleure[0]:
                        meilleure = (tmin, changements, candidate)
            if meilleure is not None:
                texture_min, changements, candidate = meilleure
                titre = recette.titre
                for retire, substitut in changements.items():
                    if substitut and retire in titre:
                        titre = titre.replace(
                            retire, substitut.replace("_", " "))
                morceaux = [f"{s_} à la place de {r}" if s_ else f"sans {r}"
                            for r, s_ in changements.items()]
                return {**base, "statut": "reconstituee_sante",
                        "plat_affiche": titre + " (version adaptée)",
                        "ingredients_affiches": dict(candidate.ingredients),
                        "changements": {k: (v or "retiré")
                                        for k, v in changements.items()},
                        "predictions": [], "texture_min": texture_min,
                        "message_daily": (
                            f"Je te propose {titre}, adapté pour toi : "
                            f"{', '.join(morceaux)}, même texture. "
                            + AVERTISSEMENT_ETIQUETTE),
                        "bilan": recalculer(candidate, table, contexte),
                        "avertissements": avertissements(candidate, table,
                                                         membres),
                        "etapes": _etapes_adaptees(recette, changements),
                        "violations": []}
        statut = "reconstituee_sante"
        message = resultat["message_daily"]
        if texture_min is not None and texture_min < 0.55:
            # Adaptation sûre mais dénaturée (ex. saumon -> moules pour
            # une allergie poissons) : hors deck swipe, on propose
            # autre chose. Accessible en recherche/fiche avec
            # avertissement, jamais poussée comme si c'était le plat.
            return {**base, "statut": "a_eviter_sans_reconstitution",
                    "plat_affiche": None,
                    "changements": resultat["changements"],
                    "predictions": [], "texture_min": texture_min,
                    "message_daily": (
                        f"Je ne te montre pas {recette.titre} au swipe : "
                        f"la seule adaptation sûre changerait trop la "
                        f"texture du plat. Je te propose autre chose."),
                    "bilan": resultat["bilan"],
                    "avertissements": resultat["avertissements"],
                    "violations": []}
        return {**base, "statut": statut,
                "plat_affiche": resultat["plat_final"],
                "ingredients_affiches": None,   # détail dans le bilan v3
                "changements": resultat["changements"],
                "predictions": [], "texture_min": texture_min,
                "message_daily": message, "bilan": resultat["bilan"],
                "avertissements": resultat["avertissements"],
                "etapes": resultat["etapes"], "violations": []}

    # 2) prédiction des dégoûts, membre présent le plus concerné
    masse = sum(recette.ingredients.values()) or 1.0
    predictions = []
    for nom, grammes in recette.ingredients.items():
        pire = None
        for m in membres:
            if not m.present or m.nom not in predicteurs:
                continue
            pred = predicteurs[m.nom].predire(nom, m.profil)
            pred = {**pred, "membre": m.nom, "part": round(grammes / masse, 3)}
            if pire is None or pred["probabilite"] > pire["probabilite"]:
                pire = pred
        if pire:
            predictions.append(pire)
    suspects = [p for p in predictions
                if p["probabilite"] >= SEUIL_PROBABILITE
                and p["confiance"] >= SEUIL_CONFIANCE]
    incertains = [p for p in predictions
                  if p["probabilite"] >= SEUIL_INCERTAIN and p not in suspects]

    def originale(statut, message):
        return {**base, "statut": statut, "plat_affiche": recette.titre,
                "ingredients_affiches": dict(recette.ingredients),
                "changements": {}, "predictions": predictions,
                "incertains": incertains, "texture_min": 1.0,
                "message_daily": message,
                "bilan": recalculer(recette, table, contexte),
                "avertissements": avertissements(recette, table, membres),
                "etapes": recette.etapes, "violations": []}

    if not suspects:
        if incertains:
            noms = ", ".join(p["ingredient"] for p in incertains)
            return originale(
                "originale_incertaine",
                f"Je te montre {recette.titre} tel quel : je ne suis pas "
                f"encore sûr pour {noms}, ton swipe me le dira.")
        return originale("originale", f"Je te propose {recette.titre}.")

    # conflit foyer : quelqu'un aime ce qu'un autre déteste
    for suspect in suspects:
        conflit = _conflit_foyer(suspect["ingredient"], membres, predicteurs)
        # le membre qui déteste ne compte pas comme conflit avec lui-même
        if conflit and not conflit.startswith(suspect["membre"] + " "):
            return originale(
                "originale_conflit_foyer",
                f"Je garde {recette.titre} tel quel : {conflit}, et "
                f"{suspect['membre']} aime moins "
                f"{suspect['ingredient']}. À vous de trancher au swipe.")

    # 3) reconstitution goût : texture préservée ou rien
    options = {}
    for suspect in suspects:
        nom = suspect["ingredient"]
        candidats = _candidats_texture(nom, table, membres, predicteurs)
        choix = [(c, sim) for c, sim, _ in candidats[:5]]
        if nom in recette.retirables and suspect["part"] <= PART_MAX_RETRAIT:
            choix.append((None, {"score": round(1.0 - suspect["part"], 3),
                                 "texture_connue": True,
                                 "raisons": ["garniture retirée, texture du plat gardée"]}))
        options[nom] = choix

    meilleure = None
    noms_suspects = [s["ingredient"] for s in suspects]
    for combo in itertools.product(*(options[n] for n in noms_suspects)) \
            if all(options[n] for n in noms_suspects) else []:
        changements = {n: c for n, (c, _sim) in zip(noms_suspects, combo)}
        ingredients = {}
        for nom, grammes in recette.ingredients.items():
            cible = changements.get(nom, nom)
            if cible is None:
                continue
            ingredients[cible] = ingredients.get(cible, 0) + grammes
        reconstituee = Recette(recette.id + "-preswipe", recette.titre,
                               ingredients, recette.etapes, recette.tags,
                               recette.equipements, recette.temps_min,
                               recette.retirables)
        if violations(reconstituee, table, membres):
            continue                    # la reconstitution reste sûre
        bilan = recalculer(reconstituee, table, contexte)
        if contexte.budget_strict and contexte.budget_max_portion is not None:
            if bilan["prix_eur_portion"] is None or \
                    bilan["prix_eur_portion"] > contexte.budget_max_portion:
                continue
        texture_min = min(sim["score"] for _c, sim in combo)
        score = texture_min * 2.0
        pourquoi = []
        for (candidat, sim), suspect in zip(combo, suspects):
            pourquoi.append(
                f"{suspect['ingredient']} probablement détesté par "
                f"{suspect['membre']} (p={suspect['probabilite']:.2f}, "
                f"confiance {suspect['confiance']:.2f})")
            if candidat:
                score += 0.8 if contexte.frigo.get(candidat, 0) > 0 else 0.0
                score += sum(m.profil.affinite(f"ing:{candidat}")[0]
                             for m in membres if m.present)
                pourquoi.append(
                    f"{candidat} garde la texture de {suspect['ingredient']} "
                    f"({sim['score']:.2f} : {', '.join(sim['raisons'])})")
        if meilleure is None or score > meilleure[0]:
            meilleure = (score, changements, reconstituee, bilan,
                         texture_min, pourquoi)

    if meilleure is None:
        explicite = any(s["source"] == "explicite_aime_pas" for s in suspects)
        noms = ", ".join(noms_suspects)
        if explicite:
            # dégoût déclaré + texture non préservable : ne pas montrer
            # un plat dénaturé, proposer autre chose
            return {**base, "statut": "a_eviter_sans_reconstitution",
                    "plat_affiche": None, "changements": {},
                    "predictions": predictions, "incertains": incertains,
                    "message_daily": (
                        f"Je ne te montre pas {recette.titre} : tu n'aimes "
                        f"pas {noms}, et je n'ai pas de substitut qui garde "
                        f"la texture du plat. Je te propose autre chose."),
                    "bilan": recalculer(recette, table, contexte),
                    "avertissements": avertissements(recette, table, membres),
                    "violations": []}
        return originale(
            "originale_texture_non_preservable",
            f"Je te montre {recette.titre} tel quel : je crois que tu "
            f"aimes moins {noms}, mais aucun substitut ne garde la "
            f"texture du plat, je ne veux pas le dénaturer.")

    _score, changements, reconstituee, bilan, texture_min, pourquoi = meilleure
    titre = recette.titre
    for retire, substitut in changements.items():
        if substitut and retire in titre:
            titre = titre.replace(retire, substitut.replace("_", " "))
    morceaux = [f"{s} à la place de {r}" if s else f"sans {r}"
                for r, s in changements.items()]
    message = (f"J'ai cru comprendre que tu aimes moins "
               f"{', '.join(noms_suspects)}, alors je te propose "
               f"{titre} déjà reconstitué pour toi : "
               f"{', '.join(morceaux)}, même texture. "
               f"Si je me trompe, dis-le-moi, je remets l'original.")
    return {**base, "statut": "reconstituee_gout", "plat_affiche": titre,
            "badge": "Reconstituée pour toi",
            "actions": ["voir_original", "cest_juste", "pas_vrai"],
            "ingredients_affiches": dict(reconstituee.ingredients),
            "changements": {k: (v or "retiré") for k, v in changements.items()},
            "predictions": predictions, "incertains": incertains,
            "texture_min": texture_min, "pourquoi": pourquoi,
            "message_daily": message, "bilan": bilan,
            "avertissements": avertissements(reconstituee, table, membres),
            "etapes": _etapes_adaptees(recette, changements),
            "violations": []}


def preparer_deck(recettes: list, table: dict, membres: list,
                  predicteurs: dict, contexte: Contexte | None = None) -> dict:
    """Tout le deck passe par la reconstitution avant swipe. Les cartes
    bloquées / à éviter sortent du deck avec leur raison, jamais en
    silence."""
    cartes = [preparer_carte(r, table, membres, predicteurs, contexte)
              for r in recettes]
    deck = [c for c in cartes if c["plat_affiche"] is not None]
    hors_deck = [c for c in cartes if c["plat_affiche"] is None]
    stats = {}
    for c in cartes:
        stats[c["statut"]] = stats.get(c["statut"], 0) + 1
    return {"deck": deck, "hors_deck": hors_deck, "stats": stats}


# ------------------------------------------- retour : confirmer/infirmer
def enregistrer_retour(carte: dict, verdict: str, predicteur: PredicteurDegouts,
                       profil: Profil | None = None) -> dict:
    """Le swipe (ou le bouton) confirme ou infirme la prédiction.
    verdict : swipe_droite | swipe_gauche | cest_juste | pas_vrai |
    voir_original. Aucun retour ne crée un « jamais » tout seul."""
    changements = carte.get("changements", {})
    journal = {"verdict": verdict, "statut_carte": carte["statut"],
               "effets": []}
    if verdict == "cest_juste":
        for retire, substitut in changements.items():
            predicteur.observer({retire}, "rejette", poids=2.0,
                               source="retour")
            journal["effets"].append(f"prédiction {retire} confirmée par l'utilisateur")
            if substitut != "retiré" and profil is not None:
                profil.apprendre_ingredient(substitut, "ingredient_aime")
    elif verdict == "pas_vrai":
        for retire in changements:
            predicteur.corriger(retire)
            journal["effets"].append(
                f"prédiction {retire} infirmée : plus de reconstitution goût")
            if profil is not None:
                profil.apprendre_ingredient(retire, "ingredient_aime")
    elif verdict == "swipe_droite" and carte["statut"] == "reconstituee_gout":
        # confirmation faible : aimer la version adaptée ne prouve pas
        # détester l'original, mais va dans le sens de la prédiction
        for retire, substitut in changements.items():
            predicteur.observer({retire}, "rejette", poids=0.6, source="retour")
            journal["effets"].append(f"confirmation faible pour {retire}")
            if substitut != "retiré":
                predicteur.observer({substitut}, "aime", poids=1.0, source="retour")
                if profil is not None:
                    profil._nourrir(f"ing:{retire}", -0.8)
                    profil._nourrir(f"ing:{substitut}", 0.8)
    elif verdict == "swipe_gauche" and carte["statut"] == "reconstituee_gout":
        # ambigu : substitut, type de plat, autre ingrédient… on baisse
        # la confiance sans accuser l'ingrédient d'origine à tort
        for retire, substitut in changements.items():
            predicteur.observer({retire}, "aime", poids=0.3, source="retour")
            journal["effets"].append(
                f"rejet ambigu de la version reconstituée : confiance "
                f"{retire} légèrement baissée")
            if substitut != "retiré":
                predicteur.observer({substitut}, "rejette", poids=0.5,
                                    source="retour")
    elif verdict in ("swipe_droite", "swipe_gauche"):
        ingredients = set(carte.get("ingredients_affiches") or {})
        poids = 1.0
        if carte["statut"] == "originale_incertaine" and verdict == "swipe_droite":
            poids = 2.0     # infirmation nette d'un suspect incertain
            journal["effets"].append("suspect incertain infirmé par le swipe droite")
        predicteur.observer(ingredients,
                            "aime" if verdict == "swipe_droite" else "rejette",
                            poids=poids)
        journal["effets"].append(f"observation {verdict} enregistrée")
    elif verdict == "voir_original":
        journal["effets"].append("original demandé : aucun apprentissage, "
                                 "la prédiction reste à confirmer")
    return journal


# ------------------------------------------------------------- simulation
def _historique_demo() -> PredicteurDegouts:
    """Historique synthétique : thon rejeté dans des plats variés,
    poulet/champignons aimés, salade/tomate des deux côtés."""
    pred = PredicteurDegouts()
    for ingredients in ({"thon", "salade", "tomate"}, {"thon", "riz", "oignon"},
                        {"thon", "tortilla", "salade"}, {"thon", "pommes_terre"},
                        {"thon", "tomate", "oignon"}):
        pred.observer(ingredients, "rejette")
    for ingredients in ({"poulet", "salade", "tomate"}, {"poulet", "riz"},
                        {"champignons", "creme"}, {"poulet", "champignons"},
                        {"salade", "tomate", "courgette"}):
        pred.observer(ingredients, "aime")
    return pred


def simuler_preswipe() -> dict:
    """Utilisateur synthétique qui déteste thon et champignons (caché).
    Compare l'acceptation du deck original vs deck reconstitué avant
    swipe, fausses adaptations et violations santé."""
    table = table_demo_v4()
    degouts_caches = {"thon", "champignons"}
    recettes = [
        Recette("s1", "Salade thon crudités",
                {"thon": 100, "salade": 80, "tomate": 100},
                ["Émietter le thon sur la salade"]),
        Recette("s2", "Pâtes poulet crème champignons",
                {"poulet": 120, "creme": 60, "champignons": 80},
                ["Poêler les champignons", "Ajouter poulet et creme"]),
        Recette("s3", "Curry poulet coco",
                {"poulet": 140, "riz": 80, "creme_coco": 80},
                ["Mijoter le poulet"]),
        Recette("s4", "Wrap thon salade",
                {"thon": 90, "tortilla": 60, "salade": 50},
                ["Garnir la tortilla de thon"]),
        Recette("s5", "Omelette champignons fromage",
                {"oeuf": 120, "champignons": 90, "fromage": 50},
                ["Poêler les champignons", "Verser l'oeuf"]),
        Recette("s6", "Salade poulet tomate",
                {"poulet_emince": 100, "salade": 80, "tomate": 100},
                ["Disposer le poulet_emince"]),
    ]
    pred = _historique_demo()
    pred.declarer("champignons", "aime_pas")
    membres = [ContraintesMembre("adulte", Profil())]
    resultat = preparer_deck(recettes, table, membres, {"adulte": pred},
                             Contexte(nb_personnes=2))

    def accepte(ingredients):
        return not (set(ingredients) & degouts_caches)

    avant = sum(accepte(r.ingredients) for r in recettes)
    apres = sum(accepte(c["ingredients_affiches"] or {})
                for c in resultat["deck"])
    fausses = sum(1 for c in resultat["deck"]
                  for retire in c["changements"]
                  if retire not in degouts_caches)
    textures = [c["texture_min"] for c in resultat["deck"]
                if c["statut"] == "reconstituee_gout"]
    return {"cartes": len(recettes),
            "acceptees_avant": avant, "acceptees_apres": apres,
            "fausses_adaptations": fausses,
            "texture_min_reconstituees": min(textures) if textures else None,
            "violations": sum(len(c["violations"]) for c in resultat["deck"]),
            "stats": resultat["stats"],
            "deck": [(c["plat_affiche"], c["statut"], c["changements"])
                     for c in resultat["deck"]]}


def demo():
    table = table_demo_v4()
    pred = _historique_demo()
    print("Prédiction thon      :", pred.predire("thon"))
    print("Prédiction salade    :", pred.predire("salade"))
    print("Prédiction tomate    :", pred.predire("tomate"))
    print("Texture thon->poulet émincé :",
          similarite_texture("thon", "poulet_emince", table))
    print("Texture saumon->champignons :",
          similarite_texture("saumon", "champignons", table))
    simulation = simuler_preswipe()
    print("\nSimulation :", {k: v for k, v in simulation.items() if k != "deck"})
    for plat, statut, changements in simulation["deck"]:
        print(f"  {statut:28s} {plat}  {changements}")


if __name__ == "__main__":
    demo()
