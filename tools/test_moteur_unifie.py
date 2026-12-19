import copy
import unittest

from tools.moteur_unifie import (
    attribuer_feedback, auditer_decision, fusionner_profils,
    preparer_carte_unifiee, simuler_politiques,
)

TEX_THON = [.9, .8, 0, .7, 0, 0, .5, 0, 0, 0, .4, 0]
TEX_POULET = [.85, .82, .05, .65, .05, .05, .52, .05, .02, .05, .38, .02]
TEX_CHAMPI = [0, 0, .8, .2, 0, .3, .6, .9, 0, .5, 0, 0]


def aliment(nom, role="principal", famille="volaille", texture=None, **kw):
    d = {"nom": nom, "role": role, "famille": famille, "forme": "emince",
         "cuissons": ["poele"], "vecteur_texture": texture or TEX_POULET,
         "allergenes": {"poisson": "absent", "lait": "absent"},
         "regimes_compatibles": ["vegetarien", "sans_porc"],
         "grossesse_ok": True, "prix": 2.0, "gout": .7,
         "association": .7, "contexte": .7, "frigo": 0}
    d.update(kw)
    return d


def recette(principal=None):
    return {"titre": "Repas test", "type": "repas", "composants": [
        principal or aliment("thon", famille="poisson", texture=TEX_THON,
                             allergenes={"poisson": "certain", "lait": "absent"}),
        aliment("riz", "feculent", "cereale", [.2] * 12),
        aliment("endive", "legume", "legume",
                [.1, .3, .4, .2, .1, .9, .7, .1, .1, .3, .4, .1]),
    ]}


def candidats():
    return [
        aliment("cabillaud", famille="poisson", texture=TEX_THON, gout=.99,
                allergenes={"poisson": "certain", "lait": "absent"}),
        aliment("poulet émincé", texture=TEX_POULET),
        aliment("champignons", famille="legume", texture=TEX_CHAMPI, gout=.99),
    ]


class TestMoteurUnifie(unittest.TestCase):
    def test_securite_avant_texture_et_gout(self):
        membre = {"allergenes_exclus": ["poisson"], "aliments_aimes": ["endive"]}
        d = preparer_carte_unifiee(recette(), candidats(), [membre])
        self.assertEqual(d["statut"], "reconstituee")
        self.assertEqual(d["changements"][0]["apres"], "poulet émincé")
        self.assertEqual(auditer_decision(d, [membre]), [])
        noms = [c["nom"] for c in d["composants"]]
        self.assertIn("endive", noms)  # aimée et sûre : jamais substituée

    def test_aime_ne_contourne_pas_allergie(self):
        membre = {"allergenes_exclus": ["poisson"], "aliments_aimes": ["thon"]}
        d = preparer_carte_unifiee(recette(), candidats(), [membre])
        self.assertNotIn("thon", [c["nom"] for c in d["composants"]])

    def test_prediction_incertaine_confirmation_sans_adaptation_silencieuse(self):
        membre = {"predictions": {"thon": {"p": .68, "incertitude": .62,
                                            "preuve_directe": False}}}
        d = preparer_carte_unifiee(recette(), candidats(), [membre])
        self.assertEqual(d["statut"], "confirmation_requise")
        self.assertIn("thon", [c["nom"] for c in d["composants"]])
        self.assertEqual(d["changements"], [])

    def test_prediction_prouvee_reconstitue_avant_swipe(self):
        membre = {"predictions": {"thon": {"p": .86, "incertitude": .2,
                                            "preuve_directe": True}}}
        d = preparer_carte_unifiee(recette(), candidats(), [membre])
        self.assertEqual(d["statut"], "reconstituee")
        self.assertEqual(d["changements"][0]["motif"], "degout_predit_prouve")

    def test_haute_probabilite_sans_preuve_directe_ne_confirme_pas(self):
        membre = {"predictions": {"thon": {"p": .95, "incertitude": .1,
                                            "preuve_directe": False}}}
        d = preparer_carte_unifiee(recette(), candidats(), [membre])
        self.assertEqual(d["statut"], "confirmation_requise")

    def test_foyer_union_securite_et_conflit_gout(self):
        membres = [{"aliments_aimes": ["thon"]},
                   {"allergenes_exclus": ["poisson"],
                    "degouts_confirmes": ["thon"]}]
        profil = fusionner_profils(membres)
        self.assertIn("thon", profil["conflits_gout"])
        self.assertNotIn("thon", profil["aliments_aimes"])
        d = preparer_carte_unifiee(recette(), candidats(), membres)
        self.assertEqual(auditer_decision(d, membres), [])

    def test_boisson_seule_hors_deck(self):
        r = {"titre": "Vin chaud", "type": "boisson",
             "composants": [aliment("vin chaud", "sauce", "boisson")]}
        d = preparer_carte_unifiee(r, candidats(), [{}])
        self.assertEqual(d["statut"], "hors_deck_repas")

    def test_completude_ajoute_seulement_sur(self):
        r = recette(aliment("poulet émincé"))
        r["composants"] = r["composants"][:1]  # principal seul, type cordon bleu
        pool = candidats() + [
            aliment("frites", "feculent", "feculent", [.3] * 12),
            aliment("salade", "legume", "legume", [.2] * 12),
            aliment("légume poisson", "legume", "poisson", [.2] * 12, gout=1,
                    allergenes={"poisson": "certain", "lait": "absent"}),
        ]
        membre = {"allergenes_exclus": ["poisson"]}
        d = preparer_carte_unifiee(r, pool, [membre])
        self.assertEqual(d["statut"], "reconstituee")
        self.assertEqual(auditer_decision(d, [membre]), [])

    def test_budget_strict_prix_inconnu_jamais_zero(self):
        pool = candidats()
        pool[1]["prix"] = None
        membre = {"allergenes_exclus": ["poisson"]}
        d = preparer_carte_unifiee(recette(), pool, [membre],
                                   {"budget_strict": True, "budget_portion": 5})
        self.assertEqual(d["statut"], "confirmation_requise")
        self.assertNotIn("champignons", [c["nom"] for c in d["composants"]])

    def test_union_allergenes_et_mention_etiquette(self):
        pool = candidats()
        pool[1]["allergenes"] = {"poisson": "absent", "lait": "possible"}
        membre = {"allergenes_exclus": ["poisson"]}
        d = preparer_carte_unifiee(recette(), pool, [membre])
        self.assertTrue(d["allergenes"]["verifier_etiquette"])
        self.assertIn("vérifier l'étiquette", d["allergenes"]["mention"])

    def test_feedback_composite_ne_condamne_personne(self):
        f = attribuer_feedback([{"nom": "thon"}, {"nom": "olives"},
                                {"nom": "céleri"}], passe=True, central="thon")
        self.assertFalse(f["confirme_degout"])
        self.assertAlmostEqual(sum(f["poids"].values()), 1.0, places=3)
        self.assertLess(max(f["poids"].values()), .6)

    def test_entrees_invalides_fail_closed(self):
        self.assertEqual(preparer_carte_unifiee(None, [], [{}])["statut"], "bloquee")
        self.assertEqual(preparer_carte_unifiee(recette(), candidats(), [])["statut"],
                         "bloquee")
        self.assertEqual(preparer_carte_unifiee(
            recette(), candidats(), [{"predictions": {"thon": "oui"}}])["statut"],
            "bloquee")

    def test_simulation_invariants(self):
        r = simuler_politiques(n=200, graine=7)
        self.assertEqual(r["unifie_violations"], 0)
        self.assertGreater(r["naive_violations"], 0)
        self.assertGreater(r["fausses_adaptations_evitees"], 0)


    def test_predictions_foyer_ne_fabriquent_pas_une_preuve(self):
        membres = [
            {"predictions": {"thon": {"p": .92, "incertitude": .12,
                                      "preuve_directe": False}}},
            {"predictions": {"thon": {"p": .20, "incertitude": .10,
                                      "preuve_directe": True}}},
        ]
        profil = fusionner_profils(membres)
        from tools.moteur_unifie import _etat_prediction
        etat, _ = _etat_prediction({"nom": "thon"}, profil)
        self.assertEqual(etat, "confirmation")

    def test_aliment_aime_ne_contourne_pas_prediction_incertaine(self):
        membre = {"aliments_aimes": ["thon"],
                  "predictions": {"thon": {"p": .70, "incertitude": .70,
                                           "preuve_directe": False}}}
        d = preparer_carte_unifiee(recette(), candidats(), [membre])
        self.assertEqual(d["statut"], "confirmation_requise")
        self.assertIn("thon", [c["nom"] for c in d["composants"]])

    def test_budget_strict_bloque_ajout_qui_depasse(self):
        r = recette(aliment("poulet", role="principal"))
        r["composants"] = r["composants"][:1]
        pool = [
            aliment("riz cher", "feculent", "cereale", [.2] * 12, prix=8.0),
            aliment("salade", "legume", "legume", [.2] * 12, prix=2.0),
        ]
        d = preparer_carte_unifiee(r, pool, [{}],
                                   {"budget_strict": True, "budget_portion": 5.0})
        self.assertEqual(d["statut"], "bloquee")
        self.assertEqual(d["motif"], "repas_incomplet_sans_feculent_sur")

    def test_feedback_distinguishes_positive_and_negative_swipes(self):
        positif = attribuer_feedback(["thon", "olives"], passe=True, central="thon")
        negatif = attribuer_feedback(["thon", "olives"], passe=False, central="thon")
        self.assertEqual(positif["direction"], 1)
        self.assertEqual(negatif["direction"], -1)
        self.assertEqual(positif["poids"], negatif["poids"])

    def test_audit_ne_valide_pas_une_confirmation_en_attente(self):
        self.assertIn("decision_non_auditable:confirmation_requise",
                      auditer_decision({"statut": "confirmation_requise"}, [{}]))

    def test_profil_allergene_mal_forme_bloque(self):
        d = preparer_carte_unifiee(recette(), candidats(),
                                   [{"allergenes_exclus": "poisson"}])
        self.assertEqual(d["statut"], "bloquee")

    def test_budget_strict_verifie_le_total_du_repas(self):
        r = recette()
        d = preparer_carte_unifiee(r, [], [{}],
                                   {"budget_strict": True, "budget_portion": 5.0})
        self.assertEqual(d["statut"], "bloquee")
        self.assertEqual(d["motif"],
                         "budget_portion_total_inconnu_ou_depasse_fail_closed")

    def test_audit_verifie_union_allergenes(self):
        d = preparer_carte_unifiee(recette(), [], [{}])
        d["allergenes"] = {"allergenes": {}, "verifier_etiquette": False, "mention": ""}
        self.assertIn("union_allergenes_incoherente", auditer_decision(d, [{}]))

    def test_audit_bloque_une_composition_mal_formee(self):
        erreurs = auditer_decision(
            {"statut": "originale", "composants": "thon"}, [{}])
        self.assertEqual(erreurs, ["composants_invalides_fail_closed"])


if __name__ == "__main__":
    unittest.main()
