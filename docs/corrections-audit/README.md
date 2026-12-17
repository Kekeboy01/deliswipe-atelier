# Corrections audit recettes — 17 décembre 2026

Demandé par Jérémy : « Ok corrige moi tout cela », puis « Oui ajoute les # en fonction des maladie un plat peux correspondre a plusieurs maladie ».

## Corrigé dans cette PR (fichiers accessibles)
- `data/ingredients.json` : 448/448 avec `al`, germes de soja→soja, pignons de pin→fruits_a_coque, levure maltée→gluten, lait végétal `al_inconnu`, 146 ingrédients avec `al_possibles`+`al_a_verifier` (transformés : bouillons, charcuteries, sauces, sulfites/céleri/moutarde possibles), vocabulaire 14 allergènes EU avec `lupin`, nutrition complétée approchée haricots rouges/maïs/salade. Schéma additif : `al` certain, `al_possibles` plausible non affirmé, `al_inconnu` distinct de `al:[]`. Fail-closed : profil strict exclut certain OU possible OU inconnu.
- `data/substitutions.json` : 27 options avec allergènes/garde-fous, `refiltrer:true`.
- `data/prix.json` : 45 `prix_inconnus`, affichage « prix inconnu », jamais 0 € silencieux, aucun prix inventé.
- `data/tout-fait.json` : règle vérifie l'étiquette + delta allergènes par produit (pâte brisée lait possible).
- `tools/verifier_catalogue.py` étendu : al obligatoire/codes UE14/lupin, tags santé faux = erreur, diabète, méta, quantités absurdes, prix absent, photos slug 70, comptages par maladie, multi-maladies.
- `tools/corriger_catalogue.py` nouveau : dry-run par défaut, `--apply --out copie` refuse l'original, jamais suppression/déplacement/réordonnancement, nutrition/tags recalculés, `méta.sante`, rapport classé par numéro.
- Échantillon 30 recettes corrigé en docs (nutrition 24/30, vegetarien saumon retiré 5, leger recalculé, quantités signalées, vérificateur 0 erreur après correction sur copies).
- Photos : liste action OVH classée absente/générique/incohérente/douteuse, procédure export slugs `photos_plats`, aucune photo inventée.
- Petit-déjeuner : 32 ajouts proposés statut propose, contrôle doublon titres, à intégrer seulement après contrôle catalogue complet par Claude.

## Tags maladies multi-tags
Un plat peut porter plusieurs tags : diabete, prediabete, sans-gluten, coeliaque (distinct, plus strict), sans-lactose, grossesse, hta, cholesterol, reflux, crohn, rch, sii, goutte, ulcere, dyspepsie, endometriose encadrée, vegetarien, vegan, leger. Émis seulement si critères stricts ingrédients/nutrition/allergènes vérifiés ; inconnu/possible/placeholder = pas de tag. Aucune promesse médicale. Diabète : glucides/portion par type + sucrants/jus/édulcorants exclus. HTA/cholestérol stricts limités par sel/saturés absents des données : pas de tag si donnée manquante. Endométriose : preuve limitée affichée, pas de promesse anti-inflammatoire. « Vérifié » à renommer « sourcé, non relu médicalement » côté app (doc santé, js compactés intouchés).

## Non corrigé ici, pourquoi
- `data/recettes.json` (13,3 Mo) et `recettes-allege.json` (7 Mo) refusés trop gros par le connecteur Muse : catalogue complet non relu, non modifié. Claude lance `tools/corriger_catalogue.py` en dry-run puis `--apply --out copie`, vérificateur, rapport par numéro, avant toute intégration. Numéro=position préservé par assertion.
- `js/health.js` et `js/health-templates.js` compactés (0 saut de ligne) : intouchés selon LISEZ-MOI. `doc-sante-pour-claude.md` donne identifiants exacts : fail-closed app, cœliaque depuis `al`, diabète seuils, grossesse exclusion stricte, appliquer tout ou afficher non appliqué, substitutions refiltrées.
- Photos OVH non accessibles ici : export à faire par Claude, recherche photo par Jérémy ensuite.
- Ajouts petit-déjeuner non appendus au catalogue complet inaccessible : proposition contrôlée titres seulement.

Rien en production sans feu vert Jérémy après tests Claude. Avertissement allergènes non affaibli : vérification des étiquettes par l'utilisateur prime.
