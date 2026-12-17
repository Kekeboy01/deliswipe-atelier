# Partie santé / vérificateur — corrections audit 17/12/2026

Travail local uniquement, rien poussé, scripts compactés `js/health.js` et
`js/health-templates.js` **non modifiés** (1 ligne, intouchés selon le
LISEZ-MOI atelier) : les corrections JS sont documentées pour Claude dans
`doc-sante-pour-claude.md`, avec identifiants exacts.

## Livrables

- `tools/corriger_catalogue.py` — dry-run par défaut ; `--apply --out copie`
  (refuse l'original) ; nutrition recalculée, tags régime + santé
  **multi-tags** recalculés fail-closed (vegetarien, vegan, leger, diabete,
  prediabete, sans-gluten, coeliaque distinct, sans-lactose, grossesse,
  hta, cholesterol, reflux, crohn, rch, sii, goutte, ulcere, dyspepsie,
  endometriose encadrée), `méta.sante`, prix inconnu signalé, copie
  ingrédients corrigée proposée (`--ingredients-out`), rapport classé par
  numéro + comptages par maladie + multi-maladies. Jamais de
  suppression/déplacement/réordonnancement ; quarantaine seulement si
  `--quarantaine-placeholder`.
- `tools/verifier_catalogue.py` — vérificateur étendu autonome : base
  d'origine + `al` obligatoire/inconnu/possibles, tags santé validés
  (faux = erreur), diabète seuils/sucrants, méta source/type/statut,
  quantités absurdes, prix absent, photos slug 70 car. (+ `--photos-index`),
  comptages par maladie, multi-maladies, `--strict-tags`.
- `doc-sante-pour-claude.md` — règles/seuils des tags, fail-closed,
  cœliaque depuis `al`, diabète, grossesse/alcool strict, bug « Appliquer
  d'un coup » (AVOID sans fréquence ignorés, vérifié par simulation),
  endométriose preuve limitée, « vérifié » → « sourcé, non relu
  médicalement », substitutions refiltrées, décisions à valider.
- `tests/test_sante.py` — 19 tests unitaires.
- `rapports-test/` — rapports avant/après sur les 30 recettes-app et copies
  corrigées de démonstration.

## Validation (échantillon recettes-app 30 + ingredients 448)

- `python3 -m py_compile` : OK (2 scripts + tests). Tests : 19/19 OK.
- Vérificateur avant : 47 erreurs (19 nutrition, 11 tags faux = 5 vegetarien
  saumon + 6 leger, 17 allergènes table), 156 avertissements.
- Corriger dry-run : nutrition recalculée 24, tags faux retirés 5 + 6,
  comptages par maladie (diabete 22/30, grossesse 25/30, hta 0/30,
  sii 0/30, endometriose 9/30…), 30 recettes multi-maladies (≥ 3 tags santé).
- Après `--apply` sur copies : vérificateur 0 erreur, numéros/titres
  inchangés, 112 avertissements restants (méta, prix, quantités).
- Garde-fous testés : `--apply` sans `--out` refusé, `--out` = entrée refusé.

## À faire par Claude sur le catalogue complet

Voir l'ordre d'exécution et les décisions à valider dans
`doc-sante-pour-claude.md` (§2 et §12). Rien en production sans feu vert de
Jérémy.
