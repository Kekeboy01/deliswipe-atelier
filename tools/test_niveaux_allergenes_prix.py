#!/usr/bin/env python3
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
d = json.loads((ROOT/"data/aliments-tous.json").read_text())
d2 = json.loads((ROOT/"data/ingredients.json").read_text())
al = d["aliments"]
assert len(al) == 448
for n, x in al.items():
    for k in ("al","al_possibles","al_traces_possibles","al_inconnu","prix_profil","prix_bio_inconnu"):
        assert k in x, (n, k)
    assert x["prix_profil"] == "generique_supermarche_be_fr"
    assert not (set(x["al"]) & set(x["al_traces_possibles"])), n
    if x["prix_inconnu"]:
        assert x["prix_eur_kg"] is None, n
    y = d2["ingredients"][n]
    assert y["al_possibles"] == x["al_possibles"] and y["al_traces_possibles"] == x["al_traces_possibles"], n
# cas pièges : sulfites/additifs restent possibles, traces seulement contact
assert "sulfites" in al["abricots secs"]["al_possibles"]
assert "arachides" in al["abricots secs"]["al_traces_possibles"]
assert "sulfites" in al["crevettes"]["al_possibles"] and al["crevettes"]["al"] == ["crustaces"]
assert al["bœuf haché"]["al_traces_possibles"] == [] and al["bœuf haché"]["al_possibles"]
assert "celeri" in al["cumin"]["al_possibles"] and "gluten" in al["cumin"]["al_traces_possibles"]
assert sum(1 for x in al.values() if x["al_traces_possibles"]) == 176
assert sum(1 for x in al.values() if x["al_possibles"]) == 225
assert sum(1 for x in al.values() if x["prix_inconnu"]) == 45
assert all(x["prix_bio_eur_kg"] is None and x["prix_bio_inconnu"] for x in al.values())
doc = (ROOT/"docs/aliments-tous-hashtags/niveaux-allergenes-prix-profil.md").read_text()
for phrase in ("possiblement présent", "possible présence (traces)", "pictogramme",
               "prix inconnu", "pas bio certifié", "vérifie toujours les étiquettes"):
    assert phrase in doc, phrase
print("test_niveaux_allergenes_prix OK")
