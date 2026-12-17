#!/usr/bin/env python3
"""Verrouille le wording honnête allergènes (profil de référence, 2026-12-17).

Vérifie que spec + textes conditions/FAQ contiennent les phrases
obligatoires (possiblement, étiquette prime, pas bio certifié, aucun des
14 relevé, bœuf non certifié) et aucune formulation interdite hors de la
section qui les liste comme interdites.
"""
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "aliments-tous-hashtags"
SPEC = (DOCS / "profil-aliment-reference-allergenes.md").read_text(encoding="utf-8")
TEXTES = (DOCS / "conditions-allergenes-texte-pret.md").read_text(encoding="utf-8")
TOUT = SPEC + "\n" + TEXTES

OBLIGATOIRES = [
    "possiblement",
    "vérifie toujours les étiquettes",
    "pas bio certifié",
    "produit générique de supermarché",
    "brut et nature",
    "aucun des 14",
    "n'est pas infaillible",
    "prime toujours",
    "alimentation des animaux",
    "ne certifie rien",
    "448 aliments",
    "17 décembre 2026",
    "fail-closed",
    "s'additionnent",
]

# Interdites comme affirmation ; autorisées seulement dans la section
# « Formulations interdites » / « Ne jamais afficher ».
INTERDITES = [
    "sûr pour toi",
    "garanti sans",
    "100 % sûr",
    "bio donc sans allergène",
    "aucun risque",
]


def sans_section_interdites(texte: str) -> str:
    lignes, garde, dans_interdites = [], True, False
    for ligne in texte.splitlines():
        bas = ligne.lower()
        if "formulations interdites" in bas or "ne jamais afficher" in bas:
            dans_interdites = True
            continue
        if dans_interdites and ligne.startswith("## "):
            dans_interdites = False
        if not dans_interdites:
            lignes.append(ligne)
    return "\n".join(lignes)


def main() -> int:
    erreurs = []
    bas = " ".join(TOUT.lower().replace(">", " ").split())
    for phrase in OBLIGATOIRES:
        if phrase.lower() not in bas:
            erreurs.append(f"phrase obligatoire absente: {phrase}")
    corps = sans_section_interdites(TOUT).lower()
    for phrase in INTERDITES:
        if phrase.lower() in corps:
            erreurs.append(f"formulation interdite présente: {phrase}")
    # « sans allergène » tout court interdit hors citations d'interdiction
    for ligne in corps.splitlines():
        if "« sans allergène »" in ligne and "jamais" not in ligne and "ne pas" not in ligne:
            erreurs.append(f"« sans allergène » non encadré: {ligne.strip()}")
    if erreurs:
        print("ÉCHEC textes allergènes:")
        for e in erreurs:
            print("-", e)
        return 1
    print(f"OK textes allergènes: {len(OBLIGATOIRES)} phrases obligatoires, "
          f"{len(INTERDITES)} formulations interdites absentes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
