#!/usr/bin/env python3
"""Tests audit allergènes approfondi 2026-12-17 (fail-closed).

Vérifie la table data/aliments-tous.json : pièges corrigés, couverture,
vocabulaire, cohérence ingredients.json. Étiquette du produit prime.
Lancer depuis la racine du dépôt : python3 tools/test_audit_allergenes.py
"""
import json
import pathlib
import unittest

RACINE = pathlib.Path(__file__).resolve().parent.parent
TABLE = json.loads((RACINE / "data/aliments-tous.json").read_text("utf-8"))
ING = json.loads((RACINE / "data/ingredients.json").read_text("utf-8"))
A = TABLE["aliments"]
VOCAB = {"gluten", "crustaces", "oeufs", "poissons", "arachides", "soja",
         "lait", "fruits_a_coque", "celeri", "moutarde", "sesame",
         "sulfites", "lupin", "mollusques"}


class TestAuditAllergenes(unittest.TestCase):
    def test_couverture_448(self):
        self.assertEqual(len(A), 448)
        self.assertEqual(set(A), set(ING["ingredients"]))
        cov = TABLE["audit_allergenes_2026_12_17"]["couverture"]
        self.assertEqual(cov["total"], 448)
        self.assertGreaterEqual(cov["avec_possibles"], 281)
        self.assertLessEqual(cov["sans_certain_ni_possible_ni_inconnu"], 132)

    def test_vocabulaire_et_coherence(self):
        for nom, v in A.items():
            self.assertLessEqual(set(v["al"]) | set(v["al_possibles"]), VOCAB, nom)
            self.assertFalse(set(v["al"]) & set(v["al_possibles"]), nom)
            e = ING["ingredients"][nom]
            self.assertEqual(v["al"], e["al"], nom)
            self.assertEqual(set(v["al_possibles"]), set(e["al_possibles"]), nom)
            self.assertEqual(v["al_inconnu"], bool(e.get("al_inconnu")), nom)

    def test_pieges_inconnus(self):
        self.assertTrue(A["blanquette de veau"]["al_inconnu"])
        self.assertTrue(A["lait végétal"]["al_inconnu"])
        for a in ("lait", "gluten", "celeri", "moutarde"):
            self.assertIn(a, A["blanquette de veau"]["al_possibles"])

    def test_epices_graines_legumineuses_cereales(self):
        for nom in ("cumin", "paprika", "poivre", "herbes de Provence"):
            for a in ("gluten", "celeri", "moutarde", "sesame"):
                self.assertIn(a, A[nom]["al_possibles"], (nom, a))
        for nom in ("graines de chia", "graines de tournesol"):
            self.assertIn("sesame", A[nom]["al_possibles"], nom)
            self.assertIn("arachides", A[nom]["al_possibles"], nom)
        for nom in ("pois chiches", "lentilles corail", "haricots rouges en boîte"):
            self.assertIn("gluten", A[nom]["al_possibles"], nom)
            self.assertIn("lupin", A[nom]["al_possibles"], nom)
        for nom in ("riz", "quinoa", "nouilles de riz", "polenta"):
            self.assertIn("gluten", A[nom]["al_possibles"], nom)

    def test_transformes(self):
        self.assertIn("sulfites", A["crevettes"]["al_possibles"])
        self.assertIn("crustaces", A["pavés de saumon"]["al_possibles"])
        self.assertIn("oeufs", A["parmesan"]["al_possibles"])  # lysozyme
        self.assertIn("gluten", A["pâte miso"]["al_possibles"])  # miso d'orge
        self.assertIn("sulfites", A["sauce soja"]["al_possibles"])
        for nom in ("jambon cru", "bacon", "chorizo", "bœuf haché"):
            self.assertIn("lait", A[nom]["al_possibles"], nom)
            self.assertIn("sulfites", A[nom]["al_possibles"], nom)
        for a in ("oeufs", "lait", "poissons", "sulfites"):
            self.assertIn(a, A["vin blanc"]["al_possibles"] + A["vin blanc"]["al"])
        self.assertIn("gluten", A["pâtes"]["al"])
        self.assertIn("oeufs", A["pâtes"]["al_possibles"])
        self.assertIn("lupin", A["pain"]["al_possibles"])

    def test_bruts_sans_allergene_14_justifies(self):
        # Brut nature, aucun des 14 constitutif ; préparé/conditionné = étiquette.
        for nom in ("carottes", "pommes", "filets de poulet", "huile d'olive"):
            if nom in A:
                self.assertEqual(A[nom]["al"], [], nom)
                self.assertEqual(A[nom]["al_possibles"], [], nom)
                self.assertFalse(A[nom]["al_inconnu"], nom)


if __name__ == "__main__":
    unittest.main(verbosity=2)
