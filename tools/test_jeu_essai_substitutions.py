"""Jeu d'essai de référence substitutions : intégrité + non-régression.

Prototype, rien branché app/prod. Les écarts connus (jugement culinaire vs
score actuel) sont documentés dans le JSON ; ce test vérifie qu'aucun
nouvel écart n'apparaît et que les cas de Jérémy tiennent.
"""
import json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
try:
    import similarite_texture as st
except Exception:
    st = None

def charger(nom):
    p = ROOT / "data" / nom
    return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None

class TestJeuEssai(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.jeu = charger("jeu-essai-substitutions.json")
        cls.prep = charger("vecteurs-preparation-40.json")
        if cls.jeu is None or cls.prep is None:
            raise unittest.SkipTest("données du jeu d'essai absentes (environnement isolé)")

    def test_100_ingredients(self):
        e = self.jeu["entrees"]
        self.assertEqual(len(e), 100)
        self.assertEqual(len({x["ingredient"] for x in e}), 100)
        for x in e:
            self.assertTrue(1 <= len(x["bons"]) <= 3, x["ingredient"])  # levure : 1 seul bon réel
            self.assertTrue(2 <= len(x["mauvais"]) <= 3, x["ingredient"])
            for y in x["bons"] + x["mauvais"]:
                self.assertTrue(y["raison"].strip())
                self.assertNotEqual(y["remplacant"], x["ingredient"])

    def test_aucun_mauvais_accepte(self):
        # Décision moteur : un mauvais ne doit jamais être auto-accepté,
        # même si son score texture brut est >= 0,70 (farine/sucre = 1,00,
        # refusé par le garde-fou culinaire).
        if st is None or not getattr(st, "TABLE_DISPONIBLE", False):
            self.skipTest("table textures absente")
        for x in self.jeu["entrees"]:
            for y in x["mauvais"]:
                d = st.evaluer_substitution(x["ingredient"], y["remplacant"])
                self.assertNotEqual(d["statut"], "accepte", f"{x['ingredient']}->{y['remplacant']}")

    def test_bons_au_moins_confirmation_sauf_ecart_connu(self):
        if st is None or not getattr(st, "TABLE_DISPONIBLE", False):
            self.skipTest("table textures absente")
        for x in self.jeu["entrees"]:
            for y in x["bons"]:
                d = st.evaluer_substitution(x["ingredient"], y["remplacant"])
                self.assertIn(d["statut"], {"accepte", "confirmation_requise"},
                              f"{x['ingredient']}->{y['remplacant']}")

    def test_ecarts_connus_bornes(self):
        # État 2026-12-19 après garde-fou culinaire : décision moteur
        # (fonction/saveur), plus seulement score brut. Écarts bons 0 (< 5),
        # mauvais auto-acceptés 0.
        if st is None or not getattr(st, "TABLE_DISPONIBLE", False):
            self.skipTest("table textures absente")
        eb = sum(st.evaluer_substitution(x["ingredient"], y["remplacant"])["statut"] == "refuse"
                 for x in self.jeu["entrees"] for y in x["bons"])
        em = sum(st.evaluer_substitution(x["ingredient"], y["remplacant"])["statut"] == "accepte"
                 for x in self.jeu["entrees"] for y in x["mauvais"])
        self.assertLess(eb, 5)
        self.assertEqual(eb, 0)
        self.assertEqual(em, 0)

    def test_40_aliments_preparation(self):
        a = self.prep["aliments"]
        self.assertEqual(len(a), 40)
        axes = set(self.prep["axes"]); self.assertEqual(len(axes), 12)
        for x in a:
            self.assertGreaterEqual(len(x["preparations"]), 2, x["ingredient"])
            for p in x["preparations"]:
                self.assertEqual(set(p["vecteur"]), axes)
                self.assertTrue(all(0.0 <= v <= 1.0 for v in p["vecteur"].values()))

    @unittest.skipIf(st is None or not getattr(st, "TABLE_DISPONIBLE", False), "table textures absente")
    def test_cas_jeremy(self):
        # Le thon ne devient jamais champignon.
        self.assertLess(st.score("thon", "champignons de Paris"), 0.55)
        self.assertLess(st.score("saumon", "champignons de Paris"), 0.55)
        self.assertGreaterEqual(st.score("thon", "poulet émincé"), 0.70)
        # Favoris conservés : aucune reconstitution.
        for fav in ("endive", "haricots rouges"):
            r = st.evaluer_substitution(fav, "poireaux", {"aliments_aimes": [fav]})
            self.assertEqual(r["statut"], "conserve_original")

if __name__ == "__main__":
    unittest.main(verbosity=2)
