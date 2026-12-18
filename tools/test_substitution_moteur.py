#!/usr/bin/env python3
"""Tests substitution moteur v3 — stdlib unittest, aucun réseau."""
import unittest

from algorithme_gouts import Profil
from moteur_gouts_v2 import Contexte
from substitution_moteur import (Aliment, ContraintesMembre, Recette, adapter,
                                 avertissements, cas_demo,
                                 classer_avec_substitution, recalculer,
                                 table_demo, violations)


class TestDixCas(unittest.TestCase):
    def setUp(self):
        self.table = table_demo()

    def test_neuf_adaptes_un_aucun_sur(self):
        statuts = []
        for _titre, recette, membres in cas_demo():
            membres[0].profil.apprendre_ingredient(
                "champignons", "ingredient_aime")
            r = adapter(recette, self.table, membres,
                        Contexte(nb_personnes=4, frigo={"poulet_hache": 300}))
            statuts.append(r["statut"])
            if r["statut"] == "adapte":
                # le plat final recalculé ne viole plus rien, jamais
                ingredients = {}
                for nom, g in recette.ingredients.items():
                    cible = r["changements"].get(nom, nom)
                    if cible != "retiré":
                        ingredients[cible] = ingredients.get(cible, 0) + g
                final = Recette("f", r["plat_final"], ingredients)
                self.assertEqual(violations(final, self.table, membres), [])
                self.assertIn("vérifie toujours les étiquettes",
                              r["message_daily"])
        self.assertEqual(statuts.count("adapte"), 9)
        self.assertEqual(statuts.count("aucun_substitut_sur"), 1)  # moules strict

    def test_boulets_volaille_pas_boeuf(self):
        _t, recette, membres = cas_demo()[0]
        r = adapter(recette, self.table, membres, Contexte())
        self.assertIn(r["changements"]["boeuf_hache"],
                      ("poulet_hache", "dinde_hachee", "porc_hache"))
        self.assertNotIn("boeuf_hache", str(r["bilan"]["courses_g"]))

    def test_carbonnade_sans_alcool_grossesse(self):
        _t, recette, membres = cas_demo()[2]
        r = adapter(recette, self.table, membres, Contexte())
        self.assertEqual(r["statut"], "adapte")
        self.assertNotIn("biere", r["changements"].values())
        self.assertTrue(any("cuisson à cœur" in a
                            for a in r["avertissements"]))

    def test_moules_aucun_substitut_sur_dit_franchement(self):
        _t, recette, membres = cas_demo()[4]
        r = adapter(recette, self.table, membres, Contexte())
        self.assertEqual(r["statut"], "aucun_substitut_sur")
        self.assertIsNone(r["plat_final"])
        self.assertIn("pas de substitut sûr", r["message_daily"])


class TestRecalcul(unittest.TestCase):
    def setUp(self):
        self.table = table_demo()

    def test_union_allergenes_niveaux(self):
        recette = Recette("x", "X", {"pain_burger": 70, "cheddar": 30})
        bilan = recalculer(recette, self.table)
        self.assertEqual(bilan["allergenes_certains"], ["gluten", "lait"])
        # lait certain ne reste pas en possible (pain) : niveau le plus fort
        self.assertNotIn("lait", bilan["allergenes_possibles"])
        self.assertIn("soja", bilan["allergenes_possibles"])

    def test_prix_inconnu_jamais_zero(self):
        self.table["mystere"] = Aliment("mystere", ["legume"], prix_eur_kg=None)
        bilan = recalculer(Recette("x", "X", {"mystere": 100, "tomate": 50}),
                           self.table)
        self.assertIsNone(bilan["prix_eur_portion"])
        self.assertEqual(bilan["prix_inconnus"], ["mystere"])

    def test_ingredient_absent_table_inconnu_fail_closed(self):
        recette = Recette("x", "X", {"inconnu_total": 100})
        strict = [ContraintesMembre("a", Profil(allergies={"lait": "strict"}))]
        self.assertTrue(violations(recette, self.table, strict))
        self.assertEqual(recalculer(recette, self.table)
                         ["ingredients_inconnus"], ["inconnu_total"])

    def test_courses_moins_frigo_personnes(self):
        recette = Recette("x", "X", {"poulet": 120, "riz": 80})
        bilan = recalculer(recette, self.table,
                           Contexte(nb_personnes=4, frigo={"poulet": 300}))
        self.assertEqual(bilan["courses_g"], {"poulet": 180, "riz": 320})

    def test_nutrition_recalculee(self):
        bilan = recalculer(Recette("x", "X", {"poulet": 200}), self.table)
        self.assertEqual(bilan["nutrition_portion"]["kcal"], 330.0)


class TestFiltresEtChoix(unittest.TestCase):
    def setUp(self):
        self.table = table_demo()

    def test_jamais_jamais_substitut(self):
        recette = Recette("x", "Boulettes", {"boeuf_hache": 150})
        profil = Profil()
        profil.apprendre_ingredient("porc_hache", "ingredient_jamais")
        membres = [ContraintesMembre("a", profil,
                                     allergies_declarees={"boeuf_hache"})]
        r = adapter(recette, self.table, membres, Contexte())
        self.assertNotEqual(r["changements"].get("boeuf_hache"), "porc_hache")

    def test_gout_et_frigo_orientent_le_choix(self):
        recette = Recette("x", "Boulettes", {"boeuf_hache": 150})
        membres = [ContraintesMembre("a", Profil(),
                                     allergies_declarees={"boeuf_hache"})]
        r = adapter(recette, self.table, membres,
                    Contexte(frigo={"dinde_hachee": 500}))
        self.assertEqual(r["changements"]["boeuf_hache"], "dinde_hachee")
        self.assertTrue(any("frigo" in p for p in r["pourquoi"]))

    def test_budget_strict_prix_inconnu_exclu(self):
        self.table["poulet_hache"].prix_eur_kg = None
        self.table["dinde_hachee"].prix_eur_kg = None
        self.table["porc_hache"].prix_eur_kg = None
        recette = Recette("x", "Boulettes", {"boeuf_hache": 150})
        membres = [ContraintesMembre("a", Profil(),
                                     allergies_declarees={"boeuf_hache"})]
        r = adapter(recette, self.table, membres,
                    Contexte(budget_max_portion=5.0, budget_strict=True))
        self.assertEqual(r["statut"], "aucun_substitut_sur")

    def test_foyer_allergie_enfant_present_exclut(self):
        recette = Recette("x", "Pâtes crème", {"creme": 80, "riz": 80})
        adulte = ContraintesMembre("adulte", Profil())
        enfant = ContraintesMembre(
            "enfant", Profil(allergies={"lait": "intermediaire"}))
        absent = ContraintesMembre(
            "absent", Profil(allergies={"gluten": "strict"}), present=False)
        r = adapter(recette, self.table, [adulte, enfant, absent], Contexte())
        self.assertEqual(r["statut"], "adapte")
        self.assertEqual(r["changements"]["creme"], "creme_coco")

    def test_traces_pictogramme_pas_exclusion_hors_strict(self):
        recette = Recette("x", "Nuggets", {"poulet": 150,
                                           "panure_sans_gluten_certifiee": 40})
        inter = [ContraintesMembre(
            "a", Profil(allergies={"sesame": "intermediaire"}))]
        self.assertEqual(violations(recette, self.table, inter), [])
        self.assertTrue(any("traces" in a and "sesame" in a
                            for a in avertissements(recette, self.table, inter)))
        strict = [ContraintesMembre("a", Profil(allergies={"sesame": "strict"}))]
        self.assertTrue(violations(recette, self.table, strict))

    def test_possible_souple_avertissement_fort(self):
        recette = Recette("x", "Burger", {"pain_burger": 70})
        souple = [ContraintesMembre("a", Profil(allergies={"lait": "souple"}))]
        # gluten certain non allergique ici ; lait possible en souple = averti
        self.assertEqual(violations(recette, self.table, souple), [])
        self.assertTrue(any("possiblement présent : lait" in a
                            for a in avertissements(recette, self.table, souple)))

    def test_etapes_sans_ingredient_interdit_cache(self):
        _t, recette, membres = cas_demo()[9]  # stroganoff triple retrait
        r = adapter(recette, self.table, membres, Contexte())
        texte = " ".join(r["etapes"])
        for interdit in ("tofu", "creme,", "moutarde", "sauce_soja"):
            self.assertNotIn(interdit, texte)

    def test_compatible_sans_adaptation_pas_de_fausse_mention(self):
        recette = Recette("x", "Poulet riz", {"poulet": 120, "riz": 80})
        r = adapter(recette, self.table, [ContraintesMembre("a", Profil())],
                    Contexte())
        self.assertEqual(r["statut"], "compatible_sans_adaptation")
        self.assertEqual(r["changements"], {})

    def test_classement_entonnoir(self):
        recettes = [r for _t, r, _m in cas_demo()[:3]]
        membres = [ContraintesMembre(
            "a", Profil(allergies={"lait": "intermediaire"}),
            allergies_declarees={"boeuf_hache"})]
        classement = classer_avec_substitution(recettes, self.table, membres,
                                               Contexte())
        total = sum(len(v) for v in classement.values())
        self.assertEqual(total, 3)
        for r in classement["adaptes"]:
            self.assertEqual(r["statut"], "adapte")


if __name__ == "__main__":
    unittest.main(verbosity=2)
