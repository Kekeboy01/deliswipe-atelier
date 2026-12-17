#!/usr/bin/env python3
"""Classe al_possibles en possible présence vs traces possibles.

Règle Jérémy 2026-12-17 : certain = exclusion ; possible présence =
avertissement fort + exclusion profil strict ou choix éclairé ; traces
risque minime = pictogramme « possible présence », visible, sans exclusion
automatique (sauf réglage utilisateur traces strictes).
Ne déplace en traces que les allergènes ajoutés par l'audit 2026-12-17
dont la raison documentée est contamination croisée / lignes partagées /
contact. Ingrédient variable, additif, liaison, saumure, collage,
lysozyme, sulfites de conservation : restent al_possibles.
Union certain+possible+traces préservée, aucun retrait.
"""
import json, pathlib, collections
ROOT = pathlib.Path(__file__).resolve().parents[1]
# famille -> allergènes déplaçables en traces (raison audit = contact/traces)
TRACES = {
 "graines": None,  # lignes partagées
 "legumineuses": {"gluten","lupin","sesame","soja"},
 "cereale_sans_gluten_generique": {"gluten"},
 "farine_sans_gluten": {"gluten","soja","lait","oeufs","lupin","sesame"},
 "epice_simple_moulue": {"gluten","sesame","arachides","fruits_a_coque","soja"},
 "fruit_sec_conserve": {"arachides","fruits_a_coque","sesame","gluten","soja","lait"},
 "sucre_cacao_cafe": {"lait","soja","fruits_a_coque","arachides","gluten","sesame"},
 "pates_ble": {"lait","soja","sesame","lupin","arachides","fruits_a_coque"},
 "boulangerie": {"sesame","fruits_a_coque","arachides"},
 "poisson_brut": {"crustaces","mollusques","poissons"},
 "crustace_sulfites": {"poissons","mollusques"},
 "fromage": {"gluten","soja","sesame","sulfites"},
 "algue": {"crustaces","mollusques","poissons"},
 "produit_soja_asie": {"sesame","arachides","fruits_a_coque","celeri","moutarde"},
}
def classify(entry):
    possibles = list(entry.get("al_possibles") or [])
    traces = list(entry.get("al_traces_possibles") or [])
    audit = entry.get("audit_allergenes_2026_12_17") or {}
    fams = audit.get("familles") or []
    # ingredients.json : familles = liste de noms, sans ajoutes -> ne rien déplacer
    moved = []
    for f in fams:
        if not isinstance(f, dict):
            continue
        allowed = TRACES.get(f.get("famille"), set())
        for al in f.get("ajoutes") or []:
            if al in possibles and (allowed is None or al in allowed):
                possibles.remove(al)
                if al not in traces:
                    traces.append(al)
                moved.append(al)
    entry["al_possibles"] = possibles
    entry["al_traces_possibles"] = traces
    entry["al_a_verifier"] = bool(possibles or entry.get("al_inconnu"))
    entry["al_traces_a_verifier"] = bool(traces)
    return moved

def main():
    report = {}
    # aliments-tous.json
    p = ROOT/"data/aliments-tous.json"; d = json.loads(p.read_text())
    before = {n: set(x.get("al") or [])|set(x.get("al_possibles") or [])|set(x.get("al_traces_possibles") or []) for n,x in d["aliments"].items()}
    moved_total = collections.Counter(); changed = 0
    for name, x in d["aliments"].items():
        m = classify(x)
        if m: changed += 1; moved_total.update(m)
        x["prix_profil"] = "generique_supermarche_be_fr"
        x.setdefault("prix_bio_eur_kg", None)
        x["prix_bio_inconnu"] = x["prix_bio_eur_kg"] is None
        x.setdefault("prix_bio_source", None)
        after = set(x.get("al") or [])|set(x.get("al_possibles") or [])|set(x.get("al_traces_possibles") or [])
        assert after == before[name], (name, before[name], after)
    d["allergenes"]["niveaux"] = {
      "certain": "al : exclusion",
      "possible_presence": "al_possibles : avertissement fort, exclusion profil strict ou choix éclairé étiquette vérifiée",
      "traces_possibles": "al_traces_possibles : pictogramme possible présence, visible, sans exclusion automatique sauf réglage traces strictes",
      "inconnu": "al_inconnu : exclusion profil strict",
      "regle": "union par niveau, jamais soustraction ; remplacement/retrait = recalcul depuis zéro ; étiquette prime"}
    d["prix"]["profil"] = "generique_supermarche_be_fr (pas bio sauf prix_bio_eur_kg sourcé séparé, jamais mélangé)"
    d["version"] += " + niveaux allergènes/prix profil 2026-12-17"
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1)+"\n")
    report["aliments_changes_traces"] = changed
    report["deplaces_par_allergene"] = dict(moved_total)
    report["avec_possibles"] = sum(1 for x in d["aliments"].values() if x["al_possibles"])
    report["avec_traces"] = sum(1 for x in d["aliments"].values() if x["al_traces_possibles"])
    report["avec_certain"] = sum(1 for x in d["aliments"].values() if x["al"])
    report["inconnus"] = sum(1 for x in d["aliments"].values() if x.get("al_inconnu"))
    # ingredients.json : miroir depuis aliments-tous (même classement)
    p2 = ROOT/"data/ingredients.json"; d2 = json.loads(p2.read_text())
    for name, x in d2["ingredients"].items():
        src = d["aliments"].get(name)
        if src:
            x["al_possibles"] = src["al_possibles"]
            x["al_traces_possibles"] = src["al_traces_possibles"]
            x["al_a_verifier"] = src["al_a_verifier"]
            x["al_traces_a_verifier"] = src["al_traces_a_verifier"]
        else:
            x.setdefault("al_traces_possibles", []); x.setdefault("al_traces_a_verifier", False)
    d2["niveaux_allergenes_2026_12_17"] = d["allergenes"]["niveaux"]
    p2.write_text(json.dumps(d2, ensure_ascii=False, indent=1)+"\n")
    print(json.dumps(report, ensure_ascii=False, indent=1))
if __name__ == "__main__":
    main()
