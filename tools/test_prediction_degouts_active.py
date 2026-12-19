#!/usr/bin/env python3
import numpy as np

from prediction_degouts_active import (
    APPETITS, BASES, CATALOGUE, INDICE, PAR_NOM, VECTEURS, ProfilDegouts,
    appliquer_temperature, brier_ece, calibrer_temperature, profil_jeremy_corrige,
    sigmoid,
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
check(cal["n_calibration"] + cal["n_validation"] == len(ech),
      "calibration/validation disjointes couvrent l'échantillon")
check(cal["n_calibration"] > 0 and cal["n_validation"] > 0,
      "Brier/ECE évalués hors ajustement")
check("avant_brier_ece_validation" in cal and "apres_brier_ece_validation" in cal,
      "métriques nommées validation indépendante")

# Catalogue : axes valides, probabilités bornées.
check(all(0 <= x <= 1 for x in ProfilDegouts(graine=9).probabilites()), "probas bornées")
check(len(CATALOGUE) >= 55 and len(PAR_NOM) == len(CATALOGUE), "catalogue suspects large unique")

# --- P0 cohérence générateur / vraisemblance mono-ingrédient ---------------
# Même graine : repas mono-ingrédient et carte-test de référence doivent
# produire exactement le même posterior (base, vecteur, appetit_base, force 1).
for nom in ["thon", "endives", "rognons"]:
    a = ProfilDegouts(graine=42); b = ProfilDegouts(graine=42)
    info = a.observer_repas([nom], True, central=nom)
    b.observer_carte(nom, True)
    check(info["mode"] == "mono_exact" and info["force"] == 1.0,
          f"{nom} mono exact")
    check(np.allclose(a.poids, b.poids) and np.allclose(a.particules, b.particules),
          f"{nom} posterior mono = carte référence")
    check(np.allclose(a.probabilites(), b.probabilites()),
          f"{nom} probabilités mono cohérentes")

# Formule explicite : poids ∝ prior × sigmoid(base + VECTEURS@theta - APPETITS).
prof_coh = ProfilDegouts(graine=43)
particules_avant = prof_coh.particules.copy(); poids_avant = prof_coh.poids.copy()
i_thon = INDICE["thon"]
p_pass = sigmoid(BASES[i_thon] + particules_avant @ VECTEURS[i_thon] - APPETITS[i_thon])
attendu = poids_avant * p_pass; attendu /= attendu.sum()
prof_coh.observer_repas(["thon"], True, central="thon")
check(np.allclose(prof_coh.poids, attendu), "vraisemblance mono = formule générative")

# Composite : approximation diluée documentée par le retour, pas mono exact.
prof_comp = ProfilDegouts(graine=44)
info_comp = prof_comp.observer_repas(["thon", "olives", "céleri"], True, central="thon")
check(info_comp["mode"] == "composite_dilue_approxime" and info_comp["force"] == .42,
      "composite dilué explicite")
check(abs(sum(info_comp["poids_attribution"].values()) - 1.0) < 1e-9,
      "poids attribution composite normalisés")
check(info_comp["poids_attribution"]["thon"] > info_comp["poids_attribution"]["olives"],
      "central pèse plus sans condamner les autres")

# --- P1 attribution multi-ingrédients ---------------------------------------
for ingredients, central in [(["thon", "olives", "céleri"], "thon"),
                             (["thon", "olives", "céleri"], None),
                             (["rognons", "tripes", "escargots"], "rognons")]:
    pr = ProfilDegouts(graine=45)
    pr.observer_repas(ingredients, True, central=central)
    bb = pr.bilan()
    check(not bb["confirmes"], f"un refus composite ne confirme rien {ingredients}")
    check(not ({x["nom"] for x in bb["confirmes"]} & set(ingredients)),
          "aucun ingrédient du plat condamné par un refus isolé")
# Répéter le même refus composite ne crée toujours pas de preuve directe.
pr = ProfilDegouts(graine=46)
for _ in range(5):
    pr.observer_repas(["thon", "olives", "céleri"], True, central="thon")
check(not pr.bilan()["confirmes"], "refus composites répétés ≠ confirmation directe")

# --- P1 confirmation active, pas d'auto-confirmation ------------------------
# Prédiction très haute sans carte directe : probable, jamais confirmé.
pr = ProfilDegouts(graine=47)
pr.particules[:] = 2.5; pr.poids[:] = 1.0 / pr.n_particules; pr._version_posterior += 1
p_haut = dict(zip([x.nom for x in CATALOGUE], pr.probabilites()))
check(max(p_haut.values()) >= .82, "scénario prédiction très haute")
check(not pr.bilan()["confirmes"], "aucune confirmation sur seule prédiction")
action = pr.prochaine_action()
check(action["action"] == "confirmer" and action["type_carte"] == "confirmation_prediction",
      "probable incertain déclenche confirmation")

# Parcours séquentiel branché sur prochaine_action : la première action est
# une confirmation, son contexte est enregistré, puis le bilan peut confirmer.
pr = ProfilDegouts(graine=48)
for nom in ["moules", "thon", "crevettes", "sardines"]:
    pr.observer_carte(nom, True)
actions_vues = []
def repondre_toujours_passe(nom, action):
    actions_vues.append(action.copy())
    return True
records = pr.parcours_sequentiel(6, repondre_toujours_passe,
                                 deja=["thon", "moules", "crevettes", "sardines"])
check(len(records) == 6 and all("preparation" in r and "base_sure" in r for r in records),
      "parcours séquentiel enregistre préparation et base sûre")
check(any(r["action"] == "confirmer" for r in records),
      "parcours séquentiel utilise réellement prochaine_action/confirmation")

# Confirmation après refus direct encore incertain : autre préparation ET base.
pr = ProfilDegouts(graine=49)
pr.observer_carte("anchois", True, preparation="dominant_cuit", base_sure="base sûre A")
# Forcer un état probable incertain pour tester la règle de contexte.
pr.particules[:] = 0.0; pr.particules[:, 2] = 1.0; pr.poids[:] = 1.0 / pr.n_particules; pr._version_posterior += 1
action = pr.prochaine_action()
check(action["action"] == "confirmer" and action["nom"] == "anchois",
      "refus direct incertain à confirmer")
check(action["preparation"] != "dominant_cuit" and action["base_sure"] != "base sûre A",
      "confirmation autre préparation et autre base sûre")
check(action["type_carte"] == "confirmation_apres_refus", "type confirmation après refus")

# --- P1 calibration indépendante et versions --------------------------------
calibration = [(0.9, True)] * 45 + [(0.9, False)] * 55 + [(0.1, True)] * 5 + [(0.1, False)] * 95
validation = [(0.9, True)] * 9 + [(0.9, False)] * 11 + [(0.1, True)] * 1 + [(0.1, False)] * 19
cal2 = calibrer_temperature(calibration, validation,
                            version_modele=ProfilDegouts().version_modele,
                            version_profil="prototype-defaut")
check(cal2["n_calibration"] == len(calibration) and cal2["n_validation"] == len(validation),
      "jeux calibration/validation séparés")
check(cal2["avant_brier_ece_validation"] == brier_ece(
    [x[0] for x in validation], [x[1] for x in validation]),
    "Brier/ECE avant calculés sur validation seulement")
pr = ProfilDegouts(graine=50)
appliquer_temperature(pr, cal2)
check(pr.temperature == cal2["temperature"] and pr.temperature_calibration["version_profil"],
      "température conservée avec version modèle/profil")
try:
    appliquer_temperature(ProfilDegouts(version_profil="autre-profil"), cal2)
    check(False, "température autre profil refusée")
except ValueError:
    check(True, "température autre profil refusée")
try:
    appliquer_temperature(ProfilDegouts(version_modele="autre-modele"), cal2)
    check(False, "température autre modèle refusée")
except ValueError:
    check(True, "température autre modèle refusée")

# --- Non-régression Jérémy renforcée ----------------------------------------
pr = profil_jeremy_corrige()
# Même après des refus voisins (amertume/légumineuses), corrections intactes.
for nom in ["choux de Bruxelles", "lentilles", "fèves", "pamplemousse"]:
    pr.observer_carte(nom, True)
p_j = dict(zip([x.nom for x in CATALOGUE], pr.probabilites()))
check(p_j["endives"] <= .05 and p_j["haricots rouges"] <= .02,
      "endives/haricots rouges toujours innocentés après voisins refusés")
b_j = pr.bilan()
check({"endives", "haricots rouges"} <= {x["nom"] for x in b_j["innocentes"]},
      "bilan innocentés Jérémy")
check(not ({"endives", "haricots rouges"} &
           {x["nom"] for x in b_j["confirmes"] + b_j["probables"]}),
      "innocentés ni confirmés ni probables, donc pas de reconstitution inutile")
deck_j = [c["nom"] for c in pr.deck_actif(20)]
check("endives" not in deck_j and "haricots rouges" not in deck_j,
      "innocentés hors cartes-test après apprentissage")
check(pr.prochaine_action()["nom"] not in {"endives", "haricots rouges"},
      "innocentés jamais proposés en confirmation")
check(pr.probabilite_contexte("haricots rouges", "dominant_cru") <= .02,
      "haricots rouges adorés prioritaires sur contexte")


print(f"{ok}/{ok} tests verts")
