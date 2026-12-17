# Architecture aliment source de vérité — réflexion Jérémy 17 décembre 2026

« Plutôt que par chaque plat tel allergène, faire tableur par aliment, tout ce qui correspond à l'aliment, tous allergènes etc, reconstruction moteur tout s'additionne. Allergènes ne peuvent jamais se retirer, ils peuvent s'additionner. »

## Principe
- Table ingrédient = source unique de vérité : allergènes certains `al`, possibles `al_possibles`, inconnu `al_inconnu`, nutrition, prix, substitutions, maladies/contre-indications par aliment.
- Recette : allergènes = union (addition) des ingrédients + composants + sauces + tout-fait + substitutions appliquées. Jamais de soustraction manuelle au niveau plat, jamais de tag allergène/santé saisi à la main sur la recette.
- Seule façon de faire disparaître un allergène : remplacer ou retirer l'ingrédient, puis recalculer la recette depuis zéro (union des ingrédients restants). Retrait de toute la recette : ingrédients, étapes, courses, nutrition, prix, allergènes, tags maladies.
- Inconnu = fail-closed : ingrédient inconnu/possible/placeholder => pas de tag santé, exclu des profils stricts, affiché « à vérifier », étiquette utilisateur prime.
- Tags maladies multi-tags dérivés : un plat peut correspondre à plusieurs maladies, tags calculés depuis union ingrédients + nutrition/portion + règles maladie, jamais manuels. Pas de promesse médicale.

## Schéma ingrédient proposé
```json
{
  "nom": "germes de soja",
  "al": ["soja"],
  "al_possibles": [],
  "al_a_verifier": false,
  "al_inconnu": false,
  "n": [30, 3, 5, 0.5],
  "nutrition_complete": {"sel": null, "fibres": null, "sucres": null, "satures": null},
  "prix": {"k": null, "prix_inconnu": true},
  "substitutions": [],
  "maladies": {"diabete": "a_eviter|limiter|neutre|inconnu", "grossesse": "strict|limiter|neutre|inconnu"}
}
```
Null = inconnu, jamais 0. Sel/fibres/sucres/saturés absents => pas de tag strict HTA/cholestérol/diabète fin.

## Moteur reconstruction
1. Résoudre chaque ingrédient recette -> ligne table aliment, composants/sauces décomposés, tout-fait delta allergènes ajouté.
2. Union allergènes certains, union possibles, inconnu si un seul inconnu.
3. Nutrition/prix = somme quantités, prix inconnu propagé, jamais 0 silencieux.
4. Tags maladies = règles sur union + nutrition/portion + type plat, multi-tags, comptages par maladie, liste multi-maladies.
5. Remplacement/retrait : recalcul complet depuis zéro, annulation possible, avertissement ingrédient central.
6. Vérificateur : tag santé manuel incohérent = erreur, al manquant = erreur, inconnu tagué = erreur, slug photo, méta, quantités.

## Migration Claude
- Étape 1 : cette PR, data corrigées + scripts dry-run, rapport catalogue complet par numéro.
- Étape 2 : app lit `al_possibles/al_inconnu`, profils stricts fail-closed, cœliaque généré depuis table, diabète seuils, grossesse strict, appliquer tout ou afficher non appliqué.
- Étape 3 : supprimer tags santé manuels plats, génération à l'affichage ou cache recalculé versionné, tests union/remplacement/retrait/inconnu/multi-tags.
- Étape 4 : compléter nutrition sel/fibres/sucres/saturés sourcée Ciqual, prix 45, photos OVH, ajouts familles sous 150 après recomptage.

Tests obligatoires : union additionne, jamais soustraction, remplacement recalcule, inconnu bloque tag, possible bloque strict, multi-maladies, diabète seuils, grossesse alcool, prix inconnu propagé, numéro recette inchangé.
