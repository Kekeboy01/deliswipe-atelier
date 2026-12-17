# Garde-robe de Daily (SwipeRepas 6.0)

- `master/daily-master.png` : Daily classique = la référence. Toujours repartir de lui.
- Un dossier par tenue (classique, belgique, france, italie, femmes, saint-nicolas, noel, paques, halloween, automne, anti-gaspi, conseils) et `poses/` (saluer, réfléchir, pointer, cuisiner, applaudir).
- Les tenues changent les accessoires, jamais le visage, le nez, la barbe ni la silhouette.
- Thèmes saisonniers : bibliothèque seulement, **non activés automatiquement** (palette Terracotta uniquement).
- Origine : découpées dans la planche « Daily_Garde_Robe_SwipeRepas » fournie par la personne (images générées avec Microsoft Copilot). Vérification de propriété intellectuelle à faire avant un usage commercial définitif.
- Le fichier 3D « master » du pack n'est PAS utilisé : il affiche le futur nom commercial sur la toque (nom privé).

## 6.1.0 (26/11/2026) — nouvelle Daily
- `master/daily-master.png` (cuillère), `poses/daily-saluer.png` (basilic), `conseils/daily-conseils.png` (livre) : nouvelle Daily avec les yeux, découpée dans la planche fournie par la personne le 26/11/2026. Le nom commercial sur la toque et les slogans ont été retirés.
- En attendant des poses dédiées : `daily-cuisiner` et `daily-reflechir` = master ; `daily-pointer` et `daily-applaudir` = saluer.
- Les tenues (dossiers belgique, noel…) gardent l'ancienne Daily : bibliothèque non activée, à refaire avec la nouvelle.

## 17/12/2026 — Daily Noël détouré (validé par Jérémy)
- Nouveau Daily Père Noël détouré, fond transparent, cadeau et pouce levé : `tenues/noel-detoure.svg` (entier) et `tenues/noel-tete-detoure.svg` (tête), images WebP embarquées en SVG car le connecteur GitHub de Muse ne pousse que du texte UTF-8. Claude peut les convertir en `tenues/noel.webp` / `noel-tete.webp` natifs et retirer le cas spécial dans `js/ui6.js`.
- `daily-noel.svg` remplacé par le même bonhomme ; `noel/daily-noel-detoure.svg` ajouté à côté de l'ancien `noel/daily-noel.png`, conservé comme archive, non supprimé.
- Anciens `tenues/noel.webp` et `tenues/noel-tete.webp` conservés dans le dépôt, non supprimés, retour arrière possible.
