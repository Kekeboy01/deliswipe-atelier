"""Audit des profils texture des ingrédients (prototype PR #14, rien branché).

Adaptation du script fourni par Jérémy au schéma réel du dépôt :
- chemin réel par défaut : ``data/table-textures-448.json`` (et non
  ``data/ingredients_448.json``) ;
- format réel : ``{"aliments": {nom: {"profil_texture": ...}}}`` — le format
  liste ``[{"key"/"name": ..., "profile"/"group": ...}]`` du script d'origine
  reste accepté ;
- profils réels composés (``fruit_juteux``, ``fromage_fondant``,
  ``conserve_tomate``...) : une famille interdite ``fruit``/``fromage``/
  ``conserve``/``liquide`` matche le profil exact OU son préfixe
  ``famille_...``, sinon les règles ne voyaient rien ;
- règle inverse ajoutée : un profil ``liquide`` sans aucun marqueur liquide
  en mot entier dans le libellé est une erreur (c'est le bug par sous-chaîne
  ``lait`` dans « laitue », ``eau`` dans « poireaux »/« pruneaux »).

Gate : code de sortie 1 si au moins une ERROR, 0 sinon. Les WARN
(collisions lexicales connues, conserve sans marqueur) sont à trier
manuellement, ils ne bloquent pas.
"""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
CHEMIN_DEFAUT = ROOT / "data" / "table-textures-448.json"


@dataclass(frozen=True)
class AuditFinding:
    severity: str  # "ERROR" | "WARN"
    rule: str
    key: str
    profile: str
    detail: str


def _normalize(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", str(text).lower().strip())
    without_accents = "".join(
        ch for ch in decomposed if unicodedata.category(ch) != "Mn"
    )
    return re.sub(r"\s+", " ", without_accents)


def _famille_interdite(profile: str, interdites: set[str]) -> bool:
    """Profil composé : ``fruit`` interdit aussi ``fruit_juteux``."""
    return any(
        profile == famille or profile.startswith(famille + "_")
        for famille in interdites
    )


# Règles lexicales simples (mots-clés -> familles de profils interdites).
# Les motifs sont cherchés sur le libellé normalisé (sans accents).
FORBIDDEN_PROFILE_RULES: list[tuple[str, tuple[str, ...], set[str], str]] = [
    (
        "feuille_ou_poireau_en_liquide",
        (r"\bpoireau(x)?\b", r"\blaitue(s)?\b", r"\bendive(s)?\b", r"\bsalade(s)?\b"),
        {"liquide", "boisson"},
        "Un légume-feuille ou poireau ne doit pas être classé en liquide/boisson.",
    ),
    (
        "tubercules_en_fruit",
        (
            r"\bpomme(s)? de terre\b",
            r"\bpatate(s)? douce(s)?\b",
            r"\bcarotte(s)?\b",
            r"\bnavet(s)?\b",
        ),
        {"fruit"},
        "Un tubercule ou racine ne doit pas être classé en fruit.",
    ),
    (
        "matiere_grasse_ou_cacao_en_fromage",
        (r"\bbeurre\b", r"\bchocolat(s)?\b", r"\bcacao\b"),
        {"fromage"},
        "Beurre, chocolat ou cacao ne doivent pas être classés en fromage.",
    ),
    (
        "chocolat_en_liquide",
        (r"\bchocolat(s)?\b",),
        {"liquide", "boisson"},
        "Un chocolat en tablette ne doit pas être classé en liquide "
        "(bug sous-chaîne « lait » dans « chocolat au lait »).",
    ),
    (
        "ingredient_frais_en_conserve",
        (r"\btomate(s)?\b", r"\blaitue(s)?\b", r"\bpoireau(x)?\b"),
        {"conserve"},
        "Vérifier qu'il ne s'agit pas d'un ingrédient brut étiqueté conserve par erreur.",
    ),
]

CONSERVE_QUALIFIERS = re.compile(
    r"\b(conserve|en boite|boite|concentre\w*|coulis|pele\w*|concasse\w*|sauce)\b"
)

# Marqueurs d'un vrai liquide, en mot entier : sans eux, un profil liquide
# vient presque toujours d'une sous-chaîne (laitue, poireaux, pruneaux...).
LIQUIDE_QUALIFIERS = re.compile(
    r"\b(lait|jus|bouillon|vin|biere|cidre|champagne|vinaigre|eau|cafe|rhum)\b"
)

COLLISION_PAIRS: list[tuple[str, str, str]] = [
    (r"\bbeurre\b", r"\bcacahuete\b", "Collision lexicale beurre vs beurre de cacahuète."),
    (r"\blait\b", r"\bcoco\b", "Vérifier séparation lait animal vs lait végétal."),
]


def _entrees(rows) -> list[dict]:
    """Normalise les deux formats acceptés vers [{key, profile}]."""
    if isinstance(rows, dict) and isinstance(rows.get("aliments"), dict):
        return [
            {"key": nom, "profile": (info or {}).get("profil_texture", "")}
            for nom, info in rows["aliments"].items()
        ]
    if isinstance(rows, dict):
        return [
            {"key": nom, "profile": (info or {}).get("profil_texture", "")}
            if isinstance(info, dict)
            else {"key": nom, "profile": ""}
            for nom, info in rows.items()
        ]
    return list(rows)


def audit_ingredients(entries: Iterable[dict]) -> list[AuditFinding]:
    items = _entrees(entries)
    findings: list[AuditFinding] = []
    seen_normalized: dict[str, str] = {}

    for row in items:
        raw_key = str(row.get("key") or row.get("name") or "")
        profile = _normalize(str(row.get("profile") or row.get("group") or ""))
        norm_key = _normalize(raw_key)

        if not norm_key:
            findings.append(AuditFinding("ERROR", "empty_key", raw_key, profile, "Clé vide."))
            continue

        # 1. Doublons canoniques / collisions d'accents ou casse
        if norm_key in seen_normalized:
            findings.append(
                AuditFinding(
                    "WARN",
                    "duplicate_normalized_key",
                    raw_key,
                    profile,
                    f"Doublon normalisé avec '{seen_normalized[norm_key]}'.",
                )
            )
        else:
            seen_normalized[norm_key] = raw_key

        # 2. Profil manquant
        if not profile:
            findings.append(
                AuditFinding("ERROR", "missing_profile", raw_key, profile, "Profil absent.")
            )
            continue

        # 3. Règles d'incompatibilité profil / libellé
        for rule_name, patterns, forbidden_profiles, msg in FORBIDDEN_PROFILE_RULES:
            if _famille_interdite(profile, forbidden_profiles) and any(
                re.search(p, norm_key) for p in patterns
            ):
                # « tomates concassées » en conserve est légitime : le
                # marqueur explicite lève la règle frais/conserve.
                if rule_name == "ingredient_frais_en_conserve" and (
                    CONSERVE_QUALIFIERS.search(norm_key)
                ):
                    continue
                findings.append(AuditFinding("ERROR", rule_name, raw_key, profile, msg))

        # 4. Liquide sans marqueur liquide en mot entier (bug sous-chaîne)
        if _famille_interdite(profile, {"liquide", "boisson"}) and not (
            LIQUIDE_QUALIFIERS.search(norm_key)
        ):
            findings.append(
                AuditFinding(
                    "ERROR",
                    "liquide_sans_marqueur",
                    raw_key,
                    profile,
                    "Classé liquide sans mot liquide entier (lait, jus, bouillon, "
                    "vin, eau...) : probable bug de sous-chaîne.",
                )
            )

        # 5. Conserve sans marqueur explicite (à trier manuellement)
        if _famille_interdite(profile, {"conserve"}) and not CONSERVE_QUALIFIERS.search(
            norm_key
        ):
            findings.append(
                AuditFinding(
                    "WARN",
                    "conserve_without_marker",
                    raw_key,
                    profile,
                    "Classé conserve sans mot-clé explicite (concentré, pelées, coulis, boîte).",
                )
            )

        # 6. Collisions lexicales connues
        for pat_a, pat_b, msg in COLLISION_PAIRS:
            if re.search(pat_a, norm_key) and re.search(pat_b, norm_key):
                findings.append(
                    AuditFinding("WARN", "lexical_collision", raw_key, profile, msg)
                )

    return findings


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    table_path = Path(argv[0]) if argv else CHEMIN_DEFAUT
    rows = json.loads(table_path.read_text(encoding="utf-8"))
    findings = audit_ingredients(rows)
    total = len(_entrees(rows))

    errors = [f for f in findings if f.severity == "ERROR"]
    warns = [f for f in findings if f.severity == "WARN"]

    print(f"Table : {table_path}")
    print(f"Total entrées: {total} | ERRORS: {len(errors)} | WARNS: {len(warns)}")
    for f in errors + warns:
        print(f"[{f.severity}] {f.rule} | {f.key} (profile={f.profile}) -> {f.detail}")

    # Gate de sortie : bloque si au moins une ERROR de profil
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
