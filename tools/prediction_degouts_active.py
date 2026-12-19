#!/usr/bin/env python3
"""Prédiction active des dégoûts DeliSwipe — prototype hors production.

Idée centrale : ne pas seulement tester les aliments déjà les plus suspects.
Daily choisit chaque carte pour son utilité totale :
  probabilité de découvrir un vrai dégoût
+ information attendue sur les axes cachés (amer, odeur, texture, piquant...)
- redondance avec les cartes déjà testées
- risque de faux positif / carte peu appétissante.

Le profil est un posterior par particules sur des axes d'aversion. Un swipe
met à jour tous les aliments partageant ces axes, mais une correction
explicite (« j'aime les endives », « j'adore les haricots rouges ») innocente
l'aliment directement et ne doit jamais être contredite par le modèle.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
import numpy as np

AXES = [
    "amertume",        # endives, choux, pamplemousse, café...
    "soufre_odeur",    # choux, oignon cru, ail, fromages forts
    "mer",             # poisson, coquillages, algues
    "abats_viande",    # rognons, foie, boudin, gibier
    "piquant",         # harissa, piment, gingembre, moutarde forte
    "acide_fermente",  # câpres, cornichons, choucroute, vinaigre
    "texture_molle",   # visqueux, gélatineux, fondant ambigu, escargots
    "sucre_sale",      # raisins secs, ananas pizza, lait de coco sucré
    "terreux_legumineuse",  # lentilles, fèves, betterave, champignons
    "herbes_fromage_fort",  # coriandre, aneth, bleu, chèvre
]
AX = {a: i for i, a in enumerate(AXES)}

# Priors populationnels prototypes (à remplacer par données testeurs réelles).
# Moyenne/écart-type de l'aversion latente par axe, échelle logit.
POP_MEAN = np.array([-.55, -.65, -.75, -.25, -.55, -.75, -.65, -.85, -.75, -.70])
POP_SD = np.array([1.05, 1.00, 1.15, 1.20, 1.10, .95, 1.05, .95, .95, 1.00])


@dataclass(frozen=True)
class Suspect:
    nom: str
    famille: str
    base: float                 # logit de départ, profil moyen
    traits: dict[str, float]    # chargements sur les axes
    appetit_base: float = 0.55  # repas-test sûr/appétissant qui porte le suspect

    def vecteur(self) -> np.ndarray:
        v = np.zeros(len(AXES))
        for k, val in self.traits.items():
            v[AX[k]] = val
        return v


def S(nom, fam, base, traits, appetit=.55):
    return Suspect(nom, fam, base, traits, appetit)


# Catalogue prototype : suspects + témoins positifs. Les traits sont des
# hypothèses à calibrer sur le catalogue 448 et les retours testeurs.
CATALOGUE = [
    S("rognons", "abats", .15, {"abats_viande": 1.25, "soufre_odeur": .35, "texture_molle": .35}),
    S("andouillette", "abats", .05, {"abats_viande": 1.15, "soufre_odeur": .55}),
    S("foie de veau", "abats", -.05, {"abats_viande": 1.05, "texture_molle": .35, "terreux_legumineuse": .25}),
    S("boudin noir", "abats", -.25, {"abats_viande": .9, "texture_molle": .45, "sucre_sale": .15}),
    S("escargots", "texture", -.05, {"texture_molle": 1.25, "soufre_odeur": .2}),
    S("huîtres", "mer", -.15, {"mer": 1.1, "texture_molle": .8}),
    S("anchois", "mer", -.15, {"mer": 1.1, "soufre_odeur": .35, "acide_fermente": .2}),
    S("sardines", "mer", -.30, {"mer": 1.0, "soufre_odeur": .3}),
    S("moules", "mer", -.55, {"mer": .95, "texture_molle": .45}),
    S("thon", "mer", -.80, {"mer": .85, "soufre_odeur": .15}),
    S("crevettes", "mer", -.95, {"mer": .75, "texture_molle": .2}),
    S("calamars", "mer", -.55, {"mer": .8, "texture_molle": .55}),
    S("choux de Bruxelles", "amertume", -.35, {"amertume": .95, "soufre_odeur": .65}),
    S("endives", "amertume", -.55, {"amertume": .8, "texture_molle": .15}),
    S("pamplemousse", "amertume", -.65, {"amertume": .9, "acide_fermente": .35}),
    S("chou-fleur", "soufre", -.85, {"soufre_odeur": .7, "amertume": .25, "texture_molle": .2}),
    S("oignon cru", "soufre", -.75, {"soufre_odeur": .9, "piquant": .25}),
    S("ail cru", "soufre", -.85, {"soufre_odeur": .85, "piquant": .2}),
    S("harissa", "piquant", -.35, {"piquant": 1.2}),
    S("piment fort", "piquant", -.45, {"piquant": 1.15}),
    S("gingembre", "piquant", -.90, {"piquant": .65, "herbes_fromage_fort": .25}),
    S("moutarde forte", "piquant", -.95, {"piquant": .7, "acide_fermente": .3}),
    S("câpres", "acide", -.45, {"acide_fermente": 1.0, "amertume": .25}),
    S("cornichons", "acide", -.85, {"acide_fermente": .8}),
    S("choucroute", "acide", -.55, {"acide_fermente": .9, "soufre_odeur": .35}),
    S("olives", "acide", -.75, {"acide_fermente": .55, "amertume": .45}),
    S("fromage bleu", "fromage", -.45, {"herbes_fromage_fort": 1.05, "soufre_odeur": .45, "texture_molle": .25}),
    S("chèvre", "fromage", -.80, {"herbes_fromage_fort": .8, "soufre_odeur": .25}),
    S("coriandre", "herbes", -.95, {"herbes_fromage_fort": .95, "amertume": .2}),
    S("aneth", "herbes", -.90, {"herbes_fromage_fort": .75}),
    S("menthe salée", "herbes", -1.05, {"herbes_fromage_fort": .6, "sucre_sale": .25}),
    S("lentilles", "légumineuses", -.80, {"terreux_legumineuse": .85, "texture_molle": .25}),
    S("fèves", "légumineuses", -.55, {"terreux_legumineuse": .9, "amertume": .25}),
    S("pois cassés", "légumineuses", -.55, {"terreux_legumineuse": .85, "texture_molle": .35}),
    S("haricots rouges", "légumineuses", -.95, {"terreux_legumineuse": .7, "texture_molle": .25}),
    S("tofu", "texture", -.55, {"texture_molle": .8, "terreux_legumineuse": .35}),
    S("betterave", "terreux", -.70, {"terreux_legumineuse": .8, "sucre_sale": .25}),
    S("champignons", "terreux", -1.05, {"terreux_legumineuse": .65, "texture_molle": .35}),
    S("céleri", "légume", -.80, {"amertume": .45, "herbes_fromage_fort": .4, "soufre_odeur": .2}),
    S("fenouil", "légume", -.50, {"herbes_fromage_fort": .65, "amertume": .35, "sucre_sale": .2}),
    S("navet", "légume", -.60, {"amertume": .5, "terreux_legumineuse": .45}),
    S("épinards", "légume", -.85, {"amertume": .45, "texture_molle": .4, "terreux_legumineuse": .3}),
    S("avocat", "texture", -1.0, {"texture_molle": .75}),
    S("raisins secs salés", "sucré-salé", -.80, {"sucre_sale": .95}),
    S("ananas sur pizza", "sucré-salé", -.70, {"sucre_sale": 1.0, "acide_fermente": .25}),
    S("lait de coco", "sucré-salé", -.95, {"sucre_sale": .6, "texture_molle": .25}),
    S("agneau", "viande", -.90, {"abats_viande": .55, "soufre_odeur": .25}),
    S("canard", "viande", -1.0, {"abats_viande": .45, "texture_molle": .2}),
    S("boudin blanc", "viande", -1.05, {"texture_molle": .45, "abats_viande": .3}),
    S("poivron", "légume", -1.05, {"amertume": .35, "herbes_fromage_fort": .25}),
    S("courgette", "légume", -1.15, {"texture_molle": .45, "amertume": .15}),
    S("petits pois", "légume", -1.15, {"texture_molle": .3, "sucre_sale": .2}),
    S("maïs", "légume", -1.25, {"sucre_sale": .35, "texture_molle": .2}),
    S("oignons cuits", "soufre", -1.20, {"soufre_odeur": .35, "sucre_sale": .25}),
    S("brocoli", "soufre", -1.05, {"soufre_odeur": .5, "amertume": .35}),
    S("artichaut", "légume", -.75, {"amertume": .55, "texture_molle": .25}),
    S("panais", "légume", -.85, {"terreux_legumineuse": .5, "sucre_sale": .3}),
    S("algues", "mer", -.45, {"mer": .8, "texture_molle": .45, "terreux_legumineuse": .3}),
    S("kimchi", "acide", -.35, {"acide_fermente": .95, "piquant": .55, "soufre_odeur": .4}),
    S("tripes", "abats", .10, {"abats_viande": 1.2, "texture_molle": .75, "soufre_odeur": .35}),
]
PAR_NOM = {s.nom: s for s in CATALOGUE}
VECTEURS = np.stack([s.vecteur() for s in CATALOGUE])
BASES = np.array([s.base for s in CATALOGUE])
APPETITS = np.array([s.appetit_base for s in CATALOGUE])


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))


def logit(p):
    p = min(max(float(p), 1e-6), 1 - 1e-6)
    return math.log(p / (1 - p))


@dataclass
class ProfilDegouts:
    """Posterior particulaire + preuves directes/corrections explicites."""
    n_particules: int = 900
    graine: int = 19
    temperature: float = 1.0     # calibration : >1 adoucit les probabilités
    particules: np.ndarray = field(init=False)
    poids: np.ndarray = field(init=False)
    rng: np.random.Generator = field(init=False)
    testes: dict[str, bool] = field(default_factory=dict)       # nom -> passé ?
    explicites: dict[str, str] = field(default_factory=dict)    # aime/adore/jamais
    preuves: dict[str, list[str]] = field(default_factory=dict)

    def __post_init__(self):
        self.rng = np.random.default_rng(self.graine)
        # Mélange populationnel : majorité tolérante, minorité aversion forte.
        forte = self.rng.random((self.n_particules, len(AXES))) < 0.22
        base = self.rng.normal(POP_MEAN, POP_SD, (self.n_particules, len(AXES)))
        base += forte * self.rng.normal(1.35, .45, base.shape)
        self.particules = np.clip(base, -3.2, 3.4)
        self.poids = np.full(self.n_particules, 1.0 / self.n_particules)

    # --- prédiction -----------------------------------------------------
    def logits_particules(self) -> np.ndarray:
        return BASES[None, :] + self.particules @ VECTEURS.T - APPETITS[None, :]

    def probabilites(self) -> np.ndarray:
        p = sigmoid(self.logits_particules() / self.temperature)
        moy = np.average(p, axis=0, weights=self.poids)
        # Corrections explicites : jamais contredites par les axes.
        for nom, avis in self.explicites.items():
            if nom not in PAR_NOM:
                continue
            i = CATALOGUE.index(PAR_NOM[nom])
            if avis == "adore":
                moy[i] = min(moy[i], .02)
            elif avis == "aime":
                moy[i] = min(moy[i], .05)
            elif avis == "jamais":
                moy[i] = max(moy[i], .97)
        return moy

    def incertitudes(self) -> np.ndarray:
        """BALD approché : désaccord des particules sur chaque aliment."""
        p = sigmoid(self.logits_particules() / self.temperature)
        moy = np.average(p, axis=0, weights=self.poids)
        ent_moy = -(moy * np.log(moy + 1e-12) + (1 - moy) * np.log(1 - moy + 1e-12))
        ent = -(p * np.log(p + 1e-12) + (1 - p) * np.log(1 - p + 1e-12))
        bald = np.maximum(ent_moy - np.average(ent, axis=0, weights=self.poids), 0)
        return bald / math.log(2)  # 0..1

    def axes_estimes(self) -> dict[str, float]:
        moy = np.average(self.particules, axis=0, weights=self.poids)
        return {a: round(float(moy[i]), 3) for i, a in enumerate(AXES)}

    # --- apprentissage --------------------------------------------------
    def _repondre(self, traits: np.ndarray, passe: bool, force: float = 1.0,
                  appetit: float = .55, base: float = -.8):
        z = base + self.particules @ traits - appetit
        p_pass = sigmoid(z)
        vraisemblance = p_pass if passe else (1 - p_pass)
        self.poids *= np.power(np.clip(vraisemblance, 1e-9, 1), force)
        total = self.poids.sum()
        if total <= 0 or not np.isfinite(total):
            self.poids[:] = 1.0 / self.n_particules
        else:
            self.poids /= total
        ess = 1.0 / np.sum(self.poids ** 2)
        if ess < self.n_particules * .45:
            idx = self.rng.choice(self.n_particules, self.n_particules, p=self.poids)
            self.particules = self.particules[idx]
            self.particules += self.rng.normal(0, .045, self.particules.shape)
            self.particules = np.clip(self.particules, -3.2, 3.4)
            self.poids[:] = 1.0 / self.n_particules

    def observer_carte(self, nom: str, passe: bool):
        s = PAR_NOM[nom]
        self.testes[nom] = passe
        # Carte-test isolée : signal fort sur le suspect, base sûre connue.
        self._repondre(s.vecteur(), passe, force=1.0, appetit=s.appetit_base, base=s.base)
        self.preuves.setdefault(nom, []).append("carte-test passée" if passe else "carte-test gardée")

    def observer_repas(self, ingredients: list[str], passe: bool, central: str | None = None):
        """Repas ordinaire : attribution diluée, le central pèse plus."""
        traits = np.zeros(len(AXES)); base = -.9; connus = 0
        for nom in ingredients:
            if nom in PAR_NOM:
                w = 1.0 if nom == central else .38
                traits += w * PAR_NOM[nom].vecteur(); base += w * PAR_NOM[nom].base; connus += 1
        if connus:
            # Un refus de repas n'accuse pas chaque ingrédient : force réduite.
            self._repondre(traits, passe, force=.42, appetit=.35, base=base)

    def corriger(self, nom: str, avis: str):
        """Correction explicite Jérémy : endives aimées, haricots rouges adorés."""
        assert avis in {"aime", "adore", "jamais"}
        self.explicites[nom] = avis
        self.preuves.setdefault(nom, []).append(f"correction explicite : {avis}")
        if nom in PAR_NOM and avis in {"aime", "adore"}:
            # Preuve positive réelle mais préparation-dépendante : on adoucit
            # les axes sans effacer les autres signaux (endives béchamel ≠
            # toute amertume aimée ; haricots rouges ≠ toutes légumineuses).
            force = .85 if avis == "adore" else .60
            s = PAR_NOM[nom]
            self._repondre(s.vecteur(), passe=False, force=force,
                           appetit=s.appetit_base, base=s.base)
        elif nom in PAR_NOM and avis == "jamais":
            s = PAR_NOM[nom]
            self._repondre(s.vecteur(), passe=True, force=1.2,
                           appetit=s.appetit_base, base=s.base)

    # --- choix actif de la prochaine carte ------------------------------
    def choisir_prochaine(self, deja: list[str] | None = None,
                          poids_decouverte: float = .68,
                          poids_info: float = .32,
                          penalite_redondance: float = .48) -> dict:
        deja = list(deja or self.testes.keys())
        p = self.probabilites(); info = self.incertitudes()
        scores = poids_decouverte * p + poids_info * info
        raisons = {}
        for i, s in enumerate(CATALOGUE):
            if s.nom in deja or s.nom in self.explicites:
                scores[i] = -999; continue
            red = 0.0
            if deja:
                v = VECTEURS[i]; nv = np.linalg.norm(v) or 1
                sims = []
                for nom in deja:
                    if nom in PAR_NOM:
                        w = PAR_NOM[nom].vecteur()
                        sims.append(float(v @ w / (nv * (np.linalg.norm(w) or 1))))
                red = max(sims) if sims else 0
            meme_famille = sum(1 for nom in deja
                               if nom in PAR_NOM and PAR_NOM[nom].famille == s.famille)
            scores[i] -= penalite_redondance * max(red, 0) + .04 * meme_famille
            raisons[s.nom] = {
                "p_degot": round(float(p[i]), 3),
                "information": round(float(info[i]), 3),
                "redondance": round(float(red), 3),
                "score": round(float(scores[i]), 3),
                "famille": s.famille,
                "axes": sorted(s.traits, key=s.traits.get, reverse=True),
            }
        i = int(np.argmax(scores))
        return {"nom": CATALOGUE[i].nom, **raisons[CATALOGUE[i].nom]}

    def deck_actif(self, n: int = 20, reponses: dict[str, bool] | None = None) -> list[dict]:
        """Deck séquentiel si reponses fournies ; sinon plan glouton diversifié."""
        deck = []
        for _ in range(n):
            choix = self.choisir_prochaine([d["nom"] for d in deck] + list(self.testes))
            deck.append(choix)
            if reponses is not None and choix["nom"] in reponses:
                self.observer_carte(choix["nom"], reponses[choix["nom"]])
        return deck

    # --- préparation / contexte ----------------------------------------
    def probabilite_contexte(self, nom: str, preparation: str = "dominant_cuit") -> float:
        """Même aliment ≠ même risque selon préparation.

        Ex. endives béchamel aimées ne prouvent pas endives crues aimées ;
        oignon cuit fondu ≠ oignon cru. La correction explicite reste prioritaire.
        """
        if self.explicites.get(nom) in {"aime", "adore"}:
            return .02 if self.explicites[nom] == "adore" else .05
        if self.explicites.get(nom) == "jamais":
            return .97
        i = CATALOGUE.index(PAR_NOM[nom])
        z = logit(float(self.probabilites()[i]))
        ajustements = {
            "dominant_cuit": 0.0,
            "dominant_cru": .55,       # odeur/texture plus exposées
            "discret_cuit": -.55,      # présent mais pas central
            "masque_sauce": -.85,      # sauce/fromage qui couvre
            "grille_croustillant": -.35,
            "mijote_fondant": .15,
        }
        return float(sigmoid(z + ajustements.get(preparation, 0.0)))

    def prochaine_action(self) -> dict:
        """Confirmer un probable incertain vaut mieux qu'accuser trop vite."""
        p = self.probabilites(); info = self.incertitudes()
        candidats = []
        for i, s in enumerate(CATALOGUE):
            if s.nom in self.explicites or s.nom in self.testes:
                continue
            if .55 <= p[i] < .82 and info[i] >= .10:
                candidats.append((float(p[i] * info[i]), s.nom, float(p[i]), float(info[i])))
        if candidats:
            _, nom, pp, ii = max(candidats)
            return {"action": "confirmer", "nom": nom, "p": round(pp, 3),
                    "incertitude": round(ii, 3),
                    "consigne": "même suspect, autre base sûre et autre préparation ; "
                                "ne pas déclarer confirmé avant cette carte"}
        choix = self.choisir_prochaine()
        return {"action": "explorer_ou_decouvrir", **choix}

    # --- décision finale anti-faux-positifs -----------------------------
    def bilan(self) -> dict[str, list[dict]]:
        p = self.probabilites(); info = self.incertitudes()
        out = {"confirmes": [], "probables": [], "a_verifier": [], "innocentes": []}
        for i, s in enumerate(CATALOGUE):
            ligne = {"nom": s.nom, "p": round(float(p[i]), 3),
                     "incertitude": round(float(info[i]), 3),
                     "teste": s.nom in self.testes,
                     "preuves": self.preuves.get(s.nom, [])}
            if self.explicites.get(s.nom) in {"aime", "adore"}:
                out["innocentes"].append(ligne); continue
            if self.explicites.get(s.nom) == "jamais":
                out["confirmes"].append(ligne); continue
            direct_passe = self.testes.get(s.nom) is True
            direct_garde = self.testes.get(s.nom) is False
            if direct_garde and p[i] <= .45:
                out["innocentes"].append(ligne)
            elif direct_passe and p[i] >= .72:
                out["confirmes"].append(ligne)       # preuve directe + modèle
            elif p[i] >= .82 and info[i] <= .16:
                out["confirmes"].append(ligne)       # très haut + peu incertain
            elif p[i] >= .62:
                out["probables"].append(ligne)
            elif p[i] >= .45:
                out["a_verifier"].append(ligne)
        for k in out:
            out[k].sort(key=lambda x: -x["p"])
        return out


def calibrer_temperature(echantillons: list[tuple[float, bool]]) -> dict:
    """Temperature scaling sur validations réelles (p prédite, passé ?).

    À ajuster sur testeurs, jamais sur les mêmes swipes que l'entraînement.
    Retourne aussi Brier et ECE avant/après pour surveiller la calibration.
    """
    if not echantillons:
        return {"temperature": 1.0, "n": 0}
    p = np.array([x[0] for x in echantillons], dtype=float)
    y = np.array([1.0 if x[1] else 0.0 for x in echantillons])
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / np.clip(1 - p, 1e-6, 1))

    def stats(pp):
        brier = float(np.mean((pp - y) ** 2))
        ece = 0.0
        for lo in np.arange(0, 1, .1):
            m = (pp >= lo) & (pp < lo + .1)
            if m.sum():
                ece += m.mean() * abs(pp[m].mean() - y[m].mean())
        return round(brier, 4), round(float(ece), 4)

    best = min(np.arange(.55, 2.61, .05),
               key=lambda t: np.mean((sigmoid(z / t) - y) ** 2))
    return {"temperature": round(float(best), 2), "n": len(y),
            "avant_brier_ece": stats(p),
            "apres_brier_ece": stats(sigmoid(z / best))}


def profil_jeremy_corrige() -> ProfilDegouts:
    """Corrections connues du 19 déc. : ne plus reconstituer ces aliments."""
    prof = ProfilDegouts()
    prof.corriger("endives", "aime")
    prof.corriger("haricots rouges", "adore")
    return prof


if __name__ == "__main__":
    prof = profil_jeremy_corrige()
    print("Axes estimés :", prof.axes_estimes())
    print("Prochaines cartes actives (plan sans réponses) :")
    for c in prof.deck_actif(20):
        print(f"- {c['nom']}: p={c['p_degot']:.0%}, info={c['information']:.2f}, "
              f"redondance={c['redondance']:.2f}, axes={', '.join(c['axes'])}")
    print("Innocentés :", [x["nom"] for x in prof.bilan()["innocentes"]])
