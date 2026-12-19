#!/usr/bin/env python3
"""Simulation comparative : ancien top-suspects statique vs choix actif séquentiel.

Utilisateurs synthétiques seulement. Ce n'est pas une promesse de précision
réelle : cela vérifie le mécanisme et donne un ordre de grandeur à recalibrer
avec les vrais testeurs.
"""
from __future__ import annotations

import json
import numpy as np

from prediction_degouts_active import (
    APPETITS, BASES, CATALOGUE, POP_MEAN, POP_SD, ProfilDegouts, VECTEURS, sigmoid,
)

# 20 repas de calibration : vecteurs larges, pas les cartes-test elles-mêmes.
CALIBRATION = [
    "thon", "moules", "choux de Bruxelles", "harissa", "fromage bleu",
    "lentilles", "escargots", "olives", "tofu", "agneau", "coriandre",
    "raisins secs salés", "choucroute", "avocat", "gingembre", "boudin noir",
    "endives", "champignons", "crevettes", "fenouil",
]


def vrai_utilisateur(rng):
    forte = rng.random(len(POP_MEAN)) < .22
    theta = rng.normal(POP_MEAN, POP_SD) + forte * rng.normal(1.35, .45, len(POP_MEAN))
    return np.clip(theta, -3.2, 3.4)


def probas_vraies(theta):
    return sigmoid(BASES + VECTEURS @ theta - APPETITS)


def observer_calibration(prof, theta, rng):
    pv = probas_vraies(theta)
    noms = [s.nom for s in CATALOGUE]
    for nom in CALIBRATION:
        i = noms.index(nom)
        passe = bool(rng.random() < pv[i])
        # Repas ordinaire : attribution diluée, comme dans l'app.
        prof.observer_repas([nom], passe, central=nom)


def metriques(prof, theta, testes):
    pv = probas_vraies(theta)
    noms = [s.nom for s in CATALOGUE]
    vrais = {noms[i] for i in range(len(noms)) if pv[i] >= .65}
    trouves = {n for n in testes if n in vrais}
    bilan = prof.bilan()
    declares = {x["nom"] for x in bilan["confirmes"]}
    faux = declares - vrais
    p = prof.probabilites()
    brier = float(np.mean((p - pv) ** 2))
    # ECE sur l'événement binaire échantillonné une fois par aliment.
    return {
        "vrais_degouts": len(vrais),
        "trouves_20": len(trouves),
        "rappel_20": len(trouves) / max(len(vrais), 1),
        "precision_cartes": len(trouves) / max(len(testes), 1),
        "declares_confirmes": len(declares),
        "faux_positifs": len(faux),
        "precision_declaration": (len(declares & vrais) / len(declares)) if declares else 1.0,
        "brier_vs_probas_vraies": brier,
    }


def run(n_users=240, graine=20261219):
    rng = np.random.default_rng(graine)
    resultats = {"ancien_statique": [], "actif_sequentiel": [], "actif_decouverte": []}
    for u in range(n_users):
        theta = vrai_utilisateur(rng)
        pv = probas_vraies(theta)
        noms = [s.nom for s in CATALOGUE]

        for strategie in resultats:
            prof = ProfilDegouts(n_particules=450, graine=1000 + u)
            # Même calibration déterministe par utilisateur pour comparer juste.
            rng_cal = np.random.default_rng(50000 + u)
            observer_calibration(prof, theta, rng_cal)
            rng_rep = np.random.default_rng(90000 + u)
            testes = []
            if strategie == "ancien_statique":
                p = prof.probabilites(); ordre = np.argsort(-p)
                fam = {}
                for i in ordre:
                    s = CATALOGUE[i]
                    if s.nom in CALIBRATION or fam.get(s.famille, 0) >= 3:
                        continue
                    testes.append(s.nom); fam[s.famille] = fam.get(s.famille, 0) + 1
                    if len(testes) == 20:
                        break
                for nom in testes:
                    prof.observer_carte(nom, bool(rng_rep.random() < pv[noms.index(nom)]))
            else:
                wd, wi = (.68, .32) if strategie == "actif_sequentiel" else (.78, .22)
                for _ in range(20):
                    choix = prof.choisir_prochaine(
                        testes + CALIBRATION, poids_decouverte=wd, poids_info=wi)
                    nom = choix["nom"]; testes.append(nom)
                    prof.observer_carte(nom, bool(rng_rep.random() < pv[noms.index(nom)]))
            resultats[strategie].append(metriques(prof, theta, testes))

    resume = {}
    for strategie, lignes in resultats.items():
        resume[strategie] = {
            k: round(float(np.mean([x[k] for x in lignes])), 4) for k in lignes[0]
        }
    return {"n_utilisateurs_synthetiques": n_users, "cartes_test": 20,
            "seuil_vrai_degot": .65, "resume": resume}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
