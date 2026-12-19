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
            self.assertTrue(2 <= len(x["bons"]) <= 3, x["ingredient"])
            self.assertTrue(2 <= len(x["mauvais"]) <= 3, x["ingredient"])
            for y in x["bons"] + x["mauvais"]:
                self.assertTrue(y["raison"].strip())
                self.assertNotEqual(y["remplacant"], x["ingredient"])

    def test_aucun_mauvais_accepte(self):
        # Un mauvais remplaçant ne doit jamais être accepté automatiquement (>=0,70),
        # sauf écart connu explicitement documenté.
        for x in self.jeu["entrees"]:
            for y in x["mauvais"]:
                if not y["ecart_connu"]:
                    self.assertLess(y["score_actuel"], 0.70, f"{x['ingredient']}->{y['remplacant']}")

    def test_bons_au_moins_confirmation_sauf_ecart_connu(self):
        for x in self.jeu["entrees"]:
            for y in x["bons"]:
                if not y["ecart_connu"]:
                    self.assertGreaterEqual(y["score_actuel"], 0.55, f"{x['ingredient']}->{y['remplacant']}")

    def test_ecarts_connus_bornes(self):
        # État 2026-12-19 : 22 écarts bons (7 ingrédients mal classés), 0 mauvais.
        # Ce test échoue si la table régresse ; il peut être resserré quand elle est corrigée.
        eb = sum(y["ecart_connu"] for x in self.jeu["entrees"] for y in x["bons"])
        em = sum(y["ecart_connu"] for x in self.jeu["entrees"] for y in x["mauvais"])
        self.assertLessEqual(eb, 22)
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
