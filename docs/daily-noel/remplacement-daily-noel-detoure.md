# Remplacement Daily Noël — bonhomme détouré (17 décembre 2026)

Demande de Jérémy : « Top remplace daily Noël avec celui là », à propos du Daily Père Noël détouré, fond supprimé, cadeau rouge à ruban vert, pouce levé, bonnet rouge « DeliSwipe » dans le bandeau blanc.

## Avant
- Interface saisonnière : `js/ui6.js` chargeait `./assets/daily/tenues/noel.webp` et `noel-tete.webp` via `dailyTenueSrc`.
- `assets/daily/daily-noel.svg` : ancien Daily Noël vectoriel, référencé par `DAILY_IMG` dans `js/app.js` (non touché, script compacté).
- Bibliothèque : `assets/daily/noel/daily-noel.png`.

## Après (cette PR, rien en production)
- `assets/daily/tenues/noel-detoure.svg` : nouveau bonhomme entier, fond transparent.
- `assets/daily/tenues/noel-tete-detoure.svg` : version tête pour le bouton flottant.
- `js/ui6.js` : cas spécial `noel` vers ces deux fichiers, autres tenues inchangées.
- `assets/daily/daily-noel.svg` : remplacé par le nouveau bonhomme, même chemin, `app.js` intouché.
- `assets/daily/noel/daily-noel-detoure.svg` : ajouté à côté de l'ancien PNG.
- Anciens fichiers conservés, aucun supprimé : retour arrière possible.

## Note technique pour Claude
Le connecteur GitHub de Muse ne pousse que du texte UTF-8, pas le PNG/WebP binaire direct. Les SVG contiennent donc une image WebP transparente embarquée en base64 (384 px de haut, environ 58 Ko). Si tu préfères, convertis-les en `tenues/noel.webp` et `tenues/noel-tete.webp` natifs optimisés, puis retire le cas spécial dans `js/ui6.js`. Original PNG transparent 1664×1280 conservé localement chez Muse : `workspace/deliswipe/daily/daily-pere-noel-detoure.png`, copie bibliothèque `references/daily-noel-detoure.png`, ancienne illustration archivée `archive/daily-noel-ancien-2026-12-12.jpg`.

## À vérifier avant production
- Rendu bouton flottant tête, accueil héros, Daily fig, mobile étroit, pas de recouvrement.
- Poids et netteté, cache `?v=20261217`.
- Feu vert Jérémy après relecture Claude, rien ne publie sans reprise dans le code principal.
