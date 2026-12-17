#!/usr/bin/env python3
"""Tests santé/tags (audit 17/12). Lancer depuis partie-sante/ :
  python3 -m unittest tests.test_sante -v
ou : python3 tests/test_sante.py
"""
import copy
import importlib.util
import json
import os
import unittest

ICI = os.path.dirname(os.path.abspath(__file__))
RACINE = os.path.dirname(ICI)
AUDIT = os.path.join(os.path.dirname(os.path.dirname(RACINE)),
                     "audit-recettes-17-dec")


def charger(nom, chemin):
    spec = importlib.util.spec_from_file_location(nom, chemin)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


corriger = charger("corriger_catalogue",
                   os.path.join(RACINE, "tools", "corriger_catalogue.py"))
verifier = charger("verifier_catalogue",
                   os.path.join(RACINE, "tools", "verifier_catalogue.py"))

with open(os.path.join(AUDIT, "data_ingredients.json"), encoding="utf-8") as f:
    TABLE = json.load(f)["ingredients"]
with open(os.path.join(AUDIT, "data_recettes-app.json"), encoding="utf-8") as f:
    APP30 = json.load(f)


def recette(titre, tags, ingredients, typ="plat", nutrition=(500, 20, 50, 20)):
    return ["🍽️", titre, 20, tags, ingredients, "Étape un. Étape deux.",
            "", *nutrition,
            {"source": "test", "type": typ, "statut": "propose",
             "steps": [{"text": "Étape un.", "timer": 1}]}]


class TestConstantesSynchronisees(unittest.TestCase):
    def test_constantes_egales(self):
        for nom in ("ALLERGENES_UE14", "SEUILS_GLUCIDES", "SEUILS_LEGER_KCAL",
                    "TAGS_SANTE", "TAGS_REGIME", "EXCLUSIONS_TAGS",
                    "AL_POSSIBLES_TRANSFORMES", "CORRECTIONS_AL_CERTAINES",
                    "SUCRANTS", "VIANDES_POISSONS"):
            self.assertEqual(getattr(corriger, nom), getattr(verifier, nom), nom)


class TestFailClosed(unittest.TestCase):
    def test_al_absent_inconnu(self):
        c, p, inc, _ = corriger.etat_allergenes("pignons de pin", TABLE)
        self.assertEqual(c, {"fruits_a_coque"})  # correction certaine
        table = {"mystère": {"n": [10, 0, 0, 0], "a": []}}
        _, _, inc, _ = corriger.etat_allergenes("mystère", table)
        self.assertTrue(inc)

    def test_germes_soja_et_levure(self):
        self.assertIn("soja", corriger.etat_allergenes("germes de soja", TABLE)[0])
        self.assertIn("gluten", corriger.etat_allergenes("levure maltée", TABLE)[0])

    def test_lait_vegetal_generique_inconnu(self):
        _, _, inc, _ = corriger.etat_allergenes("lait végétal", TABLE)
        self.assertTrue(inc)
        r = recette("Soupe test", "soupe",
                    "lait végétal;400;ml;E|carottes;400;g;E")
        a = corriger.analyser_recette(r, TABLE)
        self.assertFalse(a["tags"]["sans-gluten"][0])
        self.assertFalse(a["tags"]["sans-lactose"][0])
        self.assertFalse(a["tags"]["vegan"][0])

    def test_placeholder_aucun_tag(self):
        r = recette("Plat placeholder", "plat,diabete,vegetarien",
                    "légumes;400;g;E|protéine principale;400;g;E")
        a = corriger.analyser_recette(r, TABLE)
        self.assertTrue(a["placeholder"])
        self.assertEqual(a["tags_sante_ok"], [])
        self.assertEqual(a["tags_regime_ok"], [])

    def test_possible_transforme_exclut_sans_gluten(self):
        # Bouillon de légumes : gluten/céleri possibles => pas sans-gluten,
        # pas coeliaque, même sans gluten certain.
        r = recette("Soupe bouillon", "soupe",
                    "bouillon de légumes;1000;ml;E|carottes;400;g;E")
        a = corriger.analyser_recette(r, TABLE)
        self.assertIn("gluten", a["allergenes_possibles"])
        self.assertFalse(a["tags"]["sans-gluten"][0])
        self.assertFalse(a["tags"]["coeliaque"][0])

    def test_coeliaque_plus_strict_que_sans_gluten(self):
        # Avoine déclarée gluten dans la table ; falafels : gluten possible
        # + contamination => ni sans-gluten ni coeliaque. Riz/légumes seuls :
        # les deux tags.
        r = recette("Riz légumes", "plat",
                    "riz;200;g;E|carottes;200;g;E|huile d’olive;1;c. à soupe;E")
        a = corriger.analyser_recette(r, TABLE)
        self.assertTrue(a["tags"]["sans-gluten"][0], a["tags"]["sans-gluten"])
        self.assertTrue(a["tags"]["coeliaque"][0], a["tags"]["coeliaque"])


class TestDiabete(unittest.TestCase):
    def test_sucrant_exclu_meme_sous_seuil(self):
        r = recette("Dessert miel", "dessert", "yaourt;400;g;E|miel;40;g;E",
                    typ="dessert")
        a = corriger.analyser_recette(r, TABLE)
        self.assertFalse(a["tags"]["diabete"][0])

    def test_jus_exclu_citron_autorise(self):
        r = recette("Salade citron", "entree",
                    "carottes;400;g;E|jus de citron;40;ml;E|huile d’olive;2;c. à soupe;E",
                    typ="entree")
        self.assertTrue(corriger.analyser_recette(r, TABLE)["tags"]["diabete"][0])
        r2 = recette("Boisson orange", "boisson", "jus d’orange;800;ml;E",
                     typ="boisson")
        self.assertFalse(corriger.analyser_recette(r2, TABLE)["tags"]["diabete"][0])

    def test_seuils_par_type(self):
        # Même recette ~50 g glucides/portion : plat OK (60), dessert non (30).
        ing = "riz;240;g;E|carottes;200;g;E"  # riz 240g/4, glucides élevés
        a_plat = corriger.analyser_recette(recette("Riz", "plat", ing), TABLE)
        a_dessert = corriger.analyser_recette(
            recette("Riz dessert", "dessert", ing, typ="dessert"), TABLE)
        self.assertGreater(a_plat["nutrition_calculee"][2], 30)
        self.assertFalse(a_dessert["tags"]["diabete"][0])

    def test_chocolat85_plafond(self):
        base = "yaourt;400;g;E|chocolat noir à 85 %;{q};g;E"
        ok = corriger.analyser_recette(
            recette("Yaourt choco", "dessert", base.format(q=80), typ="dessert"),
            TABLE)  # 20 g/portion
        trop = corriger.analyser_recette(
            recette("Yaourt choco", "dessert", base.format(q=160), typ="dessert"),
            TABLE)  # 40 g/portion
        self.assertTrue(ok["tags"]["diabete"][0], ok["tags"]["diabete"])
        self.assertFalse(trop["tags"]["diabete"][0])


class TestTagsRegimeSante(unittest.TestCase):
    def test_vegetarien_saumon_faux(self):
        r = recette("Velouté saumon", "soupe,vegetarien,leger",
                    "carottes;800;g;E|saumon;400;g;E")
        a = corriger.analyser_recette(r, TABLE)
        self.assertFalse(a["tags"]["vegetarien"][0])
        self.assertFalse(a["tags"]["vegan"][0])

    def test_grossesse_alcool_exclu(self):
        r = recette("Plat vin", "plat", "carottes;400;g;E|vin blanc;200;ml;E")
        a = corriger.analyser_recette(r, TABLE)
        self.assertEqual(a["alcool"], ["vin blanc"])
        self.assertFalse(a["tags"]["grossesse"][0])
        self.assertFalse(a["tags"]["diabete"][0])

    def test_multi_maladies(self):
        r = recette("Wrap poulet avocat", "midi,wrap",
                    "tortillas;4;pce;E|filets de poulet;600;g;E|"
                    "avocat;200;g;E|tomates;150;g;E")
        a = corriger.analyser_recette(r, TABLE)
        self.assertGreaterEqual(len(a["tags_sante_ok"]), 3)
        self.assertIn("diabete", a["tags_sante_ok"])
        self.assertIn("grossesse", a["tags_sante_ok"])

    def test_endometriose_exige_deux_favor_sans_avoid(self):
        r1 = recette("Poulet tomates", "plat",
                     "filets de poulet;400;g;E|tomates;200;g;E")
        self.assertFalse(corriger.analyser_recette(r1, TABLE)
                         ["tags"]["endometriose"][0])
        r2 = recette("Saumon épinards", "plat",
                     "saumon;400;g;E|épinards;400;g;E|huile d’olive;2;c. à soupe;E")
        self.assertTrue(corriger.analyser_recette(r2, TABLE)
                        ["tags"]["endometriose"][0])
        r3 = recette("Bœuf épinards", "plat",
                     "bœuf haché;400;g;E|épinards;400;g;E|huile d’olive;2;c. à soupe;E")
        self.assertFalse(corriger.analyser_recette(r3, TABLE)
                         ["tags"]["endometriose"][0])


class TestCorrigerVerifierApp30(unittest.TestCase):
    def test_corriger_ne_deplace_rien_et_retire_faux_tags(self):
        copie, rapport = corriger.corriger(copy.deepcopy(APP30), TABLE, {})
        self.assertEqual(len(copie), len(APP30))
        self.assertEqual([r[1] for r in copie], [r[1] for r in APP30])
        self.assertEqual(rapport["comptages_tags"]["vegetarien"]["faux_retires"], 5)
        self.assertEqual(rapport["comptages_tags"]["leger"]["faux_retires"], 6)
        self.assertGreaterEqual(len(rapport["multi_maladies"]), 1)
        for r in copie:
            self.assertIn("sante", r[11])

    def test_verifier_apres_correction_sans_erreur_tags_nutrition(self):
        copie, _ = corriger.corriger(copy.deepcopy(APP30), TABLE, {})
        with open(os.path.join(AUDIT, "data_ingredients.json"),
                  encoding="utf-8") as f:
            brut = json.load(f)
        brut_corrige, changements = corriger.corriger_ingredients(brut)
        self.assertTrue(changements)
        rap, _, comptages, multi = verifier.verifier(
            copie, brut_corrige["ingredients"], ref=APP30, prix={})
        erreurs = [r for r in rap.remarques if r["niveau"] == "ERREUR"]
        self.assertEqual(erreurs, [], erreurs[:5])
        self.assertEqual(comptages["vegetarien"]["faux"], 0)
        self.assertTrue(multi)

    def test_verifier_avant_correction_signale_audit(self):
        rap, _, comptages, _ = verifier.verifier(APP30, TABLE, prix={})
        regles = {(r["niveau"], r["regle"]) for r in rap.remarques}
        self.assertIn(("ERREUR", "nutrition"), regles)
        self.assertIn(("ERREUR", "tags"), regles)
        self.assertIn(("ERREUR", "allergenes"), regles)
        self.assertEqual(comptages["vegetarien"]["faux"], 5)
        self.assertEqual(comptages["leger"]["faux"], 6)

    def test_slug_photo_collision(self):
        rap = verifier.Rapport()
        cat = [recette("Plat " + "x" * 80 + " variante poulet", "plat",
                       "riz;200;g;E"),
               recette("Plat " + "x" * 80 + " variante bœuf", "plat",
                       "riz;200;g;E")]
        verifier.verifier_photos(cat, rap)
        self.assertTrue(any(r["regle"] == "photos" and r["niveau"] == "ERREUR"
                            for r in rap.remarques))


if __name__ == "__main__":
    unittest.main()
