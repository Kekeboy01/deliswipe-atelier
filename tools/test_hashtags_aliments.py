#!/usr/bin/env python3
"""Tests hashtags_aliments — règle grossesse Jérémy + cas pièges prototype.

Table fixture autonome (format long ``aliments``), plus un cas format
compact ``ingredients`` corrigé : les tests ne dépendent pas de
``data/aliments-tous.json`` (produit par l'autre partie).
Lancer : python3 test_hashtags_aliments.py  (ou -m unittest)
"""
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).parent))
from hashtags_aliments import analyser, charger_table  # noqa: E402


def _fiche(al=(), possibles=(), nutrition=(100, 5, 5, 5), prix=5.0, **kw):
    fiche = {"al": list(al), "al_possibles": list(possibles),
             "al_inconnu": False, "al_a_verifier": bool(possibles),
             "nutrition_100g": list(nutrition), "prix_eur_kg": prix}
    fiche.update(kw)
    return fiche


TABLE = {"version": "fixture tests", "aliments": {
    "filets de poulet": _fiche(nutrition=(110, 23, 0, 1.5), prix=9.0),
    "escalope de dinde": _fiche(nutrition=(105, 22, 0, 1.5)),
    "côte de porc": _fiche(nutrition=(180, 20, 0, 11)),
    "bœuf haché": _fiche(nutrition=(200, 20, 0, 13)),
    "steak de bœuf": _fiche(nutrition=(170, 26, 0, 7)),
    "pavés de saumon": _fiche(nutrition=(180, 20, 0, 11)),
    "œufs": _fiche(al=["oeufs"], nutrition=(140, 12, 1, 10)),
    "laitue romaine": _fiche(nutrition=(17, 1.2, 3.3, 0.3), prix=3.0),
    "parmesan": _fiche(al=["lait"], nutrition=(420, 35, 0, 30), prix=25.0),
    "citron": _fiche(nutrition=(29, 1, 9, 0.3)),
    "huile d'olive": _fiche(nutrition=(900, 0, 0, 100), prix=14.0),
    "moutarde": _fiche(al=["moutarde"], nutrition=(66, 4, 6, 4)),
    "riz": _fiche(nutrition=(352, 7, 78, 0.9), prix=2.5),
    "carottes": _fiche(nutrition=(41, 0.9, 10, 0.2)),
    "courgettes": _fiche(nutrition=(17, 1.2, 3.1, 0.3)),
    "tofu ferme": _fiche(al=["soja"], nutrition=(144, 15, 3, 8)),
    "germes de soja": _fiche(al=["soja"], nutrition=(30, 3, 6, 0.2)),
    "pignons de pin": _fiche(al=["fruits_a_coque"], nutrition=(673, 14, 13, 68)),
    "lait végétal": _fiche(possibles=["soja", "fruits_a_coque", "gluten"],
                           nutrition=(45, 1, 5, 2), al_a_verifier=True,
                           al_inconnu=True),
    "bouillon de légumes": _fiche(
        possibles=["celeri", "gluten", "soja", "lait", "moutarde"],
        nutrition=(5, 0.3, 0.6, 0.2), al_a_verifier=True),
    "sucre": _fiche(nutrition=(400, 0, 100, 0)),
    "vin blanc": _fiche(nutrition=(82, 0.1, 2.6, 0)),
    "vinaigre de vin": _fiche(nutrition=(19, 0, 0.6, 0)),
    "lait cru": _fiche(al=["lait"], nutrition=(64, 3.2, 4.8, 3.6)),
    "fromage au lait cru": _fiche(al=["lait"], nutrition=(350, 22, 1, 28)),
    "camembert": _fiche(al=["lait"], nutrition=(300, 20, 0.5, 24)),
    "jambon cru": _fiche(nutrition=(240, 27, 0, 14)),
    "huîtres": _fiche(al=["mollusques"], nutrition=(68, 7, 3.9, 2.3)),
    "mayonnaise maison": _fiche(al=["oeufs", "moutarde"], nutrition=(680, 1, 1, 75)),
    "mayonnaise": _fiche(al=["oeufs", "moutarde"], nutrition=(680, 1, 1, 75)),
    "saumon fumé": _fiche(al=["poisson"], nutrition=(117, 18, 0, 4.5)),
    "thon en conserve": _fiche(al=["poissons"], nutrition=(132, 26, 0, 3)),
    "jambon blanc": _fiche(nutrition=(110, 18, 1, 3),
                           classes={"alcool": False, "cru_risque": True,
                                    "cuisson_a_coeur_requise": False,
                                    "chair": True, "produit_animal": True,
                                    "sucrant": False},
                           classes_a_verifier=[]),
    "mayonnaise en pot": _fiche(al=["oeufs", "moutarde"],
                                nutrition=(680, 1, 1, 75),
                                classes={"alcool": False, "cru_risque": False,
                                         "cuisson_a_coeur_requise": False,
                                         "chair": False, "produit_animal": True,
                                         "sucrant": False},
                                classes_a_verifier=["cru_risque"]),
}}


def charger_fixture():
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                     encoding="utf-8") as f:
        json.dump(TABLE, f, ensure_ascii=False)
        chemin = f.name
    return charger_table(chemin)


TABLE_CHARGEE = charger_fixture()


def R(titre, ings, etapes="", type="plat", portions=4):
    return analyser({"titre": titre, "type": type, "portions": portions,
                     "ingredients": [{"nom": n, "quantite_g": q} for n, q in ings],
                     "etapes": etapes}, TABLE_CHARGEE)


class TestGrossesseRegleJeremie(unittest.TestCase):
    def test_poulet_cesar_sans_mention_accorde_avec_avertissement(self):
        r = R("Salade César au poulet",
              [("filets de poulet", 600), ("laitue romaine", 300),
               ("parmesan", 40), ("citron", 30), ("huile d'olive", 28),
               ("moutarde", 10)],
              etapes="Griller le poulet, le trancher, servir sur la laitue "
                     "avec le parmesan et la sauce citron-moutarde.")
        self.assertIn("#grossesse", r["hashtags"], r)
        self.assertNotIn("grossesse", r["hashtags_refuses"])
        self.assertTrue(r["avertissements_grossesse"], r)
        self.assertIn("absolument à cœur", r["avertissements_grossesse"][0])
        self.assertIn("filets de poulet", r["avertissements_grossesse"][0])
        self.assertTrue(r["grossesse"]["accorde"])

    def test_viandes_oeufs_poisson_sans_mention_accordes_avec_avertissement(self):
        for nom in ("filets de poulet", "escalope de dinde", "côte de porc",
                    "œufs", "pavés de saumon", "bœuf haché", "steak de bœuf"):
            with self.subTest(aliment=nom):
                r = R(f"Plat {nom}", [(nom, 500), ("riz", 200)],
                      etapes="Préparer et servir avec le riz.")
                self.assertIn("#grossesse", r["hashtags"], r)
                self.assertTrue(any("absolument à cœur" in a
                                    for a in r["avertissements_grossesse"]), r)

    def test_cuisson_a_coeur_ecrite_accordee_et_signalee_quand_meme(self):
        r = R("Poulet rôti", [("filets de poulet", 600), ("riz", 200)],
              etapes="Cuisson à cœur, bien cuit, sans trace rosée.")
        self.assertIn("#grossesse", r["hashtags"])
        self.assertTrue(any("absolument à cœur" in a
                            for a in r["avertissements_grossesse"]))

    def test_tartare_refus(self):
        r = R("Tartare de bœuf", [("steak de bœuf", 600), ("moutarde", 20)],
              etapes="Hacher finement, assaisonner, servir frais.")
        self.assertIn("grossesse", r["hashtags_refuses"])
        self.assertIn("cru", r["hashtags_refuses"]["grossesse"])

    def test_carpaccio_refus(self):
        r = R("Carpaccio de bœuf", [("steak de bœuf", 400), ("parmesan", 40)],
              etapes="Tranches très fines, huile d'olive, parmesan.")
        self.assertIn("grossesse", r["hashtags_refuses"])

    def test_boeuf_saignant_explicite_refus(self):
        for cuisson in ("Saisir le steak, le servir saignant.",
                        "Cuisson rosée, cœur tendre.",
                        "Steak à point, reposer 5 minutes."):
            with self.subTest(cuisson=cuisson):
                r = R("Steak de bœuf", [("steak de bœuf", 600),
                                        ("carottes", 300)], etapes=cuisson)
                self.assertIn("grossesse", r["hashtags_refuses"], r)
                self.assertIn("saignante", r["hashtags_refuses"]["grossesse"])

    def test_alcool_refus(self):
        r = R("Poulet au vin blanc",
              [("filets de poulet", 600), ("vin blanc", 200), ("riz", 200)],
              etapes="Mijoter longuement à cœur.")
        self.assertIn("grossesse", r["hashtags_refuses"])
        self.assertIn("alcool", r["hashtags_refuses"]["grossesse"])

    def test_vinaigre_de_vin_pas_un_alcool(self):
        r = R("Poulet au vinaigre",
              [("filets de poulet", 600), ("vinaigre de vin", 30), ("riz", 200)],
              etapes="Déglacer au vinaigre, servir.")
        self.assertIn("#grossesse", r["hashtags"], r)

    def test_lait_cru_refus(self):
        for nom in ("lait cru", "fromage au lait cru"):
            with self.subTest(aliment=nom):
                r = R("Plat lait cru", [(nom, 200), ("riz", 200)],
                      etapes="Mélanger et servir.")
                self.assertIn("grossesse", r["hashtags_refuses"], r)
                self.assertIn("lait cru", r["hashtags_refuses"]["grossesse"])

    def test_autres_interdits_stricts(self):
        cas = [
            ("Jambon cru melon", [("jambon cru", 200), ("laitue romaine", 100)], ""),
            ("Huîtres", [("huîtres", 400), ("citron", 30)], "Ouvrir et servir."),
            ("Mayonnaise maison", [("mayonnaise maison", 100), ("œufs", 200)],
             "Monter la mayonnaise maison."),
            ("Saumon fumé", [("saumon fumé", 200), ("citron", 30)], ""),
            ("Sushi saumon", [("pavés de saumon", 300), ("riz", 300)],
             "Rouler les sushis."),
            ("Œuf mollet", [("œufs", 240), ("laitue romaine", 200)],
             "Œuf mollet 6 minutes, jaune coulant."),
            ("Camembert rôti ?", [("camembert", 250), ("carottes", 200)],
             "Servir le camembert à température ambiante."),
        ]
        for titre, ings, etapes in cas:
            with self.subTest(titre=titre):
                r = R(titre, ings, etapes=etapes)
                self.assertIn("grossesse", r["hashtags_refuses"], r)

    def test_mayonnaise_generique_inconnue_refusee(self):
        # Sans précision industrielle/maison : inconnu, fail-closed.
        for nom in ("mayonnaise", "mayonnaise en pot"):
            with self.subTest(aliment=nom):
                r = R("Salade poulet mayo",
                      [("filets de poulet", 500), (nom, 60),
                       ("laitue romaine", 200)], etapes="Mélanger et servir frais.")
                self.assertIn("grossesse", r["hashtags_refuses"], r)
                self.assertEqual(r["grossesse"]["statut"], "inconnu_refuse")

    def test_thon_a_limiter_pas_de_hashtag(self):
        r = R("Salade de thon", [("thon en conserve", 200),
                                 ("laitue romaine", 200)],
              etapes="Égoutter, mélanger, servir.")
        self.assertNotIn("#grossesse", r["hashtags"])
        self.assertEqual(r["grossesse"]["statut"], "limiter")
        self.assertTrue(any("limiter" in a
                            for a in r["avertissements_grossesse"]))

    def test_jambon_blanc_classe_cru_risque_refus(self):
        # Table : cru_risque sans cuisson requise = prêt-à-manger refusé.
        r = R("Wrap jambon", [("jambon blanc", 150), ("laitue romaine", 100)],
              etapes="Rouler et servir.")
        self.assertIn("grossesse", r["hashtags_refuses"], r)
        self.assertEqual(r["grossesse"]["statut"], "refuse")


class TestAllergenesEtMaladies(unittest.TestCase):
    def test_germes_soja_allergene_soja(self):
        r = R("Germes soja", [("germes de soja", 200), ("carottes", 200)],
              etapes="Sauter au wok.")
        self.assertIn("soja", r["allergenes_certains"])
        self.assertTrue(any("germes" in a.lower()
                            for a in r["avertissements_grossesse"]))

    def test_lait_vegetal_generique_fail_closed(self):
        r = R("Lait végétal générique", [("lait végétal", 400), ("riz", 200)])
        self.assertIn("sans-lactose", r["hashtags_refuses"])
        self.assertIn("coeliaque", r["hashtags_refuses"])
        self.assertIn("lait végétal", r["composition_a_verifier"])
        # …refusé comme inconnu, pas comme produit animal.
        self.assertIn("inconnu", r["hashtags_refuses"].get("vegan", ""))
        self.assertNotIn("produit animal", r["hashtags_refuses"].get("vegan", ""))

    def test_union_allergenes_possibles(self):
        r = R("Bouillon", [("bouillon de légumes", 1000), ("carottes", 400)])
        self.assertTrue({"celeri", "gluten", "soja", "lait", "moutarde"}
                        <= set(r["allergenes_possibles"]))
        self.assertIn("sans-gluten", r["hashtags_refuses"])
        self.assertIn("sans-lactose", r["hashtags_refuses"])

    def test_diabete(self):
        r = R("Diabète sucre", [("riz", 200), ("sucre", 40)])
        self.assertIn("diabete", r["hashtags_refuses"])
        r = R("Diabète riz énorme", [("riz", 600)])
        self.assertIn("glucides", r["hashtags_refuses"]["diabete"])
        r = R("Poulet riz diabète", [("filets de poulet", 600), ("riz", 200)],
              etapes="Servir.")
        self.assertIn("#diabete", r["hashtags"], r)
        self.assertIn("#grossesse", r["hashtags"], r)  # multi-maladies

    def test_multi_maladies_tofu(self):
        r = R("Tofu légumes", [("tofu ferme", 400), ("courgettes", 400),
                               ("carottes", 200), ("huile d'olive", 14)])
        self.assertTrue({"#sans-gluten", "#coeliaque", "#sans-lactose",
                         "#diabete", "#grossesse", "#vegetarien", "#vegan",
                         "#leger"} <= set(r["hashtags"]), r)
        self.assertEqual(r["avertissements_grossesse"], [])

    def test_ingredient_inconnu_fail_closed(self):
        r = R("Inconnu", [("aliment mystère", 100), ("riz", 200)])
        self.assertTrue(r["ingredients_inconnus"])
        for tag in ("sans-gluten", "coeliaque", "sans-lactose", "diabete",
                    "grossesse", "vegetarien", "vegan", "leger"):
            self.assertIn(tag, r["hashtags_refuses"], tag)
        self.assertIsNone(r["prix_par_portion_eur"])

    def test_nutrition_et_prix_par_portion(self):
        r = R("Poulet riz", [("filets de poulet", 600), ("riz", 200)])
        # kcal : (110*6 + 352*2)/4 = 341 ; prix : (9*0,6 + 2,5*0,2)/4 = 1,48
        self.assertEqual(r["nutrition_par_portion"]["kcal"], 341.0)
        self.assertEqual(r["prix_par_portion_eur"], 1.48)

    def test_format_compact_ingredients_corrige(self):
        compact = {"ingredients": {
            "riz": {"c": "f", "n": [352, 7, 78, 0.9], "al": [],
                    "a": ["paquet", "sachet 1 kg", 1000]},
            "œufs": {"c": "p", "n": [140, 12, 1, 10], "al": ["oeufs"],
                     "u": {"pce": 60}, "a": ["piece", "œuf", 60]}}}
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                         encoding="utf-8") as f:
            json.dump(compact, f, ensure_ascii=False)
            chemin = f.name
        table = charger_table(chemin)
        r = analyser({"titre": "Riz aux œufs", "type": "plat", "portions": 2,
                      "ingredients": [{"nom": "riz", "quantite_g": 150},
                                      {"nom": "œufs", "quantite": 4,
                                       "unite": "pce"}],
                      "etapes": "Mélanger."}, table)
        self.assertIn("oeufs", r["allergenes_certains"])
        self.assertIn("#grossesse", r["hashtags"], r)  # œufs sans mention
        self.assertTrue(r["avertissements_grossesse"])
        self.assertIsNone(r["prix_par_portion_eur"])  # pas de prix = inconnu


class TestTableReelle(unittest.TestCase):
    """Smoke test sur data/aliments-tous.json si la partie données l'a produit."""

    def test_cesar_reel_sans_mention(self):
        chemin = (pathlib.Path(__file__).parent.parent
                  / "data" / "aliments-tous.json")
        if not chemin.is_file():
            self.skipTest("data/aliments-tous.json absent")
        table = charger_table(chemin)
        self.assertGreaterEqual(len(table), 400)
        r = analyser({"titre": "Wrap poulet César", "type": "plat",
                      "portions": 4,
                      "ingredients": [
                          {"nom": "filets de poulet", "quantite_g": 600},
                          {"nom": "salade romaine", "quantite_g": 300},
                          {"nom": "sauce yaourt", "quantite_g": 120},
                          {"nom": "parmesan", "quantite_g": 40}],
                      "etapes": "Griller le poulet, trancher, assembler."},
                     table)
        self.assertIn("#grossesse", r["hashtags"], r)
        self.assertEqual(r["grossesse"]["statut"], "accorde_avertissement")
        self.assertTrue(any("absolument à cœur" in a
                            for a in r["avertissements_grossesse"]), r)


if __name__ == "__main__":
    unittest.main(verbosity=2)
