#!/usr/bin/env python3
"""Tests moteur de reconstruction de repas v5 — apprentissage des
associations depuis le catalogue, repas complet avant swipe."""
import unittest

from reconstruction_repas import (
    Composant, ContraintesRepas, ModeleAssociations, RecetteCatalogue,
    completude, composants_demo, modele_demo, preparer_deck_repas,
    reconstruire_repas,
)


class TestApprentissage(unittest.TestCase):
    def setUp(self):
        self.modele = modele_demo()

    def test_cordon_bleu_frites_association_apprise(self):
        assoc = self.modele.association("cordon_bleu", "frites")
        self.assertEqual(assoc["support"], 2)
        self.assertIn(assoc["verdict"], ("va_ensemble", "va_bien_ensemble"))
        self.assertTrue(assoc["preuves"])
        self.assertGreater(assoc["score"],
                           self.modele.association("cordon_bleu", "riz")["score"])

    def test_saumon_citron_forte(self):
        assoc = self.modele.association("saumon_grille", "sauce_citron")
        self.assertEqual(assoc["verdict"], "va_bien_ensemble")
        self.assertGreaterEqual(assoc["support"], 3)

    def test_conditionnelles_deux_sens(self):
        assoc = self.modele.association("cordon_bleu", "frites")
        self.assertGreater(assoc["p_b_sachant_a"], 0)
        self.assertGreater(assoc["p_a_sachant_b"], 0)
        self.assertGreater(assoc["jaccard"], 0)

    def test_absent_catalogue_inconnu_pas_incompatible(self):
        assoc = self.modele.association("vin_chaud", "frites")
        self.assertEqual(assoc["verdict"], "inconnu_catalogue")
        self.assertLessEqual(assoc["score"], 0.2)

    def test_jamais_vu_sans_preuve_pas_interdit(self):
        assoc = self.modele.association("cordon_bleu", "riz")
        self.assertEqual(assoc["verdict"], "jamais_vu_ensemble_sans_preuve")
        self.assertLessEqual(assoc["score"], 0.35)

    def test_probablement_pas_ensemble_signal_faible(self):
        # Catalogue synthétique : a et b fréquents, jamais ensemble,
        # alors que l'indépendance en attendrait plusieurs.
        composants = {
            "a": Composant("a", "principal"),
            "b": Composant("b", "feculent"),
            "c": Composant("c", "legume"),
            "d": Composant("d", "feculent"),
            "e": Composant("e", "principal"),
        }
        recettes = ([RecetteCatalogue(f"a-c-{i}", ["a", "c"]) for i in range(8)]
                    + [RecetteCatalogue(f"e-b-{i}", ["e", "b"]) for i in range(8)]
                    + [RecetteCatalogue(f"a-d-{i}", ["a", "d"]) for i in range(4)])
        modele = ModeleAssociations().entrainer(recettes, composants)
        assoc = modele.association("a", "b")
        self.assertEqual(assoc["verdict"], "probablement_pas_ensemble")
        self.assertGreaterEqual(assoc["attendu_independance"], 2.0)
        paires = modele.paires_incompatibles_probables()
        self.assertTrue(any({p["a"], p["b"]} == {"a", "b"} for p in paires))

    def test_meilleurs_accompagnements_classes(self):
        feculents = self.modele.meilleurs_accompagnements(
            "cordon_bleu", "feculent")
        self.assertEqual(feculents[0]["composant"], "frites")
        scores = [d["score"] for d in feculents]
        self.assertEqual(scores, sorted(scores, reverse=True))


class TestCompletude(unittest.TestCase):
    def setUp(self):
        self.composants = composants_demo()

    def test_vin_chaud_seul_pas_repas(self):
        etat = completude(["vin_chaud"], self.composants)
        self.assertFalse(etat["complet"])
        self.assertIn("principal", etat["manquants"])

    def test_cordon_bleu_seul_incomplet(self):
        etat = completude(["cordon_bleu"], self.composants)
        self.assertFalse(etat["complet"])
        self.assertEqual(set(etat["manquants"]), {"feculent", "legume"})

    def test_repas_complet(self):
        etat = completude(["poulet_curry", "riz", "brocoli"],
                          self.composants)
        self.assertTrue(etat["complet"])

    def test_deux_principaux_signales(self):
        etat = completude(["cordon_bleu", "poulet_roti", "frites",
                           "salade_verte"], self.composants)
        self.assertFalse(etat["complet"])
        self.assertTrue(any("concurrencent" in r for r in etat["raisons"]))


class TestReconstruction(unittest.TestCase):
    def setUp(self):
        self.modele = modele_demo()

    def test_cordon_bleu_reconstruit_repas_complet(self):
        resultat = reconstruire_repas(self.modele, ["cordon_bleu"])
        self.assertEqual(resultat["statut"], "repas_reconstruit")
        self.assertIn("frites", resultat["repas"])
        self.assertTrue(resultat["completude"]["complet"])
        ajouts = {a["composant"]: a for a in resultat["ajouts"]}
        self.assertIn("feculent", {a["emplacement"] for a in ajouts.values()})
        self.assertIn("legume", {a["emplacement"] for a in ajouts.values()})
        self.assertTrue(all(a["raisons"] for a in ajouts.values()))

    def test_vin_chaud_hors_deck_repas(self):
        resultat = reconstruire_repas(self.modele, ["vin_chaud"])
        self.assertEqual(resultat["statut"], "pas_un_repas")
        self.assertIsNone(resultat["repas"])

    def test_dessert_seul_hors_deck_repas(self):
        resultat = reconstruire_repas(self.modele, ["tiramisu"])
        self.assertEqual(resultat["statut"], "pas_un_repas")

    def test_repas_complet_origine_inchange(self):
        depart = ["poulet_curry", "riz", "brocoli"]
        resultat = reconstruire_repas(self.modele, depart)
        self.assertEqual(resultat["statut"], "repas_complet_origine")
        self.assertEqual(resultat["repas"][:3], depart)

    def test_allergie_bloque_depart(self):
        contraintes = ContraintesRepas(allergies={"gluten": "strict"})
        resultat = reconstruire_repas(self.modele, ["cordon_bleu"],
                                      contraintes)
        self.assertEqual(resultat["statut"], "bloque_contrainte_dure")
        self.assertIsNone(resultat["repas"])

    def test_allergie_ajouts_surs(self):
        # Saumon seul, allergie lait : la purée (lait certain) ne doit
        # jamais être ajoutée malgré l'association catalogue.
        contraintes = ContraintesRepas(allergies={"lait": "intermediaire"})
        resultat = reconstruire_repas(self.modele, ["saumon_grille"],
                                      contraintes)
        self.assertIsNotNone(resultat["repas"])
        self.assertNotIn("puree", resultat["repas"])
        self.assertNotIn("lait", resultat["bilan"]["allergenes_certains"])

    def test_jamais_respecte_dans_ajouts(self):
        contraintes = ContraintesRepas(jamais={"frites", "salade_verte"})
        resultat = reconstruire_repas(self.modele, ["cordon_bleu"],
                                      contraintes)
        self.assertIsNotNone(resultat["repas"])
        self.assertNotIn("frites", resultat["repas"])
        self.assertNotIn("salade_verte", resultat["repas"])
        self.assertTrue(resultat["completude"]["complet"])

    def test_vegetarien_principal_bloque(self):
        contraintes = ContraintesRepas(regime="vegetarien")
        resultat = reconstruire_repas(self.modele, ["cordon_bleu"],
                                      contraintes)
        self.assertEqual(resultat["statut"], "bloque_contrainte_dure")

    def test_grossesse_vin_chaud_bloque(self):
        contraintes = ContraintesRepas(grossesse=True)
        resultat = reconstruire_repas(self.modele, ["vin_chaud"],
                                      contraintes)
        self.assertEqual(resultat["statut"], "bloque_contrainte_dure")

    def test_frigo_et_gout_orientent(self):
        contraintes = ContraintesRepas(frigo={"riz"}, aimes={"brocoli"})
        resultat = reconstruire_repas(self.modele, ["saumon_grille"],
                                      contraintes)
        self.assertIn("brocoli", resultat["repas"])

    def test_budget_strict_prix_inconnu_jamais_devine(self):
        composants = composants_demo()
        composants["frites"].prix_eur_portion = None
        modele = ModeleAssociations().entrainer(
            __import__("reconstruction_repas").catalogue_demo(), composants)
        contraintes = ContraintesRepas(budget_max_portion=4.0,
                                       budget_strict=True)
        resultat = reconstruire_repas(modele, ["cordon_bleu"], contraintes)
        if resultat["repas"]:
            self.assertIsNotNone(resultat["bilan"]["prix_eur_portion"])
            self.assertLessEqual(resultat["bilan"]["prix_eur_portion"], 4.0)
            self.assertNotIn("frites", resultat["repas"])

    def test_bilan_allergenes_union_et_etiquette(self):
        resultat = reconstruire_repas(self.modele, ["cordon_bleu"])
        bilan = resultat["bilan"]
        self.assertIn("gluten", bilan["allergenes_certains"])
        self.assertIn("vérifie toujours les étiquettes",
                      bilan["avertissement_etiquette"])

    def test_deck_repas_uniquement(self):
        cartes = [["vin_chaud"], ["cordon_bleu"], ["tiramisu"],
                  ["poulet_curry", "riz", "brocoli"], ["saumon_grille"]]
        resultat = preparer_deck_repas(self.modele, cartes)
        self.assertEqual(len(resultat["deck"]), 3)
        self.assertEqual(len(resultat["hors_deck"]), 2)
        for carte in resultat["deck"]:
            self.assertTrue(carte["completude"]["complet"])
            self.assertNotIn("vin_chaud", carte["repas"])
            self.assertNotIn("tiramisu", carte["repas"])


if __name__ == "__main__":
    unittest.main()
