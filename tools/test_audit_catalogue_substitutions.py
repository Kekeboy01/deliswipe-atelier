"""Tests de l'audit catalogue des substitutions automatiques (PR #14).

Les paires bizarres connues sont en expectedFailure : elles documentent le
gate à faire passer dans le moteur (atelier ou gros moteur DeliSwipe), sans
vert artificiel. Quand un garde-fou les refuse, le test devient un échec
réel et force à retirer le marqueur.
"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_catalogue_substitutions as audit
import similarite_texture as st


def codes(recette, source, candidat, presents=(), quantite=None, unite=""):
    evaluation = st.evaluer_substitution(source, candidat)
    signaux = audit.classer_contexte(recette, source, candidat, evaluation,
                                     set(presents), quantite, unite)
    return {s["code"]: s["gravite"] for s in signaux}


class TestMapping(unittest.TestCase):
    def test_alias_recettes(self):
        self.assertEqual(audit.mapper("huile d'olive"), "huile d’olive")
        self.assertEqual(audit.mapper("oignons"), "oignon")
        self.assertEqual(audit.mapper("œuf"), "œufs")
        self.assertEqual(audit.mapper("blanc de poulet"), "filets de poulet")
        self.assertEqual(audit.mapper("champignons"), "champignons de Paris")
        self.assertIsNone(audit.mapper("tempeh"))

    def test_semoule_nest_pas_moule(self):
        self.assertFalse(audit._contient("semoule", audit.ANIMAUX))
        self.assertTrue(audit._contient("moules", audit.ANIMAUX))

    def test_lait_vegetal_nest_pas_laitier(self):
        self.assertFalse(audit._est_laitier("lait d’amande"))
        self.assertFalse(audit._est_laitier("lait végétal"))
        self.assertTrue(audit._est_laitier("lait"))
        self.assertTrue(audit._est_laitier("mascarpone"))

    def test_csv_point_virgule(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = Path(dossier) / "recettes.csv"
            chemin.write_text(
                'titre;"type";"ingredients";"tags";"notes"\n'
                '"Soupe test";"potage";"oignon;1;piece | lait;200;ml";"vegetarien";""\n',
                encoding="utf-8")
            recettes = audit.charger_recettes([str(chemin)])
        self.assertEqual(len(recettes), 1)
        self.assertEqual(recettes[0]["type"], "potage")


class TestContexte(unittest.TestCase):
    def test_lait_vers_vin_dessert_critique(self):
        trouves = codes({"titre": "Flan vanille", "type": "dessert", "tags": ""},
                        "lait", "vin rouge")
        self.assertEqual(trouves.get("alcool_automatique"), "critique")
        self.assertIn("liquide_fonction", trouves)

    def test_beurre_vers_chocolat_sale(self):
        trouves = codes({"titre": "Œufs pochés", "type": "plat", "tags": ""},
                        "beurre", "chocolat noir")
        self.assertEqual(trouves.get("gras_chocolat"), "haute")

    def test_oignon_vers_laitue_potage(self):
        trouves = codes({"titre": "Velouté", "type": "potage", "tags": ""},
                        "oignon", "laitue")
        self.assertEqual(trouves.get("feuille_crue_cuit"), "haute")

    def test_tofu_vers_saucisse_vegetarien_critique(self):
        trouves = codes({"titre": "Soupe miso", "type": "plat", "tags": "vegetarien"},
                        "tofu ferme", "merguez")
        self.assertEqual(trouves.get("vegetarien_casse"), "critique")
        self.assertIn("mer_tofu_saucisse", trouves)

    def test_sauce_soja_vers_poisson_vegetarien(self):
        trouves = codes({"titre": "Soupe miso", "type": "plat", "tags": "vegetarien"},
                        "sauce soja", "sauce poisson")
        self.assertEqual(trouves.get("vegetarien_casse"), "critique")

    def test_citron_vers_citron_vert_pas_bizarre(self):
        trouves = codes({"titre": "Tarte citron", "type": "dessert", "tags": ""},
                        "citron", "citron vert")
        self.assertNotIn("fruit_acide_dessert", trouves)

    def test_deja_present(self):
        trouves = codes({"titre": "Salade", "type": "entree", "tags": ""},
                        "amandes", "noisettes", presents={"noisettes"})
        self.assertIn("deja_present", trouves)

    def test_audit_petit_catalogue(self):
        recettes = [{
            "titre": "Flan test", "type": "dessert", "tags": "vegetarien",
            "notes": "", "_fichier": "test",
            "ingredients": "lait;200;ml | sucre;50;g | œuf;2;piece",
        }]
        resultat = audit.auditer(recettes)
        self.assertEqual(resultat["recettes"], 1)
        self.assertEqual(resultat["couverture_pct"], 100.0)
        paires = {(c["source"], c["candidat"]) for c in resultat["constats"]}
        self.assertIn(("lait", "vin rouge"), paires)


class TestGateMoteur(unittest.TestCase):
    """Paires que le contexte catalogue montre bizarres en automatique.

    expectedFailure tant que le moteur les accepte : le jour où un garde-fou
    les refuse ou les passe en confirmation, retirer le marqueur.
    """

    @unittest.expectedFailure
    def test_liquides_ne_sont_pas_interchangeables(self):
        for source, candidat in [("lait", "vin rouge"), ("lait", "vinaigre balsamique"),
                                 ("eau", "rhum"), ("jus de citron", "bouillon de bœuf"),
                                 ("bouillon de légumes", "champagne")]:
            self.assertNotEqual(
                st.evaluer_substitution(source, candidat)["statut"], "accepte",
                f"{source} -> {candidat}")

    @unittest.expectedFailure
    def test_fonctions_incompatibles(self):
        for source, candidat in [("beurre", "chocolat noir"),
                                 ("ail", "betterave rouge"),
                                 ("cannelle", "poudre d’amandes"),
                                 ("persil", "feuilles de nori"),
                                 ("cheddar râpé", "noix de coco râpée"),
                                 ("mayonnaise", "lait concentré sucré"),
                                 ("feuilles de brick", "pâte à pizza")]:
            self.assertNotEqual(
                st.evaluer_substitution(source, candidat)["statut"], "accepte",
                f"{source} -> {candidat}")

    @unittest.expectedFailure
    def test_legume_cuit_pas_feuille_crue_ni_popcorn(self):
        for source, candidat in [("oignon", "laitue"), ("courgettes", "salade"),
                                 ("oignon", "maïs à popcorn")]:
            self.assertNotEqual(
                st.evaluer_substitution(source, candidat)["statut"], "accepte",
                f"{source} -> {candidat}")

    @unittest.expectedFailure
    def test_proteines_formes_incompatibles(self):
        for source, candidat in [("tofu ferme", "merguez"),
                                 ("saucisses de poulet", "crevettes"),
                                 ("moules", "halloumi")]:
            self.assertNotEqual(
                st.evaluer_substitution(source, candidat)["statut"], "accepte",
                f"{source} -> {candidat}")


if __name__ == "__main__":
    unittest.main()
