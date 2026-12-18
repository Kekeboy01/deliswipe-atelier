#!/usr/bin/env python3
import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from algorithme_gouts import Profil
from moteur_gouts_v2 import (Contexte, Foyer, Membre, apprendre_implicite,
    apprendre_remplacement, catalogue_demo_v2, composer_deck, composer_semaine,
    phrase_daily, plats_calibration, quota_exploration, simuler_utilisateur)

PLATS = {p.id: p for p in catalogue_demo_v2()}
LISTE = list(PLATS.values())

class TestFoyer(unittest.TestCase):
    def test_allergie_enfant_exclut_pour_tout_le_foyer(self):
        foyer = Foyer([Membre("adulte", Profil()),
                       Membre("enfant", Profil(allergies={"poisson": "strict"}), enfant=True)])
        r = foyer.scorer(PLATS["p7"], Contexte())
        self.assertIsNone(r["score"]); self.assertIn("enfant", r["exclu"])

    def test_absent_ignore(self):
        foyer = Foyer([Membre("adulte", Profil()),
                       Membre("absent", Profil(allergies={"lait": "strict"}), present=False)])
        self.assertIsNotNone(foyer.scorer(PLATS["p1"], Contexte())["score"])

    def test_equite_enfant_malheureux_penalise(self):
        adulte, enfant = Profil(), Profil()
        adulte.apprendre_ingredient("thon", "ingredient_aime")
        enfant.apprendre_ingredient("thon", "ingredient_aime_pas")
        enfant.apprendre_ingredient("salade", "ingredient_aime_pas")
        foyer = Foyer([Membre("adulte", adulte), Membre("enfant", enfant, enfant=True)])
        r = foyer.scorer(PLATS["p3"], Contexte())
        self.assertTrue(any("aime moins" in x for x in r["pourquoi"]))

class TestContexte(unittest.TestCase):
    def setUp(self):
        self.foyer = Foyer([Membre("a", Profil())])

    def test_equipement_manquant_exclut_pratique(self):
        r = self.foyer.scorer(PLATS["p4"], Contexte(equipements_dispo={"plaques"}))
        self.assertIn("équipement manquant", r["exclu"])

    def test_budget_strict_prix_inconnu_ne_devine_pas(self):
        plat = PLATS["p9"]; plat.prix_eur = None
        try:
            r = self.foyer.scorer(plat, Contexte(budget_max_portion=3, budget_strict=True))
            self.assertIn("prix inconnu", r["exclu"])
        finally:
            plat.prix_eur = 1.8

    def test_frigo_et_restes_bonus(self):
        sans = self.foyer.scorer(PLATS["p2"], Contexte(nb_personnes=2))["score"]
        avec = self.foyer.scorer(PLATS["p2"], Contexte(
            nb_personnes=2, frigo={"poulet": 500, "riz": 500}, restes=["poulet"]))["score"]
        self.assertGreater(avec, sans + 1.5)

    def test_saison_meteo_fatigue(self):
        r = self.foyer.scorer(PLATS["p5"], Contexte(saison="hiver", meteo="pluie"))
        self.assertTrue(any("saison" in x for x in r["pourquoi"]))
        fatigue = self.foyer.scorer(PLATS["p4"], Contexte(fatigue=True))["score"]
        repos = self.foyer.scorer(PLATS["p4"], Contexte())["score"]
        self.assertLess(fatigue, repos)

    def test_anti_repetition_decroit(self):
        recent = self.foyer.scorer(PLATS["p2"], Contexte(), historique=[(PLATS["p2"], 0)])["score"]
        ancien = self.foyer.scorer(PLATS["p2"], Contexte(), historique=[(PLATS["p2"], 30)])["score"]
        self.assertLess(recent, ancien - 1.5)

class TestSignaux(unittest.TestCase):
    def test_abandon_ne_punit_pas_ingredients(self):
        profil = Profil()
        apprendre_implicite(profil, PLATS["p4"], "abandon_cuisson")
        self.assertEqual(profil.affinite("ing:boeuf"), (0.0, 0.0))
        self.assertLess(profil.affinite("tag:effort")[0], 0)

    def test_refait_plus_fort_que_ouvre_fiche(self):
        a, b = Profil(), Profil()
        apprendre_implicite(a, PLATS["p2"], "ouvre_fiche")
        apprendre_implicite(b, PLATS["p2"], "refait_plat")
        self.assertGreater(b.affinite("ing:poulet")[0], a.affinite("ing:poulet")[0])

    def test_note_et_remplacement(self):
        profil = Profil()
        apprendre_implicite(profil, PLATS["p2"], "note_smiley", note=5)
        self.assertGreater(profil.affinite("ing:poulet")[0], 0)
        apprendre_remplacement(profil, "creme", "yaourt")
        self.assertLess(profil.affinite("ing:creme")[0], 0)
        self.assertGreater(profil.affinite("ing:yaourt")[0], 0)

class TestDeckSemaineColdStart(unittest.TestCase):
    def test_quota_exploration_decroit(self):
        self.assertGreater(quota_exploration(0), quota_exploration(100))
        self.assertGreaterEqual(quota_exploration(10000), 0.10)

    def test_deck_sans_exclu_avec_nouveaute(self):
        foyer = Foyer([Membre("a", Profil(allergies={"gluten": "strict"}))])
        classement = foyer.classer(LISTE, Contexte())
        deck = composer_deck(classement["proposes"],
                             {p.titre: p for p in LISTE}, 0, {}, taille=5)
        self.assertTrue(all(r["score"] is not None for r in deck))
        self.assertEqual(len(deck), 5)

    def test_calibration_diversifiee(self):
        plats = plats_calibration(LISTE, 5)
        self.assertEqual(len(plats), 5)
        self.assertEqual(len({p.cuisine for p in plats}), 5)

    def test_semaine_courses_moins_frigo_budget(self):
        foyer = Foyer([Membre("a", Profil(allergies={"gluten": "intermediaire"}))])
        ctx = Contexte(nb_personnes=2, frigo={"riz": 10000, "poulet": 10000},
                       equipements_dispo={"plaques", "four", "mixeur"})
        semaine = composer_semaine(foyer, LISTE, ctx, nb_jours=4, budget_semaine=60)
        self.assertEqual(len(semaine["plats"]), 4)
        self.assertEqual(len(set(semaine["plats"])), 4)
        self.assertNotIn("riz", semaine["courses_g"])
        self.assertGreater(semaine["cout_estime"], 0)

    def test_phrase_daily_avec_avertissement(self):
        foyer = Foyer([Membre("a", Profil(allergies={"soja": "souple"}))])
        r = foyer.scorer(PLATS["p2"], Contexte())
        phrase = phrase_daily(r)
        self.assertIn("possiblement présent", phrase)
        self.assertIn("vérifie l'étiquette", phrase)

class TestSimulation(unittest.TestCase):
    def test_simulation_sans_violation_et_apprend(self):
        res = simuler_utilisateur(LISTE, {"poulet": 1.2, "champignons": 1.0,
            "thon": -1.5, "cremeux": 0.8, "frais": -0.6},
            {"gluten": "intermediaire"})
        self.assertEqual(res["violations_allergie"], 0)
        self.assertGreaterEqual(res["precision_top5"], 0.4)
        self.assertNotIn("Salade thon crudités", res["top5"])

    def test_simulation_vegetarien_frais(self):
        res = simuler_utilisateur(LISTE, {"lentilles": 1.2, "haricots_rouges": 1.0,
            "boeuf": -1.5, "frais": 0.8, "leger": 0.6}, {}, graine=11)
        self.assertEqual(res["violations_allergie"], 0)
        self.assertGreaterEqual(res["cuisines_top5"], 2)

if __name__ == "__main__":
    unittest.main(verbosity=2)
