#!/usr/bin/env python3
"""Tests reconstitution avant swipe v4 — prédiction dégoûts, seuils,
texture préservée, transparence, confirmation/infirmation."""
import unittest

from algorithme_gouts import Profil
from moteur_gouts_v2 import Contexte
from substitution_moteur import ContraintesMembre, Recette
from reconstitution_preswipe import (
    PredicteurDegouts, _historique_demo, enregistrer_retour,
    preparer_carte, preparer_deck, similarite_texture, simuler_preswipe,
    table_demo_v4, SEUIL_TEXTURE,
)


def membre(nom="adulte", profil=None, **kw):
    return ContraintesMembre(nom, profil or Profil(), **kw)


def salade_thon():
    return Recette("t1", "Salade thon crudités",
                   {"thon": 100, "salade": 80, "tomate": 100},
                   ["Émietter le thon sur la salade"])


class TestPrediction(unittest.TestCase):
    def test_thon_identifie_salade_tomate_innocentes(self):
        pred = _historique_demo()
        self.assertGreaterEqual(pred.predire("thon")["probabilite"], 0.75)
        self.assertGreaterEqual(pred.predire("thon")["confiance"], 0.55)
        # présents dans les rejets ET les plats aimés : pas suspects
        self.assertLess(pred.predire("salade")["probabilite"], 0.60)
        self.assertLess(pred.predire("tomate")["probabilite"], 0.60)

    def test_un_seul_swipe_ne_condamne_rien(self):
        pred = PredicteurDegouts()
        pred.observer({"thon", "salade"}, "rejette")
        p = pred.predire("thon")
        self.assertFalse(pred.assez_sur(p))

    def test_explicite_aime_pas_fort_aime_bloque(self):
        pred = PredicteurDegouts()
        pred.declarer("champignons", "aime_pas")
        self.assertTrue(pred.assez_sur(pred.predire("champignons")))
        pred.corriger("champignons")
        self.assertLess(pred.predire("champignons")["probabilite"], 0.2)


class TestTexture(unittest.TestCase):
    def setUp(self):
        self.table = table_demo_v4()

    def test_substituts_canoniques_preservent_texture(self):
        for origine, substitut in [
                ("thon", "poulet_emince"), ("boeuf_hache", "poulet_hache"),
                ("creme", "creme_coco"),
                ("tortilla", "tortilla_mais_certifiee"),
                ("chapelure", "panure_sans_gluten_certifiee")]:
            sim = similarite_texture(origine, substitut, self.table)
            self.assertGreaterEqual(sim["score"], SEUIL_TEXTURE,
                                    f"{origine}->{substitut} {sim}")

    def test_texture_differente_refusee(self):
        # saumon fondant/gras -> champignons spongieux : pas la même bouche
        sim = similarite_texture("saumon", "champignons", self.table)
        self.assertLess(sim["score"], SEUIL_TEXTURE)
        sim = similarite_texture("moules", "cabillaud", self.table)
        self.assertLess(sim["score"], SEUIL_TEXTURE)

    def test_texture_inconnue_pas_prouvee(self):
        sim = similarite_texture("thon", "ingredient_mystere", self.table)
        self.assertFalse(sim["texture_connue"])
        self.assertLess(sim["score"], SEUIL_TEXTURE)


class TestReconstitution(unittest.TestCase):
    def setUp(self):
        self.table = table_demo_v4()
        self.membres = [membre()]
        self.pred = {"adulte": _historique_demo()}

    def test_carte_reconstituee_avant_swipe(self):
        carte = preparer_carte(salade_thon(), self.table, self.membres,
                               self.pred, Contexte(nb_personnes=2))
        self.assertEqual(carte["statut"], "reconstituee_gout")
        self.assertNotIn("thon", carte["ingredients_affiches"])
        self.assertGreaterEqual(carte["texture_min"], SEUIL_TEXTURE)
        self.assertEqual(carte["violations"], [])
        self.assertEqual(carte["badge"], "Reconstituée pour toi")
        self.assertIn("voir_original", carte["actions"])
        # Daily au conditionnel, jamais une certitude sur le goût
        self.assertIn("J'ai cru comprendre", carte["message_daily"])
        self.assertIn("même texture", carte["message_daily"])
        # étapes nettoyées : l'ingrédient retiré n'y est plus caché
        self.assertNotIn("thon", " ".join(carte["etapes"]))

    def test_incertain_original_presente(self):
        pred = PredicteurDegouts()
        pred.observer({"thon", "salade"}, "rejette")
        pred.observer({"thon", "riz"}, "rejette")
        pred.observer({"poulet", "riz"}, "aime")
        carte = preparer_carte(salade_thon(), self.table, self.membres,
                               {"adulte": pred})
        self.assertIn(carte["statut"],
                      ("originale", "originale_incertaine"))
        self.assertIn("thon", carte["ingredients_affiches"])
        self.assertEqual(carte["changements"], {})

    def test_explicite_sans_texture_plat_ecarte_pas_denature(self):
        pred = PredicteurDegouts()
        pred.declarer("saumon", "aime_pas")
        # aucun substitut fondant/gras/floconneux hors poisson dans la démo
        # pour un membre aussi allergique aux poissons : cabillaud exclu
        membres = [membre(profil=Profil(allergies={"poissons": "intermediaire"}))]
        recette = Recette("t2", "Saumon grillé courgette",
                          {"saumon": 150, "courgette": 150},
                          ["Griller le saumon"])
        carte = preparer_carte(recette, self.table, membres,
                               {"adulte": pred})
        self.assertEqual(carte["statut"], "a_eviter_sans_reconstitution")
        self.assertIsNone(carte["plat_affiche"])

    def test_substitut_aussi_deteste_exclu(self):
        pred = _historique_demo()
        pred.declarer("poulet_emince", "aime_pas")
        pred.declarer("dinde_emincee", "aime_pas")
        carte = preparer_carte(salade_thon(), self.table, self.membres,
                               {"adulte": pred})
        self.assertNotEqual(carte["statut"], "reconstituee_gout")

    def test_securite_prime_sur_gout(self):
        # allergie poissons : reconstitution santé v3, pas goût
        membres = [membre(profil=Profil(allergies={"poissons": "intermediaire"}))]
        carte = preparer_carte(salade_thon(), self.table, membres, self.pred)
        self.assertTrue(carte["statut"].startswith("reconstituee_sante"))
        self.assertEqual(carte["violations"], [])
        self.assertNotIn("poissons", carte["bilan"]["allergenes_certains"])

    def test_conflit_foyer_original(self):
        pred_adulte = _historique_demo()
        profil_enfant = Profil()
        profil_enfant.apprendre_ingredient("thon", "ingredient_aime")
        pred_enfant = PredicteurDegouts()
        pred_enfant.declarer("thon", "aime")
        membres = [membre("adulte"), membre("enfant", profil_enfant)]
        carte = preparer_carte(salade_thon(), self.table, membres,
                               {"adulte": pred_adulte, "enfant": pred_enfant})
        self.assertEqual(carte["statut"], "originale_conflit_foyer")

    def test_deck_stats_et_hors_deck_motive(self):
        pred = _historique_demo()
        pred.declarer("champignons", "aime_pas")
        recettes = [salade_thon(),
                    Recette("t3", "Curry poulet coco",
                            {"poulet": 140, "riz": 80, "creme_coco": 80},
                            ["Mijoter le poulet"])]
        resultat = preparer_deck(recettes, self.table, self.membres,
                                 {"adulte": pred})
        self.assertEqual(len(resultat["deck"]), 2)
        self.assertEqual(resultat["stats"].get("reconstituee_gout"), 1)
        self.assertEqual(resultat["stats"].get("originale"), 1)


class TestRetour(unittest.TestCase):
    def setUp(self):
        self.table = table_demo_v4()
        self.membres = [membre()]
        self.pred = _historique_demo()
        self.carte = preparer_carte(salade_thon(), self.table, self.membres,
                                    {"adulte": self.pred})

    def test_cest_juste_confirme(self):
        avant = self.pred.predire("thon")["probabilite"]
        journal = enregistrer_retour(self.carte, "cest_juste", self.pred,
                                     Profil())
        self.assertTrue(journal["effets"])
        self.assertGreaterEqual(self.pred.predire("thon")["probabilite"], avant)

    def test_pas_vrai_infirmation_bloque(self):
        enregistrer_retour(self.carte, "pas_vrai", self.pred, Profil())
        self.assertLess(self.pred.predire("thon")["probabilite"], 0.2)
        carte2 = preparer_carte(salade_thon(), self.table, self.membres,
                                {"adulte": self.pred})
        self.assertNotEqual(carte2["statut"], "reconstituee_gout")

    def test_swipe_droite_confirmation_faible(self):
        journal = enregistrer_retour(self.carte, "swipe_droite", self.pred,
                                     Profil())
        self.assertTrue(any("faible" in e for e in journal["effets"]))

    def test_swipe_gauche_ambigu_baisse_confiance(self):
        avant = self.pred.predire("thon")
        journal = enregistrer_retour(self.carte, "swipe_gauche", self.pred,
                                     Profil())
        self.assertTrue(any("ambigu" in e for e in journal["effets"]))
        apres = self.pred.predire("thon")
        self.assertLessEqual(apres["probabilite"], avant["probabilite"])

    def test_swipe_droite_original_incertain_infirmation(self):
        pred = PredicteurDegouts()
        pred.observer({"thon", "salade"}, "rejette")
        pred.observer({"thon", "riz"}, "rejette")
        pred.observer({"poulet", "riz"}, "aime")
        carte = preparer_carte(salade_thon(), self.table, self.membres,
                               {"adulte": pred})
        avant = pred.predire("thon")["probabilite"]
        enregistrer_retour(carte, "swipe_droite", pred, Profil())
        self.assertLess(pred.predire("thon")["probabilite"], avant)


class TestSimulation(unittest.TestCase):
    def test_simulation_ameliore_acceptation_sans_fausse_adaptation(self):
        sim = simuler_preswipe()
        self.assertGreater(sim["acceptees_apres"], sim["acceptees_avant"])
        self.assertEqual(sim["fausses_adaptations"], 0)
        self.assertEqual(sim["violations"], 0)
        self.assertGreaterEqual(sim["texture_min_reconstituees"],
                                SEUIL_TEXTURE)


if __name__ == "__main__":
    unittest.main()
