# Aperçu DeliSwipe — fiche, allégé swipe, fêtes

Demandé par Jérémy le 17 décembre 2026 : coder l'interface, aperçu sur `deliswipe.com/apercu/` pour voir. Muse ne publie pas sur deliswipe.com : déploiement par Claude/Jérémy, feu vert Jérémy avant production. Moteur compacté intouché, rien sur `main`.

## Fichier
`apercu/index.html` autonome, aucun CDN, aucune donnée personnelle, exemples seulement.

Contient : swipe avec choix/badge Version allégée uniquement au swipe ; fiche sans bascule allégée, conseil de Daily intégré dans la recette, allergènes possiblement/traces + vérifie toujours les étiquettes, favori, portions, ingrédients ⇄, Programmer/Partager, Cuisiner maintenant, Daily bas droite ; Fête 2 entrées + 2 plats + 2 desserts selon profil, rotation Voir d'autres idées sans répétition immédiate dans l'aperçu, Retenir ; onglet Menu fête Entrée/Plat/Dessert, cases À choisir, Courses du menu.

## Déploiement exact /apercu/ (Claude/Jérémy)
1. Récupérer `apercu/index.html` depuis la PR.
2. Le copier dans le dossier web servi sous `/apercu/` en gardant le nom `index.html` (ex. racine du site : `apercu/index.html`). Aucun autre fichier requis.
3. Purger/vérifier le cache service worker pour `/apercu/` si le SW intercepte ce chemin, sinon exclure `/apercu/` du SW.
4. Ouvrir `https://deliswipe.com/apercu/` en mobile étroit, tester Swipe → Garder → fiche, Fête → Voir d'autres idées → Retenir → Menu fête.
5. Ne pas lier l'aperçu depuis la production ni l'indexer ; retirer le dossier après validation si Jérémy le demande.

## Branchement réel par Claude
Remplacer exemples par vraies recettes/profil, brancher rotation sur stock compatible fail-closed, retenir/menu/courses sur l'état app, Daily réel bas droite sans recouvrir, toque centrale logo existante. Tests spec PR #6 avant production.
