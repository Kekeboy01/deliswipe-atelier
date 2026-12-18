#!/usr/bin/env python3
"""Substitution intégrée au moteur de goûts DeliSwipe — v3 (prototype).

Demande Jérémy (18 déc. 2026, 20 h 41) : « Ajoute la substitution au
moteur ». Étend `algorithme_gouts.py` (v1) et `moteur_gouts_v2.py` (v2)
sans les modifier.

Idée centrale : un plat exclu par le filtre dur (allergie, « jamais »,
régime, grossesse) n'est pas simplement jeté. Le moteur cherche une
**adaptation** — remplacer ou retirer les ingrédients fautifs — puis
**recalcule tout depuis zéro** : union des allergènes, nutrition, prix,
liste de courses, étapes. Si aucune adaptation sûre n'existe, il le dit
franchement : « aucun substitut sûr », jamais une fausse mention
« recette adaptée » (le bug vu au test live du 17-18 déc.).

Règles santé PR #4, inchangées et jamais négociables :
- allergène certain = exclusion ; possible présence = avertissement
  fort, exclusion profil strict/intermédiaire ; traces = pictogramme,
  exclusion seulement en strict ; inconnu = exclusion profil strict ;
- « possiblement présent » obligatoire, étiquette du produit acheté
  prime, DeliSwipe fait attention mais n'est pas infaillible ;
- allergie déclarée hors EU14 (ex. bœuf) = exclusion dure aussi ;
- grossesse : alcool (même « sans alcool » non certifié 0,0 % et sans
  gluten) et cru par nature refusés, cuisson à cœur en avertissement ;
- aucun score de goût ne ressuscite un ingrédient interdit.

Choix du substitut, dans cet ordre :
1. sécurité (filtre dur complet sur le plat recalculé) ;
2. goût appris du foyer (affinité ingrédient, jamais un « jamais ») ;
3. frigo (déjà à la maison = bonus, courses réduites) ;
4. budget (prix recalculé, inconnu affiché « prix inconnu », jamais 0 €,
   budget strict = prix inconnu exclu) ;
5. proximité culinaire (même rôle : protéine, liant, panure, sauce…).

Rien en production, moteur compacté intouché : relecture Claude,
feu vert Jérémy.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

from algorithme_gouts import Profil
from moteur_gouts_v2 import Contexte, Foyer, Membre

# ------------------------------------------------------------ constantes
# Part de masse au-delà de laquelle retirer sans remplacer dénature le
# plat : retrait possible mais avertissement « ingrédient central ».
SEUIL_CENTRAL = 0.25
# Recherche combinatoire bornée : au-delà, on garde les meilleurs
# candidats par ingrédient (le catalogue réel filtrera par rôle d'abord).
MAX_CANDIDATS_PAR_INGREDIENT = 6
MAX_COMBINAISONS = 4000
AVERTISSEMENT_ETIQUETTE = ("DeliSwipe fait attention mais n'est pas "
                           "infaillible : vérifie toujours les étiquettes.")


# --------------------------------------------------------------- aliments
@dataclass
class Aliment:
    """Ligne de la table source de vérité (448 aliments en réel, PR #4).
    Ici : échantillon démo, valeurs d'ordre de grandeur, pas des relevés."""
    nom: str
    roles: list = field(default_factory=list)    # [rôle principal, …]
    allergenes_certains: set = field(default_factory=set)
    allergenes_possibles: set = field(default_factory=set)
    allergenes_traces: set = field(default_factory=set)
    allergene_inconnu: bool = False              # composition non qualifiée
    nutrition_100g: dict = field(default_factory=dict)  # kcal, proteines…
    prix_eur_kg: float | None = None             # None = prix inconnu
    viande: bool = False
    produit_animal: bool = False
    alcool: bool = False
    cru_par_nature: bool = False                 # tartare, lait cru…
    equipements: set = field(default_factory=set)


@dataclass
class Recette:
    id: str
    titre: str
    ingredients: dict          # nom -> grammes par portion
    etapes: list = field(default_factory=list)   # textes, noms d'ingrédients dedans
    tags: list = field(default_factory=list)
    equipements: set = field(default_factory=set)
    temps_min: int | None = None
    # ingrédients qu'on peut retirer sans remplacer (garniture, sauce…)
    retirables: set = field(default_factory=set)


@dataclass
class ContraintesMembre:
    """Ce qu'un membre interdit, au-delà du goût. Allergies confidentielles :
    jamais mélangées au profil de goût appris."""
    nom: str
    profil: Profil                              # goût + jamais + allergies + régime
    allergies_declarees: set = field(default_factory=set)  # hors EU14 : boeuf…
    grossesse: bool = False
    present: bool = True


# ------------------------------------------------------ recalcul depuis zéro
def recalculer(recette: Recette, table: dict, contexte: Contexte | None = None) -> dict:
    """Union allergènes, nutrition, prix, courses — depuis zéro, jamais
    par soustraction sur l'ancien plat. Ingrédient absent de la table =
    inconnu (fail-closed), jamais supposé sans allergène."""
    contexte = contexte or Contexte()
    certains, possibles, traces, inconnus = set(), set(), set(), []
    nutrition, prix_portion, prix_inconnus = {}, 0.0, []
    masse = sum(recette.ingredients.values()) or 1.0
    for nom, grammes in recette.ingredients.items():
        aliment = table.get(nom)
        if aliment is None or aliment.allergene_inconnu:
            inconnus.append(nom)
            if aliment is None:
                prix_inconnus.append(nom)
                continue
        certains |= aliment.allergenes_certains
        possibles |= aliment.allergenes_possibles
        traces |= aliment.allergenes_traces
        for cle, valeur in aliment.nutrition_100g.items():
            nutrition[cle] = nutrition.get(cle, 0.0) + valeur * grammes / 100.0
        if aliment.prix_eur_kg is None:
            prix_inconnus.append(nom)
        else:
            prix_portion += aliment.prix_eur_kg * grammes / 1000.0
    # un certain n'est plus « possible » ni « traces » : niveau le plus fort
    possibles -= certains
    traces -= certains | possibles
    courses = {}
    for nom, grammes in recette.ingredients.items():
        reste = grammes * contexte.nb_personnes - contexte.frigo.get(nom, 0)
        if reste > 0:
            courses[nom] = round(reste)
    return {
        "allergenes_certains": sorted(certains),
        "allergenes_possibles": sorted(possibles),
        "allergenes_traces": sorted(traces),
        "ingredients_inconnus": sorted(set(inconnus)),
        "nutrition_portion": {k: round(v, 1) for k, v in sorted(nutrition.items())},
        # prix inconnu jamais 0 € : None + liste, affichage « prix inconnu »
        "prix_eur_portion": None if prix_inconnus else round(prix_portion, 2),
        "prix_inconnus": sorted(set(prix_inconnus)),
        "courses_g": dict(sorted(courses.items())),
        "masse_portion_g": round(masse),
    }


def violations(recette: Recette, table: dict, membres: list) -> list:
    """Toutes les raisons dures pour lesquelles ce plat (recalculé) est
    interdit à un membre présent. Liste vide = compatible."""
    bilan = recalculer(recette, table)
    raisons = []
    for membre in membres:
        if not membre.present:
            continue
        profil = membre.profil
        for nom in recette.ingredients:
            aliment = table.get(nom)
            if nom in profil.jamais:
                raisons.append(f"{membre.nom} : ingrédient « jamais » : {nom}")
            if nom in membre.allergies_declarees:
                raisons.append(f"{membre.nom} : allergie déclarée : {nom}")
            if aliment is not None:
                if profil.regime == "vegetarien" and aliment.viande:
                    raisons.append(f"{membre.nom} : régime végétarien : {nom}")
                if profil.regime == "vegan" and aliment.produit_animal:
                    raisons.append(f"{membre.nom} : régime vegan : {nom}")
                if membre.grossesse and aliment.alcool:
                    raisons.append(f"{membre.nom} : grossesse, alcool : {nom}")
                if membre.grossesse and aliment.cru_par_nature:
                    raisons.append(f"{membre.nom} : grossesse, cru par nature : {nom}")
        for allergene, niveau in profil.allergies.items():
            if allergene in bilan["allergenes_certains"]:
                raisons.append(f"{membre.nom} : allergène certain : {allergene}")
            elif niveau in ("strict", "intermediaire") and \
                    allergene in bilan["allergenes_possibles"]:
                raisons.append(f"{membre.nom} : possiblement présent : "
                               f"{allergene} (niveau {niveau})")
            elif niveau == "strict" and allergene in bilan["allergenes_traces"]:
                raisons.append(f"{membre.nom} : traces possibles : "
                               f"{allergene} (niveau strict)")
            if niveau == "strict" and bilan["ingredients_inconnus"]:
                raisons.append(f"{membre.nom} : composition inconnue : "
                               f"{', '.join(bilan['ingredients_inconnus'])} "
                               f"(niveau strict)")
    return raisons


def avertissements(recette: Recette, table: dict, membres: list) -> list:
    """Ce qui reste à signaler sans exclure au niveau choisi : possible
    présence en souple, traces hors strict, inconnu hors strict,
    grossesse cuisson à cœur. Wording « possiblement » obligatoire."""
    bilan = recalculer(recette, table)
    out = []
    for membre in membres:
        if not membre.present:
            continue
        for allergene, niveau in membre.profil.allergies.items():
            if niveau == "souple" and allergene in bilan["allergenes_possibles"]:
                out.append(f"⚠ possiblement présent : {allergene} "
                           f"({membre.nom}) — vérifie l'étiquette")
            if niveau != "strict" and allergene in bilan["allergenes_traces"]:
                out.append(f"possible présence (traces) : {allergene} ({membre.nom})")
            if niveau == "intermediaire" and bilan["ingredients_inconnus"]:
                out.append(f"⚠ composition inconnue : "
                           f"{', '.join(bilan['ingredients_inconnus'])} "
                           f"({membre.nom}) — vérifie l'étiquette")
        if membre.grossesse:
            out.append(f"grossesse ({membre.nom}) : cuisson à cœur systématique, "
                       f"vérifie l'étiquette")
    return sorted(set(out))


# ------------------------------------------------------------- substitution
def _fautifs(recette: Recette, table: dict, membres: list) -> set:
    """Ingrédients directement responsables d'une violation. Direct, pas
    par différence de compteur : si pâte et farine portent toutes deux
    le gluten certain, retirer l'une seule ne change pas l'union, mais
    les deux sont fautives et doivent être traitées."""
    fautifs = set()
    for nom in recette.ingredients:
        aliment = table.get(nom)
        for membre in membres:
            if not membre.present:
                continue
            profil = membre.profil
            if nom in profil.jamais or nom in membre.allergies_declarees:
                fautifs.add(nom)
            if aliment is None:
                if any(n == "strict" for n in profil.allergies.values()):
                    fautifs.add(nom)
                continue
            if profil.regime == "vegetarien" and aliment.viande:
                fautifs.add(nom)
            if profil.regime == "vegan" and aliment.produit_animal:
                fautifs.add(nom)
            if membre.grossesse and (aliment.alcool or aliment.cru_par_nature):
                fautifs.add(nom)
            for allergene, niveau in profil.allergies.items():
                if allergene in aliment.allergenes_certains:
                    fautifs.add(nom)
                elif niveau in ("strict", "intermediaire") and \
                        allergene in aliment.allergenes_possibles:
                    fautifs.add(nom)
                elif niveau == "strict" and allergene in aliment.allergenes_traces:
                    fautifs.add(nom)
                elif niveau == "strict" and aliment.allergene_inconnu:
                    fautifs.add(nom)
    return fautifs


# Rôles culinaires compatibles : on ne remplace pas des moules par du
# poulet haché sous prétexte que « c'est une protéine ». La mer peut
# aller vers le végétal (velouté végétarien), l'inverse non.
ROLES_COMPATIBLES = {
    "proteine_hachee": {"proteine_hachee"},
    "volaille": {"volaille"},
    "proteine_mer": {"proteine_mer"},
    "proteine_vegetale": {"proteine_vegetale"},
    "liant": {"liant"},
    "panure": {"panure"},
    "sauce": {"sauce"},
    "cremeux": {"cremeux", "sauce"},
    "pate": {"pate"},
    "liquide_mijote": {"liquide_mijote"},
    "fromage": {"fromage"},
    "condiment": {"condiment"},
    "feculent": {"feculent"},
    "legume": {"legume"},
}


def _candidats(nom: str, recette: Recette, table: dict, membres: list,
               contexte: Contexte) -> list:
    """Substituts possibles pour un ingrédient : même rôle culinaire,
    jamais un « jamais », jamais l'ingrédient lui-même. Le tri fin
    (goût/frigo/budget) se fait sur le plat recalculé complet."""
    origine = table.get(nom)
    roles = set()
    if origine and origine.roles:
        principal = origine.roles[0]
        roles = ROLES_COMPATIBLES.get(principal, {principal})
        # régime végétarien/vegan : la protéine animale peut aller vers
        # le végétal (burrito haricots, velouté champignons). Sans régime,
        # non : des moules allergiques ne deviennent pas des champignons.
        if principal in ("proteine_hachee", "volaille", "proteine_mer") and any(
                m.present and m.profil.regime in ("vegetarien", "vegan")
                for m in membres):
            roles = roles | {"proteine_vegetale"}
    jamais = set().union(*(m.profil.jamais for m in membres if m.present)) \
        if membres else set()
    out = []
    for candidat in table.values():
        if candidat.nom == nom or candidat.nom in jamais:
            continue
        if roles and not (candidat.roles and candidat.roles[0] in roles):
            continue
        if contexte.equipements_dispo is not None and \
                not candidat.equipements <= contexte.equipements_dispo:
            continue
        out.append(candidat.nom)
    return out


def _score_adaptation(recette: Recette, table: dict, membres: list,
                      contexte: Contexte, changements: dict) -> tuple:
    """Score explicable d'une adaptation déjà sûre. Retourne (score,
    raisons). Goût foyer, frigo, budget, proximité, pénalité retrait
    central. Ne sert jamais à faire passer un plat interdit."""
    bilan = recalculer(recette, table, contexte)
    score, raisons = 0.0, []
    for retire, substitut in changements.items():
        if substitut is None:
            # retirer un condiment coûte peu, retirer le cœur du plat beaucoup
            score -= 0.4
            raisons.append(f"retrait de {retire} sans remplacement (-0.4)")
            continue
        affinite = 0.0
        for membre in membres:
            if membre.present:
                aff, _ = membre.profil.affinite(f"ing:{substitut}")
                affinite += aff
        points = affinite * 3.0
        score += points
        if abs(points) >= 0.2:
            raisons.append(f"{'tu aimes' if points > 0 else 'tu aimes moins'} "
                           f"{substitut} ({points:+.1f})")
        if contexte.frigo.get(substitut, 0) > 0:
            score += 0.8
            raisons.append(f"{substitut} déjà au frigo (+0.8)")
        origine, nouveau = table.get(retire), table.get(substitut)
        if origine and nouveau and origine.roles and nouveau.roles \
                and origine.roles[0] == nouveau.roles[0]:
            score += 0.3
            raisons.append(f"même rôle que {retire} (+0.3)")
            # même forme (tortilla plate vs pain) : proximité culinaire
            communs = set(origine.roles[1:]) & set(nouveau.roles[1:])
            if communs:
                score += 0.15 * len(communs)
                raisons.append(f"même forme que {retire} (+{0.15 * len(communs):.2f})")
    utilises = [s for s in changements.values() if s]
    for substitut in set(utilises):
        if utilises.count(substitut) > 1:
            score -= 0.5 * (utilises.count(substitut) - 1)
            raisons.append(f"{substitut} utilisé plusieurs fois (-0.5)")
    if bilan["allergenes_certains"]:
        points = -0.2 * len(bilan["allergenes_certains"])
        score += points
        raisons.append(f"nouveaux allergènes certains à afficher ({points:+.1f})")
    if contexte.budget_max_portion and bilan["prix_eur_portion"] is not None:
        ratio = bilan["prix_eur_portion"] / contexte.budget_max_portion
        points = 0.8 * (1.0 - ratio) if ratio <= 1 else -1.5 * (ratio - 1)
        score += points
        raisons.append(f"budget {bilan['prix_eur_portion']:.2f} €/portion ({points:+.1f})")
    return score, raisons


def _etapes_adaptees(recette: Recette, changements: dict) -> list:
    """Étapes réécrites : substitut nommé à la place, retrait signalé.
    Aucun ingrédient interdit ne doit rester caché dans une étape."""
    etapes = []
    for etape in recette.etapes:
        texte = etape
        for retire, substitut in changements.items():
            if retire in texte:
                texte = texte.replace(retire, substitut or f"(sans {retire})")
        etapes.append(texte)
    return etapes


def adapter(recette: Recette, table: dict, membres: list,
            contexte: Contexte | None = None) -> dict:
    """Cherche la meilleure adaptation sûre, ou dit qu'il n'y en a pas.

    Retourne toujours un bilan recalculé du plat final proposé (ou de
    l'original si aucun substitut sûr), les changements, les raisons,
    les avertissements et l'avertissement étiquette. La mention
    « adaptée » n'est vraie que si violations finales == [] et au moins
    un changement réel a eu lieu."""
    contexte = contexte or Contexte()
    violations_initiales = violations(recette, table, membres)
    base = {
        "plat_origine": recette.titre,
        "violations_initiales": violations_initiales,
        "avertissement_etiquette": AVERTISSEMENT_ETIQUETTE,
    }
    if not violations_initiales:
        return {**base, "statut": "compatible_sans_adaptation",
                "plat_final": recette.titre, "changements": {},
                "bilan": recalculer(recette, table, contexte),
                "avertissements": avertissements(recette, table, membres),
                "etapes": recette.etapes, "score": 0.0, "pourquoi": []}

    fautifs = sorted(_fautifs(recette, table, membres))
    options = {}
    for nom in fautifs:
        candidats = _candidats(nom, recette, table, membres, contexte)
        # pré-tri goût + frigo pour borner la combinatoire sans perdre
        # les candidats que le foyer aime ou a déjà à la maison
        def cle(c, _membres=membres, _ctx=contexte):
            aff = sum(m.profil.affinite(f"ing:{c}")[0]
                      for m in _membres if m.present)
            return -(aff * 3.0 + (0.8 if _ctx.frigo.get(c, 0) > 0 else 0.0))
        candidats = sorted(candidats, key=cle)[:MAX_CANDIDATS_PAR_INGREDIENT]
        choix = list(candidats)
        if nom in recette.retirables:
            choix.append(None)          # retrait sans remplacement
        options[nom] = choix

    meilleure = None
    combinaisons = itertools.product(*(options[n] for n in fautifs))
    for i, combo in enumerate(combinaisons):
        if i >= MAX_COMBINAISONS:
            break
        changements = dict(zip(fautifs, combo))
        ingredients = {}
        for nom, grammes in recette.ingredients.items():
            cible = changements.get(nom, nom)
            if cible is None:
                continue
            ingredients[cible] = ingredients.get(cible, 0) + grammes
        adaptee = Recette(recette.id + "-adapte", recette.titre, ingredients,
                          recette.etapes, recette.tags, recette.equipements,
                          recette.temps_min, recette.retirables)
        if violations(adaptee, table, membres):
            continue                    # sécurité d'abord, toujours
        bilan = recalculer(adaptee, table, contexte)
        if contexte.budget_strict and contexte.budget_max_portion is not None:
            if bilan["prix_eur_portion"] is None or \
                    bilan["prix_eur_portion"] > contexte.budget_max_portion:
                continue                # budget strict : on ne devine pas
        score, pourquoi = _score_adaptation(adaptee, table, membres,
                                            contexte, changements)
        # pénalité retrait d'ingrédient central, dite franchement
        masse_origine = sum(recette.ingredients.values()) or 1.0
        for retire, substitut in changements.items():
            part = recette.ingredients[retire] / masse_origine
            if substitut is None and part >= SEUIL_CENTRAL:
                score -= 1.0
                pourquoi.append(f"⚠ {retire} était central : plat dénaturé (-1.0)")
        if meilleure is None or score > meilleure[0]:
            meilleure = (score, changements, adaptee, bilan, pourquoi)

    if meilleure is None:
        return {**base, "statut": "aucun_substitut_sur",
                "plat_final": None, "changements": {},
                "message_daily": ("Je n'ai pas de substitut sûr pour ce plat "
                                  "avec tes contraintes : je te propose autre "
                                  "chose plutôt que de te le présenter comme "
                                  "adapté."),
                "bilan": recalculer(recette, table, contexte),
                "avertissements": avertissements(recette, table, membres),
                "etapes": recette.etapes, "score": None, "pourquoi": []}

    score, changements, adaptee, bilan, pourquoi = meilleure
    titre_final = recette.titre + " (version adaptée)"
    return {**base, "statut": "adapte", "plat_final": titre_final,
            "changements": {k: (v or "retiré") for k, v in changements.items()},
            "bilan": bilan,
            "avertissements": avertissements(adaptee, table, membres),
            "etapes": _etapes_adaptees(recette, changements),
            "score": round(score, 2), "pourquoi": pourquoi,
            "message_daily": phrase_daily_adaptation(recette.titre, changements)}


def phrase_daily_adaptation(titre: str, changements: dict) -> str:
    morceaux = [f"{s} à la place de {r}" if s else f"sans {r}"
                for r, s in changements.items()]
    return (f"Je te propose {titre}, adapté pour toi : "
            + ", ".join(morceaux) + ". " + AVERTISSEMENT_ETIQUETTE)


def classer_avec_substitution(recettes: list, table: dict, membres: list,
                              contexte: Contexte | None = None) -> dict:
    """Entonnoir complet : compatibles d'abord, adaptés ensuite (score
    d'adaptation), aucun substitut sûr à part avec la raison. Un plat
    adapté ne passe jamais devant un plat compatible d'origine à score
    égal : l'adaptation est un service, pas un passe-droit."""
    contexte = contexte or Contexte()
    compatibles, adaptes, bloques = [], [], []
    for recette in recettes:
        resultat = adapter(recette, table, membres, contexte)
        if resultat["statut"] == "compatible_sans_adaptation":
            compatibles.append(resultat)
        elif resultat["statut"] == "adapte":
            adaptes.append(resultat)
        else:
            bloques.append(resultat)
    adaptes.sort(key=lambda r: -r["score"])
    return {"compatibles": compatibles, "adaptes": adaptes, "bloques": bloques}


# ------------------------------------------------------------- démo 10 cas
def table_demo() -> dict:
    """Échantillon aligné sur les 10 cas contradictoires du 17 déc.
    Allergènes/prix/nutrition : ordres de grandeur de démonstration,
    la vraie table est celle des 448 aliments (PR #4)."""
    def A(nom, roles, certains=(), possibles=(), traces=(), kcal=100,
          proteines=5, prix=5.0, **kw):
        return Aliment(nom, list(roles), set(certains), set(possibles),
                       set(traces), nutrition_100g={"kcal": kcal,
                       "proteines_g": proteines}, prix_eur_kg=prix, **kw)
    aliments = [
        A("boeuf_hache", ["proteine_hachee"], possibles=["soja", "lait", "gluten"],
          kcal=250, proteines=26, prix=12.0, viande=True, produit_animal=True),
        A("porc_hache", ["proteine_hachee"], possibles=["soja", "lait"],
          kcal=260, proteines=17, prix=8.0, viande=True, produit_animal=True),
        A("poulet_hache", ["proteine_hachee", "volaille"], kcal=160, proteines=20, prix=9.0,
          viande=True, produit_animal=True),
        A("dinde_hachee", ["proteine_hachee", "volaille"], kcal=150, proteines=21, prix=9.5,
          viande=True, produit_animal=True),
        A("poulet", ["volaille"], kcal=165, proteines=31, prix=8.5,
          viande=True, produit_animal=True),
        A("tofu", ["proteine_vegetale"], certains=["soja"], kcal=80, proteines=8,
          prix=7.0, produit_animal=False),
        A("haricots_rouges", ["proteine_vegetale", "feculent"],
          possibles=["gluten", "lupin"], kcal=130, proteines=9, prix=2.5),
        A("pois_chiches", ["proteine_vegetale", "feculent"],
          possibles=["gluten", "lupin"], kcal=160, proteines=9, prix=2.8),
        A("champignons", ["proteine_vegetale", "legume"], kcal=22, proteines=3, prix=6.0),
        A("cabillaud", ["proteine_mer"], certains=["poissons"],
          possibles=["crustaces", "mollusques"], kcal=80, proteines=18,
          prix=18.0, viande=True, produit_animal=True),
        A("moules", ["proteine_mer"], certains=["mollusques"],
          possibles=["sulfites", "lait"], kcal=85, proteines=12, prix=6.0, viande=True,
          produit_animal=True),
        A("saumon", ["proteine_mer"], certains=["poissons"],
          possibles=["mollusques", "crustaces"], kcal=200,
          proteines=20, prix=22.0, viande=True, produit_animal=True),
        A("oeuf", ["liant"], certains=["oeufs"], kcal=155,
          proteines=13, prix=4.0, produit_animal=True),
        A("cheddar", ["fromage"], certains=["lait"], kcal=400, proteines=25,
          prix=14.0, produit_animal=True),
        A("creme", ["sauce", "cremeux"], certains=["lait"], kcal=300,
          proteines=2, prix=4.5, produit_animal=True),
        A("creme_coco", ["sauce", "cremeux"], possibles=["sulfites"],
          kcal=200, proteines=2, prix=5.5),
        A("yaourt", ["sauce"], certains=["lait"], kcal=60, proteines=4,
          prix=3.0, produit_animal=True),
        A("sauce_huile_citron", ["sauce"], kcal=450, proteines=0, prix=6.0),
        A("moutarde", ["condiment", "sauce"], certains=["moutarde"],
          kcal=120, proteines=4, prix=5.0),
        A("sauce_soja", ["condiment", "sauce"], certains=["soja"],
          possibles=["gluten", "sulfites"], kcal=60, proteines=8, prix=6.0),
        A("biere", ["liquide_mijote"], certains=["gluten"], kcal=45,
          proteines=0, prix=2.0, alcool=True),
        A("bouillon_legumes", ["liquide_mijote"],
          possibles=["celeri", "soja", "gluten"], kcal=10, proteines=0, prix=3.0),
        A("pate_feuilletee", ["pate_feuilletee"], certains=["gluten", "lait"],
          kcal=550, proteines=7, prix=6.0, produit_animal=True),
        A("tortilla", ["pate", "plat"], certains=["gluten"],
          possibles=["soja", "sesame"], kcal=300, proteines=8, prix=5.0),
        A("pain_burger", ["pate", "pain"], certains=["gluten"],
          possibles=["oeufs", "soja", "lait", "sesame", "lupin"],
          kcal=270, proteines=9, prix=4.0),
        A("chapelure", ["panure"], certains=["gluten"], kcal=390,
          proteines=13, prix=4.0),
        A("panure_sans_gluten_certifiee", ["panure"], traces=["sesame"],
          kcal=380, proteines=6, prix=9.0),
        A("farine", ["liant", "feculent"], certains=["gluten"], kcal=360,
          proteines=10, prix=1.2),
        A("fecule_mais", ["liant"], traces=["gluten"], kcal=380,
          proteines=0, prix=2.5),
        A("riz", ["feculent"], possibles=["gluten"], kcal=130, proteines=3,
          prix=2.0),
        A("pommes_terre", ["feculent"], kcal=80, proteines=2, prix=1.5),
        A("tomate", ["legume", "sauce"], kcal=20, proteines=1, prix=3.0),
        A("oignon", ["legume"], kcal=40, proteines=1, prix=1.8),
        A("salade", ["legume"], kcal=15, proteines=1, prix=4.0),
        A("courgette", ["legume"], kcal=17, proteines=1, prix=2.5),
        A("potiron", ["legume"], kcal=26, proteines=1, prix=2.0),
        A("lait_coco", ["sauce", "cremeux"],
          possibles=["lait", "soja", "gluten", "sulfites"], kcal=200,
          proteines=2, prix=5.0),
        A("levure_nutritionnelle", ["condiment"], possibles=["gluten"],
          kcal=330, proteines=45, prix=25.0),
        A("vin_blanc", ["liquide_mijote"], certains=["sulfites"], kcal=80,
          proteines=0, prix=6.0, alcool=True),
        A("pain_burger_sans_gluten_certifie", ["pate", "pain"],
          traces=["sesame"], kcal=260, proteines=5, prix=7.0),
        A("tortilla_mais_certifiee", ["pate", "plat"],
          traces=["sesame"], kcal=220, proteines=5, prix=6.0),
        A("bouillon_maison_sans_gluten", ["liquide_mijote"], kcal=10,
          proteines=0, prix=1.5),
    ]
    return {a.nom: a for a in aliments}


def cas_demo() -> list:
    """Les 10 cas contradictoires du test live, en données moteur."""
    R = Recette
    return [
        ("1 boulets allergique boeuf",
         R("c1", "Boulets sauce liégeoise",
           {"boeuf_hache": 150, "oignon": 50, "tomate": 120},
           ["Former les boulettes de boeuf_hache", "Mijoter dans la tomate"]),
         [ContraintesMembre("adulte", Profil(),
                            allergies_declarees={"boeuf_hache"})]),
        ("2 burger sans boeuf ni lait",
         R("c2", "Burger boeuf cheddar",
           {"boeuf_hache": 140, "cheddar": 30, "pain_burger": 70,
            "salade": 30, "tomate": 40},
           ["Griller le boeuf_hache", "Fondre le cheddar dessus"],
           retirables={"cheddar"}),
         [ContraintesMembre("adulte",
                            Profil(allergies={"lait": "intermediaire"}),
                            allergies_declarees={"boeuf_hache"})]),
        ("3 carbonnade enceinte gluten",
         R("c3", "Carbonnade flamande à la bière",
           {"boeuf_hache": 180, "biere": 200, "oignon": 80},
           ["Mijoter le boeuf_hache dans la biere"]),
         [ContraintesMembre("adulte",
                            Profil(allergies={"gluten": "intermediaire"}),
                            grossesse=True)]),
        ("4 vol-au-vent gluten lait",
         R("c4", "Vol-au-vent maison",
           {"pate_feuilletee": 80, "poulet": 120, "creme": 80,
            "champignons": 60, "farine": 15},
           ["Cuire la pate_feuilletee", "Lier la creme à la farine"],
           retirables={"pate_feuilletee"}),
         [ContraintesMembre("adulte", Profil(
             allergies={"gluten": "intermediaire", "lait": "intermediaire"}))]),
        ("5 moules allergique mollusques",
         R("c5", "Moules marinières",
           {"moules": 400, "vin_blanc": 80, "oignon": 50},
           ["Ouvrir les moules dans le vin_blanc"]),
         [ContraintesMembre("adulte",
                            Profil(allergies={"mollusques": "strict"}))]),
        ("6 nuggets oeufs gluten",
         R("c6", "Nuggets de poulet maison",
           {"poulet": 150, "oeuf": 30, "chapelure": 40},
           ["Paner le poulet dans l'oeuf puis la chapelure"]),
         [ContraintesMembre("adulte", Profil(
             allergies={"oeufs": "intermediaire",
                        "gluten": "intermediaire"}))]),
        ("7 wrap Cesar gluten lait oeufs",
         R("c7", "Wrap poulet César",
           {"tortilla": 60, "poulet": 120, "salade": 50, "yaourt": 60},
           ["Garnir la tortilla", "Napper de yaourt"],
           retirables={"tortilla"}),
         [ContraintesMembre("adulte", Profil(
             allergies={"gluten": "intermediaire", "lait": "intermediaire",
                        "oeufs": "intermediaire"}))]),
        ("8 burrito vegetarien soja",
         R("c8", "Burrito au boeuf",
           {"boeuf_hache": 130, "tortilla": 60, "riz": 80, "tomate": 60},
           ["Farcir la tortilla de boeuf_hache et de riz"]),
         [ContraintesMembre("adulte", Profil(
             regime="vegetarien", allergies={"soja": "intermediaire"}))]),
        ("9 veloute saumon vegetarien poisson",
         R("c9", "Velouté au saumon",
           {"saumon": 120, "creme": 60, "pommes_terre": 150, "oignon": 40},
           ["Mixer le saumon avec la creme"]),
         [ContraintesMembre("adulte", Profil(
             regime="vegetarien", allergies={"poissons": "intermediaire"}))]),
        ("10 stroganoff tofu soja lait moutarde",
         R("c10", "Stroganoff tofu crème",
           {"tofu": 130, "creme": 80, "moutarde": 10, "sauce_soja": 15,
            "champignons": 100, "riz": 80},
           ["Dorer le tofu", "Lier creme, moutarde et sauce_soja"],
           retirables={"moutarde", "sauce_soja"}),
         [ContraintesMembre("adulte", Profil(
             allergies={"soja": "intermediaire", "lait": "intermediaire",
                        "moutarde": "intermediaire"}))]),
    ]


def demo():
    table = table_demo()
    for titre, recette, membres in cas_demo():
        # goût appris : champignons aimés, thon évité (exemple v1)
        membres[0].profil.apprendre_ingredient("champignons", "ingredient_aime")
        resultat = adapter(recette, table, membres,
                           Contexte(nb_personnes=4, frigo={"poulet_hache": 300}))
        print(f"\n=== {titre} -> {resultat['statut']}")
        if resultat["violations_initiales"]:
            print("  avant :", "; ".join(resultat["violations_initiales"]))
        if resultat["statut"] == "adapte":
            print(" ", resultat["message_daily"])
            print("  changements :", resultat["changements"],
                  "| score", resultat["score"], resultat["pourquoi"])
            bilan = resultat["bilan"]
            print("  allergènes certains", bilan["allergenes_certains"],
                  "| possiblement", bilan["allergenes_possibles"],
                  "| traces", bilan["allergenes_traces"],
                  "| inconnus", bilan["ingredients_inconnus"])
            print("  nutrition", bilan["nutrition_portion"],
                  "| prix/portion", bilan["prix_eur_portion"],
                  "€" if bilan["prix_eur_portion"] is not None else "(prix inconnu)",
                  "| courses g", bilan["courses_g"])
            print("  étapes :", resultat["etapes"])
        elif resultat["statut"] == "aucun_substitut_sur":
            print(" ", resultat["message_daily"])
        for av in resultat["avertissements"]:
            print("  ⚠", av)


if __name__ == "__main__":
    demo()
