#!/usr/bin/env python3
"""Moteur de reconstruction de repas DeliSwipe — v5 (prototype).

Demande Jérémy (18 déc. 2026, 21 h 03) : « Crée un moteur de
reconstruction qui apprendra grâce aux recettes dispo de ce qui va
ensemble ou non », après avoir vu au swipe du vin chaud et un cordon
bleu seuls : le swipe doit proposer des **repas**, pas des recettes
isolées.

Ce que la v5 ajoute aux v1–v4 (goût, foyer, substitution,
reconstitution pré-swipe), sans les modifier :

1. APPRENTISSAGE depuis le catalogue de recettes disponible :
   cooccurrences ingrédient↔ingrédient, composant↔composant,
   protéine↔féculent, protéine↔sauce, légume↔sauce, textures et
   cuisines qui reviennent ensemble. Mesures : support, Jaccard,
   probabilités conditionnelles dans les deux sens, PMI lissé, et
   confiance qui monte avec le nombre de recettes preuves.
2. CE QUI NE VA PAS ENSEMBLE, honnêtement : l'absence dans le
   catalogue ne prouve pas une incompatibilité. Le moteur distingue
   (a) les incompatibilités structurelles (une boisson n'est pas un
   repas, deux plats principaux se concurrencent, un dessert ne
   complète pas un plat salé dans la même carte), (b) les paires
   « probablement pas ensemble » : fréquentes séparément, presque
   jamais ensemble alors qu'on les attendrait — signal faible, dit
   comme tel, jamais un interdit déguisé, (c) les interdits durs de
   l'utilisateur (allergies, « jamais », régime) qui restent le
   filtre v3, avant tout score.
3. REPAS COMPLET avant swipe : une carte swipe repas exige un plat
   principal substantiel + féculent (ou légume substantiel) +
   légume/accompagnement, sauce ou garniture en bonus. Boisson seule
   (vin chaud), sauce seule, dessert seul, accompagnement seul :
   hors deck repas, avec raison. Plat principal seul (cordon bleu) :
   reconstruit en repas complet avec les accompagnements que le
   catalogue associe à ce type de plat, ou hors deck si impossible.
4. RECONSTRUCTION par recherche en faisceau (beam search) : compléter
   les emplacements manquants (féculent, légume, sauce, garniture)
   en maximisant les associations apprises, la cohérence cuisine,
   le contraste de textures, le goût du foyer, le frigo et le budget,
   sous contraintes dures. Chaque ajout est expliqué avec ses
   preuves catalogue (« frites avec cordon bleu : vu dans N recettes,
   association forte »).

Règles santé PR #4 inchangées : l'apprentissage ne ressuscite jamais
un ingrédient interdit, « possiblement présent » et étiquette prime
restent l'affaire des v3/v4 ; ici les allergènes déclarés des
composants ajoutés sont recalculés en union et affichés.

Rien en production, moteur compacté intouché : relecture Claude,
feu vert Jérémy.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field

# --------------------------------------------------------------- seuils
# Association « forte » : PMI lissé et confiance minimaux.
SEUIL_PMI_FORT = 0.8
SEUIL_CONFIANCE_FORTE = 0.45
# Paire « probablement pas ensemble » : attendue au moins ce nombre de
# fois sous indépendance, observée au plus ce ratio de l'attendu.
ATTENDU_MIN_INCOMPATIBLE = 2.0
RATIO_MAX_INCOMPATIBLE = 0.25
# Beam search reconstruction.
LARGEUR_FAISCEAU = 24
MAX_AJOUTS = 4

AVERTISSEMENT_ETIQUETTE = ("DeliSwipe fait attention mais n'est pas "
                           "infaillible : vérifie toujours les étiquettes.")

# Emplacements d'un repas complet swipe. Le principal est obligatoire,
# féculent et légume rendent l'assiette complète, sauce/garniture
# sont des bonus appris, jamais des substituts d'assiette.
EMPLACEMENTS_REPAS = ("principal", "feculent", "legume")
EMPLACEMENTS_BONUS = ("sauce", "garniture")
# Types qui ne sont jamais un repas swipe à eux seuls.
TYPES_NON_REPAS = {"boisson", "sauce", "dessert", "accompagnement",
                   "garniture", "entree", "collation"}


# ------------------------------------------------------------ composants
@dataclass
class Composant:
    """Un élément d'assiette : ingrédient ou préparation composée
    (cordon bleu, sauce béchamel…). En réel : table 448 PR #4 +
    recettes composées du catalogue, rôles et allergènes sourcés."""
    nom: str
    emplacement: str            # principal|feculent|legume|sauce|garniture|boisson|dessert
    type_carte: str = "repas"   # repas|boisson|sauce|dessert|accompagnement…
    cuisine: str = "familiale"
    textures: set = field(default_factory=set)
    saveurs: set = field(default_factory=set)
    allergenes_certains: set = field(default_factory=set)
    allergenes_possibles: set = field(default_factory=set)
    allergenes_traces: set = field(default_factory=set)
    prix_eur_portion: float | None = None   # None = prix inconnu
    temps_min: int = 10
    viande: bool = False
    produit_animal: bool = False
    alcool: bool = False


@dataclass
class RecetteCatalogue:
    """Une recette du catalogue disponible = un exemple positif
    d'association. Pas d'exemple négatif : l'absence n'est pas une
    incompatibilité prouvée."""
    titre: str
    composants: list            # noms de composants
    cuisine: str = "familiale"
    type_carte: str = "repas"


@dataclass
class ContraintesRepas:
    """Contraintes dures et préférences pour la reconstruction.
    Allergies/jamais/régime excluent avant tout score (filtre v3)."""
    allergies: dict = field(default_factory=dict)   # allergène -> niveau
    jamais: set = field(default_factory=set)
    regime: str | None = None                       # vegetarien|vegan
    grossesse: bool = False
    aimes: set = field(default_factory=set)
    aime_pas: set = field(default_factory=set)
    frigo: set = field(default_factory=set)
    budget_max_portion: float | None = None
    budget_strict: bool = False
    temps_max_min: int | None = None
    cuisine_souhaitee: str | None = None


# ------------------------------------------------------------- apprentissage
class ModeleAssociations:
    """Apprend ce qui va ensemble depuis les recettes disponibles.

    Pour chaque paire (a, b) : support (recettes avec les deux),
    fréquences marginales, Jaccard, P(b|a), P(a|b), PMI lissé
    log2((support+α)·N / ((freq_a+α)(freq_b+α))) et confiance
    support/(support+3). Même apprentissage aux niveaux emplacement,
    cuisine et texture, pour généraliser aux composants rares :
    un cordon bleu jamais vu avec des frites hérite de l'association
    « principal pané ↔ féculent croustillant » si le catalogue la
    montre ailleurs.
    """

    def __init__(self, alpha: float = 0.5):
        self.alpha = alpha
        self.n_recettes = 0
        self.freq = Counter()                 # composant -> recettes
        self.paires = Counter()               # (a,b) triés -> support
        self.exemples = defaultdict(list)     # paire -> titres preuves
        self.freq_emplacement = Counter()
        self.paires_emplacement = Counter()
        self.freq_cuisine_comp = Counter()    # (cuisine, composant)
        self.freq_texture = Counter()
        self.paires_texture = Counter()
        self.composants: dict[str, Composant] = {}

    # -- entraînement -------------------------------------------------
    def entrainer(self, recettes: list, composants: dict):
        self.composants = composants
        for recette in recettes:
            noms = sorted(set(recette.composants))
            self.n_recettes += 1
            for nom in noms:
                self.freq[nom] += 1
                self.freq_cuisine_comp[(recette.cuisine, nom)] += 1
                comp = composants.get(nom)
                if comp:
                    self.freq_emplacement[comp.emplacement] += 1
                    for texture in comp.textures:
                        self.freq_texture[texture] += 1
            for i, a in enumerate(noms):
                for b in noms[i + 1:]:
                    self.paires[(a, b)] += 1
                    if len(self.exemples[(a, b)]) < 3:
                        self.exemples[(a, b)].append(recette.titre)
                    ca, cb = composants.get(a), composants.get(b)
                    if ca and cb:
                        paire_emp = tuple(sorted((ca.emplacement,
                                                  cb.emplacement)))
                        self.paires_emplacement[paire_emp] += 1
                        for ta in ca.textures:
                            for tb in cb.textures:
                                if ta != tb:
                                    self.paires_texture[
                                        tuple(sorted((ta, tb)))] += 1
        return self

    # -- mesures --------------------------------------------------------
    def _mesures(self, support: int, freq_a: int, freq_b: int) -> dict:
        n = max(self.n_recettes, 1)
        alpha = self.alpha
        pmi = math.log2((support + alpha) * n /
                        ((freq_a + alpha) * (freq_b + alpha)))
        union = freq_a + freq_b - support
        return {
            "support": support,
            "jaccard": round(support / union, 3) if union else 0.0,
            "p_b_sachant_a": round((support + alpha) / (freq_a + 2 * alpha), 3),
            "p_a_sachant_b": round((support + alpha) / (freq_b + 2 * alpha), 3),
            "pmi": round(pmi, 3),
            "confiance": round(support / (support + 3.0), 3),
            "attendu_independance": round(freq_a * freq_b / n, 2),
        }

    def association(self, a: str, b: str) -> dict:
        """Force d'association apprise entre deux composants, avec
        preuves et verdict honnête sur le niveau de certitude."""
        if a == b:
            return {"a": a, "b": b, "verdict": "meme_composant",
                    "score": 0.0, "support": self.freq[a], "preuves": []}
        paire = tuple(sorted((a, b)))
        support = self.paires[paire]
        mesures = self._mesures(support, self.freq[a], self.freq[b])
        # généralisation par emplacements : principal↔féculent etc.
        ca, cb = self.composants.get(a), self.composants.get(b)
        bonus_emplacement = 0.0
        if ca and cb:
            paire_emp = tuple(sorted((ca.emplacement, cb.emplacement)))
            support_emp = self.paires_emplacement[paire_emp]
            if support_emp:
                bonus_emplacement = min(0.35, 0.08 * math.log2(1 + support_emp))
        score = (0.55 * max(-1.5, min(2.5, mesures["pmi"])) / 2.5
                 + 0.30 * mesures["jaccard"] * 3
                 + 0.15 * max(mesures["p_b_sachant_a"],
                              mesures["p_a_sachant_b"])
                 + bonus_emplacement)
        if self.freq[a] == 0 or self.freq[b] == 0:
            # Jamais vu au catalogue : le PMI lissé serait trompeur,
            # aucune association apprise, seulement la généralisation
            # d'emplacement éventuelle, plafonnée bas.
            score = min(bonus_emplacement, 0.2)
        elif support == 0:
            # Jamais vus ensemble : pas une incompatibilité prouvée,
            # mais aucun bonus d'association directe non plus.
            score = min(score, 0.35)
        score = round(max(-1.0, min(1.5, score)), 3)

        if support == 0 and (self.freq[a] == 0 or self.freq[b] == 0):
            verdict = "inconnu_catalogue"
        elif (mesures["attendu_independance"] >= ATTENDU_MIN_INCOMPATIBLE
              and support <= RATIO_MAX_INCOMPATIBLE
              * mesures["attendu_independance"]):
            # Fréquents séparément, presque jamais ensemble : signal
            # faible d'incompatibilité, pas une preuve.
            verdict = "probablement_pas_ensemble"
        elif (mesures["pmi"] >= SEUIL_PMI_FORT
              and mesures["confiance"] >= SEUIL_CONFIANCE_FORTE):
            verdict = "va_bien_ensemble"
        elif support > 0 and mesures["pmi"] > 0:
            verdict = "va_ensemble"
        elif support > 0:
            verdict = "neutre_vu_ensemble"
        else:
            verdict = "jamais_vu_ensemble_sans_preuve"
        return {"a": a, "b": b, "score": score, "verdict": verdict,
                **mesures, "preuves": list(self.exemples[paire])}

    def score_avec_assiette(self, candidat: str, assiette: list) -> dict:
        """Score moyen d'un candidat contre tout ce qui est déjà dans
        l'assiette, avec la meilleure preuve et les alertes."""
        if not assiette:
            return {"score": 0.0, "details": [], "alertes": []}
        details = [self.association(candidat, autre) for autre in assiette]
        score = sum(d["score"] for d in details) / len(details)
        alertes = [d for d in details
                   if d["verdict"] == "probablement_pas_ensemble"]
        # une paire probablement incompatible pénalise fort, sans
        # devenir un interdit : le catalogue peut simplement manquer
        # de cette combinaison.
        score -= 0.45 * len(alertes)
        return {"score": round(score, 3), "details": details,
                "alertes": alertes}

    def meilleurs_accompagnements(self, nom: str, emplacement: str,
                                  n: int = 5) -> list:
        """Ce que le catalogue associe le plus à un composant, pour un
        emplacement donné (ex. féculents avec cordon bleu)."""
        candidats = [c for c in self.composants.values()
                     if c.emplacement == emplacement and c.nom != nom]
        classes = sorted(
            ({"composant": c.nom, **self.association(nom, c.nom)}
             for c in candidats),
            key=lambda d: -d["score"])
        return classes[:n]

    def paires_incompatibles_probables(self, n: int = 10) -> list:
        """Paires fréquentes séparément, presque jamais ensemble.
        À relire par un humain avant d'en faire des règles."""
        noms = sorted(self.freq)
        out = []
        for i, a in enumerate(noms):
            for b in noms[i + 1:]:
                assoc = self.association(a, b)
                if assoc["verdict"] == "probablement_pas_ensemble":
                    out.append(assoc)
        return sorted(out, key=lambda d: -d["attendu_independance"])[:n]


# ------------------------------------------------------- repas complet ?
def completude(noms: list, composants: dict) -> dict:
    """L'assiette est-elle un repas swipe ? Principal substantiel +
    féculent + légume. Boisson/dessert/sauce seuls : non, avec raison.
    C'est le garde-fou « vin chaud / cordon bleu seul » de Jérémy."""
    comps = [composants[n] for n in noms if n in composants]
    emplacements = Counter(c.emplacement for c in comps)
    types = {c.type_carte for c in comps}
    raisons = []
    if not comps:
        return {"complet": False, "manquants": list(EMPLACEMENTS_REPAS),
                "raisons": ["assiette vide"], "emplacements": {}}
    if types <= TYPES_NON_REPAS or emplacements["principal"] == 0:
        raisons.append("pas de plat principal : ce n'est pas un repas swipe")
    manquants = [e for e in EMPLACEMENTS_REPAS if emplacements[e] == 0]
    if "feculent" in manquants:
        raisons.append("féculent manquant : assiette pas rassasiante")
    if "legume" in manquants:
        raisons.append("légume/accompagnement frais manquant")
    if emplacements["principal"] > 1:
        raisons.append("plusieurs plats principaux : ils se concurrencent")
    if emplacements["boisson"] and emplacements["principal"] == 0:
        raisons.append("boisson seule (ex. vin chaud) : idée fête, pas repas")
    if emplacements["dessert"] and emplacements["principal"]:
        raisons.append("dessert dans la carte repas : le proposer à part")
    complet = (not manquants and emplacements["principal"] == 1
               and not (types <= TYPES_NON_REPAS))
    return {"complet": complet, "manquants": manquants,
            "raisons": raisons, "emplacements": dict(emplacements)}


def _interdit(comp: Composant, contraintes: ContraintesRepas) -> str | None:
    """Filtre dur v3 : aucun score d'association ne le contourne."""
    if comp.nom in contraintes.jamais:
        return f"ingrédient « jamais » : {comp.nom}"
    if contraintes.regime == "vegetarien" and comp.viande:
        return f"régime végétarien : {comp.nom}"
    if contraintes.regime == "vegan" and comp.produit_animal:
        return f"régime vegan : {comp.nom}"
    if contraintes.grossesse and comp.alcool:
        return f"grossesse, alcool : {comp.nom}"
    for allergene, niveau in contraintes.allergies.items():
        if allergene in comp.allergenes_certains:
            return f"allergène certain : {allergene} ({comp.nom})"
        if niveau in ("strict", "intermediaire") and \
                allergene in comp.allergenes_possibles:
            return f"possiblement présent : {allergene} ({comp.nom})"
        if niveau == "strict" and allergene in comp.allergenes_traces:
            return f"traces possibles : {allergene} ({comp.nom})"
    return None


def _bilan(noms: list, composants: dict) -> dict:
    certains, possibles, traces = set(), set(), set()
    prix, prix_inconnus, temps = 0.0, [], 0
    for nom in noms:
        comp = composants[nom]
        certains |= comp.allergenes_certains
        possibles |= comp.allergenes_possibles
        traces |= comp.allergenes_traces
        temps = max(temps, comp.temps_min)
        if comp.prix_eur_portion is None:
            prix_inconnus.append(nom)
        else:
            prix += comp.prix_eur_portion
    possibles -= certains
    traces -= certains | possibles
    return {"allergenes_certains": sorted(certains),
            "allergenes_possibles": sorted(possibles),
            "allergenes_traces": sorted(traces),
            "prix_eur_portion": None if prix_inconnus else round(prix, 2),
            "prix_inconnus": sorted(prix_inconnus),
            "temps_min_estime": temps,
            "avertissement_etiquette": AVERTISSEMENT_ETIQUETTE}


# ---------------------------------------------------------- reconstruction
def reconstruire_repas(modele: ModeleAssociations, depart: list,
                       contraintes: ContraintesRepas | None = None) -> dict:
    """Complète une assiette incomplète en repas swipe, par beam
    search sur les emplacements manquants puis bonus sauce/garniture
    si l'association apprise est forte. Chaque ajout expliqué."""
    contraintes = contraintes or ContraintesRepas()
    composants = modele.composants
    depart = [n for n in depart if n in composants]
    base = {"depart": list(depart),
            "avertissement_etiquette": AVERTISSEMENT_ETIQUETTE}

    # interdits durs dans le départ : on ne reconstruit pas autour
    interdits = [(n, _interdit(composants[n], contraintes)) for n in depart]
    interdits = [(n, r) for n, r in interdits if r]
    if interdits:
        return {**base, "statut": "bloque_contrainte_dure",
                "repas": None, "ajouts": [],
                "raisons": [r for _n, r in interdits],
                "message_daily": ("Je ne te propose pas ça au swipe : "
                                  + "; ".join(r for _n, r in interdits)
                                  + ". Je cherche un autre repas.")}

    etat = completude(depart, composants)
    # boisson/dessert/sauce seuls : pas un repas à compléter en douce,
    # c'est une autre carte (fête, dessert, accompagnement).
    if depart and all(composants[n].type_carte in TYPES_NON_REPAS
                      for n in depart):
        return {**base, "statut": "pas_un_repas", "repas": None,
                "ajouts": [], "raisons": etat["raisons"],
                "message_daily": (
                    "Ça, ce n'est pas un repas à swiper : je le garde "
                    "pour les idées fête ou en accompagnement, et je te "
                    "propose un vrai repas à la place.")}

    manquants = list(etat["manquants"])
    # emplacements à remplir : manquants obligatoires, puis bonus si
    # le catalogue les associe fortement (décidé dans le faisceau).
    a_remplir = manquants + [e for e in EMPLACEMENTS_BONUS
                             if etat["emplacements"].get(e, 0) == 0]

    def score_candidat(nom: str, assiette: list) -> tuple:
        comp = composants[nom]
        assoc = modele.score_avec_assiette(nom, assiette)
        score = 2.2 * assoc["score"]
        raisons = []
        meilleure = max(assoc["details"], key=lambda d: d["score"],
                        default=None)
        if meilleure and meilleure["support"]:
            raisons.append(
                f"{nom} va avec {meilleure['b'] if meilleure['a'] == nom else meilleure['a']} "
                f"(vu dans {meilleure['support']} recette(s)"
                + (f" : {meilleure['preuves'][0]}" if meilleure["preuves"] else "")
                + ")")
        elif meilleure:
            raisons.append(f"{nom} : association généralisée par emplacement, "
                           f"pas encore vue telle quelle au catalogue")
        for alerte in assoc["alertes"]:
            raisons.append(
                f"⚠ {alerte['a']} + {alerte['b']} presque jamais ensemble "
                f"au catalogue (attendu {alerte['attendu_independance']}, "
                f"vu {alerte['support']}) : probablement pas ensemble")
        # cohérence cuisine avec l'assiette
        cuisines = Counter(composants[n].cuisine for n in assiette)
        if cuisines and comp.cuisine == cuisines.most_common(1)[0][0]:
            score += 0.35
            raisons.append(f"même cuisine ({comp.cuisine})")
        if contraintes.cuisine_souhaitee == comp.cuisine:
            score += 0.3
        # contraste de textures : croustillant + fondant/frais > tout mou
        textures_assiette = set().union(
            *(composants[n].textures for n in assiette)) if assiette else set()
        nouvelles = comp.textures - textures_assiette
        if nouvelles:
            score += 0.12 * len(nouvelles)
            raisons.append(f"texture en plus : {', '.join(sorted(nouvelles))}")
        if comp.nom in contraintes.aimes:
            score += 0.9
            raisons.append(f"tu aimes {comp.nom}")
        if comp.nom in contraintes.aime_pas:
            score -= 1.4
            raisons.append(f"tu aimes moins {comp.nom}")
        if comp.nom in contraintes.frigo:
            score += 0.7
            raisons.append(f"{comp.nom} déjà au frigo")
        if comp.prix_eur_portion is not None:
            score -= 0.15 * comp.prix_eur_portion
        return score, raisons

    # faisceau : états = (score, assiette, ajouts expliqués)
    faisceau = [(0.0, list(depart), [])]
    for emplacement in a_remplir:
        obligatoire = emplacement in manquants
        nouveaux = []
        for score_etat, assiette, ajouts in faisceau:
            if not obligatoire:
                # bonus seulement si association forte, sinon on garde
                # l'assiette telle quelle (pas de sauce forcée).
                nouveaux.append((score_etat, assiette, ajouts))
            candidats = [c for c in composants.values()
                         if c.emplacement == emplacement
                         and c.nom not in assiette
                         and c.type_carte not in TYPES_NON_REPAS
                         and _interdit(c, contraintes) is None]
            for candidat in candidats:
                points, raisons = score_candidat(candidat.nom, assiette)
                if not obligatoire and points < 0.55:
                    continue        # bonus faible : ne pas forcer
                nouveaux.append((score_etat + points,
                                 assiette + [candidat.nom],
                                 ajouts + [{"composant": candidat.nom,
                                            "emplacement": emplacement,
                                            "score": round(points, 2),
                                            "raisons": raisons}]))
        if not nouveaux:
            return {**base, "statut": "reconstruction_impossible",
                    "repas": None, "ajouts": [],
                    "raisons": [f"aucun composant sûr pour l'emplacement "
                                f"{emplacement} avec tes contraintes"],
                    "message_daily": (
                        "Je n'arrive pas à en faire un repas complet et "
                        "sûr pour toi : je te propose autre chose plutôt "
                        "qu'une assiette bancale.")}
        faisceau = sorted(nouveaux, key=lambda e: -e[0])[:LARGEUR_FAISCEAU]
        if len(faisceau[0][2]) > MAX_AJOUTS:
            break

    # filtrer budget/temps stricts sur le bilan recalculé
    retenus = []
    for score_etat, assiette, ajouts in faisceau:
        bilan = _bilan(assiette, composants)
        if contraintes.budget_strict and \
                contraintes.budget_max_portion is not None:
            if bilan["prix_eur_portion"] is None or \
                    bilan["prix_eur_portion"] > contraintes.budget_max_portion:
                continue
        if contraintes.temps_max_min is not None and \
                bilan["temps_min_estime"] > contraintes.temps_max_min:
            continue
        retenus.append((score_etat, assiette, ajouts, bilan))
    if not retenus:
        return {**base, "statut": "reconstruction_impossible",
                "repas": None, "ajouts": [],
                "raisons": ["budget strict ou temps max non tenable "
                            "(prix inconnu jamais deviné)"],
                "message_daily": ("Je n'ai pas de version complète dans "
                                  "ton budget/temps : je te propose "
                                  "autre chose.")}
    score_etat, assiette, ajouts, bilan = retenus[0]
    etat_final = completude(assiette, composants)
    titre = " + ".join(n.replace("_", " ") for n in assiette)
    if not ajouts:
        statut = "repas_complet_origine"
        message = f"Je te propose {titre}."
    else:
        statut = "repas_reconstruit"
        morceaux = ", ".join(a["composant"].replace("_", " ")
                             for a in ajouts)
        message = (f"Je te propose un vrai repas : {titre}. "
                   f"J'ai ajouté {morceaux}, parce que le catalogue les "
                   f"associe à ce type de plat. Si tu veux autre chose, "
                   f"swipe, j'apprends.")
    return {**base, "statut": statut, "repas": assiette, "titre": titre,
            "ajouts": ajouts, "score": round(score_etat, 2),
            "completude": etat_final, "bilan": bilan,
            "message_daily": message}


def preparer_deck_repas(modele: ModeleAssociations, cartes: list,
                        contraintes: ContraintesRepas | None = None) -> dict:
    """Toutes les cartes passent par le garde-fou repas avant swipe :
    complètes telles quelles, incomplètes reconstruites, non-repas et
    bloquées hors deck avec raison. Jamais de vin chaud seul au swipe
    repas."""
    resultats = [reconstruire_repas(modele, carte, contraintes)
                 for carte in cartes]
    deck = [r for r in resultats if r["repas"]]
    hors = [r for r in resultats if not r["repas"]]
    stats = Counter(r["statut"] for r in resultats)
    return {"deck": deck, "hors_deck": hors, "stats": dict(stats)}


# ------------------------------------------------------- catalogue démo
def composants_demo() -> dict:
    """Échantillon démo aligné sur les cas de Jérémy. En réel :
    table 448 PR #4 + composants des recettes du catalogue."""
    def C(nom, emplacement, type_carte="repas", cuisine="familiale",
          textures=(), saveurs=(), certains=(), possibles=(), traces=(),
          prix=1.5, temps=15, **kw):
        return Composant(nom, emplacement, type_carte, cuisine,
                         set(textures), set(saveurs), set(certains),
                         set(possibles), set(traces), prix, temps, **kw)
    liste = [
        C("cordon_bleu", "principal", textures={"croustillant", "fondant"},
          certains={"gluten", "lait", "oeufs"}, prix=2.8, temps=20,
          viande=True, produit_animal=True),
        C("escalope_panee", "principal", textures={"croustillant", "tendre"},
          certains={"gluten", "oeufs"}, prix=2.6, temps=18,
          viande=True, produit_animal=True),
        C("poulet_roti", "principal", textures={"tendre", "juteux"},
          prix=2.4, temps=50, viande=True, produit_animal=True),
        C("poulet_curry", "principal", cuisine="indienne",
          textures={"tendre", "onctueux"}, saveurs={"epice"},
          possibles={"sulfites"}, prix=2.7, temps=30,
          viande=True, produit_animal=True),
        C("boeuf_bourguignon", "principal", cuisine="francaise",
          textures={"fondant", "onctueux"}, possibles={"sulfites"},
          prix=3.4, temps=120, viande=True, produit_animal=True),
        C("saumon_grille", "principal", textures={"fondant", "gras"},
          certains={"poissons"}, prix=3.8, temps=15,
          viande=True, produit_animal=True),
        C("cabillaud_poele", "principal", textures={"floconneux", "tendre"},
          certains={"poissons"}, possibles={"mollusques", "crustaces"},
          prix=3.2, temps=15, viande=True, produit_animal=True),
        C("boulettes_tomate", "principal", cuisine="italienne",
          textures={"moelleux", "onctueux"}, possibles={"soja", "lait"},
          prix=2.5, temps=35, viande=True, produit_animal=True),
        C("chili_haricots", "principal", cuisine="mexicaine",
          textures={"fondant", "onctueux"}, saveurs={"epice"},
          possibles={"gluten", "lupin"}, prix=1.6, temps=30),
        C("omelette_fromage", "principal", textures={"tendre", "fondant"},
          certains={"oeufs", "lait"}, prix=1.4, temps=10,
          produit_animal=True),
        C("tofu_saute", "principal", cuisine="asiatique",
          textures={"ferme", "tendre"}, certains={"soja"},
          prix=1.9, temps=15),
        C("frites", "feculent", textures={"croustillant", "fondant"},
          possibles={"gluten"}, prix=0.9, temps=25),
        C("puree", "feculent", textures={"onctueux", "fondant"},
          certains={"lait"}, prix=0.8, temps=25, produit_animal=True),
        C("riz", "feculent", textures={"granuleux", "tendre"},
          possibles={"gluten"}, prix=0.5, temps=15),
        C("pates", "feculent", cuisine="italienne",
          textures={"tendre", "moelleux"}, certains={"gluten"},
          possibles={"oeufs"}, prix=0.6, temps=12),
        C("pommes_terre_roties", "feculent",
          textures={"croustillant", "fondant"}, prix=0.7, temps=40),
        C("couscous", "feculent", cuisine="maghrebine",
          textures={"granuleux", "tendre"}, certains={"gluten"},
          prix=0.6, temps=10),
        C("salade_verte", "legume", textures={"croquant", "frais"},
          prix=0.7, temps=5),
        C("haricots_verts", "legume", textures={"tendre", "croquant"},
          prix=0.8, temps=12),
        C("carottes_roties", "legume", textures={"fondant", "tendre"},
          prix=0.6, temps=30),
        C("brocoli", "legume", textures={"tendre", "croquant"},
          prix=0.9, temps=10),
        C("ratatouille", "legume", cuisine="francaise",
          textures={"fondant", "onctueux"}, prix=1.1, temps=40),
        C("legumes_wok", "legume", cuisine="asiatique",
          textures={"croquant", "tendre"}, possibles={"soja", "sesame"},
          prix=1.0, temps=12),
        C("sauce_tomate", "sauce", type_carte="sauce", cuisine="italienne",
          textures={"onctueux"}, prix=0.5, temps=20),
        C("sauce_creme_champignons", "sauce", type_carte="sauce",
          textures={"onctueux", "gras"}, certains={"lait"},
          prix=0.9, temps=15, produit_animal=True),
        C("sauce_citron", "sauce", type_carte="sauce",
          textures={"liquide", "acidule"}, prix=0.4, temps=8),
        C("mayonnaise", "sauce", type_carte="sauce",
          textures={"onctueux", "gras"}, certains={"oeufs", "moutarde"},
          prix=0.3, temps=2, produit_animal=True),
        C("ketchup", "sauce", type_carte="sauce",
          textures={"onctueux", "sucre"}, prix=0.3, temps=1),
        C("fromage_rape", "garniture", type_carte="garniture",
          textures={"fondant"}, certains={"lait"}, prix=0.6, temps=2,
          produit_animal=True),
        C("herbes_fraiches", "garniture", type_carte="garniture",
          textures={"frais"}, prix=0.3, temps=2),
        C("vin_chaud", "boisson", type_carte="boisson",
          textures={"liquide"}, saveurs={"sucre", "epice"},
          certains={"sulfites"}, prix=1.8, temps=15, alcool=True),
        C("tiramisu", "dessert", type_carte="dessert", cuisine="italienne",
          textures={"onctueux", "fondant"},
          certains={"lait", "oeufs", "gluten"}, prix=1.6, temps=20,
          produit_animal=True),
    ]
    return {c.nom: c for c in liste}


def catalogue_demo() -> list:
    """Recettes échantillon : exemples positifs d'associations.
    En réel : tout le catalogue disponible, numéro=position intact,
    apprentissage hors ligne, jamais de recette inventée présentée
    comme du catalogue."""
    R = RecetteCatalogue
    return [
        R("Cordon bleu frites salade", ["cordon_bleu", "frites", "salade_verte", "mayonnaise"]),
        R("Cordon bleu purée haricots", ["cordon_bleu", "puree", "haricots_verts"]),
        R("Cordon bleu pommes rôties salade", ["cordon_bleu", "pommes_terre_roties", "salade_verte"]),
        R("Escalope panée frites salade", ["escalope_panee", "frites", "salade_verte", "ketchup"]),
        R("Escalope panée purée carottes", ["escalope_panee", "puree", "carottes_roties"]),
        R("Poulet rôti pommes rôties haricots", ["poulet_roti", "pommes_terre_roties", "haricots_verts", "herbes_fraiches"]),
        R("Poulet rôti frites salade", ["poulet_roti", "frites", "salade_verte", "mayonnaise"]),
        R("Poulet rôti riz brocoli", ["poulet_roti", "riz", "brocoli"]),
        R("Curry poulet riz brocoli", ["poulet_curry", "riz", "brocoli"], cuisine="indienne"),
        R("Curry poulet riz légumes wok", ["poulet_curry", "riz", "legumes_wok"], cuisine="indienne"),
        R("Bourguignon purée carottes", ["boeuf_bourguignon", "puree", "carottes_roties"], cuisine="francaise"),
        R("Bourguignon pommes rôties haricots", ["boeuf_bourguignon", "pommes_terre_roties", "haricots_verts"], cuisine="francaise"),
        R("Saumon riz brocoli citron", ["saumon_grille", "riz", "brocoli", "sauce_citron"]),
        R("Saumon pommes rôties salade", ["saumon_grille", "pommes_terre_roties", "salade_verte", "sauce_citron"]),
        R("Cabillaud riz haricots citron", ["cabillaud_poele", "riz", "haricots_verts", "sauce_citron"]),
        R("Boulettes pâtes sauce tomate", ["boulettes_tomate", "pates", "salade_verte", "sauce_tomate", "fromage_rape"], cuisine="italienne"),
        R("Boulettes riz ratatouille", ["boulettes_tomate", "riz", "ratatouille", "sauce_tomate"], cuisine="italienne"),
        R("Chili riz salade", ["chili_haricots", "riz", "salade_verte"], cuisine="mexicaine"),
        R("Chili couscous ratatouille", ["chili_haricots", "couscous", "ratatouille"], cuisine="mexicaine"),
        R("Omelette frites salade", ["omelette_fromage", "frites", "salade_verte"]),
        R("Omelette pommes rôties salade", ["omelette_fromage", "pommes_terre_roties", "salade_verte"]),
        R("Tofu wok riz", ["tofu_saute", "riz", "legumes_wok"], cuisine="asiatique"),
        R("Tofu couscous brocoli", ["tofu_saute", "couscous", "brocoli"], cuisine="asiatique"),
        R("Poulet crème champignons pâtes", ["poulet_roti", "pates", "brocoli", "sauce_creme_champignons"]),
        R("Escalope crème champignons riz", ["escalope_panee", "riz", "haricots_verts", "sauce_creme_champignons"]),
        R("Cordon bleu frites haricots", ["cordon_bleu", "frites", "haricots_verts", "ketchup"]),
        R("Saumon purée brocoli", ["saumon_grille", "puree", "brocoli", "sauce_citron"]),
        R("Curry poulet couscous carottes", ["poulet_curry", "couscous", "carottes_roties"], cuisine="indienne"),
    ]


def modele_demo() -> ModeleAssociations:
    return ModeleAssociations().entrainer(catalogue_demo(),
                                          composants_demo())


def demo():
    modele = modele_demo()
    print(f"Catalogue démo : {modele.n_recettes} recettes, "
          f"{len(modele.freq)} composants vus")
    for a, b in (("cordon_bleu", "frites"), ("cordon_bleu", "salade_verte"),
                 ("cordon_bleu", "riz"), ("vin_chaud", "frites"),
                 ("saumon_grille", "sauce_citron"),
                 ("poulet_curry", "pates")):
        assoc = modele.association(a, b)
        print(f"  {a} + {b} : {assoc['verdict']} score {assoc['score']} "
              f"support {assoc['support']} PMI {assoc['pmi']} "
              f"preuves {assoc['preuves']}")
    print("\nFéculents avec cordon bleu :",
          [(d["composant"], d["score"], d["support"])
           for d in modele.meilleurs_accompagnements("cordon_bleu", "feculent")])
    print("Paires probablement pas ensemble :",
          [(d["a"], d["b"], d["support"], d["attendu_independance"])
           for d in modele.paires_incompatibles_probables(5)])
    cartes = [["vin_chaud"], ["cordon_bleu"], ["saumon_grille"],
              ["poulet_curry", "riz", "brocoli"], ["tiramisu"]]
    resultat = preparer_deck_repas(modele, cartes)
    print("\nDeck repas :", resultat["stats"])
    for carte in resultat["deck"]:
        print(f"  [{carte['statut']}] {carte['message_daily']}")
        for ajout in carte["ajouts"]:
            print(f"      + {ajout['composant']} : "
                  f"{'; '.join(ajout['raisons'])}")
    for carte in resultat["hors_deck"]:
        print(f"  [hors deck {carte['statut']}] {carte['depart']} : "
              f"{carte['message_daily']}")


if __name__ == "__main__":
    demo()
