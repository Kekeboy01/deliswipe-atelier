#!/usr/bin/env python3
"""Tests reconstruction repas v6 — pertinence swipe et vraie vie."""
import copy
import unittest

from reconstruction_repas import ContraintesRepas, catalogue_demo
from reconstruction_repas_v6 import (
    ApprentissageFeedback, ContexteRepasV6, ContexteSwipe,
    bilan_nutrition, choisir_substitut, composer_semaine,
    evaluer_offline, meta_demo, modele_v6_demo, plan_cuisson,
    preparer_deck_pertinent, reconstruire_repas_v6, score_repas_v6,
    simuler_precision_swipe_droite,
)


class Base(unittest.TestCase):
    def setUp(self):
        self.modele, self.meta = modele_v6_demo()
        self.contexte = ContexteRepasV6(
            saison="hiver", enfants=True,
            equipements_disponibles={"poele", "casserole", "four"},
            temps_total_max_min=75, temps_actif_max_min=30)
        self.swipe = ContexteSwipe(heure=19, occasion="soir_semaine",
                                   envie={"cremeux"}, fatigue=2, faim=3)


class TestNutrition(Base):
    def test_bilan_complet_satiete(self):
        bilan = bilan_nutrition(["saumon_grille", "riz", "brocoli"], self.meta)
        self.assertGreater(bilan["proteines_g"], 35)
        self.assertGreater(bilan["fibres_g"], 5)
        self.assertGreater(bilan["satiete_indicative"], 70)
        self.assertEqual(bilan["inconnus"], {})

    def test_nutrition_inconnue_jamais_inventee(self):
        meta = copy.deepcopy(self.meta)
        meta["riz"].kcal = None
        bilan = bilan_nutrition(["saumon_grille", "riz", "brocoli"], meta)
        self.assertIsNone(bilan["kcal"])
        self.assertIsNone(bilan["satiete_indicative"])
        self.assertIn("riz", bilan["inconnus"]["kcal"])

    def test_equilibre_recompense_assiette_complete(self):
        bon = score_repas_v6(self.modele, ["saumon_grille", "riz", "brocoli"],
                             self.meta, self.contexte, self.swipe)
        pauvre = score_repas_v6(self.modele, ["omelette_fromage", "frites", "salade_verte"],
                                self.meta, self.contexte, self.swipe)
        self.assertGreater(bon["parties"]["equilibre_nutrition"],
                           pauvre["parties"]["equilibre_nutrition"])


class TestPertinenceSwipe(Base):
    def test_vin_chaud_tiramisu_hors_deck(self):
        deck = preparer_deck_pertinent(
            self.modele, [["vin_chaud"], ["tiramisu"], ["saumon_grille"]],
            self.meta, self.contexte, self.swipe)
        self.assertEqual(len(deck["deck"]), 1)
        self.assertEqual(len(deck["hors_deck"]), 2)
        self.assertEqual(deck["violations"], 0)

    def test_score_explicable_parties(self):
        resultat = reconstruire_repas_v6(self.modele, ["saumon_grille"],
                                         self.meta, self.contexte, self.swipe)
        self.assertIsNotNone(resultat["repas"])
        for partie in ("associations_catalogue", "equilibre_nutrition",
                       "gout_foyer_feedback", "frigo_restes", "saison",
                       "budget", "enfants", "fusion_coherence",
                       "variete_semaine", "contexte_swipe"):
            self.assertIn(partie, resultat["score_detail"]["parties"])
        self.assertTrue(resultat["score_detail"]["raisons"])

    def test_fatigue_favorise_peu_actif(self):
        fatigue = ContexteSwipe(heure=19, fatigue=3, envie=set())
        repos = ContexteSwipe(heure=12, occasion="weekend", fatigue=0, envie=set())
        rapide = ["omelette_fromage", "riz", "brocoli"]
        lent = ["boeuf_bourguignon", "puree", "carottes_roties"]
        ecart_fatigue = (score_repas_v6(self.modele, rapide, self.meta, self.contexte, fatigue)["score"]
                         - score_repas_v6(self.modele, lent, self.meta, self.contexte, fatigue)["score"])
        ecart_repos = (score_repas_v6(self.modele, rapide, self.meta, self.contexte, repos)["score"]
                       - score_repas_v6(self.modele, lent, self.meta, self.contexte, repos)["score"])
        self.assertGreater(ecart_fatigue, ecart_repos)

    def test_envie_cremeux_oriente(self):
        cremeux = ContexteSwipe(envie={"cremeux"})
        frais = ContexteSwipe(envie={"epice"})
        repas = ["poulet_roti", "pates", "brocoli", "sauce_creme_champignons"]
        self.assertGreater(
            score_repas_v6(self.modele, repas, self.meta, self.contexte, cremeux)["parties"]["contexte_swipe"],
            score_repas_v6(self.modele, repas, self.meta, self.contexte, frais)["parties"]["contexte_swipe"])

    def test_deck_sans_doublon_repas(self):
        deck = preparer_deck_pertinent(
            self.modele, [["cordon_bleu"], ["omelette_fromage"], ["saumon_grille"]],
            self.meta, ContexteRepasV6(
                contraintes=ContraintesRepas(allergies={"gluten": "intermediaire"})),
            self.swipe)
        repas = [tuple(sorted(r["repas"])) for r in deck["deck"]]
        self.assertEqual(len(repas), len(set(repas)))

    def test_nouveaute_dosee(self):
        swipe = ContexteSwipe(nouveaute_cible=.25, deja_vus={"saumon_grille", "familiale"})
        deck = preparer_deck_pertinent(
            self.modele, [["saumon_grille"], ["chili_haricots"], ["tofu_saute"]],
            self.meta, self.contexte, swipe)
        self.assertTrue(all(0 <= r["nouveaute"] <= 1 for r in deck["deck"]))


class TestVraieVie(Base):
    def test_saison_penalise_hors_saison(self):
        hiver = ContexteRepasV6(saison="hiver")
        ete = ContexteRepasV6(saison="ete")
        repas = ["poulet_roti", "riz", "ratatouille"]
        self.assertGreater(
            score_repas_v6(self.modele, repas, self.meta, ete, self.swipe)["parties"]["saison"],
            score_repas_v6(self.modele, repas, self.meta, hiver, self.swipe)["parties"]["saison"])

    def test_restes_et_frigo_bonus(self):
        contexte = ContexteRepasV6(restes={"poulet_roti": 1},
                                   frigo_quantites={"riz": 1})
        resultat = reconstruire_repas_v6(self.modele, ["poulet_roti"],
                                         self.meta, contexte, self.swipe)
        self.assertGreater(resultat["score_detail"]["parties"]["frigo_restes"], 0)
        self.assertTrue(any("reste" in r for r in resultat["score_detail"]["raisons"]))

    def test_equipement_manquant_exclut(self):
        contexte = ContexteRepasV6(equipements_disponibles={"poele", "casserole"})
        resultat = reconstruire_repas_v6(self.modele, ["poulet_roti"],
                                         self.meta, contexte, self.swipe)
        # poulet rôti four substitué ou bloqué, jamais servi tel quel
        if resultat["repas"]:
            self.assertNotIn("poulet_roti", resultat["repas"])
            self.assertEqual(resultat["violations"], [])

    def test_enfants_piquant_penalise(self):
        contexte = ContexteRepasV6(enfants=True, piquant_max_enfant=0)
        resultat = score_repas_v6(self.modele, ["chili_haricots", "riz", "salade_verte"],
                                  self.meta, contexte, self.swipe)
        self.assertLess(resultat["parties"]["enfants"], 0)
        self.assertTrue(any("piquant" in a for a in resultat["alertes"]))

    def test_fusion_sans_pont_penalisee(self):
        repas = ["tofu_saute", "pates", "ratatouille"]
        resultat = score_repas_v6(self.modele, repas, self.meta,
                                  self.contexte, self.swipe)
        self.assertLess(resultat["parties"]["fusion_coherence"], 0)

    def test_plan_cuisson_synchronise(self):
        plan = plan_cuisson(["poulet_roti", "pommes_terre_roties", "brocoli"], self.meta)
        self.assertTrue(all(e["pret_min"] == plan["duree_totale_min"]
                            for e in plan["etapes"]))
        debuts = {e["composant"]: e["debut_min"] for e in plan["etapes"]}
        self.assertLess(debuts["poulet_roti"], debuts["brocoli"])

    def test_conflit_four_signale(self):
        plan = plan_cuisson(["poulet_roti", "frites", "salade_verte"], self.meta)
        self.assertTrue(plan["conflits_ressource"])
        self.assertFalse(plan["synchronise"])

    def test_budget_strict_prix_inconnu(self):
        modele = copy.deepcopy(self.modele)
        modele.composants["riz"].prix_eur_portion = None
        contexte = ContexteRepasV6(contraintes=ContraintesRepas(
            budget_max_portion=6, budget_strict=True))
        resultat = reconstruire_repas_v6(modele, ["saumon_grille"],
                                         self.meta, contexte, self.swipe)
        if resultat["repas"]:
            self.assertNotIn("riz", resultat["repas"])
            self.assertIsNotNone(resultat["score_detail"]["prix_eur_portion"])


class TestSubstitutionFeedback(Base):
    def test_allergie_substitution_texture(self):
        contexte = ContexteRepasV6(contraintes=ContraintesRepas(
            allergies={"gluten": "intermediaire"}))
        resultat = reconstruire_repas_v6(self.modele, ["cordon_bleu"],
                                         self.meta, contexte, self.swipe)
        self.assertIsNotNone(resultat["repas"])
        self.assertNotIn("cordon_bleu", resultat["repas"])
        self.assertTrue(resultat["substitutions"])
        self.assertGreaterEqual(
            resultat["substitutions"][0]["details"]["similarite_texture"], .62)
        self.assertEqual(resultat["violations"], [])

    def test_degout_predit_reconstitution_avant_swipe(self):
        contexte = ContexteRepasV6(predictions_degout={"cordon_bleu": (.9, .8)})
        resultat = reconstruire_repas_v6(self.modele, ["cordon_bleu"],
                                         self.meta, contexte, self.swipe)
        self.assertNotIn("cordon_bleu", resultat["repas"])
        self.assertIn("texture gardée", resultat["message_daily"])

    def test_prediction_incertaine_ne_substitue_pas(self):
        contexte = ContexteRepasV6(predictions_degout={"cordon_bleu": (.6, .4)})
        resultat = reconstruire_repas_v6(self.modele, ["cordon_bleu"],
                                         self.meta, contexte, self.swipe)
        self.assertIn("cordon_bleu", resultat["repas"])

    def test_aucun_substitut_honnete(self):
        contexte = ContexteRepasV6(contraintes=ContraintesRepas(
            allergies={"poissons": "strict", "lait": "strict",
                       "oeufs": "strict", "gluten": "strict", "soja": "strict"}))
        choix = choisir_substitut("saumon_grille", self.modele.composants,
                                  self.meta, contexte)
        self.assertIsNone(choix["substitut"])

    def test_feedback_apprend_sans_accuser_tout(self):
        feedback = ApprentissageFeedback()
        for _ in range(5):
            feedback.enregistrer(["saumon_grille", "riz", "brocoli"],
                                 "cuisine_note_5")
        self.assertGreater(feedback.poids["saumon_grille"], .3)
        self.assertLess(feedback.poids["riz"], feedback.poids["saumon_grille"] + .01)
        feedback.enregistrer(["chili_haricots", "riz", "salade_verte"],
                             "enfants_refusent", composant_vise="chili_haricots")
        self.assertLess(feedback.poids["chili_haricots"], 0)

    def test_feedback_evenement_inconnu(self):
        with self.assertRaises(ValueError):
            ApprentissageFeedback().enregistrer(["riz"], "nimporte_quoi")


class TestSemaineEvaluation(Base):
    def test_variete_semaine_penalise_repetition(self):
        contexte = ContexteRepasV6(historique_semaine=[
            ["poulet_roti", "riz", "brocoli"],
            ["poulet_roti", "frites", "salade_verte"]])
        repete = score_repas_v6(self.modele, ["poulet_roti", "riz", "brocoli"],
                                self.meta, contexte, self.swipe)
        nouveau = score_repas_v6(self.modele, ["saumon_grille", "riz", "brocoli"],
                                 self.meta, contexte, self.swipe)
        self.assertLess(repete["parties"]["variete_semaine"],
                        nouveau["parties"]["variete_semaine"])

    def test_composer_semaine_diversite(self):
        cartes = [[n] for n in ("poulet_roti", "saumon_grille", "chili_haricots",
                                "tofu_saute", "omelette_fromage",
                                "boulettes_tomate", "cabillaud_poele")]
        semaine = composer_semaine(self.modele, cartes, self.meta,
                                   ContexteRepasV6(), self.swipe, jours=5)
        self.assertGreaterEqual(len(semaine["semaine"]), 4)
        self.assertGreaterEqual(semaine["principaux_distincts"], 4)

    def test_evaluation_offline(self):
        evaluation = evaluer_offline(self.modele, catalogue_demo(), self.meta,
                                     self.contexte, self.swipe, k=3)
        self.assertGreater(evaluation["precision_top_k"], .7)
        self.assertEqual(evaluation["violations"], 0)
        self.assertGreater(evaluation["cas_evalues"], 30)

    def test_simulation_swipe_droite(self):
        simulation = simuler_precision_swipe_droite(
            self.modele, self.meta, tours=8)
        self.assertGreater(simulation["cartes_montrees"], 0)
        self.assertGreaterEqual(simulation["precision_swipe_droite"], 0)
        self.assertLessEqual(simulation["precision_swipe_droite"], 1)
        self.assertEqual(simulation["violations"], 0)


if __name__ == "__main__":
    unittest.main()
