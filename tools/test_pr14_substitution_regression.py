"""Régression PR #14 — traduction Python du fichier Vitest fourni.

Le dépôt atelier est en Python (aucun Vitest/TypeScript) : mêmes cas,
adaptés aux exports réels via ``pr14_substitution_adapter``. Différences
assumées par rapport au fichier d'origine :
- clés canoniques = clés réelles de la table 448 (``tomates`` et non
  ``tomate``, ``tofu ferme``, ``champignons de Paris``) ;
- endives/haricots rouges : ce sont deux favoris conservés séparément,
  pas une paire de substitution (leur score croisé est bas, c'est normal) ;
- gate benchmark : audit profils puis garde-fou culinaire du 19 déc. 2026
  (fonction/saveur) : anomalies critiques 0, écarts bons 21 -> 6 -> 0 en
  décision moteur, mauvais auto-acceptés 0. Les paires poudre/poudre
  (farine/sucre/levure) réétiquetées mauvaises, à valider par le chef.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import similarite_texture as st
from pr14_substitution_adapter import (
    evaluate_benchmark,
    evaluate_substitution,
    normalize_ingredient_key,
)

HUIT_ANOMALIES = [
    "tomates",
    "pommes de terre",
    "beurre",
    "chocolat",
    "poireaux",
    "laitue",
    "tofu",
    "champignons",
]


@unittest.skipUnless(st.TABLE_DISPONIBLE, "table textures 448 absente (environnement isolé)")
class TestNormalisationHuitAnomalies(unittest.TestCase):
    def test_normalise_vers_cle_reelle_table(self):
        cas = [
            ("Tomates", "tomates"),
            ("tomates", "tomates"),
            ("Pommes de terre", "pommes de terre"),
            ("pomme-de-terre", "pommes de terre"),
            ("Poireaux", "poireaux"),
            ("Champignons de Paris", "champignons de Paris"),
            ("Laitue", "laitue"),
            ("Tofu", "tofu ferme"),
            ("Beurre doux", "beurre"),
            ("Chocolat noir", "chocolat noir"),
        ]
        for brut, attendu in cas:
            with self.subTest(brut=brut):
                self.assertEqual(normalize_ingredient_key(brut), attendu)

    def test_collision_beurre_cacahuete_rejetee(self):
        res = evaluate_substitution("beurre", "beurre de cacahuète")
        self.assertFalse(res["autoAccepted"])
        self.assertLess(res["score"], 0.5)

    def test_huit_ingredients_sans_erreur_lookup(self):
        for ing in HUIT_ANOMALIES:
            with self.subTest(ing=ing):
                self.assertTrue(normalize_ingredient_key(ing))
                probe = evaluate_substitution(ing, ing)
                self.assertTrue(probe["group"])
                self.assertNotIn(probe["reason"], {"missing_table", "unknown_key"})


@unittest.skipUnless(st.TABLE_DISPONIBLE, "table textures 448 absente (environnement isolé)")
class TestSymetrieGardeFousRejets(unittest.TestCase):
    def test_thon_poulet_accepte_poulet_thon_garde_fou(self):
        thon_vers_poulet = evaluate_substitution("thon", "poulet")
        poulet_vers_thon = evaluate_substitution("poulet", "thon")
        self.assertGreaterEqual(thon_vers_poulet["score"], 0.75)
        self.assertLessEqual(thon_vers_poulet["score"], 0.9)
        self.assertTrue(thon_vers_poulet["autoAccepted"])
        # Décision verrouillée : introduire du poisson n'est jamais auto-accepté.
        self.assertTrue(poulet_vers_thon["groupGuardTriggered"])
        self.assertFalse(poulet_vers_thon["autoAccepted"])
        self.assertTrue(poulet_vers_thon["reason"])

    def test_exclusion_poisson_sans_corrompre_score_brut(self):
        brut = evaluate_substitution("poulet", "thon")
        res = evaluate_substitution("poulet", "thon", {"excludedGroups": ["poisson"]})
        self.assertTrue(res["blockedByUserFilter"])
        self.assertFalse(res["autoAccepted"])
        self.assertEqual(res["score"], brut["score"])

    def test_thon_saumon_vers_champignons_refuses(self):
        for source in ("thon", "saumon"):
            with self.subTest(source=source):
                res = evaluate_substitution(source, "champignons")
                self.assertFalse(res["autoAccepted"])
                self.assertLess(res["score"], 0.35)

    def test_favoris_endives_haricots_rouges_conserves(self):
        for favori in ("endives", "haricots rouges"):
            with self.subTest(favori=favori):
                res = evaluate_substitution(
                    favori, "poireaux", {"aliments_aimes": [favori]}
                )
                self.assertTrue(res["conserveOriginal"])
                self.assertFalse(res["autoAccepted"])
                self.assertEqual(res["reason"], "aliment_aime_non_substitue")


@unittest.skipUnless(st.TABLE_DISPONIBLE, "table textures 448 absente (environnement isolé)")
class TestGateBenchmark(unittest.TestCase):
    def test_adaptateur_reflete_exactement_le_moteur(self):
        cas = [
            ("thon", "poulet émincé", {}),
            ("poulet", "thon", {}),
            ("poulet", "thon", {"excludedGroups": ["poisson"]}),
            ("endive", "poireaux", {"aliments_aimes": ["endive"]}),
        ]
        for source, candidat, contexte in cas:
            with self.subTest(source=source, candidat=candidat, contexte=contexte):
                s = normalize_ingredient_key(source)
                c = normalize_ingredient_key(candidat)
                profil = {
                    "aliments_aimes": [normalize_ingredient_key(x) for x in contexte.get("aliments_aimes", [])],
                    "familles_exclues": list(contexte.get("excludedGroups", [])),
                }
                moteur = st.evaluer_substitution(s, c, profil)
                adapte = evaluate_substitution(source, candidat, contexte)
                self.assertEqual(adapte["score"], moteur.get("score"))
                self.assertEqual(adapte["autoAccepted"], moteur.get("statut") == "accepte")
                self.assertEqual(adapte["reason"], moteur.get("motif"))

    def test_comptes_benchmark(self):
        report = evaluate_benchmark()
        self.assertEqual(report["goodCount"], 295)  # levure : 1 seul bon réel
        self.assertEqual(report["badCount"], 300)
        self.assertEqual(report["profilesCount"], 43)
        self.assertEqual(report["prepItemsCount"], 40)
        self.assertEqual(report["vectorsCount"], 110)
        self.assertEqual(report["badAutoAccepted"], 0)
        # Décisions familles du 2026-12-20 : 97 -> 26 mauvais en
        # confirmation (12 fromages + 11 légumes + 3 cas particuliers).
        self.assertEqual(report["badConfirmation"], 26)
        self.assertEqual(report["goodAccepted"], 201)
        self.assertEqual(report["scoreDrift"], 0)
        self.assertGreaterEqual(report["goodBelowConfirmation"], 0)

    def test_seuils_bloquants_avant_fusion_branchement(self):
        # État 2026-12-20 après garde-fou culinaire et décisions par
        # famille : écarts bons 0, mauvais auto-acceptés 0.
        report = evaluate_benchmark()
        self.assertLess(report["goodBelowConfirmation"], 5)
        self.assertEqual(report["goodBelowConfirmation"], 0)
        self.assertEqual(report["badAutoAccepted"], 0)
        self.assertEqual(report["badConfirmation"], 26)
        self.assertEqual(report["criticalProfileAnomalies"], 0)


@unittest.skipUnless(st.TABLE_DISPONIBLE, "table textures 448 absente (environnement isolé)")
class TestGardeFouCulinaire(unittest.TestCase):
    def test_poudres_fonctions_incompatibles_refusees(self):
        for source, candidat in [("farine", "sucre"), ("farine", "levure chimique"),
                                 ("sucre", "sel"), ("sucre", "farine"),
                                 ("levure chimique", "levure maltée")]:
            with self.subTest(source=source, candidat=candidat):
                res = evaluate_substitution(source, candidat)
                self.assertFalse(res["autoAccepted"])
                self.assertTrue(res["rejectedAsBad"])
                self.assertEqual(res["reason"], "fonction_culinaire_incompatible")
                self.assertEqual(res["score"], 1.0)  # score brut inchangé

    def test_meme_fonction_acceptee_ou_confirmation(self):
        self.assertTrue(evaluate_substitution("farine", "farine de riz")["autoAccepted"])
        self.assertTrue(evaluate_substitution("sucre", "sucre roux")["autoAccepted"])
        res = evaluate_substitution("cumin", "paprika")
        self.assertFalse(res["autoAccepted"])  # épice/épice : goût différent
        self.assertFalse(res["rejectedAsBad"])
        res = evaluate_substitution("feta", "mozzarella")
        self.assertFalse(res["autoAccepted"])
        self.assertFalse(res["rejectedAsBad"])

    def test_role_incompatible_refuse(self):
        for source, candidat in [
            ("menthe", "épinards"),
            ("oignon", "pommes de terre"),
        ]:
            with self.subTest(source=source, candidat=candidat):
                self.assertTrue(evaluate_substitution(source, candidat)["rejectedAsBad"])

    def test_aromates_frais_vers_ingredient_principal_confirmation(self):
        # Hors familles refusées le 2026-12-20, un aromate vers un légume
        # d'accompagnement reste une confirmation dosée.
        for source, candidat in [("ail", "courgettes"),
                                 ("gingembre", "oignon"),
                                 ("oignon", "ail")]:
            with self.subTest(source=source, candidat=candidat):
                res = evaluate_substitution(source, candidat)
                self.assertFalse(res["autoAccepted"])
                self.assertFalse(res["rejectedAsBad"])
                self.assertEqual(res["reason"], "aromate_dosage_a_confirmer")

    def test_decisions_familles_cas_limites_refusees(self):
        cas = [
            # 1. Légume cuit ou aromatique -> concombre / radis.
            ("oignon", "concombre"), ("ail", "radis"),
            ("brocoli", "concombre"), ("champignons de Paris", "radis"),
            ("ail", "pommes de terre"),
            # 2. Féculent / légumineuse -> autre famille féculente.
            ("pommes de terre", "riz"), ("riz", "lentilles vertes"),
            ("pois chiches", "quinoa"), ("semoule", "pommes de terre"),
            # 5. Huile / sauce / crème -> autre fonction liquide.
            ("huile d’olive", "lait"), ("moutarde", "huile d’olive"),
            ("sauce soja", "huile d’olive"), ("crème fraîche", "huile d’olive"),
            ("lait de coco", "lait"),
            # 6. Poisson / fruits de mer -> volaille ou tofu (cas limites).
            ("crevettes", "poulet émincé"), ("thon", "saucisses de poulet"),
            ("saumon", "tofu ferme"), ("moules", "poulet émincé"),
            # 7. Tomates -> autre légume.
            ("tomates", "poivrons"), ("tomates", "carottes"),
            ("tomates", "concombre"),
        ]
        for source, candidat in cas:
            with self.subTest(source=source, candidat=candidat):
                res = evaluate_substitution(source, candidat)
                self.assertFalse(res["autoAccepted"])
                self.assertTrue(res["rejectedAsBad"], res)
                self.assertTrue(res["reason"].startswith("famille_"), res)

    def test_decisions_familles_cas_limites_confirmation(self):
        cas = [
            # 3. Fromage frais <-> fromage fondant.
            ("yaourt", "mozzarella"), ("feta", "ricotta"),
            ("parmesan", "fromage blanc"),
            # 4. Légume croquant / feuille -> autre profil légume.
            ("carottes", "courgettes"), ("poivrons", "épinards"),
            ("salade", "chou blanc"), ("endive", "épinards"),
            ("laitue", "chou kale"),
            # 8. Trois cas particuliers.
            ("lait", "lait de coco"), ("œufs", "tofu soyeux"),
            ("tofu ferme", "champignons de Paris"),
        ]
        for source, candidat in cas:
            with self.subTest(source=source, candidat=candidat):
                res = evaluate_substitution(source, candidat)
                self.assertFalse(res["autoAccepted"], res)
                self.assertFalse(res["rejectedAsBad"], res)

    def test_familles_preservent_meme_profil_et_reference_thon(self):
        # Même profil/fonction : les bons du benchmark ne sont pas refusés.
        self.assertTrue(evaluate_substitution("carottes", "concombre")["autoAccepted"])
        self.assertTrue(evaluate_substitution("salade", "épinards")["autoAccepted"])
        self.assertFalse(evaluate_substitution("beurre", "huile d’olive")["rejectedAsBad"])
        self.assertFalse(evaluate_substitution("tomates", "coulis de tomate")["rejectedAsBad"])
        # Référence antérieure conservée : filet de thon -> poulet émincé.
        self.assertTrue(evaluate_substitution("thon", "poulet")["autoAccepted"])

    def test_cremes_ne_gagnent_pas_pates_oleagineuses(self):
        # Défaut signalé le 2026-12-20 : crème, crème de marrons et lait
        # de coco gagnaient beurre de cacahuète / pâte de pistache en
        # automatique (score texture 0,707). Refus dans les deux sens,
        # score brut inchangé, jamais simple confirmation.
        sources = ["crème fraîche", "crème fraîche épaisse", "crème légère",
                   "crème liquide", "crème de marrons", "lait de coco",
                   "lait de coco léger", "béchamel toute prête"]
        pates = ["beurre de cacahuète", "pâte de pistache"]
        for source in sources:
            for pate in pates:
                for a, b in [(source, pate), (pate, source)]:
                    with self.subTest(source=a, candidat=b):
                        res = st.evaluer_substitution(a, b)
                        self.assertEqual(res["statut"], "refuse", res)
                        self.assertEqual(res["score"], 0.707, res)
                        self.assertEqual(
                            res["motif"],
                            "famille_pate_oleagineuse_vers_creme_liquide_refusee")
        # Même classe : purée de fruits -> purée d'oléagineux refusée,
        # pâte d'oléagineux -> autre pâte en confirmation (saveur/allergène).
        res = st.evaluer_substitution("compote de pommes", "purée de noisettes")
        self.assertEqual(res["statut"], "refuse", res)
        res = evaluate_substitution("beurre de cacahuète", "pâte de pistache")
        self.assertFalse(res["autoAccepted"])
        self.assertFalse(res["rejectedAsBad"])

    def test_creme_marrons_bechamel_conserve_tomate_pas_cremes(self):
        # Pièges du même profil « creme » relevés au scan de la classe :
        # crème de marrons (pâte sucrée), béchamel (sauce crémeuse) et
        # tomates concassées ne remplacent pas une crème de cuisine.
        for source, candidat in [
                ("crème fraîche", "crème de marrons"),
                ("crème de marrons", "crème fraîche"),
                ("lait de coco", "crème de marrons"),
                ("crème fraîche", "béchamel toute prête"),
                ("béchamel toute prête", "crème fraîche"),
                ("crème fraîche", "tomates concassées"),
                ("crème de marrons", "tomates concassées"),
                ("béchamel toute prête", "tomates concassées")]:
            with self.subTest(source=source, candidat=candidat):
                res = st.evaluer_substitution(source, candidat)
                self.assertEqual(res["statut"], "refuse", res)
        # Voisins préservés : vraies crèmes entre elles, tahini reste une
        # sauce, tomate transformée reste en confirmation.
        self.assertTrue(evaluate_substitution("crème fraîche", "lait de coco")["autoAccepted"])
        self.assertTrue(evaluate_substitution("lait de coco", "crème légère")["autoAccepted"])
        self.assertFalse(evaluate_substitution("moutarde", "tahini")["rejectedAsBad"])
        self.assertFalse(evaluate_substitution("tomates", "tomates concassées")["rejectedAsBad"])
        self.assertFalse(evaluate_substitution(
            "tomates concassées", "coulis de tomate")["rejectedAsBad"])

    def test_confirmation_explicite_jamais_automatique(self):
        for source, candidat in [("tomates", "coulis de tomate"),
                                 ("tofu ferme", "falafels"),
                                 ("champignons de Paris", "oignon")]:
            with self.subTest(source=source, candidat=candidat):
                res = evaluate_substitution(source, candidat)
                self.assertFalse(res["autoAccepted"])
                self.assertFalse(res["rejectedAsBad"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
