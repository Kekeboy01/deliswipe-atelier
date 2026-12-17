#!/usr/bin/env python3
"""Vérificateur du catalogue data/recettes.json (garde-fou de la relecture en masse).

Usage (Windows : « py » à la place de « python3 ») :
  python3 tools/verifier_catalogue.py
  python3 tools/verifier_catalogue.py --reference sauvegarde.json
  python3 tools/verifier_catalogue.py --git origin/main --rapport rapport.md --json rapport.json

Options :
  --catalogue CHEMIN    catalogue à vérifier (défaut : data/recettes.json)
  --ingredients CHEMIN  table nutrition (défaut : data/ingredients.json)
  --reference CHEMIN    ancien catalogue à comparer (lignes, numéros)
  --git REF             prend l'ancien catalogue dans git (ex. origin/main, HEAD~1)
  --rapport CHEMIN      écrit un rapport lisible en Markdown
  --json CHEMIN         écrit toutes les remarques en JSON (pour les fils de relecture)

Code de sortie : 0 si aucune ERREUR (les avertissements ne bloquent pas), 1 sinon,
2 si un fichier est illisible.

Règles bloquantes (ERREUR) :
  - le catalogue est un tableau de lignes de 12 champs, la 12e est un objet (méta) ;
  - le nombre de lignes ne baisse jamais par rapport à la référence ;
  - chaque numéro reste à sa place : une recette ne change pas de ligne
    (retirer une recette = la mettre en quarantaine, jamais supprimer la ligne) ;
  - recettes actives : champs requis présents et bien typés ;
  - recettes actives : chaque ingrédient est connu de ingredients.json, avec une unité convertible ;
  - recettes actives : la nutrition enregistrée correspond au calcul de l'app ;
  - recettes actives : pas deux fois le même titre (casse, accents et ponctuation ignorés) ;
  - recettes actives : chaque sauce citée dans méta.sauces existe et est active.

Avertissements (à relire, ne bloquent pas) : kcal ou temps hors des bornes habituelles,
« portions » différent de 4 sans « entier », étapes très courtes, mêmes ingrédients
qu'une autre recette active, recette sortie de quarantaine.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import unicodedata
from collections import defaultdict

CHEMIN_CATALOGUE = "data/recettes.json"
CHEMIN_INGREDIENTS = "data/ingredients.json"
CHEMIN_SUBSTITUTIONS = "data/substitutions.json"

NB_CHAMPS = 12
# Tolérance nutrition : on accepte l'écart d'arrondi, pas une erreur de calcul.
TOL_KCAL = (15, 0.08)   # 15 kcal ou 8 %, le plus grand des deux
TOL_MACRO = (3, 0.15)   # 3 g ou 15 %
KCAL_MIN, KCAL_MAX = 60, 1100        # par portion, plats seulement
TEMPS_MIN, TEMPS_MAX = 3, 300        # minutes
TYPES_SANS_BORNES_KCAL = {"sauce", "brique", "base", "accompagnement", "dessert", "entree", "boisson"}
NOMS_NUTRITION = ("kcal", "protéines", "glucides", "lipides")


def normaliser(texte):
    t = unicodedata.normalize("NFD", str(texte).lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = t.replace("œ", "oe").replace("æ", "ae")
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def est_nombre(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def meta_de(ligne):
    if isinstance(ligne, list) and len(ligne) == NB_CHAMPS and isinstance(ligne[11], dict):
        return ligne[11]
    return {}


def ligne_valide(ligne):
    return isinstance(ligne, list) and len(ligne) == NB_CHAMPS and isinstance(ligne[11], dict)


def est_active(ligne):
    return not meta_de(ligne).get("quarantaine")


def titre_de(ligne):
    if isinstance(ligne, list) and len(ligne) > 1 and isinstance(ligne[1], str):
        return ligne[1]
    return ""


class Rapport:
    def __init__(self):
        self.remarques = []  # dicts : niveau, regle, numero, titre, message

    def ajouter(self, niveau, regle, message, numero=None, titre=""):
        self.remarques.append({"niveau": niveau, "regle": regle, "numero": numero,
                               "titre": titre, "message": message})

    def erreur(self, regle, message, numero=None, titre=""):
        self.ajouter("ERREUR", regle, message, numero, titre)

    def avert(self, regle, message, numero=None, titre=""):
        self.ajouter("AVERTISSEMENT", regle, message, numero, titre)

    def nb(self, niveau):
        return sum(1 for r in self.remarques if r["niveau"] == niveau)


# ───────────────────────── calcul nutrition (mêmes règles que nutri() dans js/app.js) ──

def lire_ingredients(texte):
    """Renvoie (liste de (nom, qte, unite, drapeau), liste de problèmes de format)."""
    liste, problemes = [], []
    for morceau in str(texte).split("|"):
        if not morceau:
            continue
        a = morceau.split(";")
        if len(a) != 4:
            problemes.append(f"ingrédient mal formé « {morceau} » (attendu nom;quantité;unité;E|F)")
            continue
        nom, qte, unite, drapeau = a
        try:
            q = float(qte)
        except ValueError:
            problemes.append(f"quantité illisible « {qte} » pour « {nom} »")
            continue
        if q <= 0:
            problemes.append(f"quantité nulle ou négative pour « {nom} »")
        if drapeau not in ("E", "F"):
            problemes.append(f"drapeau « {drapeau} » pour « {nom} » (attendu E ou F)")
        liste.append((nom, q, unite, drapeau))
    return liste, problemes


def calculer_nutrition(ligne, table):
    """Nutrition par portion telle que l'app l'affiche, ou (None, problèmes)."""
    m = meta_de(ligne)
    liste, problemes = lire_ingredients(ligne[4])
    total = [0.0] * 4
    for nom, q, unite, _ in liste:
        e = table.get(nom)
        if not e or not e.get("n"):
            problemes.append(f"ingrédient inconnu « {nom} » (absent de ingredients.json)")
            continue
        if unite in ("g", "ml"):
            g = q
        else:
            poids = (e.get("u") or {}).get(unite)
            if poids is None:
                problemes.append(f"unité « {unite} » inconnue pour « {nom} »")
                continue
            g = q * poids
        for i in range(4):
            total[i] += e["n"][i] * g / 100
    if problemes or not liste:
        if not liste:
            problemes.append("aucun ingrédient")
        return None, problemes
    # L'app : recette « entier » = quantités fixes divisées par méta.portions ;
    # sinon quantités prévues pour 4, ramenées à 1 portion.
    diviseur = (float(m.get("portions") or 4)) if m.get("entier") else 4.0
    return [round(t / diviseur) for t in total], []


def hors_tolerance(attendu, enregistre, tol):
    absolu, relatif = tol
    return abs(attendu - enregistre) > max(absolu, relatif * abs(attendu))


# ───────────────────────── règles ─────────────────────────

def verifier_structure(cat, rap):
    if not isinstance(cat, list):
        rap.erreur("structure", "le catalogue n'est pas un tableau JSON")
        return False
    for i, ligne in enumerate(cat):
        if not isinstance(ligne, list) or len(ligne) != NB_CHAMPS:
            n = len(ligne) if isinstance(ligne, list) else type(ligne).__name__
            rap.erreur("structure", f"la ligne doit être une liste de {NB_CHAMPS} champs (trouvé : {n})",
                       i, titre_de(ligne))
        elif not isinstance(ligne[11], dict):
            rap.erreur("structure", "le 12e champ (méta) doit être un objet", i, titre_de(ligne))
    return True


def verifier_champs(i, ligne, rap):
    t = ligne[1] if isinstance(ligne[1], str) else ""
    m = ligne[11]
    ok = True

    def manque(msg):
        nonlocal ok
        ok = False
        rap.erreur("champs", msg, i, t)

    if not isinstance(ligne[0], str) or not ligne[0].strip():
        manque("emoji (champ 0) vide")
    if not isinstance(ligne[1], str) or not ligne[1].strip():
        manque("titre (champ 1) vide")
    elif ligne[1] != ligne[1].strip() or "  " in ligne[1]:
        rap.avert("champs", "titre avec espaces en trop", i, t)
    if not est_nombre(ligne[2]) or ligne[2] <= 0:
        manque(f"temps (champ 2) invalide : {ligne[2]!r}")
    elif not TEMPS_MIN <= ligne[2] <= TEMPS_MAX:
        rap.avert("bornes", f"temps inhabituel : {ligne[2]} min", i, t)
    if not isinstance(ligne[3], str) or not ligne[3].strip():
        manque("tags (champ 3) vides")
    if not isinstance(ligne[4], str) or not ligne[4].strip():
        manque("ingrédients (champ 4) vides")
    etapes_meta = m.get("steps")
    if etapes_meta is not None:
        if not isinstance(etapes_meta, list) or not etapes_meta or not all(
                isinstance(s, dict) and str(s.get("text", "")).strip() for s in etapes_meta):
            manque("méta.steps vide ou mal formé (chaque étape : {text, timer})")
    if not isinstance(ligne[5], str) or not ligne[5].strip():
        if not etapes_meta:
            manque("étapes (champ 5) vides et pas de méta.steps")
    elif len(ligne[5]) < 60 and not etapes_meta:
        rap.avert("etapes", f"étapes très courtes ({len(ligne[5])} caractères)", i, t)
    if not isinstance(ligne[6], str):
        manque(f"champ 6 doit être un texte (trouvé {type(ligne[6]).__name__})")
    for k, nom in zip(range(7, 11), NOMS_NUTRITION):
        if not est_nombre(ligne[k]) or ligne[k] < 0:
            manque(f"{nom} (champ {k}) invalide : {ligne[k]!r}")
    if "portions" in m and (not est_nombre(m["portions"]) or m["portions"] <= 0):
        manque(f"méta.portions invalide : {m['portions']!r}")
    return ok


def verifier_nutrition(i, ligne, table, rap, champs_ok):
    t = ligne[1]
    calc, problemes = calculer_nutrition(ligne, table)
    for p in problemes:
        rap.erreur("ingredients", p, i, t)
    if calc is None or not champs_ok:
        return
    m = ligne[11]
    ecarts = []
    for k, nom in enumerate(NOMS_NUTRITION):
        tol = TOL_KCAL if k == 0 else TOL_MACRO
        if hors_tolerance(calc[k], ligne[7 + k], tol):
            ecarts.append(f"{nom} {ligne[7 + k]} enregistré, {calc[k]} calculé")
    if ecarts:
        cause = ""
        if not m.get("entier") and m.get("portions") not in (None, 4):
            cause = (f" — méta.portions vaut {m['portions']} sans « entier » : l'app lit les"
                     f" quantités comme pour 4 personnes")
        rap.erreur("nutrition", "nutrition incohérente avec ingredients.json : "
                   + " ; ".join(ecarts) + cause, i, t)
    elif not m.get("entier") and m.get("portions") not in (None, 4):
        rap.avert("portions", f"méta.portions vaut {m['portions']} sans « entier » : l'app lit"
                  " les quantités comme pour 4 personnes", i, t)
    typ = m.get("type")
    tags = set(str(ligne[3]).split(","))
    if typ not in TYPES_SANS_BORNES_KCAL and not tags & TYPES_SANS_BORNES_KCAL:
        if not KCAL_MIN <= calc[0] <= KCAL_MAX:
            rap.avert("bornes", f"{calc[0]} kcal par portion, inhabituel pour un plat", i, t)


def verifier_actives(cat, table, rap, groupe_de=None):
    groupe_de = groupe_de or {}
    titres = defaultdict(list)
    signatures = defaultdict(list)
    titres_actifs = set()
    for i, ligne in enumerate(cat):
        if not ligne_valide(ligne) or not est_active(ligne):
            continue
        champs_ok = verifier_champs(i, ligne, rap)
        if isinstance(ligne[4], str) and ligne[4].strip():
            verifier_nutrition(i, ligne, table, rap, champs_ok)
            liste, _ = lire_ingredients(ligne[4])
            if not ligne[11].get("variante_de"):
                signatures[frozenset(n for n, *_ in liste)].append(i)
        if isinstance(ligne[1], str) and ligne[1].strip():
            titres[normaliser(ligne[1])].append(i)
            titres_actifs.add(ligne[1])
    for nums in titres.values():
        if len(nums) > 1:
            for i in nums:
                autres = ", ".join(f"n° {j}" for j in nums if j != i)
                rap.erreur("doublon", f"même titre qu'une autre recette active ({autres})", i, cat[i][1])
    for nums in signatures.values():
        # deux composants du même groupe de substitution (ex. potatoes au four / au air fryer) : voulu
        if len({groupe_de.get(cat[i][1]) for i in nums}) == 1 and groupe_de.get(cat[nums[0]][1]):
            continue
        if len(nums) > 1:
            for i in nums:
                autres = ", ".join(f"n° {j}" for j in nums if j != i)
                rap.avert("quasi-doublon", f"mêmes ingrédients que {autres}", i, cat[i][1])
    for i, ligne in enumerate(cat):
        m = meta_de(ligne)
        if not ligne_valide(ligne) or not est_active(ligne):
            continue
        sauces = m.get("sauces") or []
        if not isinstance(sauces, list):
            rap.erreur("sauces", "méta.sauces doit être une liste de titres", i, ligne[1])
            continue
        for s in sauces:
            if s not in titres_actifs:
                rap.erreur("sauces", f"sauce « {s} » introuvable parmi les recettes actives", i, ligne[1])


def verifier_quarantaine(cat, rap):
    for i, ligne in enumerate(cat):
        m = meta_de(ligne)
        if ligne_valide(ligne) and not est_active(ligne) and not titre_de(ligne).strip():
            rap.avert("quarantaine", "recette en quarantaine sans titre", i)


def comparer_reference(cat, ref, rap):
    """Lignes jamais supprimées, numéros jamais décalés. Renvoie un résumé des changements."""
    resume = {"reference": len(ref), "actuel": len(cat), "ajoutees": max(0, len(cat) - len(ref)),
              "titres_changes": 0, "mises_en_quarantaine": 0, "sorties_de_quarantaine": 0,
              "modifiees": 0}
    if len(cat) < len(ref):
        rap.erreur("lignes", f"le catalogue a perdu {len(ref) - len(cat)} ligne(s) : {len(ref)} avant,"
                   f" {len(cat)} maintenant. Ne jamais supprimer une ligne : mettre la recette en"
                   " quarantaine (méta.quarantaine).")
    places = defaultdict(set)
    for j, ligne in enumerate(ref):
        places[normaliser(titre_de(ligne))].add(j)
    deplacees = []
    for i in range(min(len(cat), len(ref))):
        a, n = ref[i], cat[i]
        if a != n:
            resume["modifiees"] += 1
        ta, tn = normaliser(titre_de(a)), normaliser(titre_de(n))
        if ta != tn:
            resume["titres_changes"] += 1
            ailleurs = [j for j in places.get(tn, ()) if j != i and (
                j >= len(cat) or normaliser(titre_de(cat[j])) != normaliser(titre_de(ref[j])))]
            if ailleurs:
                deplacees.append((i, ailleurs[0]))
        if est_active(a) and not est_active(n):
            resume["mises_en_quarantaine"] += 1
        if not est_active(a) and est_active(n):
            resume["sorties_de_quarantaine"] += 1
            rap.avert("quarantaine", "recette sortie de quarantaine : vérifier que c'est voulu", i, titre_de(n))
    for i, j in deplacees:
        rap.erreur("numeros", f"cette recette était au n° {j} : les numéros ont été décalés"
                   " (ligne supprimée ou insérée au milieu ?)", i, titre_de(cat[i]))
    resume["deplacees"] = len(deplacees)
    return resume


# ───────────────────────── entrée / sortie ─────────────────────────

def charger_json(chemin, quoi):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        print(f"Impossible de lire {quoi} ({chemin}) : {e}", file=sys.stderr)
        sys.exit(2)


def charger_git(ref, chemin):
    try:
        sortie = subprocess.run(["git", "show", f"{ref}:{chemin}"], capture_output=True, check=True)
    except (OSError, subprocess.CalledProcessError) as e:
        msg = e.stderr.decode("utf-8", "replace").strip() if hasattr(e, "stderr") and e.stderr else e
        print(f"Impossible de lire {chemin} dans git ({ref}) : {msg}", file=sys.stderr)
        sys.exit(2)
    return json.loads(sortie.stdout.decode("utf-8"))


def ecrire_markdown(chemin, rap, stats, resume):
    lignes = ["# Vérification du catalogue", ""]
    lignes.append(f"- Lignes : {stats['lignes']} ({stats['actives']} actives, {stats['quarantaine']} en quarantaine)")
    if resume:
        lignes.append(f"- Référence : {resume['reference']} lignes ; {resume['ajoutees']} ajoutée(s),"
                      f" {resume['modifiees']} modifiée(s), {resume['titres_changes']} titre(s) changé(s),"
                      f" {resume['mises_en_quarantaine']} mise(s) en quarantaine,"
                      f" {resume['sorties_de_quarantaine']} sortie(s) de quarantaine")
    lignes.append(f"- **{rap.nb('ERREUR')} erreur(s)**, {rap.nb('AVERTISSEMENT')} avertissement(s)")
    for niveau, titre in (("ERREUR", "Erreurs (bloquantes)"), ("AVERTISSEMENT", "Avertissements (à relire)")):
        liste = [r for r in rap.remarques if r["niveau"] == niveau]
        if not liste:
            continue
        lignes += ["", f"## {titre}", "", "| N° | Recette | Règle | Détail |", "|---|---|---|---|"]
        for r in liste:
            num = "" if r["numero"] is None else r["numero"]
            det = r["message"].replace("|", "\\|")
            lignes.append(f"| {num} | {r['titre'].replace('|', '/')} | {r['regle']} | {det} |")
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("\n".join(lignes) + "\n")


def verifier_substitutions(cat, subs, rap):
    """Table de substitution (data/substitutions.json) et plats types (méta.plat_type)."""
    groupes = (subs or {}).get("groupes") or {}
    actives = {l[1] for l in cat if ligne_valide(l) and est_active(l)}
    for nom, g in groupes.items():
        opts = g.get("options") or []
        if not opts:
            rap.erreur("substitutions", f"groupe « {nom} » sans option")
        for o in opts:
            if o.get("titre") not in actives:
                rap.erreur("substitutions", f"groupe « {nom} » : composant « {o.get('titre')} » introuvable parmi les recettes actives")
            if not isinstance(o.get("equip", []), list):
                rap.erreur("substitutions", f"groupe « {nom} » : « equip » doit être une liste ({o.get('titre')})")
    for i, ligne in enumerate(cat):
        if not ligne_valide(ligne) or not est_active(ligne):
            continue
        pt = meta_de(ligne).get("plat_type")
        if pt is None:
            continue
        places = pt.get("places") if isinstance(pt, dict) else None
        if not places:
            rap.erreur("substitutions", "méta.plat_type sans places", i, ligne[1])
            continue
        roles = {p.get("role") for p in places}
        for p in places:
            if "fixe" in p:  # 7.36.0 : composant unique (plats types automatiques)
                if p.get("fixe") not in actives:
                    rap.erreur("substitutions", f"place « {p.get('role')} » : composant « {p.get('fixe')} » introuvable parmi les recettes actives", i, ligne[1])
                continue
            if p.get("groupe") not in groupes:
                rap.erreur("substitutions", f"place « {p.get('role')} » : groupe « {p.get('groupe')} » absent de substitutions.json", i, ligne[1])
            elif "classique" in p and p["classique"] not in {o.get("titre") for o in groupes[p["groupe"]].get("options") or []}:
                rap.erreur("substitutions", f"place « {p.get('role')} » : « {p['classique']} » absent du groupe « {p['groupe']} »", i, ligne[1])
        for champ in ("titre", "service"):
            for r in re.findall(r"\{(\w+)\}", str(pt.get(champ, ""))):
                if r not in roles:
                    rap.erreur("substitutions", f"plat_type.{champ} cite « {{{r}}} », qui n'est pas une place", i, ligne[1])


def verifier(cat, table, ref=None, subs=None):
    rap = Rapport()
    resume = None
    if verifier_structure(cat, rap):
        groupe_de = {o.get("titre"): nom for nom, g in ((subs or {}).get("groupes") or {}).items() for o in g.get("options") or []}
        verifier_actives(cat, table, rap, groupe_de)
        if subs is not None:
            verifier_substitutions(cat, subs, rap)
        verifier_quarantaine(cat, rap)
        if ref is not None:
            resume = comparer_reference(cat, ref, rap)
    return rap, resume


def main(argv=None):
    for flux in (sys.stdout, sys.stderr):
        if hasattr(flux, "reconfigure"):
            flux.reconfigure(encoding="utf-8", errors="replace")
    p = argparse.ArgumentParser(description="Vérifie data/recettes.json.")
    p.add_argument("--catalogue", default=CHEMIN_CATALOGUE)
    p.add_argument("--ingredients", default=CHEMIN_INGREDIENTS)
    p.add_argument("--substitutions", default=None,
                   help="table de substitution (défaut : data/substitutions.json à côté du catalogue, si elle existe)")
    g = p.add_mutually_exclusive_group()
    g.add_argument("--reference")
    g.add_argument("--git")
    p.add_argument("--rapport")
    p.add_argument("--json")
    p.add_argument("--max", type=int, default=40, help="remarques affichées par niveau (défaut 40)")
    a = p.parse_args(argv)

    cat = charger_json(a.catalogue, "le catalogue")
    table = charger_json(a.ingredients, "la table des ingrédients")
    table = table.get("ingredients", table) if isinstance(table, dict) else {}
    ref = None
    if a.reference:
        ref = charger_json(a.reference, "la référence")
    elif a.git:
        ref = charger_git(a.git, CHEMIN_CATALOGUE if a.catalogue == CHEMIN_CATALOGUE else a.catalogue)
    if ref is not None and not isinstance(ref, list):
        print("La référence n'est pas un tableau JSON.", file=sys.stderr)
        return 2

    chemin_subs = a.substitutions or os.path.join(os.path.dirname(os.path.abspath(a.catalogue)), "substitutions.json")
    subs = charger_json(chemin_subs, "la table de substitution") if os.path.exists(chemin_subs) else None
    rap, resume = verifier(cat, table, ref, subs)
    lignes = cat if isinstance(cat, list) else []
    actives = sum(1 for l in lignes if ligne_valide(l) and est_active(l))
    stats = {"lignes": len(lignes), "actives": actives, "quarantaine": len(lignes) - actives}

    print(f"Catalogue : {stats['lignes']} lignes ({stats['actives']} actives, {stats['quarantaine']} en quarantaine)")
    if resume:
        print(f"Référence : {resume['reference']} lignes → {resume['ajoutees']} ajoutée(s), "
              f"{resume['modifiees']} modifiée(s), {resume['titres_changes']} titre(s) changé(s), "
              f"{resume['mises_en_quarantaine']} mise(s) en quarantaine")
    else:
        print("Pas de référence : le contrôle « lignes et numéros » n'a pas été fait (--reference ou --git).")
    for niveau in ("ERREUR", "AVERTISSEMENT"):
        liste = [r for r in rap.remarques if r["niveau"] == niveau]
        for r in liste[:a.max]:
            num = "" if r["numero"] is None else f"n° {r['numero']} "
            tit = f"« {r['titre']} » " if r["titre"] else ""
            print(f"{niveau} [{r['regle']}] {num}{tit}: {r['message']}")
        if len(liste) > a.max:
            print(f"… et {len(liste) - a.max} autre(s) {niveau.lower()}(s) (voir --rapport).")
    print(f"Bilan : {rap.nb('ERREUR')} erreur(s), {rap.nb('AVERTISSEMENT')} avertissement(s).")

    if a.rapport:
        ecrire_markdown(a.rapport, rap, stats, resume)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump({"stats": stats, "reference": resume, "remarques": rap.remarques},
                      f, ensure_ascii=False, indent=1)
    return 1 if rap.nb("ERREUR") else 0


if __name__ == "__main__":
    sys.exit(main())
