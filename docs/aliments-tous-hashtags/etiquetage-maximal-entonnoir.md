# Étiquetage maximal + entonnoir de propositions — spec

Demande Jérémy (17 déc. 2026) : « maximum étiquetage, si tu sais rajouter
rajoute, moteur entonnoir plus étiquettes mieux, aliment plusieurs catégories
plus propositions, n'hésite pas » + « mieux cibler ce que la personne veut :
envie, humeur, texture, goût, occasion, effort, enfants, budget, saison,
météo, temps, équipements, protéines, satiété, plaisir, familiarité,
nouveauté… ».

Livré : `tools/etiquetage_maximal.py` (stdlib seule) +
`tools/test_etiquetage_maximal.py` (19 tests). Rien poussé sur GitHub,
rien intégré à l'app : proposition à relire par Claude puis feu vert Jérémy.

## 1. Principe : trois couches, jamais mélangées

| Couche | Quoi | Où ça vit | Effet |
|---|---|---|---|
| **Tags objectifs/dérivés** | aliment (famille, allergènes, nutrition, prix, cuisine, texture, saison…) et recette (type, santé, budget/portion, temps, envie du plat…) | calculés depuis la table 448 + recette, chaque tag avec `{categorie, confiance: certain\|derive, preuves[]}` | décrivent, ne décident pas seuls |
| **Filtre dur santé** | allergies (3 niveaux), diabète, grossesse, coeliaque, vegan… | profil utilisateur validé | **exclut** (fail-closed) |
| **Signaux session** | envie crémeux, fatigue, météo, restes du frigo, enfants ce soir, budget serré… | session du moment, **jamais stockés sur la recette** | **scorent/classent**, n'excluent jamais |

C'est la distinction clé : « crémeux » sur une recette est un fait dérivé ;
« j'ai envie de crémeux ce soir » est un signal. Le score explique ses
points (`pourquoi: ["envie_cremeux → #cremeux (+6)", …]`) pour que Daily
puisse dire pourquoi il propose ce plat.

## 2. Garde-fous (santé fail-closed, aucun tag faux)

- Allergène certain, possible **ou traces**, composition inconnue, classe
  à vérifier, ingrédient absent de la table, nutrition inconnue ⇒ tag
  santé refusé, raison dans `refuses`. Ex. réel : lentilles corail =
  gluten/lupin en traces possibles dans la table auditée ⇒ **pas** de
  `sans_gluten`/`coeliaque`, malgré l'aliment naturellement sans gluten.
- Grossesse, règle Jérémy : cuisson non marquée ≠ refus (accordé +
  avertissement « cuire absolument à cœur ») ; refus stricts : alcool,
  cru/fumé/salaison prêt à manger, tartare/carpaccio/sushi…, cuisson
  saignante/rosée/mollet explicite, œuf cru présumé (mousse, tiramisu,
  mayonnaise maison), fromage mou non qualifié pasteurisé et non cuit à
  cœur ; à vérifier (pasteurisation…) = refus fail-closed ; thon/dorade/
  bar/lotte = à limiter, pas de hashtag.
- Diabète : aucun sucrant/édulcorant/jus sucré (à vérifier = refus),
  chocolat noir ≤ 20 g/portion, fruits secs ≤ 15 g/portion, seuils
  glucides/portion par type (plat 60, petit-déjeuner 45, collation 20,
  entrée/potage 25, dessert 35).
- **Jamais émis faute de données** (refus explicite avec raison) : HTA,
  cholestérol, reflux, Crohn, RCH, SII/FODMAP, endométriose, goutte,
  rénal, histamine (sel, saturés, fibres, purines absents de la table),
  halal, casher, bio (certification non vérifiable). Seuls `sans_porc` /
  `sans_boeuf` prudemment dérivables sont émis.
- Prix inconnu ⇒ aucun tag budget (jamais 0 €). Temps/équipements absents
  ⇒ aucun tag temps ; `sans_four` seulement si le champ `equipements`
  exhaustif est fourni (l'absence dans les étapes ne prouve rien).
- Avertissement toujours joint : allergènes = union, DeliSwipe fait
  attention mais n'est pas infaillible, vérifier les étiquettes.

## 3. Tags aliment — 162 distincts, 15 catégories, multi-appartenance

Comptages réels sur les 448 aliments (mois = décembre) :
**32,0 tags/aliment en moyenne** (min 16, max 42), **8,3 catégories/
aliment**, aucun aliment sans famille, aucune référence curatée absente
de la table (`verifier_references()` = []).

| Catégorie | Tags distincts | Exemples (comptage) |
|---|---:|---|
| allergene | 41 | `contient_X`, `possible_X`, `sans_X` × 14 allergènes (`sans_gluten` 211, `sans_lait` 255…) |
| famille | 25 | legume, fruit, legumineuse, feculent, pain_pate, fromage, viande, volaille, poisson, charcuterie, herbe_epice, sauce_condiment, algue… (multi : avocat = legume + cremeux + …) |
| sante_regime | 14 | vegetarien 367, vegan 245, coeliaque 183, grossesse 336, grossesse_si_cuit_a_coeur 71, a_eviter_grossesse 17, sans_alcool 438, sans_sucrant 395, sans_porc 287, sans_boeuf 301 |
| nutrition | 13 | leger_100g, proteines_elevees_100g, proteine_maigre 35, rassasiant_proteique 76, volume_leger, faible_glucides_100g… (seuils internes explicites, pas d'allégation) |
| texture_gout | 13 | cremeux 16, croustillant 23, fondant, juteux_frais, acide, sucre_gout, sale_umami, piquant 7, releve_parfume, doux, amer, fume, texture_douce |
| cuisine | 11 | italienne, méditerranéenne 20, asiatique 28, japonaise, thaïe, indienne, mexicaine, française/belge, moyen-orient, nordique, street_food 19 |
| usage_moment | 9 | petit_dejeuner, collation, apero, dessert, boisson_usage, assaisonnement, base_proteine_plat, base_feculent_plat, accompagnement_legume |
| prix | 8 | economique_kg 49 (≤ 3 €/kg), prix_abordable_kg, premium_kg 58 (≥ 25 €/kg), tres_premium_kg, prix_inconnu 45, prix_releve/repere_estime |
| saison | 7 | saison_printemps/ete/automne/hiver, toute_annee, disponible_toute_annee (conserve/surgelé), de_saison 33 en décembre (calendrier BE/FR large, dérivé) |
| apparence | 5 | couleur_verte/rouge/orange/jaune/blanche (assiette colorée, enfants) |
| conservation | 4 | surgele, conserve, tout_fait, se_conserve_longtemps |
| preparation | 4 | a_cuire_a_coeur, pret_a_manger, cru_possible, a_laver_si_cru |
| familiarite | 4 | ingredient_courant 41, familier, decouverte 25, nouveaute_possible |
| enfants_familial | 3 | enfants_texture_douce 15, gout_doux_enfants, a_adapter_petits_enfants (étouffement si entier) |
| flexibilite | 1 | substitutions_possibles_a_refiltrer 42 (jamais affirmées sûres) |

Exemple : lentilles corail = 36 tags (légumineuse, protéine végétale,
végétarien, vegan, grossesse, protéines élevées, protéine maigre,
cuisine indienne, base protéine, ingrédient courant, prix abordable
relevé, possible_gluten/lupin…) dans 9 catégories.

## 4. Tags recette — agrégation pondérée + titre/étapes/champs

Échantillon de 14 recettes variées intégré au module
(`ECHANTILLON_RECETTES`) : **144 tags distincts, 50,2 tags/recette en
moyenne**. Agrégation par part de masse (texture/cuisine/saison si
ingrédients concernés ≥ 10–25 % de la masse, seuils dans le code) +
titre (type de plat, cuisine, cru par nature) + étapes (équipements,
cuisson incomplète) + champs explicites (temps, équipements, portions,
`se_congele`, `lunchbox`…).

Catégories recette : allergene (union certain/possible/traces séparés),
sante_regime (sans_X × 14, coeliaque, sans_lactose, végétarien, vegan,
pescetarien, flexitarien dérivé, sans_porc/bœuf/viande rouge, diabète,
grossesse + statut), nutrition/portion (leger, tres_leger, copieux,
riche_proteines, faible/très faible glucides, gourmand, assiette_complete
= structure protéine+légume+féculent, riche_en_legumes/fruits),
satiete_plaisir (rassasiant, tres_rassasiant, gourmand_allege,
volume_leger_rassasiant, plaisir_street_food/sucre), prix/portion
(economique ≤ 2 €, budget_malin ≤ 3 €, abordable, premium, budget_familial),
type_plat (soupe, salade, sandwich_wrap, pizza_tarte, pates_riz,
curry_mijote, gratin_four, grillade, omelette, dessert, boisson, apéro),
cuisine (multi, titre + ingrédients), texture_gout + envie
(reconfort_cremeux/chaud, frais_ete, releve, envie_sucree), saison_meteo
(saison_X, de_saison, plat_hiver/ete), temps_effort (express ≤ 15 min,
rapide, semaine_soir, mijote_long, sans_cuisson, peu_ingredients/etapes,
simple, une_seule_casserole, peu_vaisselle, facile_debutant,
preparation_rapide), equipement (equipement_X, sans_X si champ exhaustif),
occasion (semaine, weekend_tranquille, soigne_invites, occasion_festive,
convivial_partage, lunchbox(_possible), pique_nique_possible,
compatible_restes, batch_cooking, grande_tablee, pour_une_personne/deux,
a_manger_avec_les_mains), enfants_familial (familial, enfants_compatible,
legumes_caches, a_adapter_petits_enfants), familiarite (familier,
ingredients_courants, decouverte, nouveaute), flexibilite, apparence
(assiette_coloree ≥ 3 couleurs).

Sur l'échantillon : grossesse 7/14, diabète 9/14, végétarien 9/14,
vegan 2/14 (fail-closed : lait de coco « produit animal à vérifier »
bloque le curry de lentilles), léger 9/14, économique 8/14, rapide 7/14,
enfants_compatible 5/14, street_food 4/14, peu_vaisselle 7/14.

## 5. Entonnoir : dur → doux → diversité

```python
entonnoir(resultats, allergies=["gluten"], sante=["grossesse"],
          niveau_allergie="strict",                 # défaut, fail-closed
          signaux={"envie_cremeux": 2, "fatigue": 1,
                   "budget_serre": 1, "meteo_froid_pluie": 1}, n=10)
# -> {propositions: [...score, pourquoi...], suite: [...],
#     exclus_sante: [{titre, raisons}]}
```

1. **Dur** : allergies + santé excluent, avec raisons (jamais proposés).
2. **Doux** : 38 signaux de session scorent (poids positifs et négatifs ;
   un poids négatif descend, ne supprime pas) : envie_cremeux/
   croustillant/frais/reconfort/piquant/doux/sucre/acide/umami/fume,
   fatigue, grande/petite faim, plaisir_sans_culpabilite, envie_nouveaute/
   familier, semaine_soir, weekend, invites, enfants_ce_soir,
   lunchbox_demain, batch_cooking, restes_a_finir, frigo_presque_vide,
   temps_15/30_min, eviter_vaisselle, pas_de_four_ce_soir,
   barbecue/airfryer_dispo, budget_serre, se_faire_plaisir_budget,
   meteo_froid_pluie/chaleur, de_saison, objectif_proteines/leger/legumes.
3. **Diversité** : max 2 recettes par type de plat et 3 par cuisine dans
   le top, le reste suit par score — on ne propose pas 10 gratins.

### Impact mesuré des niveaux d'allergie (échantillon 14, gluten)

| Niveau (choix utilisateur) | Règle | Recettes gardées |
|---|---|---:|
| strict (défaut) | certain + possible + traces + inconnu exclus | 2/14 |
| intermédiaire | certain + possible exclus, traces signalées | 3/14 |
| souple | certain seul exclu, possible/traces signalés | 7/14 |

C'est l'impact principal à assumer en produit : en strict, l'entonnoir
santé est très étroit (traces partout dans la table auditée). Le niveau
doit être un choix explicite et éclairé de l'utilisateur, jamais un
défaut abaissé en silence ; les niveaux non stricts affichent
possible/traces et « vérifie l'étiquette ». Même logique à prévoir pour
les prix (profil générique vs bio, déjà séparés dans la table).

## 6. Comment Daily récolte les signaux (proposition, à valider)

Questions courtes, une à la fois, réponses = signaux, jamais un formulaire :
« Tu as envie de quoi : crémeux, frais, croustillant, piquant ? » ·
« Fatigué ou tu as le temps ? » (fatigue / temps_15_min / weekend) ·
« Les enfants mangent avec toi ce soir ? » · « Il te reste quoi au
frigo ? » (restes + ingrédients courants) · météo/saison automatiques
(date + météo si l'utilisateur l'autorise) · budget depuis le profil.
Chaque proposition affiche 2–3 raisons issues de `pourquoi`.

## 7. Spec d'intégration pour Claude (si Jérémy valide)

- Porter `etiquetage_maximal.py` en JS ou l'exécuter en génération
  catalogue : tags recette **précalculés** à l'intégration de la recette
  (recalcul complet à chaque modification d'ingrédient, jamais de
  soustraction), stockés en index inversé tag → recettes pour l'entonnoir.
- Champs recette à garantir au catalogue pour débloquer les tags :
  `temps_preparation_min`, `temps_cuisson_min`, `equipements[]`
  exhaustif, `portions`, `type`, et si connus `se_congele`, `lunchbox`,
  `se_rechauffe`, `a_preparer_avance`, `difficulte`. Sans eux, les tags
  correspondants restent absents (voulu).
- Profil : allergies + niveau (strict par défaut), santé, budget,
  équipements possédés, familiarité apprise (swipes) — le score de
  session s'ajoute, ne remplace pas le profil.
- Affichage : ne jamais montrer un tag santé refusé comme acquis ;
  montrer avertissements grossesse et possible/traces selon le niveau.
- Tests à porter : les 19 cas de `test_etiquetage_maximal.py`, dont
  fail-closed traces, grossesse stricte, niveaux d'allergie, signal qui
  classe sans exclure.

## 8. Pour aller encore plus loin (données à collecter, pas devinées)

Sel/sodium, graisses saturées, fibres, sucres totaux (débloquent HTA,
cholestérol, SII partiel, « riche en fibres ») ; temps/équipements/
conservation sur tout le catalogue ; saisonnalité fine par produit ;
texture/goût relus par le chef sur les plats (ici dérivés des
ingrédients) ; apprentissage familiarité/nouveauté par utilisateur via
les swipes et smileys ; prix par profil (bio) déjà séparé dans la table.

## Commandes

```bash
python3 tools/etiquetage_maximal.py --rapport            # comptages 448 + échantillon
python3 tools/etiquetage_maximal.py --aliment "lentilles corail"
python3 tools/etiquetage_maximal.py recette.json --allergies gluten \
    --sante grossesse --signaux '{"envie_cremeux":2,"fatigue":1}'
cd tools && python3 -m unittest test_etiquetage_maximal -v   # 19 tests
```
