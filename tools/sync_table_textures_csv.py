"""Synchronise/vérifie table-textures-448.csv depuis le JSON (schéma réel PR #12).
Usage : python tools/sync_table_textures_csv.py [--check]"""
import argparse, csv, io, json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
JSON_PATH = ROOT / "data/table-textures-448.json"; CSV_PATH = ROOT / "data/table-textures-448.csv"

def build_csv_text(data):
    axes, aliments = data["axes"], data["aliments"]
    if len(aliments) != 448 or len(axes) != 12:
        raise ValueError(f"Attendu 448 aliments / 12 axes, reçu {len(aliments)}/{len(axes)}")
    buf = io.StringIO(); w = csv.writer(buf, lineterminator="\n")
    w.writerow(["aliment", "role", "forme", "cuissons", "profil", "confiance"] + axes)
    for nom in sorted(aliments):
        x = aliments[nom]
        w.writerow([nom, x["role"], x["forme"], x["cuissons"], x["profil_texture"], x["confiance"]]
                   + [x["texture"][a] for a in axes])
    return buf.getvalue()

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--check", action="store_true"); args = ap.parse_args()
    data = json.loads(JSON_PATH.read_text(encoding="utf-8"))
    if data.get("metadata", {}).get("pr_source") != 4:
        print("ERREUR : métadonnées source PR #4 manquantes", file=sys.stderr); return 1
    expected = build_csv_text(data)
    if args.check:
        actual = CSV_PATH.read_text(encoding="utf-8").replace("\r\n", "\n") if CSV_PATH.exists() else ""
        # le CSV livré peut différer en fins de ligne/quotage : comparer le contenu parsé
        def parse(t): return list(csv.reader(io.StringIO(t)))
        if parse(actual) != parse(expected):
            print("ERREUR : CSV désynchronisé du JSON (448/parité)", file=sys.stderr); return 1
        print("OK : parité JSON/CSV 448 entrées uniques"); return 0
    CSV_PATH.write_text(expected, encoding="utf-8", newline="\n")
    print(f"OK : 448 lignes écrites dans {CSV_PATH}"); return 0

if __name__ == "__main__":
    raise SystemExit(main())
