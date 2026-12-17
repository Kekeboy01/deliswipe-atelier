# Audit recettes DeliSwipe — 17 décembre 2026

## Limite d'accès vérifiée (à lire d'abord)

- Dépôt `Kekeboy01/deliswipe-atelier`, branche `main` au commit `38309ce`.
- `data/recettes.json` = 13 252 705 octets, `data/recettes-allege.json` = 7 009 085 octets.
- Le connecteur GitHub refuse de les afficher (« too large ») et masque le token de téléchargement. **Le catalogue complet ligne par ligne n'a donc pas pu être relu ici**, et `tools/verifier_catalogue.py` n'a pas pu être lancé sur le vrai catalogue.
- Audité directement : LISEZ-MOI, verifier_catalogue.py, ingredients.json (448 ingrédients), substitutions, prix, tout-fait, recettes-app.json (30 recettes), desire.json (3 209 titres), health.js / health-templates.js, photos-pro.js, assets/photos (index + 4 webp), catalogue03 local (3 429 titres, état 14-15 déc., catalogue réel ensuite ~6 250 selon Claude).
- Aucune recette supprimée/déplacée/réordonnée. Aucune promesse médicale. Avertissement allergènes non affaibli : vérification des étiquettes par l'utilisateur prime toujours.

## Soucis classés

### Gravité 1 — Santé / étiquetage trompeur (échantillon recettes-app, 30 recettes)
- 5 veloutés tagués `vegetarien` contiennent du saumon : Velouté de carottes au cumin et saumon, Velouté de potiron au lait de coco et saumon, Velouté de champignons et saumon, Velouté d'épinards et saumon, Bortsch et saumon. Correction : retirer le tag vegetarien (pescétarien), ou retirer le saumon. À chercher dans tout le catalogue : tag vegetarien/vegan + poisson/viande/œuf/lait selon le cas.
- Tag `leger` sur des veloutés à 654-692 kcal/portion. Correction : seuil leger défini et appliqué par recalcul, pas à la main.
- Maladies couvertes dans health.js : reflux, diabète 1/2, prédiabète, Crohn, RCH, MICI, endométriose, SII, cœliaque, allergie, intolérances lactose/fructose, hypertension, cholestérol, goutte, ulcère, dyspepsie, grossesse, maladie rénale. Templates sourcés (ameli, Santé publique France) pour reflux et grossesse au moins ; vérifier que chaque maladie a un template vérifié, sinon MANUAL_ONLY affiché comme tel, jamais présenté comme avis médical.

### Gravité 2 — Nutrition fausse (vérificateur lancé sur les 30 recettes-app)
- 19/20 wraps/burritos : nutrition enregistrée identique 450 kcal / 25 P / 45 G / 14 L alors que le calcul ingredients.json donne 313-675 kcal. Ex. Wrap poulet César enregistré 450, calculé 340 ; Burrito saumon frais enregistré 450, calculé 675. Erreurs bloquantes du vérificateur.
- Quantités irréalistes pour 4 : houmous 600 g, falafels 600 g, œufs 600 g, thon en conserve 600 g, lentilles cuites 600 g + feta 200 g dans un wrap.
- Correction sûre : recalculer nutrition depuis ingredients.json (le vérificateur le fait), revoir quantités protéine principale 600 g systématique.

### Gravité 3 — Allergènes ingredients.json
- 448 ingrédients, 159 avec allergène déclaré, 289 sans.
- Manque évident : `germes de soja` sans allergène soja (pousses de soja l'a). Correction sûre proposée.
- À vérifier humainement : vinaigre de cidre (sulfites ?), bière brune (sulfites en plus du gluten), biscuits secs / biscuits à l'avoine (œuf ? lait déjà pour avoine), chocolat noir 85 % (soja seul, lait en traces possible selon marque — étiquette prime).
- 3 ingrédients sans valeurs nutrition `n` : haricots rouges, maïs, salade (seulement achat/boîte). Toute recette les utilisant aura une nutrition incomplète.
- Faux positifs à ne pas « corriger » : lait de coco, laitue, beurre de cacahuète, farines de sarrasin/riz/pois chiches/maïs, nouilles de riz, noix de coco, noix de Saint-Jacques (mollusque, correct).

### Gravité 4 — Photos
- assets/photos : 4 webp, index 6 clés → 6 titres couverts sur 3 429 catalogue03 (0,17 %) : n°99 Pavés de saumon riz brocoli curry, n°5280/5322/5323 Stoemp carottes chipolatas/saucisses poulet/dinde (même photo partagée, risque variante viande), n°5432 Riz cantonais poulet, n°5536 Poulet crème champignons riz. 0 orphelin. Voisins non couverts n°5324 stoemp bœuf, n°5325 merguez, n°5462 riz cantonais saumon. Slug OVH 70 car. : 10 titres >70, 0 collision sur ancien catalogue.
- Ordre d'affichage (photos-pro.js) : photo utilisateur > assets/photos par slug du titre > photo OVH Supabase `photos_plats` par slug tronqué 70 caractères > dessin. Plat assemblé sans photo reprend la photo du plat classique : risque photo générique/variante (ingrédient principal différent de l'assiette montrée).
- Liste OVH non accessible ici (table Supabase, pas d'accès direct) : impossible de dire quelles recettes ont une photo OVH ni si elle correspond visuellement. Action Claude/Jérémy : exporter la liste des slugs photos_plats + comparer aux titres, puis contrôle visuel par échantillon, recherche photo OVH pour les absentes/incohérentes.
- Risque slug : titres longs tronqués à 70 caractères, collisions possibles entre variantes ne différant qu'après le 70e caractère.

### Familles sous 150 (catalogue03, 3 429 titres, avant lots 13-21 intégrés en partie)
- Types : plat 3 055, entree 103, dessert 87, brique 74, petit_dejeuner 43, collation 39, sauce 15, boissons 10, base 2, accompagnement 1.
- Titres : soupe/velouté 74, salade 51, street-food explicite 31, fête 5, enfant 0, diabète 0, sans gluten 0 (le diabète/sans-gluten se joue dans les ingrédients et le contrôle, pas le titre).
- Lots déjà déposés pour combler : 13 (300), 14 régime (550), 15 healthy (150), 16 mocktails (150), 17-18 fête (312), 19 desserts diabète (150, intégrés selon Claude), 21 diabète (170). Avant tout nouvel ajout, vérifier ce qui est réellement intégré dans recettes.json actuel pour ne pas doubler.

## Corrections proposées à Claude (dans cet ordre)
1. Lancer `python3 tools/verifier_catalogue.py --git origin/main --rapport rapport.md --json rapport.json` sur le vrai catalogue et déposer le rapport : c'est lui qui classe toutes les recettes à souci avec numéro.
2. Script de contrôle tags : vegetarien/vegan/leger/diabete/sans-gluten recalculés depuis ingrédients, jamais tagués à la main.
3. Recalcul nutrition des wraps/burritos et de toute recette en erreur nutrition.
4. ingredients.json : ajouter soja à germes de soja ; compléter nutrition haricots rouges, maïs, salade ; trancher vinaigre de cidre/bière brune/biscuits.
5. Photos : export slugs OVH, liste numéro/titre/photo absente-générique-incohérente, recherche photo OVH par Jérémy.
6. Ajouts seulement après 1 : familles encore sous 150 après intégrations réelles, lots de 25, statut propose, fin de fichier, contrôle doublon complet.

## Interprétation « r - 150 recette »
Phrase ambiguë, interprétée comme : familles/maladies sous 150 recettes, faire des ajouts. Si Jérémy voulait autre chose (ex. retirer 150 recettes, ou recettes sous 150 kcal), corriger l'interprétation avant ajouts.
