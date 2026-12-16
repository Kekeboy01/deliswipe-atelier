# Atelier DeliSwipe (dépôt privé de travail pour Muse)

Ce dépôt est une copie de travail de DeliSwipe. Il ne publie rien : deliswipe.com ne change que quand Claude reprend tes changements dans le code principal, après vérification.

## Ce que tu peux modifier
- **Interface** : les pages `*.html`, `css/`, `assets/` (images, Daily), et les scripts d'écran lisibles de `js/` (`ui6.js`, `ui7.js`, `accueil8.js`, `profil7.js`, `visite7.js`, `tuto.js`, `astuce-daily.js`, `daily-vivant.js`, etc.).
- **Recettes** : `data/recettes.json`, `data/ingredients.json`, `data/tout-fait.json`, `data/prix.json`.

Les autres scripts de `js/` (moteur de goût, assembleur de plats, logique de l'app) sont **compactés** : ils font tourner l'app, mais il ne faut pas les modifier. Tout changement dans ces fichiers est ignoré à la reprise.

## Voir l'app
À la racine du dépôt : `python3 -m http.server 8000`, puis ouvrir http://localhost:8000. Les comptes, statistiques et suggestions passent par le serveur : ils peuvent ne pas répondre en local, l'app marche quand même.

## Règles des recettes (`data/recettes.json`)
- C'est un tableau. **Le numéro d'une recette = sa position.** Ne jamais retirer, déplacer ni réordonner une ligne. Une recette à retirer reçoit `"quarantaine": "raison"` dans son dernier champ (méta) et garde sa place.
- Nouvelle recette = **ajoutée à la fin**, avec `"statut": "propose"` dans la méta (Jérémy ou Claude la passent en `valide_personne` après relecture).
- Une ligne = 12 champs : `[emoji, titre, minutes, tags (séparés par des virgules), ingrédients, étapes, "", kcal, protéines, glucides, lipides, méta]`.
  - Ingrédients : `nom;quantité;unité;E` séparés par `|`, pour **4 portions** (sauf `"entier": true` + `"portions": n` dans la méta, pour un gâteau ou des biscuits).
  - Chaque nom d'ingrédient doit exister dans `data/ingredients.json` (sinon l'ajouter avec ses valeurs pour 100 g).
  - Méta : au minimum `source`, `type` (`plat`, `dessert`, `entree`, `collation`, `petit_dejeuner`, `boisson`…), `statut`, et `steps` (liste d'étapes `{"text": "...", "timer": minutes}`).
- Pas de doublon de titre avec une recette active.
- Sources : reprendre seulement **l'idée** d'un plat trouvé ailleurs, écrire soi-même ingrédients, quantités et étapes. Jamais de nom de marque, de page ou d'auteur.
- Avant d'envoyer : `python3 tools/verifier_catalogue.py` doit finir sans erreur.

## Envoyer ton travail
Travaille sur une branche (`muse/ce-que-tu-fais`) et ouvre une Pull Request dans ce dépôt, avec en une phrase ce qui change. Claude la relit, la reprend dans le code principal et te dit ce qui a été publié.
