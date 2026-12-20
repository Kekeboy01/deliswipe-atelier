"""Rapport de triage des mauvais candidats qui restent en confirmation.

Ce rapport ne requalifie aucune paire du jeu de référence. Depuis les
decisions par famille du 2026-12-20, il expose les confirmations explicites
voulues (fromages, legumes croquants/feuilles, cas particuliers), sans
modifier les scores, les labels bons/mauvais, ni les decisions du moteur.
Usage: python tools/rapport_relecture_confirmations.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import similarite_texture as st
from pr14_substitution_adapter import normalize_ingredient_key


def collecter_confirmations():
    jeu = json.loads(
        (ROOT / "data" / "jeu-essai-substitutions.json").read_text(encoding="utf-8")
    )
    lignes = []
    for entree in jeu["entrees"]:
        source = entree["ingredient"]
        for item in entree["mauvais"]:
            candidat = item["remplacant"]
            cle_source = normalize_ingredient_key(source)
            cle_candidat = normalize_ingredient_key(candidat)
            decision = st.evaluer_substitution(cle_source, cle_candidat, {})
            if decision.get("statut") != "confirmation_requise":
                continue
            lignes.append({
                "source": source,
                "candidat": candidat,
                "score_brut": decision.get("score"),
                "fonction_source": decision.get("fonction_source", "inconnue"),
                "fonction_candidat": decision.get("fonction_candidat", "inconnue"),
                "motif_moteur": decision.get("motif", "non_documente"),
                "raison_historique": item.get("raison", ""),
            })
    return sorted(lignes, key=lambda x: (x["source"].casefold(), x["candidat"].casefold()))


def _cellule(value):
    return str(value or "").replace("|", "\\|").replace("\n", " ").strip()


def rendre_markdown(lignes):
    lignes_md = [
        "# Confirmations voulues — mauvais candidats en confirmation explicite",
        "",
        f"**Total en confirmation explicite : {len(lignes)} paire(s).**",
        "",
        "Ces paires sont étiquetées « mauvais » dans le jeu de référence, "
        "mais les décisions par famille du 2026-12-20 les placent en "
        "confirmation explicite. Elles ne sont ni acceptées "
        "automatiquement ni requalifiées ici.",
        "",
        "Ce ne sont plus des cas à comparer un par un : l'utilisateur "
        "doit confirmer explicitement, car le rôle, le goût, l'humidité, "
        "la cuisson ou les quantités peuvent changer.",
        "",
        "| Ingrédient remplacé | Candidat | Score texture brut | Fonction source → candidat | Motif moteur | Raison historique |",
        "|---|---|---:|---|---|---|",
    ]
    for x in lignes:
        fonction = f'{x["fonction_source"]} → {x["fonction_candidat"]}'
        lignes_md.append(
            f'| {_cellule(x["source"])} | {_cellule(x["candidat"])} | '
            f'{_cellule(x["score_brut"])} | {_cellule(fonction)} | '
            f'{_cellule(x["motif_moteur"])} | {_cellule(x["raison_historique"])} |'
        )
    lignes_md += [
        "",
        "## Règle applicable",
        "",
        "Confirmation explicite obligatoire, jamais automatique. Toute "
        "évolution vers l'automatique exige une nouvelle décision de "
        "Jérémy et du chef, puis une mise à jour du benchmark.",
        "",
        "**Aucune étiquette du JSON n'est modifiée par ce rapport.** "
        "Pas d'auto-acceptation, pas de fusion, pas de branchement production.",
    ]
    return "\n".join(lignes_md) + "\n"


def main():
    if not st.TABLE_DISPONIBLE:
        print("ERREUR: table textures absente; rapport non généré.", file=sys.stderr)
        return 2
    rapport = rendre_markdown(collecter_confirmations())
    print(rapport, end="")
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fichier:
            fichier.write(rapport)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
