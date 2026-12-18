# Fiche recette allégée — conseils intégrés, allégé au swipe (17 décembre 2026)

Demandé par Jérémy le 17 décembre 2026 : « la partie conseil on la dégage, on la fout dans la recette », « la partie allégée on va la retirer, on va la mettre uniquement dans le swipe », libérer de la place, pas trop de choix, aller à l'essentiel comme Tinder ne montre pas tout son algorithme. Automatisation de la toque : plus tard, pas dans ce pack.

État vérifié avant : atelier `main`, PR #5 fusionnée, app 7.37.0, fiche recette 8 (`css/fiche8.css`) reprise de la maquette validée. PR #4 allergènes ouverte, gardée par Claude pour le moment, non intégrée. Recherche de code GitHub incomplète sur ce dépôt privé : l'emplacement exact actuel de la partie Conseils et de la bascule allégée dans le code compacté est à confirmer par Claude fichier par fichier. Moteur compacté intouché par Muse.

## Décisions

1. **Conseils : plus de partie séparée.** Supprimer l'entrée/section Conseils autonome. Les conseils vivent dans la recette, courts, au bon endroit : un encadré « Conseil de Daily », une à deux lignes maximum, sous les allergènes et avant les ingrédients, ou rattaché à l'étape concernée en mode cuisson. Un seul conseil visible à la fois, pas de liste lourde, pas d'onglet Conseils. Si aucun conseil pour la recette, rien ne s'affiche, pas de bloc vide.
2. **Allégé : retiré de la fiche, uniquement au swipe.** Aucune bascule Normal / Allégé sur la fiche recette. Le choix se fait au swipe : badge « Version allégée » sur la carte quand le profil/réglage allégé est actif, la fiche s'ouvre déjà dans la version choisie, ingrédients, kcal, prix et courses correspondent à cette version. Changer de version = retour au swipe ou réglage profil, pas un choix de plus sur la fiche.
3. **Essentiel seulement.** La fiche garde : photo, favori unique mis en valeur, titre, badges temps/difficulté/prix/kcal, allergènes avec niveaux certain / possiblement / traces possibles et « Vérifie toujours les étiquettes », conseil court, portions −/+, ingrédients avec ⇄ remplacer/retirer, Programmer et Partager secondaires, « Cuisiner maintenant » principal pleine largeur, navigation avec toque centrale façon logo, Daily en bas à droite sans recouvrir contenu, quantité, prix ni bouton, zone de sécurité en bas.
4. **Ne pas montrer l'algorithme.** Pas d'explication technique sur la fiche, pas de scores, pas de tags bruts. Daily explique en une phrase humaine si on lui demande, pas par défaut.

## Interactions

- Swipe version allégée gardée : fiche, semaine, courses, nutrition et prix en version allégée, cohérents partout.
- Swipe version classique : même cohérence, aucun badge allégé trompeur.
- Remplacer/retirer un ingrédient : recalcul complet ingrédients, étapes, courses, nutrition, prix, allergènes ; avertissement si ingrédient central ; annulation possible. Le conseil affiché reste vrai après remplacement, sinon il disparaît ou est remplacé.
- Conseil rattaché à une étape : visible à cette étape en cuisson, pas dupliqué partout.

## Défauts maquette à ne pas coder

- Photo et plat schématiques, prix/kcal d'exemple : reprendre vraies données.
- Daily non dessiné sur la maquette : garder son emplacement bas droite existant fiche8, sans recouvrir.
- Navigation du bas non dessinée : inchangée, toque centrale logo.

## Tests avant production

1. Aucune bascule allégé sur la fiche ; badge allégé seulement au swipe quand actif.
2. Fiche ouverte depuis swipe allégé : ingrédients/kcal/prix/courses allégés, allergènes recalculés.
3. Aucune entrée Conseils séparée ; conseil court dans la recette, absent si aucun conseil.
4. Mobile étroit : Daily ne recouvre rien, dernière ligne et « Cuisiner maintenant » libres.
5. Favori unique, Programmer, Partager, portions, ⇄ remplacer/retirer inchangés.
6. Allergènes niveaux visibles, avertissement étiquettes jamais affaibli, aucune promesse médicale.

Rien en production, rien sur `main` : branche `muse/...` + Pull Request, relecture et reprise Claude, feu vert Jérémy.

## Ajout fêtes — six recettes tournantes (17 décembre 2026)

Demandé par Jérémy : toujours six recettes, deux propositions entrée, deux plat, deux dessert, tenant compte du profil type de la personne, effet tournant à chaque recherche ou ouverture de l'application, deux différentes, clic retenir pour les fêtes, petit onglet repas de fête.

- **Accueil fête** : bloc « Pour tes fêtes », six cartes seulement, groupées Entrées / Plats / Desserts, deux par service. Chaque carte : photo, titre, temps, prix par personne, bouton « Retenir ». Pas de catalogue, pas de choix en plus.
- **Profil type** : sélection filtrée par profil du foyer, allergies et maladies fail-closed, régime et version allégée choisie au swipe/profil, budget, temps disponible, nombre de personnes, équipements, goûts appris. Allergènes certains exclus, possiblement signalés, traces possibles en pictogramme, inconnu exclu profil strict. Grossesse : cru, alcool, lait cru, charcuterie crue exclus, cuisson à cœur avertie. Avertissement étiquettes jamais affaibli, aucune promesse médicale.
- **Rotation** : à chaque ouverture de l'application ou nouvelle recherche fête, deux propositions différentes par service, sans répétition immédiate des six précédentes tant que le stock compatible le permet. Recettes retenues, refusées et déjà cuisinées récemment dépriorisées. Bouton « Voir d'autres idées » relance une rotation. Si stock compatible insuffisant, Daily le dit honnêtement et propose d'élargir un critère, jamais de recette incompatible en silence.
- **Retenir** : un clic « Retenir » met la recette dans l'onglet repas de fête, état visible, annulation possible. Retenir une deuxième entrée, plat ou dessert demande remplacer ou garder les deux, sans casser le menu.
- **Petit onglet « Fête » / repas de fête** : menu en composition Entrée / Plat / Dessert, cases « À choisir » quand il manque un service, Daily propose deux idées du service manquant selon profil. Actions Programmer, Partager, « Courses du menu » liste par rayon recalculée selon personnes, remplacements ⇄ et allergènes. Daily en bas à droite sans recouvrir.
- **Saison** : onglet mis en avant en période de fêtes, discret le reste de l'année, anniversaires et repas d'invités peuvent réutiliser le même menu sans changer les règles.

Tests fêtes : toujours 2+2+2 compatibles profil, rotation sans répétition immédiate sur ouvertures successives, retenir/annuler/remplacer, menu incomplet guidé par Daily, courses du menu recalculées, mobile étroit sans recouvrement.
