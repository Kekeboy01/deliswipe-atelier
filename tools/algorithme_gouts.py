#!/usr/bin/env python3
"""Algorithme de goûts DeliSwipe — prototype (stdlib seule).

But : identifier les plats que la personne souhaite, et les aliments
qu'elle aime ou n'aime pas, à partir de ses swipes.

Principe en 3 couches, jamais mélangées :
1. FILTRE DUR (exclut) : allergies (certain / possible / traces selon
   niveau), ingrédient « jamais », régime. Fail-closed.
2. GOÛT APPRIS (score) : chaque swipe nourrit un profil pondéré
   ingrédients + tags + cuisine + type de plat + texture. Un swipe
   gauche sur un plat n'est PAS un rejet de chaque ingrédient : le
   signal négatif est faible et réparti. Seul un « je n'aime pas X »
   explicite est fort, et « jamais X » est un filtre dur.
3. CONTEXTE SESSION (score seulement) : envie du moment, temps,
   restes… n'exclut jamais, ne s'apprend pas comme un goût durable.

Score explicable : chaque point a une raison lisible pour Daily.
Confiance : lissage bayésien — un seul swipe ne verrouille rien,
le profil se précise avec le nombre de signaux. Décroissance douce :
les goûts récents comptent un peu plus que les anciens.

Rien ici ne touche à la production : prototype à relire par Claude,
puis feu vert Jérémy.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

# ---------------------------------------------------------------- poids
# Force de chaque type de signal (avant répartition sur les ingrédients)
POIDS_SIGNAL = {
    "swipe_droite": 1.0,      # j'aime ce plat
    "swipe_gauche": -0.55,    # pas ce plat (faible : pas forcément les ingrédients)
    "super_like": 1.8,        # favori
    "cuisine_note_bien": 1.6,  # cuisiné + smiley content : signal le plus fiable
    "cuisine_note_mal": -1.2,  # cuisiné + smiley mécontent
    "ingredient_aime": 2.2,   # explicite « j'aime X »
    "ingredient_aime_pas": -2.2,  # explicite « je n'aime pas X » (fort, pas dur)
    # "ingredient_jamais" -> filtre dur, pas un poids
    "skip": 0.0,              # passer sans avis n'apprend rien
}
# Répartition d'un signal plat : ingrédients centraux d'abord
PART_INGREDIENTS = 0.62
PART_TAGS = 0.23
PART_CUISINE_TYPE = 0.15
# Lissage : en dessous de ~4 signaux sur un élément, on reste prudent
LISSAGE = 4.0
# Décroissance : demi-vie des signaux en jours
DEMI_VIE_JOURS = 120.0
# Exploration : bonus nouveauté (décroît quand le profil est riche)
BONUS_NOUVEAUTE = 0.35
# Diversité semaine : pénalité si même protéine/cuisine déjà choisie
PENALITE_REPETITION = 0.8


@dataclass
class Plat:
    id: str
    titre: str
    ingredients: dict  # nom -> part de masse 0..1 (central = grosse part)
    tags: list = field(default_factory=list)        # cremeux, rapide, enfants…
    cuisine: str = ""
    type_plat: str = ""                              # pates, soupe, curry…
    allergenes_certains: list = field(default_factory=list)
    allergenes_possibles: list = field(default_factory=list)
    allergenes_traces: list = field(default_factory=list)
    regimes_ok: list = field(default_factory=list)   # vegetarien, vegan…


@dataclass
class Profil:
    # goûts appris : élément -> [somme pondérée, nombre de signaux]
    gouts: dict = field(default_factory=dict)
    jamais: set = field(default_factory=set)          # filtre dur ingrédients
    allergies: dict = field(default_factory=dict)     # allergène -> niveau strict|intermediaire|souple
    regime: str = ""                                  # "" | vegetarien | vegan
    plats_vus: set = field(default_factory=set)
    nb_signaux: int = 0

    # ---------------------------------------------------------- apprentissage
    def _nourrir(self, element: str, valeur: float, age_jours: float = 0.0):
        decay = 0.5 ** (age_jours / DEMI_VIE_JOURS)
        somme, n = self.gouts.get(element, (0.0, 0.0))
        self.gouts[element] = (somme + valeur * decay, n + decay)

    def apprendre_plat(self, plat: Plat, signal: str, age_jours: float = 0.0):
        """Un swipe (ou une note après cuisson) sur un plat entier."""
        poids = POIDS_SIGNAL[signal]
        self.plats_vus.add(plat.id)
        if poids == 0:
            return
        self.nb_signaux += 1
        masse_totale = sum(plat.ingredients.values()) or 1.0
        for nom, part in plat.ingredients.items():
            # ingrédient central (grosse part) = signal plus fort
            centralite = 0.35 + 0.65 * (part / masse_totale) * len(plat.ingredients) / 2
            self._nourrir(f"ing:{nom}", poids * PART_INGREDIENTS * min(centralite, 1.4), age_jours)
        for tag in plat.tags:
            self._nourrir(f"tag:{tag}", poids * PART_TAGS / max(len(plat.tags), 1) * 3, age_jours)
        if plat.cuisine:
            self._nourrir(f"cuisine:{plat.cuisine}", poids * PART_CUISINE_TYPE, age_jours)
        if plat.type_plat:
            self._nourrir(f"type:{plat.type_plat}", poids * PART_CUISINE_TYPE, age_jours)

    def apprendre_ingredient(self, nom: str, signal: str):
        """Signal explicite sur un aliment : aime / aime_pas / jamais."""
        if signal == "ingredient_jamais":
            self.jamais.add(nom)
            return
        self.nb_signaux += 1
        self._nourrir(f"ing:{nom}", POIDS_SIGNAL[signal])

    # ---------------------------------------------------------- lecture du goût
    def affinite(self, element: str) -> tuple[float, float]:
        """(affinité -1..1 lissée, confiance 0..1)."""
        somme, n = self.gouts.get(element, (0.0, 0.0))
        if n == 0:
            return 0.0, 0.0
        brut = somme / n
        confiance = n / (n + LISSAGE)
        return math.tanh(brut) * confiance, confiance

    def aliments_aimes(self, seuil: float = 0.12) -> list:
        out = []
        for el in self.gouts:
            if el.startswith("ing:"):
                aff, conf = self.affinite(el)
                if aff >= seuil:
                    out.append((el[4:], round(aff, 2), round(conf, 2)))
        return sorted(out, key=lambda x: -x[1])

    def aliments_aime_pas(self, seuil: float = -0.12) -> list:
        out = []
        for el in self.gouts:
            if el.startswith("ing:"):
                aff, conf = self.affinite(el)
                if aff <= seuil:
                    out.append((el[4:], round(aff, 2), round(conf, 2)))
        return sorted(out, key=lambda x: x[1])

    # ---------------------------------------------------------- filtre dur
    def exclusion(self, plat: Plat) -> str | None:
        """Raison d'exclusion dure, ou None. Fail-closed santé."""
        for nom in plat.ingredients:
            if nom in self.jamais:
                return f"ingrédient « jamais » : {nom}"
        for allergene, niveau in self.allergies.items():
            if allergene in plat.allergenes_certains:
                return f"allergène certain : {allergene}"
            if niveau in ("strict", "intermediaire") and allergene in plat.allergenes_possibles:
                return f"possiblement présent : {allergene} (niveau {niveau})"
            if niveau == "strict" and allergene in plat.allergenes_traces:
                return f"traces possibles : {allergene} (niveau strict)"
        if self.regime and self.regime not in plat.regimes_ok:
            return f"régime {self.regime} non respecté"
        return None

    # ---------------------------------------------------------- score explicable
    def scorer(self, plat: Plat, contexte: dict | None = None,
               deja_choisis: list | None = None) -> dict:
        raison_excl = self.exclusion(plat)
        if raison_excl:
            return {"plat": plat.titre, "score": None, "exclu": raison_excl, "pourquoi": []}
        contexte = contexte or {}
        deja_choisis = deja_choisis or []
        score, pourquoi = 0.0, []

        masse_totale = sum(plat.ingredients.values()) or 1.0
        for nom, part in plat.ingredients.items():
            aff, conf = self.affinite(f"ing:{nom}")
            if aff:
                points = aff * 6.0 * (0.4 + part / masse_totale)
                score += points
                if abs(points) >= 0.25:
                    pourquoi.append(f"{'tu aimes' if points > 0 else 'tu aimes moins'} {nom} ({points:+.1f})")
        for tag in plat.tags:
            aff, _ = self.affinite(f"tag:{tag}")
            if aff:
                points = aff * 2.5
                score += points
                if abs(points) >= 0.25:
                    pourquoi.append(f"tu aimes les plats {tag} ({points:+.1f})" if points > 0
                                    else f"tu évites les plats {tag} ({points:+.1f})")
        for cle, libelle in ((f"cuisine:{plat.cuisine}", f"cuisine {plat.cuisine}"),
                             (f"type:{plat.type_plat}", f"plat {plat.type_plat}")):
            if cle.split(":")[1]:
                aff, _ = self.affinite(cle)
                if aff:
                    points = aff * 2.0
                    score += points
                    if abs(points) >= 0.25:
                        pourquoi.append(f"{libelle} ({points:+.1f})")

        # contexte session : score seulement, jamais appris, jamais excluant
        for envie, bonus in contexte.items():
            if envie in plat.tags:
                score += bonus
                pourquoi.append(f"envie du moment : {envie} ({bonus:+.1f})")

        # exploration : proposer parfois du nouveau, surtout profil jeune
        if plat.id not in self.plats_vus:
            bonus = BONUS_NOUVEAUTE * max(0.0, 1.0 - self.nb_signaux / 60.0)
            if bonus > 0.05:
                score += bonus
                pourquoi.append(f"nouveauté à découvrir ({bonus:+.1f})")

        # diversité semaine : pas 4 fois la même protéine/cuisine
        for autre in deja_choisis:
            communs = set(plat.ingredients) & set(autre.ingredients)
            proteines = [c for c in communs if c in PROTEINES]
            if proteines:
                score -= PENALITE_REPETITION
                pourquoi.append(f"déjà {proteines[0]} cette semaine ({-PENALITE_REPETITION:+.1f})")
            if plat.cuisine and plat.cuisine == autre.cuisine:
                score -= PENALITE_REPETITION / 2
                pourquoi.append(f"déjà cuisine {plat.cuisine} cette semaine ({-PENALITE_REPETITION/2:+.1f})")

        # avertissements allergènes non excluant au niveau choisi
        avertissements = []
        for allergene, niveau in self.allergies.items():
            if allergene in plat.allergenes_possibles and niveau == "souple":
                avertissements.append(f"⚠ possiblement présent : {allergene} — vérifie l'étiquette")
            if allergene in plat.allergenes_traces and niveau != "strict":
                avertissements.append(f"possible présence (traces) : {allergene}")

        return {"plat": plat.titre, "score": round(score, 2), "exclu": None,
                "pourquoi": pourquoi, "avertissements": avertissements}

    def classer(self, plats: list, contexte: dict | None = None,
                deja_choisis: list | None = None) -> dict:
        resultats = [self.scorer(p, contexte, deja_choisis) for p in plats]
        proposes = sorted((r for r in resultats if r["score"] is not None),
                          key=lambda r: -r["score"])
        exclus = [r for r in resultats if r["score"] is None]
        return {"proposes": proposes, "exclus": exclus}


PROTEINES = {"poulet", "boeuf", "porc", "saumon", "thon", "oeuf", "tofu",
             "lentilles", "pois_chiches", "haricots_rouges", "dinde", "crevettes"}


# ------------------------------------------------------------------ démo
def catalogue_demo() -> list:
    return [
        Plat("p1", "Pâtes poulet crème champignons",
             {"pates": .45, "poulet": .3, "creme": .15, "champignons": .1},
             ["cremeux", "reconfort", "rapide"], "italienne", "pates",
             ["gluten", "lait"], [], []),
        Plat("p2", "Curry poulet lait de coco",
             {"poulet": .35, "riz": .4, "lait_coco": .15, "oignon": .1},
             ["cremeux", "releve", "reconfort"], "indienne", "curry",
             [], ["soja"], []),
        Plat("p3", "Salade thon crudités",
             {"thon": .3, "salade": .35, "tomate": .2, "mais": .15},
             ["frais", "leger", "rapide"], "mediterraneenne", "salade",
             ["poisson", "oeuf"], [], []),
        Plat("p4", "Boulettes boeuf sauce tomate frites",
             {"boeuf": .4, "tomate": .3, "pommes_terre": .3},
             ["reconfort", "enfants", "gourmand"], "belge", "mijote",
             ["gluten", "oeuf"], [], []),
        Plat("p5", "Soupe lentilles corail coco",
             {"lentilles": .4, "lait_coco": .2, "carotte": .25, "oignon": .15},
             ["cremeux", "leger", "economique"], "indienne", "soupe",
             [], [], ["gluten", "lupin"], ["vegetarien", "vegan"]),
        Plat("p6", "Wrap poulet César",
             {"tortilla": .3, "poulet": .35, "salade": .2, "yaourt": .15},
             ["rapide", "frais", "street_food"], "americaine", "wrap",
             ["gluten", "lait"], [], []),
        Plat("p7", "Saumon grillé légumes",
             {"saumon": .45, "courgette": .3, "riz": .25},
             ["leger", "frais"], "nordique", "grillade",
             ["poisson"], [], []),
        Plat("p8", "Chili haricots rouges",
             {"haricots_rouges": .4, "tomate": .3, "riz": .3},
             ["releve", "economique", "reconfort"], "mexicaine", "mijote",
             [], [], [], ["vegetarien", "vegan"]),
        Plat("p9", "Omelette champignons fromage",
             {"oeuf": .5, "champignons": .25, "fromage": .25},
             ["rapide", "economique", "cremeux"], "francaise", "omelette",
             ["oeuf", "lait"], [], [], ["vegetarien"]),
        Plat("p10", "Pâtes saumon crème",
             {"pates": .45, "saumon": .3, "creme": .25},
             ["cremeux", "reconfort"], "italienne", "pates",
             ["gluten", "lait", "poisson"], [], []),
    ]


def demo():
    plats = {p.id: p for p in catalogue_demo()}
    profil = Profil(allergies={"gluten": "intermediaire"})
    # Historique de swipe simulé
    profil.apprendre_plat(plats["p1"], "swipe_droite")       # pâtes poulet crème : oui
    profil.apprendre_plat(plats["p4"], "swipe_droite")       # boulettes : oui
    profil.apprendre_plat(plats["p2"], "cuisine_note_bien")  # curry cuisiné, adoré
    profil.apprendre_plat(plats["p3"], "swipe_gauche")       # salade thon : non
    profil.apprendre_plat(plats["p7"], "swipe_gauche")       # saumon grillé : non
    profil.apprendre_ingredient("champignons", "ingredient_aime")
    profil.apprendre_ingredient("thon", "ingredient_aime_pas")
    profil.apprendre_ingredient("crevettes", "ingredient_jamais")

    print("Aliments aimés   :", profil.aliments_aimes())
    print("Aliments évités  :", profil.aliments_aime_pas())
    print("Jamais (dur)     :", sorted(profil.jamais), "| allergies :", profil.allergies)
    print()
    classement = profil.classer(list(plats.values()), contexte={"reconfort": 1.0})
    for r in classement["proposes"]:
        print(f"{r['score']:+6.2f}  {r['plat']}")
        for raison in r["pourquoi"]:
            print(f"         · {raison}")
        for av in r.get("avertissements", []):
            print(f"         ⚠ {av}")
    print("\nExclus (filtre dur) :")
    for r in classement["exclus"]:
        print(f"  ✗ {r['plat']} — {r['exclu']}")


if __name__ == "__main__":
    demo()
