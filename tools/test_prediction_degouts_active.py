#!/usr/bin/env python3
import numpy as np

from prediction_degouts_active import (
    CATALOGUE, PAR_NOM, ProfilDegouts, calibrer_temperature, profil_jeremy_corrige,
)

ok = 0
def check(cond, msg):
    global ok
    assert cond, msg
    ok += 1

# Corrections Jérémy : innocentés, jamais reconstitués/testés comme suspects.
prof = profil_jeremy_corrige()
p = dict(zip([s.nom for s in CATALOGUE], prof.probabilites()))
check(p["endives"] <= .05, "endives aimées innocentées")
check(p["haricots rouges"] <= .02, "haricots rouges adorés innocentés")
deck = [c["nom"] for c in prof.deck_actif(20)]
check("endives" not in deck and "haricots rouges" not in deck, "innocentés hors deck")
check(len(deck) == len(set(deck)) == 20, "deck actif 20 unique")
check({x["nom"] for x in prof.bilan()["innocentes"]} >= {"endives", "haricots rouges"},
      "bilan innocentés")

# Généralisation par axes, mais bornée : refus mer -> cousins montent,
# sans condamner automatiquement tout aliment de la mer.
prof2 = ProfilDegouts(graine=3)
avant = dict(zip([s.nom for s in CATALOGUE], prof2.probabilites()))
for nom in ["moules", "thon", "crevettes"]:
    prof2.observer_carte(nom, True)
apres = dict(zip([s.nom for s in CATALOGUE], prof2.probabilites()))
check(apres["anchois"] > avant["anchois"] + .08, "anchois soupçonné après refus mer")
check(apres["sardines"] > avant["sardines"] + .08, "sardines soupçonnées")
check(apres["harissa"] < apres["anchois"], "piquant non accusé par la mer")

# Un seul refus de repas n'accuse pas chaque ingrédient.
prof3 = ProfilDegouts(graine=4)
prof3.observer_repas(["thon", "olives", "céleri"], True, central="thon")
b = prof3.bilan()
check(not b["confirmes"], "aucun confirmé sur un seul repas refusé")

# Carte gardée innocente davantage qu'une prédiction ne condamne.
prof4 = ProfilDegouts(graine=5)
prof4.observer_carte("anchois", False)
p4 = dict(zip([s.nom for s in CATALOGUE], prof4.probabilites()))
check(p4["anchois"] < .35, "carte-test gardée innocente")

# Préparation : cru dominant plus risqué que masqué, correction prioritaire.
prof5 = ProfilDegouts(graine=6)
check(prof5.probabilite_contexte("oignon cru", "dominant_cru") >
      prof5.probabilite_contexte("oignon cru", "masque_sauce"),
      "contexte préparation différencie le risque")
check(profil_jeremy_corrige().probabilite_contexte("endives", "dominant_cru") <= .05,
      "correction explicite prioritaire sur contexte")

# Choix actif : score explicable, redondance pénalisée, explicites exclus.
choix = ProfilDegouts(graine=7).choisir_prochaine()
check({"nom", "p_degot", "information", "redondance", "score", "axes"} <= set(choix),
      "choix actif explicable")
prof6 = ProfilDegouts(graine=8)
prof6.corriger("rognons", "aime")
check(prof6.choisir_prochaine()["nom"] != "rognons", "aliment aimé jamais carte-test")

# Calibration : température >1 si modèle trop sûr de lui.
ech = [(0.92, False)] * 30 + [(0.92, True)] * 20 + [(0.08, True)] * 10 + [(0.08, False)] * 40
cal = calibrer_temperature(ech)
check(cal["temperature"] > 1.0, "temperature scaling adoucit surconfiance")
check(cal["apres_brier_ece"][0] <= cal["avant_brier_ece"][0], "Brier amélioré ou égal")

# Catalogue : axes valides, probabilités bornées.
check(all(0 <= x <= 1 for x in ProfilDegouts(graine=9).probabilites()), "probas bornées")
check(len(CATALOGUE) >= 55 and len(PAR_NOM) == len(CATALOGUE), "catalogue suspects large unique")

print(f"{ok}/{ok} tests verts")
