"""Tests de l'audit des profils ingrédients (PR #14, prototype, rien branché).

Le gate doit attraper les bugs de sous-chaîne du générateur
(« lait » dans laitue, « eau » dans poireaux/pruneaux, « pommes » dans
pommes de terre, « oseille » dans groseilles) et rester vert sur la
table 448 corrigée le 19 décembre 2026.
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_profils_ingredients import audit_ingredients, main

ROOT = Path(__file__).resolve().parents[1]
TABLE = ROOT / "data" / "table-textures-448.json"


def erreurs(entries):
    return [f for f in audit_ingredients(entries) if f.severity == "ERROR"]


def regles(entries):
    return {f.rule for f in erreurs(entries)}


class TestReglesAudit(unittest.TestCase):
    def test_profils_composes_matches_par_famille(self):
        # fruit_juteux / fromage_fondant / conserve_tomate doivent matcher
        # les familles fruit / fromage / conserve du script d'origine.
        cas = [
            ({"key": "pommes de terre", "profile": "fruit_juteux"}, "tubercules_en_fruit"),
            ({"key": "beurre", "profile": "fromage_fondant"}, "matiere_grasse_ou_cacao_en_fromage"),
            ({"key": "chocolat noir", "profile": "fromage_fondant"}, "matiere_grasse_ou_cacao_en_fromage"),
            ({"key": "tomates", "profile": "conserve_tomate"}, "ingredient_frais_en_conserve"),
            ({"key": "laitue", "profile": "liquide"}, "feuille_ou_poireau_en_liquide"),
            ({"key": "poireaux", "profile": "liquide"}, "feuille_ou_poireau_en_liquide"),
            ({"key": "chocolat au lait", "profile": "liquide"}, "chocolat_en_liquide"),
        ]
        for entree, regle in cas:
            with self.subTest(entree=entree):
                self.assertIn(regle, regles([entree]))

    def test_liquide_sans_marqueur_bug_sous_chaine(self):
        for nom in ("poireaux", "laitue", "pruneaux", "gâteaux de riz coréens"):
            with self.subTest(nom=nom):
                self.assertIn(
                    "liquide_sans_marqueur",
                    regles([{"key": nom, "profile": "liquide"}]),
                )
        # Vrais liquides : aucun faux positif.
        for nom in ("lait", "jus d'orange", "bouillon de légumes", "vin rouge", "eau"):
            with self.subTest(nom=nom):
                self.assertEqual(erreurs([{"key": nom, "profile": "liquide"}]), [])

    def test_conserve_avec_marqueur_legitime(self):
        self.assertEqual(
            erreurs([{"key": "tomates concassées", "profile": "conserve_tomate"}]), []
        )

    def test_cle_vide_et_profil_absent(self):
        self.assertIn("empty_key", regles([{"key": "", "profile": "liquide"}]))
        self.assertIn("missing_profile", regles([{"key": "lait", "profile": ""}]))

    def test_collisions_lexicales_en_warn_pas_error(self):
        findings = audit_ingredients(
            [
                {"key": "beurre de cacahuète", "profile": "puree"},
                {"key": "lait de coco", "profile": "creme"},
            ]
        )
        self.assertEqual([f for f in findings if f.severity == "ERROR"], [])
        self.assertEqual({f.rule for f in findings}, {"lexical_collision"})

    def test_formats_acceptes(self):
        # Format réel du dépôt.
        reel = {"aliments": {"laitue": {"profil_texture": "liquide"}}}
        self.assertTrue(erreurs(reel))
        # Format liste du script d'origine.
        self.assertTrue(erreurs([{"name": "laitue", "group": "liquide"}]))


@unittest.skipUnless(TABLE.is_file(), "table textures 448 absente (environnement isolé)")
class TestGateTableReelle(unittest.TestCase):
    def test_gate_vert_sur_table_corrigee(self):
        self.assertEqual(main([str(TABLE)]), 0)

    def test_non_regression_18_profils_corriges(self):
        aliments = json.loads(TABLE.read_text(encoding="utf-8"))["aliments"]
        attendu = {
            "beurre": "gras_fondant",
            "chocolat": "chocolat",
            "chocolat au lait": "chocolat",
            "chocolat noir": "chocolat",
            "chocolat noir à 85 %": "chocolat",
            "tomates": "legume_juteux",
            "tomates concassées": "conserve_tomate",
            "pommes de terre": "feculent_racine",
            "patates douces": "feculent_racine",
            "poireaux": "legume_cuit_tendre",
            "laitue": "legume_feuille",
            "groseilles": "fruit_juteux",
            "pruneaux": "fruit_sec",
            "pruneaux dénoyautés": "fruit_sec",
            "gâteaux de riz coréens": "pates",
            "sauce aux champignons toute prête": "sauce",
            "nouilles aux œufs": "pates",
            "citronnelle hachée": "herbe",
            "biscuits à l’avoine": "biscuit",
            # Favoris de Jérémy inchangés.
            "endive": "legume_cru_croquant",
            "haricots rouges": "legumineuse",
        }
        for nom, profil in attendu.items():
            with self.subTest(nom=nom):
                self.assertEqual(aliments[nom]["profil_texture"], profil)


if __name__ == "__main__":
    unittest.main(verbosity=2)
