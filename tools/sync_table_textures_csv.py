"""Synchronise/vérifie table-textures-448.csv depuis le JSON (prototype PR #12).

Usage : python tools/sync_table_textures_csv.py [--check]

Sécurité d'entrée : seuls les deux fichiers fixes du prototype sont lus/écrits,
les liens symboliques sont refusés, les tailles sont bornées et le schéma est
validé avant toute comparaison ou écriture. Rien n'est branché à l'app.
"""

import argparse
import csv
import io
import json
import math
import os
import stat
import sys
import tempfile
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
JSON_PATH = DATA_DIR / "table-textures-448.json"
CSV_PATH = DATA_DIR / "table-textures-448.csv"

EXPECTED_COUNT = 448
EXPECTED_AXES = 12
MAX_JSON_BYTES = 2_000_000
MAX_CSV_BYTES = 1_000_000
REQUIRED_TEXT_FIELDS = ("role", "forme", "cuissons", "profil_texture", "confiance", "source")


def _normaliser_id(valeur):
    texte = unicodedata.normalize("NFKD", str(valeur).casefold())
    return "".join(c for c in texte if not unicodedata.combining(c)).strip()


def _valider_chemin_fixe(path, nom_attendu, taille_max, *, doit_exister=True):
    """Refuse tout chemin hors du prototype, lien symbolique ou fichier anormal."""
    attendu = DATA_DIR / nom_attendu
    if Path(path) != attendu:
        raise ValueError(f"chemin refusé hors prototype : {path}")
    if attendu.is_symlink():
        raise ValueError(f"lien symbolique refusé : {attendu}")
    if not attendu.exists():
        if doit_exister:
            raise ValueError(f"fichier d'entrée absent : {attendu}")
        return None
    infos = attendu.lstat()
    if not stat.S_ISREG(infos.st_mode):
        raise ValueError(f"entrée refusée, fichier régulier attendu : {attendu}")
    if infos.st_size > taille_max:
        raise ValueError(
            f"fichier trop volumineux : {attendu} ({infos.st_size} octets, maximum {taille_max})"
        )
    if attendu.resolve().parent != DATA_DIR.resolve():
        raise ValueError(f"chemin résolu hors du dossier data du prototype : {attendu}")
    return infos


def _lire_texte_fixe(path, nom_attendu, taille_max):
    _valider_chemin_fixe(path, nom_attendu, taille_max)
    try:
        return path.read_bytes().decode("utf-8", errors="strict")
    except UnicodeDecodeError as exc:
        raise ValueError(f"encodage UTF-8 invalide dans {path} : {exc}") from exc


def valider_table(data):
    """Valide le schéma complet et retourne (axes, aliments).

    Les clés de ``aliments`` sont les IDs du prototype : elles doivent être
    non vides, sans caractère de contrôle et uniques après normalisation.
    """
    erreurs = []
    if not isinstance(data, dict):
        raise ValueError("racine JSON invalide : objet attendu")

    metadata = data.get("metadata")
    if not isinstance(metadata, dict) or metadata.get("pr_source") != 4:
        erreurs.append("métadonnées source PR #4 manquantes ou invalides")
    elif not str(metadata.get("source", "")).strip():
        erreurs.append("métadonnée metadata.source vide")

    axes = data.get("axes")
    if not isinstance(axes, list) or len(axes) != EXPECTED_AXES:
        erreurs.append(f"axes invalides : {EXPECTED_AXES} attendus")
        axes = axes if isinstance(axes, list) else []
    axes_normalises = []
    for axe in axes:
        if not isinstance(axe, str) or not axe.strip():
            erreurs.append(f"axe vide ou non textuel : {axe!r}")
        else:
            axes_normalises.append(_normaliser_id(axe))
    if len(set(axes_normalises)) != len(axes_normalises):
        erreurs.append("axes dupliqués après normalisation")

    aliments = data.get("aliments")
    if not isinstance(aliments, dict):
        erreurs.append("champ aliments invalide : objet attendu")
        aliments = {}
    if len(aliments) != EXPECTED_COUNT:
        erreurs.append(f"nombre d'aliments invalide : {len(aliments)} reçu, {EXPECTED_COUNT} attendus")

    ids_normalises = {}
    for identifiant, aliment in aliments.items():
        if not isinstance(identifiant, str) or not identifiant.strip():
            erreurs.append(f"ID aliment vide ou non textuel : {identifiant!r}")
            continue
        if any(unicodedata.category(c).startswith("C") for c in identifiant):
            erreurs.append(f"ID aliment avec caractère de contrôle : {identifiant!r}")
        cle = _normaliser_id(identifiant)
        if cle in ids_normalises:
            erreurs.append(
                f"IDs dupliqués après normalisation : {ids_normalises[cle]!r} et {identifiant!r}"
            )
        else:
            ids_normalises[cle] = identifiant

        if not isinstance(aliment, dict):
            erreurs.append(f"{identifiant} : entrée non objet")
            continue
        for champ in REQUIRED_TEXT_FIELDS:
            if not isinstance(aliment.get(champ), str) or not aliment[champ].strip():
                erreurs.append(f"{identifiant} : champ {champ} vide ou non textuel")
        texture = aliment.get("texture")
        if not isinstance(texture, dict) or set(texture) != set(axes):
            erreurs.append(f"{identifiant} : texture ne contient pas exactement les 12 axes")
            continue
        for axe in axes:
            valeur = texture.get(axe)
            if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
                erreurs.append(f"{identifiant} : axe {axe} non numérique")
            elif not math.isfinite(float(valeur)) or not 0.0 <= float(valeur) <= 1.0:
                erreurs.append(f"{identifiant} : axe {axe} hors [0, 1]")

    if erreurs:
        resume = "; ".join(erreurs[:10])
        suffixe = f" (+{len(erreurs) - 10} autres)" if len(erreurs) > 10 else ""
        raise ValueError(f"schéma table-textures invalide : {resume}{suffixe}")
    return axes, aliments


def build_csv_rows(data):
    axes, aliments = valider_table(data)
    rows = [["aliment", "role", "forme", "cuissons", "profil", "confiance"] + axes]
    for identifiant in sorted(aliments):
        aliment = aliments[identifiant]
        rows.append(
            [
                identifiant,
                aliment["role"],
                aliment["forme"],
                aliment["cuissons"],
                aliment["profil_texture"],
                aliment["confiance"],
            ]
            + [str(aliment["texture"][axe]) for axe in axes]
        )
    return rows


def build_csv_text(data):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerows(build_csv_rows(data))
    return buffer.getvalue()


def _parse_csv(texte):
    try:
        return list(csv.reader(io.StringIO(texte), strict=True))
    except csv.Error as exc:
        raise ValueError(f"CSV illisible : {exc}") from exc


def _exemples(valeurs, limite=5):
    valeurs = list(valeurs)
    texte = ", ".join(repr(v) for v in valeurs[:limite])
    if len(valeurs) > limite:
        texte += f", … (+{len(valeurs) - limite})"
    return texte


def resumer_ecarts(rows_attendues, rows_actuelles):
    """Retourne un résumé lisible et borné des écarts JSON/CSV."""
    if rows_attendues == rows_actuelles:
        return []

    ecarts = []
    entete_attendue = rows_attendues[0] if rows_attendues else []
    entete_actuelle = rows_actuelles[0] if rows_actuelles else []
    if entete_actuelle != entete_attendue:
        ecarts.append(
            f"en-tête différent (attendu {len(entete_attendue)} colonnes, "
            f"reçu {len(entete_actuelle)})"
        )

    corps_attendu = rows_attendues[1:]
    corps_actuel = rows_actuelles[1:]
    if len(corps_actuel) != len(corps_attendu):
        ecarts.append(
            f"nombre de lignes différent : {len(corps_actuel)} reçu, "
            f"{len(corps_attendu)} attendu"
        )

    def indexer(rows):
        index = {}
        doublons = []
        vides = 0
        largeurs_invalides = 0
        for numero, row in enumerate(rows, start=2):
            if len(row) != len(entete_attendue):
                largeurs_invalides += 1
            identifiant = row[0] if row else ""
            if not isinstance(identifiant, str) or not identifiant.strip():
                vides += 1
                continue
            if identifiant in index:
                doublons.append(identifiant)
            else:
                index[identifiant] = (numero, row)
        return index, doublons, vides, largeurs_invalides

    attendu, _, _, _ = indexer(corps_attendu)
    actuel, doublons, vides, largeurs = indexer(corps_actuel)
    if vides:
        ecarts.append(f"{vides} ID(s) vide(s) dans le CSV")
    if doublons:
        ecarts.append(
            f"{len(doublons)} ID(s) dupliqué(s) dans le CSV : {_exemples(sorted(set(doublons)))}"
        )
    if largeurs:
        ecarts.append(f"{largeurs} ligne(s) CSV avec un nombre de colonnes invalide")

    manquants = sorted(set(attendu) - set(actuel))
    supplementaires = sorted(set(actuel) - set(attendu))
    if manquants:
        ecarts.append(f"{len(manquants)} ID(s) manquant(s) : {_exemples(manquants)}")
    if supplementaires:
        ecarts.append(f"{len(supplementaires)} ID(s) supplémentaire(s) : {_exemples(supplementaires)}")

    lignes_modifiees = []
    champs_modifies = Counter()
    for identifiant in sorted(set(attendu) & set(actuel)):
        numero, row_actuelle = actuel[identifiant]
        row_attendue = attendu[identifiant][1]
        if row_actuelle != row_attendue:
            lignes_modifiees.append((identifiant, numero))
            for colonne, (avant, apres) in enumerate(zip(row_attendue, row_actuelle)):
                if avant != apres:
                    nom = entete_attendue[colonne] if colonne < len(entete_attendue) else f"colonne {colonne + 1}"
                    champs_modifies[nom] += 1
    if lignes_modifiees:
        exemples = [f"{nom} (ligne {numero})" for nom, numero in lignes_modifiees[:5]]
        ecarts.append(f"{len(lignes_modifiees)} ligne(s) modifiée(s) : {_exemples(exemples)}")
        if champs_modifies:
            detail = ", ".join(f"{champ}×{nombre}" for champ, nombre in champs_modifies.most_common(8))
            ecarts.append(f"champs concernés : {detail}")

    if not ecarts:
        ecarts.append("ordre des lignes ou format CSV différent, sans écart d'ID identifié")
    return ecarts


def _ecrire_csv_atomiquement(texte):
    infos = _valider_chemin_fixe(
        CSV_PATH, "table-textures-448.csv", MAX_CSV_BYTES, doit_exister=False
    )
    mode = stat.S_IMODE(infos.st_mode) if infos else 0o644
    fd, temporaire = tempfile.mkstemp(
        prefix=".table-textures-448.", suffix=".tmp", dir=DATA_DIR
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fichier:
            fichier.write(texte)
            fichier.flush()
            os.fsync(fichier.fileno())
        os.chmod(temporaire, mode)
        os.replace(temporaire, CSV_PATH)
    except BaseException:
        try:
            os.unlink(temporaire)
        except FileNotFoundError:
            pass
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Synchronise ou vérifie le CSV du prototype table-textures-448."
    )
    parser.add_argument("--check", action="store_true", help="vérifie sans écrire")
    args = parser.parse_args(argv)

    try:
        texte_json = _lire_texte_fixe(JSON_PATH, "table-textures-448.json", MAX_JSON_BYTES)
        try:
            data = json.loads(texte_json)
        except json.JSONDecodeError as exc:
            raise ValueError(f"JSON illisible : {exc}") from exc
        rows_attendues = build_csv_rows(data)

        if args.check:
            if not CSV_PATH.exists() and not CSV_PATH.is_symlink():
                print(
                    "ERREUR : CSV absent ; résumé des écarts : "
                    f"{EXPECTED_COUNT} lignes attendues, 0 reçue",
                    file=sys.stderr,
                )
                return 1
            texte_csv = _lire_texte_fixe(CSV_PATH, "table-textures-448.csv", MAX_CSV_BYTES)
            rows_actuelles = _parse_csv(texte_csv)
            ecarts = resumer_ecarts(rows_attendues, rows_actuelles)
            if ecarts:
                print("ERREUR : CSV désynchronisé du JSON", file=sys.stderr)
                for ecart in ecarts:
                    print(f"  - {ecart}", file=sys.stderr)
                print("Relancez sans --check pour régénérer le CSV du prototype.", file=sys.stderr)
                return 1
            print(f"OK : parité JSON/CSV, {EXPECTED_COUNT} IDs non vides et uniques")
            return 0

        _ecrire_csv_atomiquement(build_csv_text(data))
        print(f"OK : {EXPECTED_COUNT} lignes écrites dans {CSV_PATH}")
        return 0
    except (OSError, ValueError) as exc:
        print(f"ERREUR : {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
