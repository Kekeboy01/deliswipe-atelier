#!/usr/bin/env python3
"""Tests algorithme de goûts — python3 -m unittest."""
import unittest

from algorithme_gouts import Plat, Profil, catalogue_demo


class TestAlgorithmeGouts(unittest.TestCase):
    def setUp(self):
        self.plats = {p.id: p for p in catalogue_demo()}

    def test_swipe_droite_fait_remonter_similaires(self):
        profil = Profil()
        profil.apprendre_plat(self.plats["p1"], "swipe_droite")  # pâtes poulet crème
        classement = profil.classer([self.plats["p2"], self.plats["p3"]])
        # curry poulet crémeux devant salade thon fraîche
        self.assertEqual(classement["proposes"][0]["plat"], self.plats["p2"].titre)

    def test_swipe_gauche_ne_condamne_pas_chaque_ingredient(self):
        profil = Profil()
        profil.apprendre_plat(self.plats["p3"], "swipe_gauche")  # salade thon
        # un seul refus : aucun ingrédient ne passe le seuil "aime pas"
        self.assertEqual(profil.aliments_aime_pas(), [])

    def test_refus_repetes_identifient_aliment_evite(self):
        profil = Profil()
        for _ in range(4):
            profil.apprendre_plat(self.plats["p3"], "swipe_gauche")
            profil.apprendre_plat(self.plats["p7"], "swipe_gauche")
        evites = [nom for nom, _, _ in profil.aliments_aime_pas()]
        self.assertIn("thon", evites)

    def test_ingredient_explicite_plus_fort_que_swipe(self):
        profil = Profil()
        profil.apprendre_ingredient("champignons", "ingredient_aime")
        aimes = [nom for nom, _, _ in profil.aliments_aimes()]
        self.assertIn("champignons", aimes)

    def test_jamais_est_un_filtre_dur(self):
        profil = Profil()
        profil.apprendre_ingredient("poulet", "ingredient_jamais")
        profil.apprendre_plat(self.plats["p1"], "super_like")
        resultat = profil.scorer(self.plats["p2"])  # curry poulet
        self.assertIsNone(resultat["score"])
        self.assertIn("jamais", resultat["exclu"])

    def test_allergie_certain_exclut_toujours(self):
        profil = Profil(allergies={"gluten": "souple"})
        self.assertIsNone(profil.scorer(self.plats["p1"])["score"])

    def test_allergie_possible_selon_niveau(self):
        # curry : soja possiblement présent
        strict = Profil(allergies={"soja": "strict"})
        self.assertIsNone(strict.scorer(self.plats["p2"])["score"])
        souple = Profil(allergies={"soja": "souple"})
        resultat = souple.scorer(self.plats["p2"])
        self.assertIsNotNone(resultat["score"])
        self.assertTrue(any("possiblement" in a for a in resultat["avertissements"]))

    def test_traces_pictogramme_pas_exclusion_sauf_strict(self):
        # soupe lentilles : traces gluten/lupin
        inter = Profil(allergies={"gluten": "intermediaire"})
        resultat = inter.scorer(self.plats["p5"])
        self.assertIsNotNone(resultat["score"])
        self.assertTrue(any("traces" in a for a in resultat["avertissements"]))
        strict = Profil(allergies={"gluten": "strict"})
        self.assertIsNone(strict.scorer(self.plats["p5"])["score"])

    def test_regime_exclut(self):
        profil = Profil(regime="vegan")
        self.assertIsNone(profil.scorer(self.plats["p1"])["score"])
        self.assertIsNotNone(profil.scorer(self.plats["p8"])["score"])

    def test_score_explicable(self):
        profil = Profil()
        profil.apprendre_plat(self.plats["p1"], "swipe_droite")
        resultat = profil.scorer(self.plats["p10"])  # pâtes saumon crème
        self.assertTrue(resultat["pourquoi"])
        self.assertTrue(any("pates" in r or "creme" in r for r in resultat["pourquoi"]))

    def test_contexte_session_ne_s_apprend_pas(self):
        profil = Profil()
        avant = dict(profil.gouts)
        profil.scorer(self.plats["p5"], contexte={"cremeux": 2.0})
        self.assertEqual(profil.gouts, avant)

    def test_diversite_semaine_penalise_repetition(self):
        profil = Profil()
        profil.apprendre_plat(self.plats["p1"], "swipe_droite")
        seul = profil.scorer(self.plats["p2"])["score"]
        apres_poulet = profil.scorer(self.plats["p2"], deja_choisis=[self.plats["p6"]])["score"]
        self.assertLess(apres_poulet, seul)

    def test_note_cuisine_plus_fiable_que_swipe(self):
        p_swipe, p_note = Profil(), Profil()
        p_swipe.apprendre_plat(self.plats["p2"], "swipe_droite")
        p_note.apprendre_plat(self.plats["p2"], "cuisine_note_bien")
        self.assertGreater(p_note.affinite("ing:poulet")[0],
                           p_swipe.affinite("ing:poulet")[0])

    def test_skip_n_apprend_rien(self):
        profil = Profil()
        profil.apprendre_plat(self.plats["p1"], "skip")
        self.assertEqual(profil.gouts, {})

    def test_cold_start_propose_nouveaute_sans_exclure(self):
        profil = Profil()
        classement = profil.classer(list(self.plats.values()))
        self.assertEqual(len(classement["proposes"]), len(self.plats))
        self.assertEqual(classement["exclus"], [])


if __name__ == "__main__":
    unittest.main()
