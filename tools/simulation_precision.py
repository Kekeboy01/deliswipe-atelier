#!/usr/bin/env python3
"""Simulation indépendante et volontairement mal spécifiée.

Le modèle d'inférence (``ProfilDegouts``) ne génère plus les utilisateurs
synthétiques à l'identique. Pour chaque graine, le processus vrai décale les
priors, perturbe bases/appétits/traits, ajoute des effets aléatoires par
aliment, des utilisateurs atypiques et du bruit de réponse. Les métriques
portent sur les aliments hors calibration. Plusieurs graines et des
intervalles de confiance sont rapportés ; l'ancien +11 % n'est pas conservé
comme acquis, il est remesuré.

Utilisateurs synthétiques seulement : ordre de grandeur du mécanisme, pas
une promesse de précision réelle. Les vrais testeurs restent nécessaires.
"""
from __future__ import annotations

import argparse
import json
import math

import numpy as np

from prediction_degouts_active import (
    APPETITS, BASES, CATALOGUE, POP_MEAN, POP_SD, PREPARATIONS,
    ProfilDegouts, VECTEURS, calibrer_temperature, sigmoid,
)

CALIBRATION = [
    "thon", "moules", "choux de Bruxelles", "harissa", "fromage bleu",
    "lentilles", "escargots", "olives", "tofu", "agneau", "coriandre",
    "raisins secs salés", "choucroute", "avocat", "gingembre", "boudin noir",
    "endives", "champignons", "crevettes", "fenouil",
]
NOMS = [s.nom for s in CATALOGUE]
INDICE = {n: i for i, n in enumerate(NOMS)}
HORS_CALIBRATION = [n for n in NOMS if n not in CALIBRATION]
GRAINES_DEFAUT = [20261219, 20261220, 20261221, 20261222, 20261223]


def scenario_vrai(rng: np.random.Generator) -> dict:
    """Paramètres vrais d'une graine, décalés par rapport au modèle."""
    return {
        "decalage_prior": rng.normal(0, .28, len(POP_MEAN)),
        "echelle_sd": float(rng.uniform(.85, 1.25)),
        "part_aversion_forte": float(rng.uniform(.12, .32)),
        "bases_vraies": BASES + rng.normal(0, .22, len(CATALOGUE)),
        "vecteurs_vrais": np.clip(
            VECTEURS * np.exp(rng.normal(0, .18, VECTEURS.shape))
            + rng.normal(0, .03, VECTEURS.shape), 0, None),
        "appetits_vrais": np.clip(
            APPETITS * rng.uniform(.75, 1.20) + rng.normal(0, .08, len(CATALOGUE)),
            .05, 1.20),
        "bruit_reponse": float(rng.uniform(.03, .07)),
    }


def vrai_utilisateur(rng: np.random.Generator, scenario: dict) -> tuple[np.ndarray, str]:
    """70 % population décalée, 30 % atypiques (axe dominant ou global)."""
    tirage = rng.random()
    if tirage < .15:
        theta = rng.normal(POP_MEAN - .8, POP_SD * .7)
        axes = rng.choice(len(POP_MEAN), size=int(rng.integers(1, 3)), replace=False)
        theta[axes] += rng.normal(2.4, .35, len(axes))
        type_utilisateur = "atypique_axe_dominant"
    elif tirage < .30:
        signe = 1.0 if rng.random() < .5 else -1.0
        theta = rng.normal(POP_MEAN + signe * 1.05, POP_SD * .8)
        type_utilisateur = ("atypique_global_difficile" if signe > 0
                            else "atypique_global_tolérant")
    else:
        forte = rng.random(len(POP_MEAN)) < scenario["part_aversion_forte"]
        theta = rng.normal(POP_MEAN + scenario["decalage_prior"],
                           POP_SD * scenario["echelle_sd"])
        theta += forte * rng.normal(1.35, .45, len(POP_MEAN))
        type_utilisateur = "population_priors_decales"
    return np.clip(theta, -3.6, 3.8), type_utilisateur


def probas_vraies(theta: np.ndarray, scenario: dict,
                  preparation: str = "dominant_cuit") -> np.ndarray:
    """Probabilités latentes vraies, processus distinct du modèle d'inférence."""
    return sigmoid(scenario["bases_vraies"]
                   + scenario["vecteurs_vrais"] @ theta
                   - scenario["appetits_vrais"]
                   + PREPARATIONS[preparation])


def repondre_vrai(rng: np.random.Generator, p_latente: float, bruit: float) -> bool:
    passe = bool(rng.random() < p_latente)
    if rng.random() < bruit:
        passe = not passe
    return passe


def metriques(prof: ProfilDegouts, theta: np.ndarray, scenario: dict,
              testes: list[str], records: list[dict],
              rng_evaluation: np.random.Generator) -> tuple[dict, list[tuple[float, bool]]]:
    pv = probas_vraies(theta, scenario)
    vrais = {n for n in HORS_CALIBRATION if pv[INDICE[n]] >= .65}
    testes_uniques = list(dict.fromkeys(testes))
    trouves = {n for n in testes_uniques if n in vrais}
    bilan = prof.bilan()
    declares = {x["nom"] for x in bilan["confirmes"]}
    probables = {x["nom"] for x in bilan["probables"]}
    p = prof.probabilites()
    idx_hors = [INDICE[n] for n in HORS_CALIBRATION]
    echantillons = [
        (float(p[i]), repondre_vrai(rng_evaluation, float(pv[i]),
                                    scenario["bruit_reponse"]))
        for i in idx_hors
    ]
    return {
        "vrais_degouts_hors_calibration": len(vrais),
        "trouves_20": len(trouves),
        "rappel_20": len(trouves) / max(len(vrais), 1),
        "precision_cartes": len(trouves) / 20,
        "cartes_uniques": len(testes_uniques),
        "cartes_confirmation": sum(
            1 for r in records
            if str(r.get("type_carte", "")).startswith("confirmation")),
        "declares_confirmes": len(declares),
        "faux_positifs": len(declares - vrais),
        "declares_probables": len(probables),
        "brier_vs_probas_vraies_hors_calibration":
            float(np.mean((p[idx_hors] - pv[idx_hors]) ** 2)),
    }, echantillons


def _ic95(valeurs: list[float]) -> dict:
    x = np.asarray(valeurs, dtype=float)
    moyenne = float(x.mean()) if len(x) else float("nan")
    if len(x) < 2:
        return {"moyenne": round(moyenne, 4), "ic95": [round(moyenne, 4)] * 2}
    marge = 1.96 * float(x.std(ddof=1)) / math.sqrt(len(x))
    return {"moyenne": round(moyenne, 4),
            "ic95": [round(moyenne - marge, 4), round(moyenne + marge, 4)]}


def _gain_relatif_ic95(statique: list[float], actif: list[float],
                       graine: int = 7) -> dict:
    a = np.asarray(statique, dtype=float); b = np.asarray(actif, dtype=float)
    gain = float((b.mean() / a.mean() - 1) * 100) if a.mean() else float("nan")
    rng = np.random.default_rng(graine)
    gains = []
    for _ in range(2000):
        idx = rng.integers(0, len(a), len(a))
        if a[idx].mean() > 0:
            gains.append((b[idx].mean() / a[idx].mean() - 1) * 100)
    lo, hi = np.percentile(gains, [2.5, 97.5])
    return {"gain_relatif_pct": round(gain, 2),
            "ic95_bootstrap_pct": [round(float(lo), 2), round(float(hi), 2)]}


def run(n_users_par_graine: int = 200, graines: list[int] | None = None) -> dict:
    graines = list(graines or GRAINES_DEFAUT)
    strategies = ["ancien_statique", "actif_sequentiel"]
    lignes: dict[str, list[dict]] = {s: [] for s in strategies}
    par_graine: dict[str, dict] = {}
    ech_cal: dict[str, list] = {s: [] for s in strategies}
    ech_val: dict[str, list] = {s: [] for s in strategies}
    types_utilisateurs: dict[str, int] = {}

    for graine in graines:
        scenario = scenario_vrai(np.random.default_rng(graine))
        lignes_graine: dict[str, list[dict]] = {s: [] for s in strategies}
        for u in range(n_users_par_graine):
            rng_user = np.random.default_rng(graine * 1000 + u)
            theta, type_utilisateur = vrai_utilisateur(rng_user, scenario)
            types_utilisateurs[type_utilisateur] = \
                types_utilisateurs.get(type_utilisateur, 0) + 1
            pv = probas_vraies(theta, scenario)
            rng_cal = np.random.default_rng(graine * 100000 + u)
            reponses_calibration = {
                nom: repondre_vrai(rng_cal, float(pv[INDICE[nom]]),
                                   scenario["bruit_reponse"])
                for nom in CALIBRATION
            }
            for strategie in strategies:
                prof = ProfilDegouts(n_particules=400, graine=1000 + u)
                for nom in CALIBRATION:
                    prof.observer_repas([nom], reponses_calibration[nom],
                                        central=nom)
                rng_rep = np.random.default_rng(graine * 200000 + u)
                if strategie == "ancien_statique":
                    p = prof.probabilites(); ordre = np.argsort(-p)
                    testes, records, fam = [], [], {}
                    for i in ordre:
                        s = CATALOGUE[i]
                        if s.nom in CALIBRATION or fam.get(s.famille, 0) >= 3:
                            continue
                        testes.append(s.nom)
                        fam[s.famille] = fam.get(s.famille, 0) + 1
                        if len(testes) == 20:
                            break
                    for nom in testes:
                        passe = repondre_vrai(rng_rep, float(pv[INDICE[nom]]),
                                              scenario["bruit_reponse"])
                        records.append(prof.observer_carte(nom, passe))
                else:
                    def repondre(nom, action, _rng=rng_rep, _theta=theta,
                                 _scenario=scenario):
                        p_vraie = probas_vraies(
                            _theta, _scenario, action["preparation"])[INDICE[nom]]
                        return repondre_vrai(_rng, float(p_vraie),
                                             _scenario["bruit_reponse"])
                    records = prof.parcours_sequentiel(20, repondre,
                                                       deja=CALIBRATION)
                    testes = [r["nom"] for r in records]
                rng_eval = np.random.default_rng(graine * 300000 + u)
                ligne, echantillons = metriques(prof, theta, scenario, testes,
                                                records, rng_eval)
                ligne["graine"] = graine
                lignes[strategie].append(ligne)
                lignes_graine[strategie].append(ligne)
                (ech_cal if u % 2 == 0 else ech_val)[strategie] += echantillons
        par_graine[str(graine)] = {
            strategie: {
                k: round(float(np.mean([x[k] for x in lignes_graine[strategie]])), 4)
                for k in lignes_graine[strategie][0] if k != "graine"
            } for strategie in strategies
        }
        par_graine[str(graine)]["bruit_reponse"] = round(scenario["bruit_reponse"], 4)
        par_graine[str(graine)]["part_aversion_forte"] = round(
            scenario["part_aversion_forte"], 4)

    resume = {}
    for strategie in strategies:
        rows = lignes[strategie]
        declares = sum(x["declares_confirmes"] for x in rows)
        faux = sum(x["faux_positifs"] for x in rows)
        resume[strategie] = {k: _ic95([x[k] for x in rows])
                             for k in rows[0] if k != "graine"}
        resume[strategie]["precision_declaration_pooled"] = (
            round(1 - faux / declares, 4) if declares else None)
        resume[strategie]["calibration_temperature_validation_independante"] = \
            calibrer_temperature(ech_cal[strategie], ech_val[strategie])

    differences = {}
    for k in ["trouves_20", "rappel_20", "faux_positifs", "declares_confirmes"]:
        diffs = [b[k] - a[k] for a, b in zip(lignes["ancien_statique"],
                                             lignes["actif_sequentiel"])]
        differences[k] = _ic95(diffs)
    differences["trouves_20_gain_relatif"] = _gain_relatif_ic95(
        [x["trouves_20"] for x in lignes["ancien_statique"]],
        [x["trouves_20"] for x in lignes["actif_sequentiel"]])

    return {
        "protocole": {
            "utilisateurs_synthetiques_total": n_users_par_graine * len(graines),
            "utilisateurs_par_graine": n_users_par_graine,
            "graines": graines,
            "cartes_calibration": len(CALIBRATION),
            "cartes_test": 20,
            "seuil_vrai_degot_latent": .65,
            "evaluation": "aliments hors calibration uniquement",
            "processus_vrai": [
                "priors décalés par graine (moyenne, dispersion, mélange)",
                "15 % atypiques axe dominant, 15 % atypiques globaux",
                "bases, traits et appétits vrais perturbés, effets aléatoires par aliment",
                "bruit de réponse 3 à 7 % selon graine",
                "réponses de calibration appariées entre stratégies",
                "actif branché sur prochaine_action() avec confirmations",
                "température ajustée utilisateurs pairs, Brier/ECE utilisateurs impairs",
            ],
            "types_utilisateurs": types_utilisateurs,
        },
        "resume": resume,
        "differences_actif_moins_statique_appariees": differences,
        "par_graine": par_graine,
        "limites": [
            "utilisateurs synthétiques, priors et traits prototypes non calibrés testeurs",
            "vrai dégoût défini par seuil latent 65 %, convention de simulation",
            "préparations et bases sûres représentées par offsets logit simples",
            "catalogue prototype 60 aliments, pas table 448 ni repas réels complets",
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--utilisateurs-par-graine", type=int, default=200)
    parser.add_argument("--graines", type=int, nargs="*", default=None)
    args = parser.parse_args()
    print(json.dumps(run(args.utilisateurs_par_graine, args.graines),
                     ensure_ascii=False, indent=2))
