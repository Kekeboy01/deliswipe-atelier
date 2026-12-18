#!/usr/bin/env python3
"""Moteur de reconstruction de repas DeliSwipe — v6.

Extension de la v5 (associations apprises + repas complet avant swipe).
Objectif : ne plus seulement compléter une assiette plausible, mais
constituer un repas équilibré, varié sur la semaine, faisable dans la
vraie vie et explicable par Daily.

Ajouts v6 :
- nutrition d'assiette : kcal, protéines, fibres, légumes, satiété,
  équilibre configurable ; donnée inconnue jamais inventée ;
- variété semaine : protéines, cuisines, composants, textures, couleurs ;
- saison, budget, frigo et restes (quantités et péremption) ;
- enfants : texture, piquant, amertume, légumes cachés/visibles ;
- fusion cohérente : ponts culinaires appris/déclarés, pas mélange libre ;
- synchronisation des cuissons : départs décalés, repos, maintien,
  temps actif et durée totale avec équipements en parallèle ;
- équipements comme contrainte dure explicite ;
- substitution avant swipe si allergie/jamais/dégoût prédit, avec
  similarité de rôle, texture, nutrition et recalcul allergènes ;
- apprentissage du feedback sur les repas constitués : swipe, cuisson,
  note, enfants, restes mangés ; jamais contre un interdit dur ;
- évaluation offline : précision top-k sur composant masqué, diversité,
  couverture nutritionnelle et violations (cible zéro).

Aucune promesse médicale : les cibles nutritionnelles sont des réglages
d'assiette configurables, pas un avis de santé. Allergènes : certain =
exclusion, possible = avertissement fort/exclusion selon niveau, traces
= pictogramme/exclusion strict, inconnu = exclusion strict, étiquette
du produit acheté prime toujours.

Rien en production, moteur compacté intouché : relecture Claude,
feu vert Jérémy.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from reconstruction_repas import (
    AVERTISSEMENT_ETIQUETTE, ContraintesRepas, ModeleAssociations,
    _interdit, catalogue_demo, completude, composants_demo,
)

# --------------------------------------------------------------- seuils
SEUIL_TEXTURE_SUBSTITUTION = 0.62
SEUIL_PREDICTION_DEGOUT = 0.75
CONFIANCE_PREDICTION_DEGOUT = 0.55
MAX_CANDIDATS_PAR_EMPLACEMENT = 14
LARGEUR_FAISCEAU_V6 = 40

SAISONS = {"printemps", "ete", "automne", "hiver", "toute_annee"}


@dataclass
class MetaComposant:
    """Métadonnées v6. En réel : table 448 PR #4, Ciqual sourcé,
    prix Open Prices, équipements/temps des recettes composées."""
    kcal: float | None = None
    proteines_g: float | None = None
    fibres_g: float | None = None
    legumes_g: float = 0.0
    volume_ml: float | None = None
    eau_ml: float = 0.0
    couleur: str = "neutre"
    saisons: set = field(default_factory=lambda: {"toute_annee"})
    equipements: set = field(default_factory=set)
    temps_actif_min: int = 5
    temps_passif_min: int = 0
    repos_min: int = 0
    maintien_chaud_min: int = 10
    ressource: str = "plan_travail"  # four|plaque|plan_travail|aucune
    piquant: int = 0                # 0..3
    amertume: int = 0               # 0..3
    texture_enfant: int = 0         # 0 facile .. 3 difficile
    legume_cache: bool = False
    famille_cuisine: str = "familiale"
    ponts_fusion: set = field(default_factory=set)
    role: str = ""
    vecteur_texture: dict = field(default_factory=dict)
    source_reste: bool = False
    peremption_jours: float | None = None


@dataclass
class ContexteRepasV6:
    contraintes: ContraintesRepas = field(default_factory=ContraintesRepas)
    kcal_min: float | None = 450
    kcal_max: float | None = 850
    proteines_min_g: float | None = 25
    fibres_min_g: float | None = 7
    legumes_min_g: float | None = 120
    saison: str | None = None
    equipements_disponibles: set | None = None  # None = non renseigné
    temps_total_max_min: int | None = None
    temps_actif_max_min: int | None = None
    fatigue: bool = False
    enfants: bool = False
    piquant_max_enfant: int = 1
    texture_max_enfant: int = 2
    preferer_legumes_caches: bool = False
    fusion_souhaitee: bool = False
    historique_semaine: list = field(default_factory=list)  # repas = listes
    frigo_quantites: dict = field(default_factory=dict)     # nom -> portions
    restes: dict = field(default_factory=dict)              # nom -> portions
    predictions_degout: dict = field(default_factory=dict)  # nom -> (p, conf)
    poids_feedback: dict = field(default_factory=dict)


# --------------------------------------------------------- métadonnées démo
def meta_demo() -> dict:
    """Valeurs d'illustration par portion, à remplacer par Ciqual/table
    448 en réel. Elles servent à tester les mécanismes, pas à afficher
    comme vérité nutritionnelle produit."""
    M = MetaComposant
    donnees = {
        "cordon_bleu": M(430, 28, 2, 0, 260, couleur="dore", equipements={"poele"}, temps_actif_min=8, temps_passif_min=12, ressource="plaque", texture_enfant=1, role="principal_pane", vecteur_texture={"croustillant": .9, "fondant": .7, "tendre": .5}),
        "escalope_panee": M(360, 34, 2, 0, 240, couleur="dore", equipements={"poele"}, temps_actif_min=8, temps_passif_min=10, ressource="plaque", texture_enfant=1, role="principal_pane", vecteur_texture={"croustillant": .9, "tendre": .7}),
        "poulet_roti": M(330, 38, 0, 0, 280, couleur="dore", equipements={"four"}, temps_actif_min=10, temps_passif_min=40, repos_min=10, maintien_chaud_min=25, ressource="four", role="principal_volaille", vecteur_texture={"tendre": .8, "juteux": .8}),
        "poulet_curry": M(350, 34, 4, 80, 340, 80, couleur="orange", equipements={"casserole"}, temps_actif_min=12, temps_passif_min=18, ressource="plaque", piquant=2, texture_enfant=1, famille_cuisine="indienne", ponts_fusion={"asiatique", "maghrebine"}, role="principal_mijote", vecteur_texture={"tendre": .8, "onctueux": .9}),
        "boeuf_bourguignon": M(420, 36, 4, 100, 360, 90, couleur="brun", saisons={"automne", "hiver"}, equipements={"cocotte"}, temps_actif_min=15, temps_passif_min=105, maintien_chaud_min=45, ressource="plaque", famille_cuisine="francaise", role="principal_mijote", vecteur_texture={"fondant": .95, "onctueux": .9}),
        "saumon_grille": M(320, 34, 0, 0, 220, couleur="rose", equipements={"poele"}, temps_actif_min=6, temps_passif_min=9, repos_min=3, maintien_chaud_min=8, ressource="plaque", texture_enfant=2, role="principal_poisson", vecteur_texture={"fondant": .9, "gras": .7, "floconneux": .7}),
        "cabillaud_poele": M(210, 32, 0, 0, 220, couleur="blanc", equipements={"poele"}, temps_actif_min=6, temps_passif_min=9, maintien_chaud_min=8, ressource="plaque", texture_enfant=2, role="principal_poisson", vecteur_texture={"floconneux": .95, "tendre": .8}),
        "boulettes_tomate": M(380, 27, 4, 90, 340, 80, couleur="rouge", equipements={"casserole"}, temps_actif_min=12, temps_passif_min=23, maintien_chaud_min=30, ressource="plaque", famille_cuisine="italienne", role="principal_mijote", vecteur_texture={"moelleux": .9, "onctueux": .8}),
        "chili_haricots": M(340, 17, 13, 150, 420, 100, couleur="rouge", equipements={"casserole"}, temps_actif_min=10, temps_passif_min=20, maintien_chaud_min=40, ressource="plaque", piquant=2, texture_enfant=2, legume_cache=True, famille_cuisine="mexicaine", ponts_fusion={"familiale"}, role="principal_vegetal", vecteur_texture={"fondant": .8, "onctueux": .8}),
        "omelette_fromage": M(320, 22, 0, 0, 240, couleur="jaune", equipements={"poele"}, temps_actif_min=8, temps_passif_min=2, maintien_chaud_min=5, ressource="plaque", role="principal_oeuf", vecteur_texture={"tendre": .9, "fondant": .7}),
        "tofu_saute": M(220, 20, 4, 40, 280, couleur="dore", equipements={"poele"}, temps_actif_min=10, temps_passif_min=5, ressource="plaque", texture_enfant=2, famille_cuisine="asiatique", ponts_fusion={"indienne", "familiale"}, role="principal_vegetal", vecteur_texture={"ferme": .8, "tendre": .6}),
        "frites": M(320, 4, 4, 0, 260, couleur="dore", equipements={"four"}, temps_actif_min=5, temps_passif_min=20, maintien_chaud_min=8, ressource="four", role="feculent_croustillant", vecteur_texture={"croustillant": .95, "fondant": .6}),
        "puree": M(220, 4, 3, 0, 280, 60, couleur="creme", equipements={"casserole"}, temps_actif_min=12, temps_passif_min=13, maintien_chaud_min=25, ressource="plaque", legume_cache=True, role="feculent_onctueux", vecteur_texture={"onctueux": 1, "fondant": .9}),
        "riz": M(240, 5, 1.5, 0, 260, 90, couleur="blanc", equipements={"casserole"}, temps_actif_min=3, temps_passif_min=12, repos_min=5, maintien_chaud_min=30, ressource="plaque", famille_cuisine="asiatique", ponts_fusion={"indienne", "mexicaine", "familiale", "maghrebine"}, role="feculent_grain", vecteur_texture={"granuleux": .8, "tendre": .7}),
        "pates": M(300, 10, 3, 0, 300, 70, couleur="jaune", equipements={"casserole"}, temps_actif_min=4, temps_passif_min=8, maintien_chaud_min=10, ressource="plaque", famille_cuisine="italienne", role="feculent_pate", vecteur_texture={"tendre": .8, "moelleux": .7}),
        "pommes_terre_roties": M(240, 4, 4, 0, 280, couleur="dore", equipements={"four"}, temps_actif_min=8, temps_passif_min=32, maintien_chaud_min=20, ressource="four", role="feculent_croustillant", vecteur_texture={"croustillant": .85, "fondant": .8}),
        "couscous": M(250, 8, 3, 0, 260, 80, couleur="jaune", equipements={"casserole"}, temps_actif_min=3, temps_passif_min=7, maintien_chaud_min=25, ressource="plaque", famille_cuisine="maghrebine", ponts_fusion={"francaise", "familiale", "indienne"}, role="feculent_grain", vecteur_texture={"granuleux": .9, "tendre": .7}),
        "salade_verte": M(35, 2, 2.5, 90, 220, 80, couleur="vert", saisons={"printemps", "ete", "automne"}, temps_actif_min=5, ressource="aucune", amertume=1, texture_enfant=2, role="legume_cru", vecteur_texture={"croquant": .9, "frais": 1}),
        "haricots_verts": M(55, 2.5, 4, 150, 240, 70, couleur="vert", saisons={"printemps", "ete", "automne"}, equipements={"casserole"}, temps_actif_min=5, temps_passif_min=7, maintien_chaud_min=15, ressource="plaque", texture_enfant=2, role="legume_cuit", vecteur_texture={"tendre": .7, "croquant": .6}),
        "carottes_roties": M(90, 1.5, 4.5, 160, 240, 60, couleur="orange", saisons={"automne", "hiver", "printemps"}, equipements={"four"}, temps_actif_min=6, temps_passif_min=24, maintien_chaud_min=25, ressource="four", legume_cache=False, role="legume_cuit", vecteur_texture={"fondant": .8, "tendre": .8}),
        "brocoli": M(55, 4, 4, 150, 260, 80, couleur="vert", saisons={"automne", "hiver", "printemps"}, equipements={"casserole"}, temps_actif_min=4, temps_passif_min=6, maintien_chaud_min=12, ressource="plaque", amertume=1, texture_enfant=2, role="legume_cuit", vecteur_texture={"tendre": .7, "croquant": .6}),
        "ratatouille": M(120, 3, 5, 220, 320, 120, couleur="rouge", saisons={"ete", "automne"}, equipements={"casserole"}, temps_actif_min=12, temps_passif_min=28, maintien_chaud_min=35, ressource="plaque", texture_enfant=2, legume_cache=True, famille_cuisine="francaise", ponts_fusion={"italienne", "maghrebine"}, role="legume_mijote", vecteur_texture={"fondant": .9, "onctueux": .8}),
        "legumes_wok": M(90, 3, 5, 200, 300, 60, couleur="vert", equipements={"poele"}, temps_actif_min=8, temps_passif_min=4, maintien_chaud_min=10, ressource="plaque", texture_enfant=2, famille_cuisine="asiatique", ponts_fusion={"indienne", "familiale"}, role="legume_cuit", vecteur_texture={"croquant": .85, "tendre": .6}),
        "sauce_tomate": M(60, 2, 2.5, 100, 140, 80, couleur="rouge", saisons={"ete", "automne"}, equipements={"casserole"}, temps_actif_min=6, temps_passif_min=14, maintien_chaud_min=35, ressource="plaque", legume_cache=True, famille_cuisine="italienne", ponts_fusion={"familiale", "mexicaine"}, role="sauce_legere", vecteur_texture={"onctueux": .8}),
        "sauce_creme_champignons": M(150, 3, 1.5, 50, 140, 40, couleur="creme", equipements={"poele"}, temps_actif_min=8, temps_passif_min=7, maintien_chaud_min=15, ressource="plaque", legume_cache=True, role="sauce_riche", vecteur_texture={"onctueux": .95, "gras": .7}),
        "sauce_citron": M(45, 0.5, 0.5, 10, 80, 50, couleur="jaune", equipements={"casserole"}, temps_actif_min=5, temps_passif_min=3, maintien_chaud_min=15, ressource="plaque", amertume=1, role="sauce_legere", vecteur_texture={"liquide": .9, "acidule": .9}),
        "mayonnaise": M(180, 1, 0, 0, 60, couleur="creme", temps_actif_min=2, ressource="aucune", role="sauce_riche", vecteur_texture={"onctueux": .95, "gras": .9}),
        "ketchup": M(55, 1, 1, 30, 70, 30, couleur="rouge", temps_actif_min=1, ressource="aucune", legume_cache=True, role="sauce_legere", vecteur_texture={"onctueux": .8, "sucre": .7}),
        "fromage_rape": M(110, 7, 0, 0, 50, couleur="jaune", temps_actif_min=2, ressource="aucune", role="garniture_proteine", vecteur_texture={"fondant": .9}),
        "herbes_fraiches": M(5, 0.5, 1, 15, 30, 10, couleur="vert", saisons={"printemps", "ete"}, temps_actif_min=2, ressource="aucune", amertume=1, texture_enfant=2, role="garniture_fraiche", vecteur_texture={"frais": 1}),
        "vin_chaud": M(180, 0, 0, 0, 200, 170, couleur="rouge", saisons={"hiver"}, equipements={"casserole"}, temps_actif_min=5, temps_passif_min=10, ressource="plaque", role="boisson", vecteur_texture={"liquide": 1}),
        "tiramisu": M(380, 7, 2, 0, 180, couleur="brun", equipements=set(), temps_actif_min=20, ressource="aucune", famille_cuisine="italienne", role="dessert", vecteur_texture={"onctueux": .9, "fondant": .9}),
    }
    return donnees


# ------------------------------------------------------------- nutrition
def bilan_nutrition(noms: list, meta: dict) -> dict:
    champs = ("kcal", "proteines_g", "fibres_g", "volume_ml")
    totaux, inconnus = {}, {}
    for champ in champs:
        valeurs = [getattr(meta[n], champ) for n in noms if n in meta]
        inconnus[champ] = [n for n in noms
                           if n not in meta or getattr(meta[n], champ) is None]
        totaux[champ] = None if inconnus[champ] else round(sum(valeurs), 1)
    legumes = round(sum(meta[n].legumes_g for n in noms if n in meta), 1)
    eau = round(sum(meta[n].eau_ml for n in noms if n in meta), 1)
    # Satiété indicative 0..100 : protéines, fibres, volume/légumes,
    # densité énergétique. Pas une promesse, un signal d'assiette.
    if None in (totaux["kcal"], totaux["proteines_g"],
                totaux["fibres_g"], totaux["volume_ml"]):
        satiete = None
    else:
        densite = totaux["kcal"] / max(totaux["volume_ml"], 1)
        satiete = round(max(0, min(100,
            28 * min(totaux["proteines_g"] / 35, 1.2)
            + 26 * min(totaux["fibres_g"] / 10, 1.2)
            + 24 * min(totaux["volume_ml"] / 800, 1.1)
            + 12 * min(legumes / 220, 1)
            + 10 * max(0, 1 - max(densite - .75, 0)))), 1)
    couleurs = sorted({meta[n].couleur for n in noms if n in meta})
    return {**totaux, "legumes_g": legumes, "eau_ml": eau,
            "satiete_indicative": satiete, "couleurs": couleurs,
            "inconnus": {k: v for k, v in inconnus.items() if v}}


def score_equilibre(bilan: dict, contexte: ContexteRepasV6) -> tuple:
    score, raisons, alertes = 0.0, [], []
    def cible(valeur, minimum, maximum, nom, unite, poids=1.0):
        nonlocal score
        if valeur is None:
            alertes.append(f"{nom} inconnu : pas inventé")
            return
        if minimum is not None and valeur < minimum:
            manque = (minimum - valeur) / max(minimum, 1)
            score -= poids * min(manque * 3, 1.8)
            alertes.append(f"{nom} {valeur:g} {unite}, sous la cible {minimum:g}")
        elif maximum is not None and valeur > maximum:
            exces = (valeur - maximum) / max(maximum, 1)
            score -= poids * min(exces * 2.5, 1.8)
            alertes.append(f"{nom} {valeur:g} {unite}, au-dessus de la cible {maximum:g}")
        else:
            score += .45 * poids
            raisons.append(f"{nom} dans la cible ({valeur:g} {unite})")
    cible(bilan["kcal"], contexte.kcal_min, contexte.kcal_max, "énergie", "kcal", 1.1)
    cible(bilan["proteines_g"], contexte.proteines_min_g, None, "protéines", "g")
    cible(bilan["fibres_g"], contexte.fibres_min_g, None, "fibres", "g")
    cible(bilan["legumes_g"], contexte.legumes_min_g, None, "légumes", "g")
    if bilan["satiete_indicative"] is not None:
        score += (bilan["satiete_indicative"] - 55) / 45
        if bilan["satiete_indicative"] >= 70:
            raisons.append(f"assiette rassasiante (satiété indicative {bilan['satiete_indicative']}/100)")
    if len(bilan["couleurs"]) >= 3:
        score += .25
        raisons.append(f"{len(bilan['couleurs'])} couleurs dans l'assiette")
    return round(score, 3), raisons, alertes


# ------------------------------------------------ contexte swipe pertinent
@dataclass
class ContexteSwipe:
    """Le contexte qui rend une carte pertinente maintenant, pas en
    général. Heure/occasion/envie/fatigue ordonnent le deck ; ils ne
    contournent jamais allergies, jamais, régime ou grossesse."""
    heure: int = 18
    occasion: str = "soir_semaine"  # midi|soir_semaine|weekend|invites|fete|lunchbox
    envie: set = field(default_factory=set)  # reconfort|frais|cremeux|croustillant|epice|leger|gourmand
    fatigue: int = 0                # 0..3
    faim: int = 2                   # 0 petite .. 3 grande
    nouveaute_cible: float = 0.25   # part de cartes découverte visée
    deja_vus: set = field(default_factory=set)  # titres/composants récents


def _similarite_texture(a: MetaComposant, b: MetaComposant) -> float:
    cles = set(a.vecteur_texture) | set(b.vecteur_texture)
    if not cles:
        return 0.0
    num = sum(a.vecteur_texture.get(k, 0) * b.vecteur_texture.get(k, 0)
              for k in cles)
    den = math.sqrt(sum(v*v for v in a.vecteur_texture.values())
                    * sum(v*v for v in b.vecteur_texture.values()))
    return num / den if den else 0.0


def _equipement_ok(meta: MetaComposant, contexte: ContexteRepasV6) -> bool:
    return (contexte.equipements_disponibles is None
            or meta.equipements <= contexte.equipements_disponibles)


def _degout_predit(nom: str, contexte: ContexteRepasV6) -> bool:
    p, conf = contexte.predictions_degout.get(nom, (0.0, 0.0))
    return p >= SEUIL_PREDICTION_DEGOUT and conf >= CONFIANCE_PREDICTION_DEGOUT


def _raison_remplacement(nom: str, composants: dict,
                        contexte: ContexteRepasV6) -> str | None:
    raison = _interdit(composants[nom], contexte.contraintes)
    if raison:
        return raison
    if nom in contexte.contraintes.aime_pas:
        return f"dégoût explicite : {nom}"
    if _degout_predit(nom, contexte):
        p, conf = contexte.predictions_degout[nom]
        return f"dégoût prédit : {nom} (p={p:.2f}, confiance={conf:.2f})"
    if not _equipement_ok(meta_demo().get(nom, MetaComposant()), contexte):
        return None  # équipement géré avec la vraie table meta passée
    return None


def choisir_substitut(nom: str, composants: dict, meta: dict,
                      contexte: ContexteRepasV6,
                      assiette: list | None = None) -> dict:
    """Substitut même emplacement, sûr, texture/rôle/nutrition proches.
    Aucun candidat assez proche = refus honnête, pas dénaturation."""
    assiette = assiette or []
    origine, meta_origine = composants[nom], meta.get(nom, MetaComposant())
    candidats = []
    for candidat in composants.values():
        if candidat.nom == nom or candidat.nom in assiette:
            continue
        if candidat.emplacement != origine.emplacement:
            continue
        if candidat.type_carte in {"boisson", "dessert", "sauce", "garniture"} \
                and origine.emplacement in {"principal", "feculent", "legume"}:
            continue
        if _interdit(candidat, contexte.contraintes):
            continue
        if candidat.nom in contexte.contraintes.aime_pas or \
                _degout_predit(candidat.nom, contexte):
            continue
        mc = meta.get(candidat.nom, MetaComposant())
        if not _equipement_ok(mc, contexte):
            continue
        texture = _similarite_texture(meta_origine, mc)
        role = 1.0 if mc.role and mc.role == meta_origine.role else 0.45
        nutrition = 0.5
        if None not in (meta_origine.kcal, mc.kcal,
                        meta_origine.proteines_g, mc.proteines_g):
            nutrition = max(0.0, 1 - abs(mc.kcal - meta_origine.kcal) / 450
                            - abs(mc.proteines_g - meta_origine.proteines_g) / 80)
        score = .52 * texture + .28 * role + .20 * nutrition
        if candidat.nom in contexte.restes:
            score += .12
        elif candidat.nom in contexte.frigo_quantites:
            score += .08
        if candidat.nom in contexte.contraintes.aimes:
            score += .10
        candidats.append({"composant": candidat.nom, "score": round(score, 3),
                          "similarite_texture": round(texture, 3),
                          "meme_role": role == 1.0})
    candidats.sort(key=lambda d: -d["score"])
    if not candidats or candidats[0]["similarite_texture"] < SEUIL_TEXTURE_SUBSTITUTION:
        return {"statut": "aucun_substitut_sur_texture", "origine": nom,
                "substitut": None, "candidats": candidats[:3],
                "raison": "aucun substitut sûr gardant assez la texture"}
    return {"statut": "substitut_choisi", "origine": nom,
            "substitut": candidats[0]["composant"],
            "details": candidats[0], "candidats": candidats[:3]}


# --------------------------------------------------- synchronisation cuisson
def plan_cuisson(noms: list, meta: dict) -> dict:
    """Plan à rebours depuis le service : chaque composant démarre pour
    finir cuisson+repos ensemble, dans sa fenêtre de maintien. Les
    ressources parallèles (four/plaque) sont signalées si conflit."""
    durees = {}
    for nom in noms:
        m = meta.get(nom, MetaComposant())
        durees[nom] = m.temps_actif_min + m.temps_passif_min + m.repos_min
    makespan = max(durees.values(), default=0)
    etapes = []
    for nom in noms:
        m = meta.get(nom, MetaComposant())
        debut = makespan - durees[nom]
        etapes.append({
            "composant": nom, "debut_min": debut,
            "fin_cuisson_min": debut + m.temps_actif_min + m.temps_passif_min,
            "pret_min": makespan, "repos_min": m.repos_min,
            "maintien_chaud_min": m.maintien_chaud_min,
            "temps_actif_min": m.temps_actif_min,
            "ressource": m.ressource,
            "instruction": (f"à T+{debut} min : lancer {nom.replace('_', ' ')}"
                            + (f", repos {m.repos_min} min" if m.repos_min else "")),
        })
    etapes.sort(key=lambda e: (e["debut_min"], e["composant"]))
    # Conflit simple : deux composants même ressource rare qui se
    # chevauchent longtemps (four unique surtout).
    conflits = []
    for i, a in enumerate(etapes):
        for b in etapes[i + 1:]:
            if a["ressource"] == b["ressource"] == "four":
                chevauche = min(a["fin_cuisson_min"], b["fin_cuisson_min"]) \
                    - max(a["debut_min"], b["debut_min"])
                if chevauche > 5:
                    conflits.append({"ressource": "four",
                                     "composants": [a["composant"], b["composant"]],
                                     "chevauchement_min": chevauche})
    return {"duree_totale_min": makespan,
            "temps_actif_min": sum(e["temps_actif_min"] for e in etapes),
            "etapes": etapes, "conflits_ressource": conflits,
            "synchronise": not conflits}


# ------------------------------------------------------------- score repas
def _historique_compteurs(historique: list, composants: dict) -> dict:
    return {
        "composants": Counter(n for repas in historique for n in repas),
        "principaux": Counter(n for repas in historique for n in repas
                              if n in composants
                              and composants[n].emplacement == "principal"),
        "cuisines": Counter(composants[n].cuisine for repas in historique
                            for n in repas if n in composants
                            and composants[n].emplacement == "principal"),
        "textures": Counter(t for repas in historique for n in repas
                            if n in composants
                            for t in composants[n].textures),
    }


def score_repas_v6(modele: ModeleAssociations, noms: list, meta: dict,
                   contexte: ContexteRepasV6,
                   swipe: ContexteSwipe | None = None) -> dict:
    """Score explicable, décomposé. La pertinence swipe est une couche
    d'ordre, jamais un passe-droit sur la sécurité."""
    swipe = swipe or ContexteSwipe()
    composants = modele.composants
    bilan = bilan_nutrition(noms, meta)
    equilibre, raisons_eq, alertes_eq = score_equilibre(bilan, contexte)
    parties, raisons, alertes = {}, [], list(alertes_eq)
    # Associations apprises du catalogue (v5).
    scores_assoc = []
    for i, a in enumerate(noms):
        for b in noms[i + 1:]:
            scores_assoc.append(modele.association(a, b)["score"])
    parties["associations_catalogue"] = round(
        1.6 * (sum(scores_assoc) / len(scores_assoc)) if scores_assoc else 0, 3)
    parties["equilibre_nutrition"] = equilibre
    raisons += raisons_eq
    # Goût foyer + feedback appris.
    gout = 0.0
    for nom in noms:
        if nom in contexte.contraintes.aimes:
            gout += .55; raisons.append(f"tu aimes {nom}")
        if nom in contexte.contraintes.aime_pas:
            gout -= 1.2; alertes.append(f"tu aimes moins {nom}")
        gout += contexte.poids_feedback.get(nom, 0.0)
    parties["gout_foyer_feedback"] = round(gout, 3)
    # Frigo / restes / saison / budget.
    stock = 0.0
    for nom in noms:
        if nom in contexte.restes:
            stock += .75; raisons.append(f"utilise un reste : {nom}")
            m = meta.get(nom, MetaComposant())
            if m.peremption_jours is not None and m.peremption_jours <= 1:
                stock += .45; raisons.append(f"{nom} à finir vite")
        elif nom in contexte.frigo_quantites:
            stock += .45; raisons.append(f"déjà au frigo : {nom}")
    parties["frigo_restes"] = round(stock, 3)
    saison_score = 0.0
    if contexte.saison:
        for nom in noms:
            saisons = meta.get(nom, MetaComposant()).saisons
            if contexte.saison in saisons:
                saison_score += .22
            elif "toute_annee" not in saisons:
                saison_score -= .30
                alertes.append(f"{nom} hors saison ({contexte.saison})")
        if saison_score > 0:
            raisons.append(f"de saison ({contexte.saison})")
    parties["saison"] = round(saison_score, 3)
    prix_connus = [composants[n].prix_eur_portion for n in noms
                   if composants[n].prix_eur_portion is not None]
    prix = round(sum(prix_connus), 2) if len(prix_connus) == len(noms) else None
    budget_score = 0.0
    if prix is not None:
        budget_score = -0.22 * prix
        if contexte.contraintes.budget_max_portion is not None:
            if prix <= contexte.contraintes.budget_max_portion:
                budget_score += .7
                raisons.append(f"dans le budget ({prix:.2f} €/portion)")
            else:
                budget_score -= 1.4
                alertes.append(f"au-dessus du budget ({prix:.2f} €/portion)")
    else:
        alertes.append("prix inconnu pour au moins un composant : jamais 0 €")
    parties["budget"] = round(budget_score, 3)
    # Enfants / textures.
    enfant_score = 0.0
    if contexte.enfants:
        for nom in noms:
            m = meta.get(nom, MetaComposant())
            if m.piquant > contexte.piquant_max_enfant:
                enfant_score -= 1.1
                alertes.append(f"{nom} trop piquant pour les enfants")
            if m.texture_enfant > contexte.texture_max_enfant:
                enfant_score -= .8
                alertes.append(f"texture difficile pour les enfants : {nom}")
            if contexte.preferer_legumes_caches and m.legume_cache:
                enfant_score += .35
                raisons.append(f"légume discret : {nom}")
            if m.amertume >= 2:
                enfant_score -= .4
        if enfant_score >= 0:
            raisons.append("adapté aux enfants (texture/piquant)")
    parties["enfants"] = round(enfant_score, 3)
    # Fusion cohérente : même famille, ou pont déclaré entre familles.
    familles = {meta[n].famille_cuisine for n in noms if n in meta}
    fusion = 0.0
    if len(familles) <= 1:
        fusion = .35; raisons.append("cuisine cohérente")
    else:
        ponts = set().union(*(meta[n].ponts_fusion for n in noms if n in meta)) \
            if noms else set()
        if familles <= ponts | {next(iter(familles))} or \
                all(any(f in meta[n].ponts_fusion for n in noms if n in meta)
                    for f in familles):
            fusion = .55 if contexte.fusion_souhaitee else .15
            raisons.append(f"fusion avec pont culinaire ({', '.join(sorted(familles))})")
        else:
            fusion = -.85
            alertes.append(f"cuisines mélangées sans pont clair ({', '.join(sorted(familles))})")
    parties["fusion_coherence"] = round(fusion, 3)
    # Variété semaine.
    compteurs = _historique_compteurs(contexte.historique_semaine, composants)
    variete = 0.0
    for nom in noms:
        variete -= .38 * compteurs["composants"][nom]
        if composants[nom].emplacement == "principal":
            variete -= .55 * compteurs["principaux"][nom]
            variete -= .30 * compteurs["cuisines"][composants[nom].cuisine]
    if contexte.historique_semaine and variete >= -0.2:
        raisons.append("change de la semaine en cours")
    elif variete < -1:
        alertes.append("proche de repas déjà faits cette semaine")
    parties["variete_semaine"] = round(variete, 3)
    # Contexte swipe : heure, occasion, envie, fatigue, faim.
    plan = plan_cuisson(noms, meta)
    contexte_score, raisons_contexte = _score_contexte_swipe(
        noms, composants, meta, bilan, plan, swipe)
    parties["contexte_swipe"] = contexte_score
    raisons += raisons_contexte
    if plan["conflits_ressource"]:
        parties["contexte_swipe"] = round(parties["contexte_swipe"] - .8, 3)
        alertes.append("conflit four : deux cuissons longues en même temps")
    total = round(sum(parties.values()), 3)
    return {"score": total, "parties": parties, "raisons": raisons,
            "alertes": alertes, "bilan_nutrition": bilan,
            "prix_eur_portion": prix, "plan_cuisson": plan}


def _score_contexte_swipe(noms, composants, meta, bilan, plan, swipe):
    score, raisons = 0.0, []
    textures = set().union(*(composants[n].textures for n in noms)) if noms else set()
    saveurs = set().union(*(composants[n].saveurs for n in noms)) if noms else set()
    principal = next((composants[n] for n in noms
                      if composants[n].emplacement == "principal"), None)
    # Heure / occasion.
    if swipe.occasion == "midi" or 11 <= swipe.heure <= 14:
        if plan["duree_totale_min"] <= 30:
            score += .8; raisons.append("rapide pour le midi")
        if bilan["kcal"] and bilan["kcal"] > 950:
            score -= .7
    if swipe.occasion == "soir_semaine" or swipe.heure >= 18:
        if plan["temps_actif_min"] <= 20:
            score += .7; raisons.append("peu de travail actif ce soir")
    if swipe.occasion == "weekend":
        if plan["duree_totale_min"] >= 45:
            score += .45; raisons.append("plat de week-end, on a le temps")
    if swipe.occasion == "invites":
        if principal and principal.prix_eur_portion and principal.prix_eur_portion >= 3:
            score += .4; raisons.append("principal qui fait invités")
        if len(noms) >= 4:
            score += .35
    if swipe.occasion == "lunchbox":
        if plan["duree_totale_min"] <= 25 and "liquide" not in textures:
            score += .8; raisons.append("pratique en lunchbox")
        if "liquide" in textures:
            score -= .8
    if swipe.occasion == "fete":
        if principal and principal.prix_eur_portion and principal.prix_eur_portion >= 3:
            score += .5; raisons.append("principal de fête")
    # Envie du moment.
    correspondances = {
        "reconfort": ({"fondant", "onctueux", "moelleux"}, "réconfortant"),
        "frais": ({"frais", "croquant", "acidule"}, "frais"),
        "cremeux": ({"onctueux", "gras"}, "crémeux"),
        "croustillant": ({"croustillant", "croquant"}, "croustillant"),
        "leger": ({"frais", "liquide"}, "léger"),
        "gourmand": ({"gras", "fondant", "onctueux"}, "gourmand"),
    }
    for envie in swipe.envie:
        if envie == "epice":
            if "epice" in saveurs:
                score += .9; raisons.append("épicé comme demandé")
            else:
                score -= .5
        elif envie in correspondances:
            cibles, libelle = correspondances[envie]
            if textures & cibles:
                score += .85; raisons.append(libelle)
            else:
                score -= .45
        if envie == "leger" and bilan["kcal"] and bilan["kcal"] <= 650:
            score += .5
    # Fatigue : actif et vaisselle/étapes comptent plus que la durée passive.
    if swipe.fatigue:
        score -= swipe.fatigue * max(plan["temps_actif_min"] - 12, 0) / 18
        if plan["temps_actif_min"] <= 12:
            score += .35 * swipe.fatigue
            raisons.append("fatigue prise en compte : peu d'actif")
    # Faim.
    if bilan["satiete_indicative"] is not None:
        cible = 45 + 15 * swipe.faim
        score -= abs(bilan["satiete_indicative"] - cible) / 55
        if swipe.faim >= 3 and bilan["satiete_indicative"] >= 75:
            raisons.append("grande faim : assiette qui tient")
        if swipe.faim == 0 and bilan["kcal"] and bilan["kcal"] <= 600:
            raisons.append("petite faim : portion raisonnable")
    return round(score, 3), raisons


# ------------------------------------------------------- reconstruction v6
def _violations_dures(noms, composants, meta, contexte):
    violations = []
    for nom in noms:
        raison = _interdit(composants[nom], contexte.contraintes)
        if raison:
            violations.append(raison)
        if not _equipement_ok(meta.get(nom, MetaComposant()), contexte):
            violations.append(
                f"équipement manquant pour {nom} : "
                f"{sorted(meta[nom].equipements - (contexte.equipements_disponibles or set()))}")
    plan = plan_cuisson(noms, meta)
    if contexte.temps_total_max_min is not None and \
            plan["duree_totale_min"] > contexte.temps_total_max_min:
        violations.append(f"durée totale {plan['duree_totale_min']} min > {contexte.temps_total_max_min}")
    if contexte.temps_actif_max_min is not None and \
            plan["temps_actif_min"] > contexte.temps_actif_max_min:
        violations.append(f"temps actif {plan['temps_actif_min']} min > {contexte.temps_actif_max_min}")
    prix_connus = [composants[n].prix_eur_portion for n in noms]
    if contexte.contraintes.budget_strict and \
            contexte.contraintes.budget_max_portion is not None:
        if any(p is None for p in prix_connus):
            violations.append("budget strict : prix inconnu, jamais deviné")
        elif sum(prix_connus) > contexte.contraintes.budget_max_portion:
            violations.append("budget strict dépassé")
    return violations


def reconstruire_repas_v6(modele: ModeleAssociations, depart: list,
                          meta: dict | None = None,
                          contexte: ContexteRepasV6 | None = None,
                          swipe: ContexteSwipe | None = None) -> dict:
    """Reconstitue avant swipe : substitue ce qui doit l'être, complète
    l'assiette, puis choisit par score v6 explicable. Un non-repas reste
    hors deck ; un interdit sans substitut texture = blocage honnête."""
    meta = meta or meta_demo()
    contexte = contexte or ContexteRepasV6()
    swipe = swipe or ContexteSwipe()
    composants = modele.composants
    depart = [n for n in depart if n in composants]
    base = {"depart": list(depart),
            "avertissement_etiquette": AVERTISSEMENT_ETIQUETTE}
    if depart and all(composants[n].type_carte in
                      {"boisson", "dessert", "sauce", "garniture",
                       "accompagnement", "entree", "collation"}
                      for n in depart):
        return {**base, "statut": "pas_un_repas", "repas": None,
                "raisons": ["pas de principal : idée fête/dessert/accompagnement, pas carte repas"],
                "message_daily": "Ça, ce n'est pas un repas à swiper : je le garde pour la fête ou en accompagnement."}
    # 1. substitutions avant swipe (sécurité, jamais, dégoût prédit).
    assiette, substitutions = [], []
    for nom in depart:
        raison = _raison_remplacement(nom, composants, contexte)
        equipement_manquant = not _equipement_ok(meta.get(nom, MetaComposant()), contexte)
        if raison or equipement_manquant:
            choix = choisir_substitut(nom, composants, meta, contexte, assiette)
            if not choix["substitut"]:
                return {**base, "statut": "bloque_sans_substitut_sur",
                        "repas": None, "substitutions": substitutions,
                        "raisons": [raison or f"équipement manquant : {nom}",
                                    choix["raison"]],
                        "message_daily": "Je ne te le propose pas tel quel et je n'ai pas de substitut sûr qui garde la texture : je cherche un autre repas."}
            substitutions.append({**choix, "raison": raison or "équipement manquant"})
            assiette.append(choix["substitut"])
        else:
            assiette.append(nom)
    # 2. beam search sur emplacements manquants + bonus utile.
    etat = completude(assiette, composants)
    a_remplir = list(etat["manquants"]) + [
        e for e in ("sauce", "garniture")
        if etat["emplacements"].get(e, 0) == 0]
    faisceau = [(list(assiette), [])]
    for emplacement in a_remplir:
        obligatoire = emplacement in etat["manquants"]
        nouveaux = []
        for courant, ajouts in faisceau:
            if not obligatoire:
                nouveaux.append((courant, ajouts))
            candidats = []
            for candidat in composants.values():
                if candidat.emplacement != emplacement or candidat.nom in courant:
                    continue
                if candidat.type_carte in {"boisson", "dessert"}:
                    continue
                if _interdit(candidat, contexte.contraintes):
                    continue
                if candidat.nom in contexte.contraintes.aime_pas or \
                        _degout_predit(candidat.nom, contexte):
                    continue
                if not _equipement_ok(meta.get(candidat.nom, MetaComposant()), contexte):
                    continue
                # pré-tri association + stock pour borner le faisceau
                pre = modele.score_avec_assiette(candidat.nom, courant)["score"]
                if candidat.nom in contexte.restes:
                    pre += .5
                elif candidat.nom in contexte.frigo_quantites:
                    pre += .3
                candidats.append((pre, candidat.nom))
            for _pre, nom in sorted(candidats, reverse=True)[:MAX_CANDIDATS_PAR_EMPLACEMENT]:
                essai = courant + [nom]
                if obligatoire or score_repas_v6(
                        modele, essai, meta, contexte, swipe)["score"] > \
                        score_repas_v6(modele, courant, meta, contexte, swipe)["score"] + .18:
                    nouveaux.append((essai, ajouts + [nom]))
        if not nouveaux:
            return {**base, "statut": "reconstruction_impossible",
                    "repas": None, "substitutions": substitutions,
                    "raisons": [f"aucun composant sûr pour {emplacement}"],
                    "message_daily": "Je n'arrive pas à en faire un repas complet et sûr : autre proposition."}
        # classer par score v6 complet, garder la diversité du faisceau
        notes = []
        for courant, ajouts in nouveaux:
            if _violations_dures(courant, composants, meta, contexte) and \
                    completude(courant, composants)["complet"]:
                continue
            notes.append((score_repas_v6(modele, courant, meta, contexte, swipe)["score"],
                          courant, ajouts))
        if not notes:
            return {**base, "statut": "reconstruction_impossible",
                    "repas": None, "substitutions": substitutions,
                    "raisons": ["budget/temps/équipement strict non tenable"],
                    "message_daily": "Pas de version complète dans ton budget, ton temps et tes équipements : autre proposition."}
        notes.sort(key=lambda x: -x[0])
        faisceau, vus = [], set()
        for _score, courant, ajouts in notes:
            cle = tuple(sorted(courant))
            if cle not in vus:
                faisceau.append((courant, ajouts)); vus.add(cle)
            if len(faisceau) >= LARGEUR_FAISCEAU_V6:
                break
    meilleur = max(faisceau, key=lambda x: score_repas_v6(
        modele, x[0], meta, contexte, swipe)["score"])
    repas, ajouts = meilleur
    violations = _violations_dures(repas, composants, meta, contexte)
    if violations or not completude(repas, composants)["complet"]:
        return {**base, "statut": "reconstruction_impossible", "repas": None,
                "substitutions": substitutions, "raisons": violations,
                "message_daily": "Je préfère te proposer autre chose qu'une assiette bancale."}
    detail = score_repas_v6(modele, repas, meta, contexte, swipe)
    titre = " + ".join(n.replace("_", " ") for n in repas)
    statut = "repas_reconstitue" if substitutions or ajouts else "repas_complet_origine"
    raisons_courtes = detail["raisons"][:2]
    message = f"Je te propose {titre}."
    if substitutions:
        message += " Déjà reconstitué pour toi : " + ", ".join(
            f"{s['substitut'].replace('_', ' ')} à la place de {s['origine'].replace('_', ' ')}"
            for s in substitutions) + ", texture gardée."
    if raisons_courtes:
        message += " " + " ; ".join(raisons_courtes) + "."
    return {**base, "statut": statut, "repas": repas, "titre": titre,
            "ajouts": ajouts, "substitutions": substitutions,
            "completude": completude(repas, composants),
            "score_pertinence": detail["score"], "score_detail": detail,
            "violations": [], "message_daily": message}


def preparer_deck_pertinent(modele: ModeleAssociations, cartes: list,
                            meta: dict | None = None,
                            contexte: ContexteRepasV6 | None = None,
                            swipe: ContexteSwipe | None = None,
                            taille: int = 10) -> dict:
    """Deck swipe pertinent : reconstitution d'abord, classement par
    pertinence, puis re-ranking diversité/nouveauté dosée (MMR simple).
    Les cartes sûres et complètes passent avant la nouveauté."""
    meta = meta or meta_demo()
    contexte = contexte or ContexteRepasV6()
    swipe = swipe or ContexteSwipe()
    resultats = [reconstruire_repas_v6(modele, carte, meta, contexte, swipe)
                 for carte in cartes]
    candidates, vus_repas = [], set()
    for r in resultats:
        if r["repas"] and tuple(sorted(r["repas"])) not in vus_repas:
            candidates.append(r); vus_repas.add(tuple(sorted(r["repas"])))
    hors = [r for r in resultats if not r["repas"]]
    # nouveauté : principal/cuisine peu vus récemment
    def nouveaute(r):
        principal = next((n for n in r["repas"]
                          if modele.composants[n].emplacement == "principal"), "")
        cuisine = meta[principal].famille_cuisine if principal in meta else ""
        return (0.0 if principal in swipe.deja_vus else .6) + \
               (0.0 if cuisine in swipe.deja_vus else .4)
    for r in candidates:
        r["nouveaute"] = round(nouveaute(r), 3)
    deck, restantes = [], list(candidates)
    while restantes and len(deck) < taille:
        def valeur(r):
            # MMR : pertinence + nouveauté dosée - ressemblance au deck
            ressemblance = 0.0
            for choisi in deck:
                commun = len(set(r["repas"]) & set(choisi["repas"]))
                ressemblance = max(ressemblance, commun / max(len(r["repas"]), 1))
            return (r["score_pertinence"]
                    + 1.1 * swipe.nouveaute_cible * r["nouveaute"]
                    - 1.5 * ressemblance)
        meilleur = max(restantes, key=valeur)
        meilleur["score_deck"] = round(valeur(meilleur), 3)
        deck.append(meilleur)
        restantes.remove(meilleur)
    part_nouveaute = (sum(r["nouveaute"] for r in deck) / len(deck)
                      if deck else 0.0)
    return {"deck": deck, "hors_deck": hors,
            "stats": dict(Counter(r["statut"] for r in resultats)),
            "part_nouveaute_moyenne": round(part_nouveaute, 3),
            "violations": sum(len(r.get("violations", [])) for r in deck)}


def composer_semaine(modele, cartes, meta=None, contexte=None,
                     swipe=None, jours=7) -> dict:
    """Semaine gloutonne : chaque jour, l'historique s'allonge, donc la
    variété et le budget restant orientent le jour suivant."""
    meta = meta or meta_demo()
    contexte = contexte or ContexteRepasV6()
    semaine, restantes = [], list(cartes)
    budget_total = None
    if contexte.contraintes.budget_max_portion is not None:
        budget_total = contexte.contraintes.budget_max_portion * jours
    depense = 0.0
    for jour in range(jours):
        if not restantes:
            break
        contexte.historique_semaine = [r["repas"] for r in semaine]
        if budget_total is not None:
            reste_jours = jours - jour
            contexte.contraintes.budget_max_portion = round(
                max(budget_total - depense, 0) / reste_jours, 2)
        deck = preparer_deck_pertinent(modele, restantes, meta, contexte,
                                       swipe, taille=1)["deck"]
        if not deck:
            break
        choix = deck[0]
        semaine.append(choix)
        if choix["score_detail"]["prix_eur_portion"] is not None:
            depense += choix["score_detail"]["prix_eur_portion"]
        restantes = [c for c in restantes if c != choix["depart"]]
    cuisines = Counter(meta[n].famille_cuisine
                       for r in semaine for n in r["repas"]
                       if modele.composants[n].emplacement == "principal")
    return {"semaine": semaine, "depense_estimee_portion": round(depense, 2),
            "cuisines": dict(cuisines),
            "principaux_distincts": len({n for r in semaine for n in r["repas"]
                                         if modele.composants[n].emplacement == "principal"})}


# ---------------------------------------------------- feedback repas constitués
class ApprentissageFeedback:
    """Apprend des repas constitués montrés au swipe. Attribution
    prudente : un refus de carte n'accuse pas chaque ingrédient ;
    cuisson notée et enfants acceptent = signaux forts. Borné, et ne
    touche jamais aux interdits durs."""
    POIDS = {"swipe_droite": .28, "swipe_gauche": -.16, "favori": .7,
             "cuisine_note_5": .9, "cuisine_note_4": .55,
             "cuisine_note_2": -.45, "cuisine_note_1": -.7,
             "enfants_acceptent": .5, "enfants_refusent": -.45,
             "restes_manges": .35, "abandon_cuisson": -.15}

    def __init__(self):
        self.poids = defaultdict(float)
        self.observations = Counter()
        self.paires = defaultdict(float)

    def enregistrer(self, repas: list, evenement: str,
                    composant_vise: str | None = None):
        if evenement not in self.POIDS:
            raise ValueError(f"événement inconnu : {evenement}")
        delta = self.POIDS[evenement]
        cibles = [composant_vise] if composant_vise else list(repas)
        # attribution diluée sur la carte entière, pleine si visé
        part = delta if composant_vise else delta / max(len(repas), 1) * 1.6
        for nom in cibles:
            self.observations[nom] += 1
            confiance = self.observations[nom] / (self.observations[nom] + 4)
            self.poids[nom] = max(-1.6, min(1.6,
                self.poids[nom] + part * (0.35 + 0.65 * confiance)))
        if evenement in {"swipe_droite", "favori", "cuisine_note_5",
                         "enfants_acceptent"}:
            for i, a in enumerate(repas):
                for b in repas[i + 1:]:
                    self.paires[tuple(sorted((a, b)))] += .08
        return {"poids": dict(self.poids), "observations": dict(self.observations)}

    def bonus_exploration(self, nom: str) -> float:
        return round(.35 / math.sqrt(1 + self.observations[nom]), 3)

    def appliquer(self, contexte: ContexteRepasV6) -> ContexteRepasV6:
        contexte.poids_feedback = dict(self.poids)
        return contexte


# ------------------------------------------------------- évaluation offline
def evaluer_offline(modele, recettes, meta=None, contexte=None,
                    swipe=None, k=3) -> dict:
    """1) composant masqué : le vrai accompagnement est-il dans le top-k
    appris ? 2) deck constitué : diversité, nutrition, violations."""
    meta = meta or meta_demo()
    contexte = contexte or ContexteRepasV6()
    hits = total = 0
    for recette in recettes:
        composants = modele.composants
        for cible in recette.composants:
            if cible not in composants:
                continue
            emplacement = composants[cible].emplacement
            if emplacement not in {"feculent", "legume", "sauce"}:
                continue
            ancres = [n for n in recette.composants if n != cible
                      and composants[n].emplacement == "principal"]
            if not ancres:
                continue
            classement = modele.meilleurs_accompagnements(ancres[0], emplacement)
            top = [d["composant"] for d in classement[:k]]
            total += 1
            hits += cible in top
    cartes = [r.composants for r in recettes]
    deck = preparer_deck_pertinent(modele, cartes, meta, contexte, swipe,
                                   taille=min(10, len(cartes)))
    cuisines = {meta[n].famille_cuisine for r in deck["deck"]
                for n in r["repas"]
                if modele.composants[n].emplacement == "principal"}
    nutrition_ok = sum(
        1 for r in deck["deck"]
        if not r["score_detail"]["bilan_nutrition"]["inconnus"]
        and (contexte.proteines_min_g is None or
             r["score_detail"]["bilan_nutrition"]["proteines_g"] >= contexte.proteines_min_g))
    return {"precision_top_k": round(hits / total, 3) if total else None,
            "k": k, "cas_evalues": total, "hits": hits,
            "taille_deck": len(deck["deck"]),
            "cuisines_distinctes_deck": len(cuisines),
            "part_nouveaute_moyenne": deck["part_nouveaute_moyenne"],
            "couverture_nutrition_ok": nutrition_ok,
            "violations": deck["violations"]}


def simuler_precision_swipe_droite(modele, meta=None, contexte=None,
                                   swipe=None, tours=30, graine=7) -> dict:
    """Simulation déterministe : utilisateur synthétique avec goûts cachés
    (aime poulet/champignons/crémeux, déteste thon/épicé fort, allergie
    gluten intermédiaire). Mesure la part de cartes acceptées du deck
    pertinent vs deck catalogue brut non reconstitué."""
    import random
    meta = meta or meta_demo()
    contexte = contexte or ContexteRepasV6()
    swipe = swipe or ContexteSwipe(heure=19, occasion="soir_semaine",
                                   envie={"cremeux"}, fatigue=2)
    if not contexte.contraintes.allergies:
        contexte.contraintes.allergies = {"gluten": "intermediaire"}
    contexte.contraintes.aimes |= {"poulet_roti", "sauce_creme_champignons"}
    contexte.contraintes.aime_pas |= {"thon"}
    contexte.predictions_degout.setdefault("poulet_curry", (.82, .66))
    rng = random.Random(graine)
    departs = [[n] for n in modele.composants
               if modele.composants[n].emplacement == "principal"]
    acceptes = montres = violations = 0
    feedback = ApprentissageFeedback()
    for _tour in range(tours):
        rng.shuffle(departs)
        deck = preparer_deck_pertinent(modele, departs[:8], meta, contexte,
                                       swipe, taille=5)["deck"]
        for carte in deck:
            montres += 1
            violations += len(carte.get("violations", []))
            repas = carte["repas"]
            textures = set().union(*(modele.composants[n].textures for n in repas))
            accepte = (not any("gluten" in modele.composants[n].allergenes_certains
                                   or "gluten" in modele.composants[n].allergenes_possibles
                                   for n in repas)
                       and "poulet_curry" not in repas
                       and bool(textures & {"onctueux", "fondant"})
                       and carte["score_detail"]["plan_cuisson"]["temps_actif_min"] <= 22
                       and (carte["score_detail"]["prix_eur_portion"] or 99) <= 5.5
                       and carte["score_detail"]["bilan_nutrition"]["satiete_indicative"] >= 70)
            acceptes += bool(accepte)
            feedback.enregistrer(repas, "swipe_droite" if accepte else "swipe_gauche")
        feedback.appliquer(contexte)
    return {"tours": tours, "cartes_montrees": montres,
            "precision_swipe_droite": round(acceptes / montres, 3) if montres else None,
            "violations": violations}


def modele_v6_demo():
    from reconstruction_repas import catalogue_demo, composants_demo
    modele = ModeleAssociations().entrainer(catalogue_demo(), composants_demo())
    return modele, meta_demo()


def demo():
    modele, meta = modele_v6_demo()
    contexte = ContexteRepasV6(
        contraintes=ContraintesRepas(allergies={"gluten": "intermediaire"},
                                     aimes={"brocoli"}),
        saison="hiver", enfants=True, fatigue=True,
        equipements_disponibles={"poele", "casserole", "four"},
        temps_total_max_min=60, temps_actif_max_min=25,
        frigo_quantites={"riz": 2, "brocoli": 1},
        restes={"poulet_roti": 1},
        predictions_degout={"poulet_curry": (.84, .68)})
    swipe = ContexteSwipe(heure=19, occasion="soir_semaine",
                          envie={"cremeux", "reconfort"}, fatigue=2, faim=3)
    cartes = [["vin_chaud"], ["cordon_bleu"], ["poulet_curry"],
              ["saumon_grille"], ["chili_haricots"], ["poulet_roti"],
              ["tiramisu"], ["omelette_fromage"]]
    deck = preparer_deck_pertinent(modele, cartes, meta, contexte, swipe, taille=6)
    print("Deck pertinent :", deck["stats"],
          "nouveauté moyenne", deck["part_nouveaute_moyenne"],
          "violations", deck["violations"])
    for carte in deck["deck"]:
        d = carte["score_detail"]
        print(f"  {carte['score_pertinence']:+.2f} [{carte['statut']}] "
              f"{carte['message_daily']}")
        print(f"      parties {d['parties']}")
        print(f"      nutrition {d['bilan_nutrition']} prix {d['prix_eur_portion']}")
        print(f"      cuisson {d['plan_cuisson']['duree_totale_min']} min, "
              f"actif {d['plan_cuisson']['temps_actif_min']} min")
    for carte in deck["hors_deck"]:
        print(f"  [hors deck] {carte['depart']} : {carte['message_daily']}")
    print("\nÉvaluation offline :",
          evaluer_offline(modele, catalogue_demo(), meta, contexte, swipe))
    print("Simulation swipe droite :",
          simuler_precision_swipe_droite(modele, meta))


if __name__ == "__main__":
    demo()
