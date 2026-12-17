# Interface recette DeliSwipe — spécification validée pour Claude (17 décembre 2026)

Statut : direction validée par Jérémy le 17 décembre 2026. Pack déposé pour codage par Claude, rien en production, rien poussé sur `main`. Travail en branche `muse/interface-recette`, Pull Request pour relecture Claude, scripts moteur compactés intouchés, rien ne publie sur deliswipe.com sans reprise par Claude après vérification et feu vert de Jérémy.

Photo de référence : `maquette-interface-recette-finale.html` dans ce dossier (image embarquée, le connecteur GitHub n'acceptant que du texte UTF-8 en snapshot) ; originale WebP dans Drive : https://drive.google.com/file/d/1xLwzg0zJH7AwopZDuc0OGoGW7TbxiJL9/view?usp=drivesdk ; spécification Drive : https://docs.google.com/document/d/1BpPTIxecAZFHm-1NwX0FLyBG0M-F5QGS/edit?usp=drivesdk C'est une maquette de direction, pas un écran à recopier pixel par pixel : voir les défauts à ne pas coder plus bas.

## Décisions validées par Jérémy

1. **Daily** : en bas à droite, sans recouvrir le contenu, ni quantité, ni prix, ni bouton, ni texte.
2. **Bouton toque central** : modifier pour ressembler au logo, partir de `assets/logo-deliswipe.png`, pas une toque générique. Fonction actuelle inchangée.
3. **Mode allégé** : retiré en dessous sur la fiche recette. Pas de bascule Normal / Allégé sur la fiche ; l'allégé reste un réglage du profil.
4. **Favori** : beaucoup plus mis en valeur, un seul bouton évident, gros, bordeaux, cœur blanc + libellé « Favori ». Pas de double cœur, pas de compteur inventé.
5. **Action principale en dessous** : uniquement « Cuisiner maintenant », pleine largeur.
6. **Programmer et Partager** : actions secondaires visibles, icône + mot, au-dessus de « Cuisiner maintenant », sans encombrer. Partager doit vérifier la destination du lien avant diffusion.
7. **Remplacer un ingrédient** : discret mais visible. Petite icône ⇄ par ligne d'ingrédient, contour léger, phrase unique en haut de la liste : « Touche ⇄ pour remplacer ou retirer un ingrédient ». Au toucher, feuille Daily : « Remplacer le [ingrédient] ? », alternatives adaptées aux goûts, allergies et budget, par exemple brocoli remplacé par haricots verts, courgettes, chou-fleur ; viande remplacée selon la même logique.
8. **Retirer un ingrédient** : dans la même feuille, action claire « Retirer de la recette ». Le retrait vaut pour toute la recette : ingrédients, étapes où l'ingrédient est cité, liste de courses, nutrition et prix recalculés. Une étape devenue inutile est retirée ou réécrite proprement. Si l'ingrédient est central, par exemple le poulet dans un poulet soja-miel, Daily prévient avant : sans lui, ce n'est plus le même plat, proposer un remplacement d'abord.
9. **Allergènes visibles** sous les badges, avec « Vérifie toujours les étiquettes ». Avertissement jamais affaibli. Si aucun allergène connu, ne pas laisser croire que la fiche les signale : formulation selon la donnée réelle, à valider avec Claude.
10. **Portions et onglets** : « 4 personnes » avec − / +, quantités recalculées, onglets Ingrédients / Étapes / Nutrition, quantités alignées, cases à cocher.
11. **Navigation** : Accueil, Recettes, bouton central toque-logo, Courses, Profil.

## Fiche, de haut en bas

- Grande photo, retour en haut à gauche, un seul bouton Favori en haut à droite sur la photo, état actif/inactif lisible d'un coup d'œil.
- Titre, courte description, badges temps, difficulté, prix par portion, kcal.
- Ligne allergènes visible, avertissement étiquettes.
- Portions − / +, jamais recouvertes par Daily.
- Onglets Ingrédients / Étapes / Nutrition.
- Liste d'ingrédients avec icône ⇄ par ligne et phrase d'aide unique.
- Boutons secondaires Programmer et Partager.
- Bouton principal pleine largeur « Cuisiner maintenant ».
- Navigation du bas avec toque centrale façon logo.
- Daily en bas à droite, dépassant à peine, zone de sécurité pour la dernière ligne au défilement.

## Remplacer et retirer, règles de calcul

- Remplacement : ingrédient, quantité adaptée, étapes, courses, nutrition et prix recalculés ; allergènes de la fiche mis à jour, avertissement conservé.
- Retrait : même recalcul complet, étapes nettoyées, courses sans l'ingrédient.
- Ingrédient central : avertissement Daily et proposition de remplacement avant retrait définitif.
- Annulation possible après remplacement ou retrait, retour à la recette d'origine.
- Aucune promesse médicale, aucune affirmation allergène sans donnée.

## Défauts de maquette à ne pas coder

- Daily recouvre encore les quantités des dernières lignes sur certaines maquettes : prévoir zone de sécurité ou retrait pendant lecture.
- Double cœur et compteur « 128 » sur les premières maquettes : un seul favori, compteur seulement si vraie donnée.
- Toque générique sur maquette : partir de `assets/logo-deliswipe.png`.
- Navigation Découvrir / Mes recettes sur la première maquette : garder Accueil, Recettes, toque, Courses, Profil.

## Repères dépôt, lecture seule

- Logo : `assets/logo-deliswipe.png`.
- Favoris : `js/favoris.js`. Fiche côté `js/plat-v2.js`, Daily côté `js/daily-vivant.js`, styles `css/` — à confirmer fichier par fichier avant de toucher, moteur compacté intouchable selon le lisez-moi.
- Recherche de code GitHub incomplète sur ce dépôt privé : lire les fichiers directement.

## Tests à passer avant reprise en production

1. Mobile étroit : aucun élément recouvert par Daily, dernière ligne d'ingrédients et « Cuisiner maintenant » compris.
2. Favori : un seul bouton, toucher change l'état visiblement, recharger conserve l'état, pas de compteur inventé.
3. Portions − / + : quantités recalculées, allergènes inchangés, kcal par portion inchangées.
4. Aucune bascule allégé sur la fiche ; réglage profil Allégé inchangé.
5. Bouton central : visuel logo, fonction inchangée, zone tactile au moins aussi grande, libellé accessible.
6. Allergènes affichés quand la donnée existe, avertissement présent, rien d'affirmé sans donnée.
7. Programmer et Partager fonctionnent, lien partagé vérifié, pas de doublon d'action.
8. Remplacer un légume et une viande : ingrédients, étapes, courses, nutrition, prix et allergènes recalculés.
9. Retirer un ingrédient secondaire : disparition complète ingrédients, étapes, courses, nutrition, prix ; annulation ramène l'original.
10. Retirer un ingrédient central : avertissement Daily et remplacement proposé avant retrait.
11. Navigation Accueil, Recettes, Courses, Profil inchangée, retour fiche fonctionnel.
12. Capture propre Facebook / Instagram / TikTok sans recadrage de secours.

## Limites de cette mission

Photo et spécification seulement, pas de code d'interface dans ce pack. Claude code, relit, mesure, puis Jérémy donne le feu vert avant production.
