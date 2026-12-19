"""Tests PR #12 : intégrité 448, parité JSON/CSV, fail-closed, seuils, non-régression."""
import csv, json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from similarite_texture import (A, AXES, T, calculer_similarite, evaluer_substitution,
                                filtrer_candidats_securite, recalculer_union_allergenes, score, verdict)
from sync_table_textures_csv import resumer_ecarts, valider_table
ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "data/table-textures-448.json"
CSV_PATH = ROOT / "data/table-textures-448.csv"

def _aliment(aid, nom, famille="proteine", role="proteine_principale", forme="emince",
             cuissons=None, vecteur=None, allergenes=None, regimes=None, grossesse_ok=True):
    return {"id": aid, "nom": nom, "famille": famille, "role": role, "forme": forme,
            "cuissons": cuissons or ["poele", "vapeur"], "vecteur_texture": vecteur or [0.5]*12,
            "allergenes": allergenes, "regimes_compatibles": regimes or ["omnivore", "sans_porc"],
            "grossesse_ok": grossesse_ok}

class TestIntegrite(unittest.TestCase):
    @unittest.skipUnless(JSON_PATH.is_file(), "table JSON absente en environnement isolé")
    def test_448_schema_metadata(self):
        self.assertEqual(len(A), 448); self.assertEqual(len(AXES), 12)
        self.assertEqual(T["metadata"]["pr_source"], 4)
        self.assertIn("aliments-tous", T["metadata"]["source"])
        for nom, x in A.items():
            self.assertTrue(nom.strip())
            self.assertEqual(set(x["texture"]), set(AXES), nom)
            self.assertTrue(all(0.0 <= float(v) <= 1.0 for v in x["texture"].values()), nom)
            for champ in ("role", "forme", "cuissons", "profil_texture", "confiance", "source"):
                self.assertTrue(x.get(champ), f"{nom}:{champ}")
    @unittest.skipUnless(JSON_PATH.is_file() and CSV_PATH.is_file(),
                         "table JSON/CSV absente en environnement isolé")
    def test_parite_json_csv(self):
        with open(CSV_PATH, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        noms = [r["aliment"] for r in rows]
        self.assertEqual(len(rows), 448); self.assertEqual(len(set(noms)), 448)
        self.assertEqual(set(noms), set(A))
        for r in rows:
            x = A[r["aliment"]]
            self.assertEqual((r["role"], r["forme"], r["profil"], r["confiance"]),
                             (x["role"], x["forme"], x["profil_texture"], x["confiance"]))
            for a in AXES:
                self.assertAlmostEqual(float(r[a]), float(x["texture"][a]), places=9)

class TestSyncEtEntreesVides(unittest.TestCase):
    def test_resume_ecarts_ids_vides_doublons_et_champs(self):
        attendues = [["aliment", "role"], ["thon", "poisson"], ["poulet", "volaille"]]
        actuelles = [["aliment", "role"], ["thon", "autre"], ["thon", "poisson"], ["", "vide"]]
        resume = "\n".join(resumer_ecarts(attendues, actuelles))
        self.assertIn("ID(s) vide(s)", resume)
        self.assertIn("ID(s) dupliqué(s)", resume)
        self.assertIn("ID(s) manquant(s)", resume)
        self.assertIn("ligne(s) modifiée(s)", resume)
        self.assertIn("role×1", resume)

    def test_table_id_vide_refusee(self):
        with self.assertRaisesRegex(ValueError, "ID aliment vide"):
            valider_table({"metadata": {"pr_source": 4, "source": "test"},
                           "axes": [f"axe{i}" for i in range(12)],
                           "aliments": {"": {}}})

    def test_entrees_vides_none_fail_closed(self):
        profil = {"allergenes_exclus": ["poisson"], "regimes": ["vegetarien"],
                  "grossesse": True}
        sur = _aliment("sur", "Tofu", allergenes={"poisson": "absent"},
                       regimes=["vegetarien"], grossesse_ok=True)
        candidats = [None, {}, "", [], sur]
        self.assertEqual(filtrer_candidats_securite(candidats, profil), [sur])
        self.assertEqual(filtrer_candidats_securite(None, profil), [])
        for source, candidat in [(None, sur), (sur, None), ("", sur), (sur, {})]:
            decision = evaluer_substitution(source, candidat, profil)
            self.assertEqual(decision["statut"], "refuse")
            self.assertEqual(decision["motif"], "entree_vide_fail_closed")
        union = recalculer_union_allergenes(None, None)
        self.assertEqual(union["allergenes"], {"inconnu": "inconnu"})
        self.assertTrue(union["verifier_etiquette"])

class TestFailClosed(unittest.TestCase):
    def test_certain_possible_traces_inconnu_bloques(self):
        profil = {"allergenes_exclus": ["poisson", "arachide"], "regimes": ["omnivore"]}
        candidats = [_aliment("c1", "Cabillaud", allergenes={"poisson": "certain"}),
                     _aliment("c2", "Surimi", allergenes={"poisson": "possible"}),
                     _aliment("c3", "Pané usine", allergenes={"arachide": "traces"}),
                     _aliment("c4", "Douteux", allergenes=None),
                     _aliment("c5", "Poulet", allergenes={"poisson": "absent", "arachide": "aucun"})]
        self.assertEqual([c["id"] for c in filtrer_candidats_securite(candidats, profil)], ["c5"])

    def test_allergene_exclu_absent_de_la_fiche_bloque(self):
        profil = {"allergenes_exclus": ["sésame"]}
        candidat = _aliment("x", "Produit incomplet", allergenes={"arachide": "absent"})
        self.assertEqual(filtrer_candidats_securite([candidat], profil), [])

    def test_allergene_exclu_normalise_et_statut_inconnu_bloque(self):
        profil = {"allergenes_exclus": ["sésame"]}
        traces = _aliment("x", "Produit", allergenes={"sesame": "traces"})
        inconnu = _aliment("y", "Produit", allergenes={"sésame": "à vérifier"})
        self.assertEqual(filtrer_candidats_securite([traces, inconnu], profil), [])

    def test_vecteur_texture_malforme_refuse(self):
        source = _aliment("s", "Source", vecteur=[0.5] * 11)
        candidat = _aliment("c", "Candidat")
        with self.assertRaisesRegex(ValueError, "12 valeurs"):
            calculer_similarite(source, candidat)

    def test_vecteur_texture_hors_bornes_refuse(self):
        source = _aliment("s", "Source", vecteur=[1.2] + [0.5] * 11)
        candidat = _aliment("c", "Candidat")
        with self.assertRaisesRegex(ValueError, "compris entre 0 et 1"):
            calculer_similarite(source, candidat)
    def test_grossesse_regime(self):
        profil = {"regimes": ["vegetarien"], "grossesse": True}
        candidats = [_aliment("s", "Saumon fumé", regimes=["omnivore"], grossesse_ok=False),
                     _aliment("t", "Tofu", regimes=["vegetarien", "vegan"], grossesse_ok=True),
                     _aliment("f", "Fromage cru", regimes=["vegetarien"], grossesse_ok=False)]
        self.assertEqual([c["id"] for c in filtrer_candidats_securite(candidats, profil)], ["t"])
    def test_union_et_mention(self):
        r = recalculer_union_allergenes({"gluten": "certain"},
            _aliment("seitan", "Seitan", allergenes={"soja": "possible", "sesame": "traces", "gluten": "traces"}))
        self.assertEqual(r["allergenes"], {"gluten": "certain", "soja": "possible", "sesame": "traces"})
        self.assertTrue(r["verifier_etiquette"]); self.assertIn("vérifier l'étiquette", r["mention"])

    def test_statut_allergene_inconnu_declenche_verification(self):
        r = recalculer_union_allergenes({}, {"allergenes": {"sésame": "à confirmer"}})
        self.assertEqual(r["allergenes"], {"sesame": "inconnu"})
        self.assertTrue(r["verifier_etiquette"])
        self.assertIn("vérifier l'étiquette", r["mention"])

class TestSeuilsExclusions(unittest.TestCase):
    @unittest.skipUnless(JSON_PATH.is_file(), "table JSON absente en environnement isolé")
    def test_cas_reels_table(self):
        self.assertGreaterEqual(score("thon", "poulet émincé"), 0.70)
        self.assertLess(score("thon", "champignons de Paris"), 0.55)
        self.assertLess(score("saumon", "champignons de Paris"), 0.55)
        self.assertGreaterEqual(score("bœuf haché", "poulet haché"), 0.70)
    def test_bornes_exactes(self):
        self.assertEqual(verdict(0.70), "reconstituer")
        self.assertEqual(verdict(0.55), "confirmation seulement")
        self.assertEqual(verdict(0.549), "refuser, plat dénaturé")
    def test_famille_poisson_exclue_malgre_similarite(self):
        cab = _aliment("cabillaud", "Cabillaud", famille="poisson")
        col = _aliment("colin", "Colin", famille="poisson")
        d = evaluer_substitution(cab, col, {"familles_exclues": ["poisson"]})
        self.assertEqual((d["statut"], d["motif"]), ("refuse", "famille_exclue"))
    @unittest.skipUnless(JSON_PATH.is_file(), "table JSON absente en environnement isolé")
    def test_favoris_non_substitues(self):
        for fav in ("endive", "haricots rouges"):
            d = evaluer_substitution(fav, "poireaux", {"aliments_aimes": [fav]})
            self.assertEqual(d["statut"], "conserve_original", fav)

    @unittest.skipUnless(JSON_PATH.is_file(), "table JSON absente en environnement isolé")
    def test_favori_reconnu_par_nom_meme_si_id_present(self):
        source = _aliment("ingredient-42", "Endive")
        d = evaluer_substitution(source, "poireaux", {"aliments_aimes": ["endive"]})
        self.assertEqual(d["statut"], "conserve_original")
    def test_confirmation_zone(self):
        src = _aliment("s", "Dinde", forme="tranche", vecteur=[0.6]*12)
        cand = _aliment("c", "Tempeh", forme="cube", vecteur=[0.35]*12, allergenes={})
        s = calculer_similarite(src, cand)
        if 0.55 <= s < 0.70:
            self.assertEqual(evaluer_substitution(src, cand, {})["statut"], "confirmation_requise")

if __name__ == "__main__":
    unittest.main(verbosity=2)
