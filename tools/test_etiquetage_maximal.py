#!/usr/bin/env python3
"""Tests étiquetage maximal : multi-catégories, santé fail-closed, entonnoir.

Lancer : python3 -m unittest test_etiquetage_maximal -v   (depuis tools/)
Table : aliments-tous.json cherchée par charger_table() (snapshot 448).
"""
import unittest

from etiquetage_maximal import (ECHANTILLON_RECETTES, SIGNAUX_SESSION,
                                charger_table, compatible_profil, entonnoir,
                                rapport, scorer_recette, tags_aliment,
                                tags_recette, verifier_references)

TABLE = charger_table()


def aliment(nom, mois=12):
    orig, fiche = TABLE[nom.lower().replace("œ", "oe")] \
        if nom.lower().replace("œ", "oe") in TABLE else (None, None)
    if orig is None:  # recherche par nom original exact
        orig, fiche = next((o, f) for o, f in TABLE.values() if o == nom)
    return tags_aliment(orig, fiche, mois=mois)


def recette(titre):
    r = next(r for r in ECHANTILLON_RECETTES if r["titre"] == titre)
    return tags_recette(r, TABLE, mois=12)


class TestAliments(unittest.TestCase):
    def test_table_448_et_references(self):
        self.assertEqual(len(TABLE), 448)
        self.assertEqual(verifier_references(TABLE), [])

    def test_multi_categories_lentilles(self):
        a = aliment("lentilles corail")
        for tag in ("legumineuse", "proteine_vegetale", "vegetarien",
                    "vegan", "grossesse", "proteines_elevees_100g",
                    "cuisine_indienne", "base_proteine_plat",
                    "prix_abordable_kg", "ingredient_courant"):
            self.assertIn(tag, a["tags"], tag)
        # Table auditée : gluten/lupin en traces possibles -> fail-closed,
        # pas de sans_gluten/coeliaque malgré l'aliment naturellement sans.
        self.assertIn("possible_gluten", a["tags"])
        self.assertNotIn("sans_gluten", a["tags"])
        self.assertNotIn("coeliaque", a["tags"])
        self.assertGreaterEqual(len(a["par_categorie"]), 7)
        # Chaque tag porte catégorie + confiance + preuve.
        for tag, d in a["details"].items():
            self.assertTrue(d["categorie"] and d["preuves"], tag)

    def test_fail_closed_possibles_traces(self):
        # Tofu : soja certain, gluten possible -> pas de sans_gluten.
        a = aliment("tofu ferme")
        self.assertIn("contient_soja", a["tags"])
        self.assertIn("possible_gluten", a["tags"])
        self.assertNotIn("sans_gluten", a["tags"])
        self.assertIn("sans_gluten", a["refuses"])
        # Abricots secs : traces arachides/fruits à coque/sésame.
        a = aliment("abricots secs")
        for al in ("arachides", "fruits_a_coque", "sesame", "sulfites"):
            self.assertNotIn(f"sans_{al}", a["tags"], al)

    def test_grossesse_aliment(self):
        self.assertIn("a_eviter_grossesse", aliment("saumon fumé")["tags"])
        self.assertNotIn("grossesse", aliment("saumon fumé")["tags"])
        self.assertIn("contient_alcool", aliment("vin blanc")["tags"])
        poulet = aliment("filets de poulet")
        self.assertIn("grossesse_si_cuit_a_coeur", poulet["tags"])
        self.assertIn("a_cuire_a_coeur", poulet["tags"])
        # Reblochon : cru_risque à vérifier -> pas de tag grossesse.
        self.assertNotIn("grossesse", aliment("reblochon")["tags"])

    def test_prix_inconnu_jamais_economique(self):
        a = aliment("framboises")  # prix inconnu dans la table
        if "prix_inconnu" in a["tags"]:
            self.assertNotIn("economique_kg", a["tags"])
            self.assertIn("economique_kg", a["refuses"])

    def test_sante_sans_donnees_refusee(self):
        a = aliment("lentilles corail")
        for tag in ("hta", "cholesterol", "crohn", "fodmap", "halal", "bio"):
            self.assertNotIn(tag, a["tags"])
            self.assertIn(tag, a["refuses"])

    def test_saison_et_texture(self):
        self.assertIn("saison_ete", aliment("fraises")["tags"])
        self.assertIn("de_saison", aliment("potiron", mois=12)["tags"])
        self.assertNotIn("de_saison", aliment("fraises", mois=12)["tags"])
        self.assertIn("cremeux", aliment("avocat")["tags"])
        self.assertIn("piquant", aliment("piment")["tags"])
        self.assertIn("street_food", aliment("pains burger complets")["tags"])


class TestRecettes(unittest.TestCase):
    def test_wrap_multi(self):
        r = recette("Wrap poulet César")
        for tag in ("sandwich_wrap", "street_food", "rapide", "semaine",
                    "grossesse", "diabete", "riche_proteines", "familial",
                    "enfants_compatible", "lunchbox_possible",
                    "une_seule_casserole", "peu_vaisselle", "sans_four",
                    "contient_gluten", "contient_lait"):
            self.assertIn(tag, r["tags"], tag)
        self.assertNotIn("sans_gluten", r["tags"])
        self.assertTrue(r["avertissements_grossesse"])  # cuisson à cœur

    def test_grossesse_refus_stricts(self):
        self.assertNotIn("grossesse", recette("Pâtes au saumon fumé")["tags"])
        self.assertNotIn("grossesse", recette("Tartare de bœuf")["tags"])
        self.assertNotIn("grossesse", recette("Ramen aux œufs")["tags"])  # mollets
        self.assertNotIn("grossesse",
                         recette("Mousse au chocolat noir")["tags"])  # œuf cru
        self.assertEqual(recette("Tartare de bœuf")["grossesse_statut"], "refuse")

    def test_diabete_sucrant_refuse(self):
        r = recette("Petit-déjeuner flocons banane")  # miel
        self.assertNotIn("diabete", r["tags"])
        self.assertIn("diabete", r["refuses"])
        self.assertIn("diabete", recette("Salade de fruits")["tags"])

    def test_vegan_fail_closed_lait_coco(self):
        # Lait de coco : produit_animal à vérifier dans la table.
        r = recette("Curry de lentilles corail")
        self.assertIn("vegetarien", r["tags"])
        self.assertNotIn("vegan", r["tags"])
        self.assertIn("vegan", r["refuses"])
        self.assertIn("vegan", recette("Salade quinoa avocat")["tags"])

    def test_ingredient_inconnu_fail_closed(self):
        r = tags_recette({"titre": "Plat mystère", "portions": 2,
                          "ingredients": [{"nom": "riz", "quantite_g": 200},
                                          {"nom": "ingrédient inconnu xyz",
                                           "quantite_g": 100}]}, TABLE)
        for tag in ("sans_gluten", "vegan", "diabete", "grossesse", "leger"):
            self.assertNotIn(tag, r["tags"], tag)
        self.assertIsNone(r["prix_par_portion_eur"])
        self.assertIn("prix_inconnu", r["tags"])

    def test_temps_equipement_non_devines(self):
        r = tags_recette({"titre": "Riz nature", "portions": 2,
                          "ingredients": [{"nom": "riz", "quantite_g": 200}],
                          "etapes": ["Cuire le riz en casserole"]}, TABLE)
        self.assertNotIn("rapide", r["tags"])       # temps absent
        self.assertNotIn("sans_four", r["tags"])    # absence non prouvée
        self.assertIn("equipement_casserole", r["tags"])

    def test_envie_texture_occasion(self):
        self.assertIn("reconfort_chaud",
                      recette("Gratin de pommes de terre au reblochon")["tags"])
        self.assertIn("frais_ete", recette("Salade de fruits")["tags"])
        self.assertNotIn("frais_ete", recette("Pizza mozzarella basilic")["tags"])
        self.assertIn("legumes_caches", recette("Soupe de potiron")["tags"])
        self.assertIn("cuisine_mexicaine",
                      recette("Tacos de cabillaud pimenté")["tags"])
        self.assertNotIn("enfants_compatible",
                         recette("Tacos de cabillaud pimenté")["tags"])  # piment
        self.assertIn("gourmand_allege",
                      recette("Mousse au chocolat noir")["tags"])


class TestEntonnoir(unittest.TestCase):
    def setUp(self):
        self.resultats = [tags_recette(r, TABLE, mois=12)
                          for r in ECHANTILLON_RECETTES]

    def test_filtre_dur_allergie_sante(self):
        ok, raisons = compatible_profil(recette("Wrap poulet César"),
                                        allergies=["gluten"])
        self.assertFalse(ok)
        self.assertTrue(raisons)
        sortie = entonnoir(self.resultats, allergies=["gluten"],
                           sante=["grossesse"], n=5)
        for p in sortie["propositions"]:
            self.assertIn("sans_gluten", p["tags"])
            self.assertIn("grossesse", p["tags"])
        titres_exclus = {e["titre"] for e in sortie["exclus_sante"]}
        self.assertIn("Wrap poulet César", titres_exclus)
        self.assertIn("Tartare de bœuf", titres_exclus)

    def test_niveaux_allergie(self):
        # Salade quinoa : gluten en traces seulement.
        r = recette("Salade quinoa avocat")
        self.assertFalse(compatible_profil(r, allergies=["gluten"])[0])
        self.assertTrue(compatible_profil(
            r, allergies=["gluten"], niveau="intermediaire")[0])
        # Curry lentilles : gluten possible -> exclu aussi en intermédiaire,
        # gardé seulement en souple (choix explicite utilisateur).
        r = recette("Curry de lentilles corail")
        self.assertFalse(compatible_profil(
            r, allergies=["gluten"], niveau="intermediaire")[0])
        self.assertTrue(compatible_profil(
            r, allergies=["gluten"], niveau="souple")[0])
        # Wrap : gluten certain -> exclu à tous les niveaux.
        for niveau in ("strict", "intermediaire", "souple"):
            self.assertFalse(compatible_profil(
                recette("Wrap poulet César"), allergies=["gluten"],
                niveau=niveau)[0], niveau)

    def test_signal_score_sans_exclure(self):
        # Envie crémeux + fatigue : classe, n'exclut rien à lui seul.
        sortie = entonnoir(self.resultats,
                           signaux={"envie_cremeux": 2, "fatigue": 1},
                           n=20, diversifier=False)
        self.assertEqual(len(sortie["propositions"]), len(self.resultats))
        self.assertEqual(sortie["exclus_sante"], [])
        scores = [p["score"] for p in sortie["propositions"]]
        self.assertEqual(scores, sorted(scores, reverse=True))
        self.assertTrue(sortie["propositions"][0]["pourquoi"])

    def test_signaux_catalogue(self):
        for signal in ("envie_cremeux", "envie_croustillant", "fatigue",
                       "meteo_froid_pluie", "meteo_chaleur", "budget_serre",
                       "enfants_ce_soir", "lunchbox_demain", "temps_15_min",
                       "eviter_vaisselle", "envie_nouveaute", "envie_familier",
                       "plaisir_sans_culpabilite", "restes_a_finir"):
            self.assertIn(signal, SIGNAUX_SESSION)
        score, raisons = scorer_recette(recette("Salade de fruits"),
                                        {"meteo_chaleur": 1})
        self.assertGreater(score, 0)
        self.assertTrue(raisons)

    def test_rapport_comptages(self):
        r = rapport(TABLE, mois=12)
        self.assertEqual(r["aliments"]["total"], 448)
        self.assertEqual(r["aliments"]["sans_famille"], [])
        self.assertGreater(r["aliments"]["tags_par_aliment_moyen"], 25)
        self.assertGreater(r["aliments"]["tags_distincts"], 140)
        self.assertEqual(r["recettes_echantillon"]["total"],
                         len(ECHANTILLON_RECETTES))
        self.assertGreater(r["recettes_echantillon"]["tags_par_recette_moyen"], 40)


if __name__ == "__main__":
    unittest.main()
