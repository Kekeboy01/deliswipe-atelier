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
INDICE = {s.nom: i for i, s in enumerate(CATALOGUE)}
VERSION_MODELE = "prediction-degouts-active-v2-correctifs-gpt"

# Ajustements logit par préparation. dominant_cuit est la référence exacte du
# modèle génératif (offset 0) ; les autres préparations sont des contextes
# d'observation distincts, utilisés notamment pour les confirmations.
PREPARATIONS = {
    "dominant_cuit": 0.0,
    "dominant_cru": .55,
    "discret_cuit": -.55,
    "masque_sauce": -.85,
    "grille_croustillant": -.35,
    "mijote_fondant": .15,
}
# Contextes de carte-test : une confirmation change préparation ET base sûre.
CONTEXTES_CARTE = [
    ("dominant_cuit", "base sûre A"),
    ("grille_croustillant", "base sûre B"),
    ("discret_cuit", "base sûre C"),
    ("mijote_fondant", "base sûre D"),
]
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
    version_modele: str = VERSION_MODELE
    version_profil: str = "prototype-defaut"
    temperature_calibration: dict | None = None
    particules: np.ndarray = field(init=False)
    poids: np.ndarray = field(init=False)
    rng: np.random.Generator = field(init=False)
    testes: dict[str, bool] = field(default_factory=dict)       # nom -> passé ?
    explicites: dict[str, str] = field(default_factory=dict)    # aime/adore/jamais
    preuves: dict[str, list[str]] = field(default_factory=dict)
    preuves_directes: dict[str, list[dict]] = field(default_factory=dict)
    _version_posterior: int = field(default=0, init=False, repr=False)
    _cache_cle: tuple | None = field(default=None, init=False, repr=False)
    _cache_p_particules: np.ndarray | None = field(default=None, init=False, repr=False)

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

    def _p_particules(self) -> np.ndarray:
        cle = (self._version_posterior, float(self.temperature))
        if self._cache_cle != cle or self._cache_p_particules is None:
            self._cache_p_particules = sigmoid(
                self.logits_particules() / self.temperature)
            self._cache_cle = cle
        return self._cache_p_particules

    def probabilites(self) -> np.ndarray:
        p = self._p_particules()
        moy = np.average(p, axis=0, weights=self.poids)
        # Corrections explicites : jamais contredites par les axes.
        for nom, avis in self.explicites.items():
            if nom not in PAR_NOM:
                continue
            i = INDICE[nom]
            if avis == "adore":
                moy[i] = min(moy[i], .02)
            elif avis == "aime":
                moy[i] = min(moy[i], .05)
            elif avis == "jamais":
                moy[i] = max(moy[i], .97)
        return moy

    def incertitudes(self) -> np.ndarray:
        """BALD approché : désaccord des particules sur chaque aliment."""
        p = self._p_particules()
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
        self._version_posterior += 1
        ess = 1.0 / np.sum(self.poids ** 2)
        if ess < self.n_particules * .45:
            idx = self.rng.choice(self.n_particules, self.n_particules, p=self.poids)
            self.particules = self.particules[idx]
            self.particules += self.rng.normal(0, .045, self.particules.shape)
            self.particules = np.clip(self.particules, -3.2, 3.4)
            self.poids[:] = 1.0 / self.n_particules

    def observer_carte(self, nom: str, passe: bool,
                       preparation: str = "dominant_cuit",
                       base_sure: str = "base sûre A",
                       type_carte: str = "carte_test") -> dict:
        """Carte-test isolée : vraisemblance exacte du modèle génératif.

        Pour la préparation de référence ``dominant_cuit`` :
        ``P(passé | theta) = sigmoid(base + vecteur @ theta - appetit_base)``,
        exactement comme ``probas_vraies()`` dans la simulation. Une autre
        préparation ajoute seulement son offset logit documenté dans
        ``PREPARATIONS`` ; elle constitue un contexte d'observation distinct.
        """
        if preparation not in PREPARATIONS:
            raise ValueError(f"préparation inconnue : {preparation}")
        s = PAR_NOM[nom]
        record = {"nom": nom, "passe": bool(passe), "preparation": preparation,
                  "base_sure": base_sure, "type_carte": type_carte}
        self.testes[nom] = passe
        self.preuves_directes.setdefault(nom, []).append(record)
        self._repondre(s.vecteur(), passe, force=1.0,
                       appetit=s.appetit_base,
                       base=s.base + PREPARATIONS[preparation])
        self.preuves.setdefault(nom, []).append(
            f"{type_carte} {'passée' if passe else 'gardée'} "
            f"({preparation}, {base_sure})")
        return record

    def observer_repas(self, ingredients: list[str], passe: bool,
                       central: str | None = None) -> dict:
        """Observer un repas de calibration ou ordinaire.

        Mono-ingrédient connu : cohérence stricte générateur/vraisemblance.
        L'observateur utilise exactement ``base``, ``vecteur`` et
        ``appetit_base`` de l'aliment, force 1, sans intercept artificiel :
        ``sigmoid(base + vecteur @ theta - appetit_base)``.

        Repas composite : approximation assumée, pas un modèle génératif du
        plat. Traits, base et appétit sont des moyennes pondérées (central
        1,0 ; autres 0,38, poids normalisés), puis la pseudo-vraisemblance est
        tempérée par force=0,42. Un refus composite est donc une preuve
        diluée qui ne condamne aucun ingrédient isolément. Les ingrédients
        inconnus du catalogue prototype sont ignorés : limite explicite, à
        lever avec la table 448.
        """
        connus = list(dict.fromkeys(n for n in ingredients if n in PAR_NOM))
        inconnus = [n for n in ingredients if n not in PAR_NOM]
        if len(ingredients) == 1 and len(connus) == 1:
            nom = connus[0]; s = PAR_NOM[nom]
            self._repondre(s.vecteur(), passe, force=1.0,
                           appetit=s.appetit_base, base=s.base)
            self.preuves.setdefault(nom, []).append(
                "repas mono-ingrédient " + ("passé" if passe else "gardé"))
            return {"mode": "mono_exact", "ingredients_connus": connus,
                    "ingredients_inconnus": [], "force": 1.0}
        if not connus:
            return {"mode": "ignore_inconnus", "ingredients_connus": [],
                    "ingredients_inconnus": inconnus, "force": 0.0}
        poids = np.array([1.0 if n == central else .38 for n in connus], dtype=float)
        poids = poids / poids.sum()
        traits = np.average(np.stack([PAR_NOM[n].vecteur() for n in connus]),
                            axis=0, weights=poids)
        base = float(np.average([PAR_NOM[n].base for n in connus], weights=poids))
        appetit = float(np.average([PAR_NOM[n].appetit_base for n in connus],
                                   weights=poids))
        self._repondre(traits, passe, force=.42, appetit=appetit, base=base)
        return {"mode": "composite_dilue_approxime",
                "ingredients_connus": connus,
                "ingredients_inconnus": inconnus, "force": .42,
                "poids_attribution": {n: round(float(w), 3)
                                      for n, w in zip(connus, poids)}}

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
        """Choisir une nouvelle carte d'exploration/découverte.

        Les aliments déjà testés directement sont exclus ici : une éventuelle
        confirmation est décidée par ``prochaine_action()``, pas par le score
        d'exploration.
        """
        deja = list(dict.fromkeys(list(deja or []) + list(self.testes.keys())))
        p = self.probabilites(); info = self.incertitudes()
        scores = poids_decouverte * p + poids_info * info
        normes = np.linalg.norm(VECTEURS, axis=1)
        normes[normes == 0] = 1.0
        redondances = np.zeros(len(CATALOGUE))
        deja_connus = [n for n in deja if n in PAR_NOM]
        if deja_connus:
            idx = [INDICE[n] for n in deja_connus]
            sims = (VECTEURS / normes[:, None]) @ (VECTEURS[idx] / normes[idx, None]).T
            redondances = np.maximum(sims.max(axis=1), 0)
        familles_deja: dict[str, int] = {}
        for nom in deja_connus:
            fam = PAR_NOM[nom].famille
            familles_deja[fam] = familles_deja.get(fam, 0) + 1
        meme_famille = np.array([familles_deja.get(s.famille, 0) for s in CATALOGUE],
                                dtype=float)
        scores = scores - penalite_redondance * redondances - .04 * meme_famille
        for nom in deja:
            if nom in INDICE:
                scores[INDICE[nom]] = -999
        for nom in self.explicites:
            if nom in INDICE:
                scores[INDICE[nom]] = -999
        i = int(np.argmax(scores)); s = CATALOGUE[i]
        return {"nom": s.nom, "p_degot": round(float(p[i]), 3),
                "information": round(float(info[i]), 3),
                "redondance": round(float(redondances[i]), 3),
                "score": round(float(scores[i]), 3), "famille": s.famille,
                "axes": sorted(s.traits, key=s.traits.get, reverse=True)}

    def _contexte_confirmation(self, nom: str) -> tuple[str, str]:
        """Premier contexte dont préparation ET base diffèrent des preuves."""
        utilises = {(r["preparation"], r["base_sure"])
                    for r in self.preuves_directes.get(nom, [])}
        preparations = {r["preparation"] for r in self.preuves_directes.get(nom, [])}
        bases = {r["base_sure"] for r in self.preuves_directes.get(nom, [])}
        for prep, base in CONTEXTES_CARTE:
            if prep not in preparations and base not in bases:
                return prep, base
        for prep, base in CONTEXTES_CARTE:
            if (prep, base) not in utilises:
                return prep, base
        return CONTEXTES_CARTE[-1]

    def prochaine_action(self, deja: list[str] | None = None,
                         poids_decouverte: float = .68,
                         poids_info: float = .32) -> dict:
        """Décider confirmation vs exploration, à chaque pas du parcours.

        Un probable incertain déclenche une carte de confirmation isolant le
        suspect, avec autre préparation et autre base sûre si une preuve
        directe existe déjà. Aucune prédiction, même très haute, ne déclare
        un dégoût confirmé sans carte directe passée (voir ``bilan()``).
        """
        deja_set = set(deja or [])
        p = self.probabilites(); info = self.incertitudes()
        candidats = []
        for i, s in enumerate(CATALOGUE):
            if s.nom in self.explicites:
                continue
            direct = self.preuves_directes.get(s.nom, [])
            direct_passe = any(r["passe"] for r in direct)
            direct_garde = any(not r["passe"] for r in direct)
            if direct_passe and not direct_garde:
                # Déjà confirmé par le bilan : inutile de brûler une carte.
                if p[i] >= .72:
                    continue
                # Passé une fois mais encore incertain : confirmer autrement.
                if p[i] >= .45 and len(direct) < len(CONTEXTES_CARTE):
                    candidats.append((2.0 + float(p[i]), s.nom, float(p[i]),
                                      float(info[i]), "confirmation_apres_refus"))
                continue
            if direct:
                continue  # gardé directement : ne pas harceler, bilan tranche
            if s.nom in deja_set:
                continue  # calibration déjà vue, pas une carte-test directe
            if p[i] >= .55 and (info[i] >= .08 or p[i] >= .82):
                candidats.append((float(p[i] * max(info[i], .08)), s.nom,
                                  float(p[i]), float(info[i]),
                                  "confirmation_prediction"))
        if candidats:
            _, nom, pp, ii, type_carte = max(candidats)
            prep, base = self._contexte_confirmation(nom)
            return {"action": "confirmer", "nom": nom, "p": round(pp, 3),
                    "p_degot": round(pp, 3), "incertitude": round(ii, 3),
                    "information": round(ii, 3), "preparation": prep,
                    "base_sure": base, "type_carte": type_carte,
                    "consigne": "suspect isolé, autre préparation et autre base "
                                "sûre si preuve directe déjà présente ; ne pas "
                                "déclarer confirmé avant cette carte"}
        choix = self.choisir_prochaine(list(deja_set),
                                       poids_decouverte=poids_decouverte,
                                       poids_info=poids_info)
        return {"action": "explorer_ou_decouvrir", "preparation": "dominant_cuit",
                "base_sure": "base sûre A", "type_carte": "carte_test", **choix}

    def parcours_sequentiel(self, n: int, repondre,
                            deja: list[str] | None = None,
                            poids_decouverte: float = .68,
                            poids_info: float = .32) -> list[dict]:
        """Parcours réel carte par carte, branché sur ``prochaine_action()``.

        ``repondre(nom, action) -> bool`` retourne True si la carte est
        passée. Chaque réponse met à jour le posterior avant le choix suivant,
        confirmation comprise.
        """
        records = []
        deja_exploration = list(deja or [])
        for _ in range(n):
            action = self.prochaine_action(deja_exploration,
                                           poids_decouverte=poids_decouverte,
                                           poids_info=poids_info)
            nom = action["nom"]
            passe = bool(repondre(nom, action))
            record = self.observer_carte(
                nom, passe, preparation=action["preparation"],
                base_sure=action["base_sure"], type_carte=action["type_carte"])
            records.append({**action, **record})
        return records

    def deck_actif(self, n: int = 20, reponses: dict[str, bool] | None = None) -> list[dict]:
        """Plan glouton sans réponses, ou parcours séquentiel si réponses."""
        if reponses is not None:
            return self.parcours_sequentiel(
                n, lambda nom, action: reponses.get(nom, False))
        deck = []
        for _ in range(n):
            choix = self.choisir_prochaine([d["nom"] for d in deck] + list(self.testes))
            deck.append(choix)
        return deck

    # --- préparation / contexte ----------------------------------------
    def probabilite_contexte(self, nom: str, preparation: str = "dominant_cuit") -> float:
        """Même aliment ≠ même risque selon préparation.

        Ex. endives béchamel aimées ne prouvent pas endives crues aimées ;
        oignon cuit fondu ≠ oignon cru. La correction explicite reste prioritaire.
        """
        if preparation not in PREPARATIONS:
            raise ValueError(f"préparation inconnue : {preparation}")
        if self.explicites.get(nom) in {"aime", "adore"}:
            return .02 if self.explicites[nom] == "adore" else .05
        if self.explicites.get(nom) == "jamais":
            return .97
        i = INDICE[nom]
        z = logit(float(self.probabilites()[i]))
        return float(sigmoid(z + PREPARATIONS[preparation]))

    # --- décision finale anti-faux-positifs -----------------------------
    def bilan(self) -> dict[str, list[dict]]:
        """Déclarer sans confirmation automatique sur la seule prédiction.

        Confirmé = correction explicite « jamais », ou carte directe isolée
        passée (carte-test/confirmation) avec P ≥ 72 %. Un refus de repas
        composite, même répété dans les preuves indirectes, ne suffit pas.
        """
        p = self.probabilites(); info = self.incertitudes()
        out = {"confirmes": [], "probables": [], "a_verifier": [], "innocentes": []}
        for i, s in enumerate(CATALOGUE):
            direct = self.preuves_directes.get(s.nom, [])
            ligne = {"nom": s.nom, "p": round(float(p[i]), 3),
                     "incertitude": round(float(info[i]), 3),
                     "teste": bool(direct),
                     "preuves_directes": direct,
                     "preuves": self.preuves.get(s.nom, [])}
            if self.explicites.get(s.nom) in {"aime", "adore"}:
                out["innocentes"].append(ligne); continue
            if self.explicites.get(s.nom) == "jamais":
                out["confirmes"].append(ligne); continue
            direct_passe = any(r["passe"] for r in direct)
            direct_garde = any(not r["passe"] for r in direct)
            if direct_garde and p[i] <= .45:
                out["innocentes"].append(ligne)
            elif direct_passe and not direct_garde and p[i] >= .72:
                out["confirmes"].append(ligne)
            elif p[i] >= .62 or direct_passe:
                out["probables"].append(ligne)
            elif p[i] >= .45:
                out["a_verifier"].append(ligne)
        for k in out:
            out[k].sort(key=lambda x: -x["p"])
        return out

def brier_ece(probabilites, resultats) -> tuple[float, float]:
    """Brier et ECE (10 tranches) sur un jeu d'évaluation donné."""
    p = np.asarray(probabilites, dtype=float)
    y = np.asarray([1.0 if r else 0.0 for r in resultats], dtype=float)
    if len(p) == 0:
        return float("nan"), float("nan")
    brier = float(np.mean((p - y) ** 2))
    ece = 0.0
    for lo in np.arange(0, 1, .1):
        m = (p >= lo) & (p < lo + .1 if lo < .9 else p <= 1.0)
        if m.sum():
            ece += m.mean() * abs(p[m].mean() - y[m].mean())
    return round(brier, 4), round(float(ece), 4)


def calibrer_temperature(echantillons_calibration: list[tuple[float, bool]],
                         echantillons_validation: list[tuple[float, bool]] | None = None,
                         version_modele: str = VERSION_MODELE,
                         version_profil: str = "prototype-defaut",
                         graine: int = 19) -> dict:
    """Temperature scaling ajustée et évaluée sur des jeux disjoints.

    ``echantillons_calibration`` sert uniquement à ajuster la température.
    Brier/ECE avant/après sont calculés uniquement sur
    ``echantillons_validation``, qui doit venir d'utilisateurs/validations
    indépendants de l'entraînement et de la calibration. Si la validation
    n'est pas fournie, l'échantillon fourni est scindé de façon stratifiée
    et déterministe en deux moitiés disjointes ; l'appelant reste responsable
    de ne fournir que des données hors entraînement. La température retournée
    est liée à ``version_modele`` + ``version_profil`` et ne doit pas être
    réutilisée pour une autre version sans recalibration.
    """
    calibration = list(echantillons_calibration)
    validation = list(echantillons_validation) if echantillons_validation is not None else None
    methode = "validation_independante_fournie"
    if validation is None:
        methode = "scission_stratifiee_disjointe"
        rng = np.random.default_rng(graine)
        calibration, validation = [], []
        for resultat in (False, True):
            groupe = [x for x in echantillons_calibration if bool(x[1]) is resultat]
            ordre = rng.permutation(len(groupe))
            moitie = len(groupe) // 2
            calibration += [groupe[j] for j in ordre[:moitie]]
            validation += [groupe[j] for j in ordre[moitie:]]
    if not calibration or not validation:
        return {"temperature": 1.0, "n_calibration": len(calibration),
                "n_validation": len(validation or []), "methode": methode,
                "version_modele": version_modele, "version_profil": version_profil}
    p_cal = np.array([x[0] for x in calibration], dtype=float)
    y_cal = np.array([1.0 if x[1] else 0.0 for x in calibration])
    z_cal = np.log(np.clip(p_cal, 1e-6, 1 - 1e-6) /
                   np.clip(1 - p_cal, 1e-6, 1))
    best = min(np.arange(.55, 2.61, .05),
               key=lambda t: np.mean((sigmoid(z_cal / t) - y_cal) ** 2))
    p_val = np.array([x[0] for x in validation], dtype=float)
    y_val = [bool(x[1]) for x in validation]
    z_val = np.log(np.clip(p_val, 1e-6, 1 - 1e-6) /
                   np.clip(1 - p_val, 1e-6, 1))
    return {"temperature": round(float(best), 2),
            "n_calibration": len(calibration), "n_validation": len(validation),
            "methode": methode, "version_modele": version_modele,
            "version_profil": version_profil,
            "avant_brier_ece_validation": brier_ece(p_val, y_val),
            "apres_brier_ece_validation": brier_ece(sigmoid(z_val / best), y_val)}


def appliquer_temperature(profil: ProfilDegouts, calibration: dict) -> ProfilDegouts:
    """Appliquer une température seulement à sa version modèle/profil."""
    if calibration.get("version_modele") != profil.version_modele:
        raise ValueError("température calibrée pour une autre version de modèle")
    if calibration.get("version_profil") != profil.version_profil:
        raise ValueError("température calibrée pour une autre version de profil")
    profil.temperature = float(calibration["temperature"])
    profil.temperature_calibration = dict(calibration)
    profil._version_posterior += 1
    return profil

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
