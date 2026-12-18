# Reconstruction de repas v6 — swipe pertinent, spec pour Claude

Demandes Jérémy (18 déc. 2026) : « largement améliorer » le moteur de
reconstruction, puis précision : **swipe plus pertinent**. Priorité du
deck : repas complet, contexte heure/occasion/envie/fatigue, budget,
temps, frigo, goût du foyer, prédiction des dégoûts et reconstitution
texture, diversité et nouveauté dosées, pas de recettes isolées, score
explicable, précision swipe-droite mesurée en simulation.

Prototype : `tools/reconstruction_repas_v6.py` (étend la v5 sans la
modifier) + `tools/test_reconstruction_repas_v6.py` (**27 tests verts,
121 au total** avec v1–v5). Rien en production, moteur compacté
intouché, feu vert Jérémy avant production.

Règles allergènes PR #4 inchangées : certain = exclusion, possible
présence = avertissement fort / exclusion selon niveau, traces =
pictogramme / exclusion strict, inconnu = exclusion strict,
« possiblement » obligatoire, étiquette du produit acheté prime,
aucune promesse médicale. Le contexte swipe ordonne le deck ; il ne
contourne jamais allergies, « jamais », régime ou grossesse.

## 1. Ordre de pertinence du deck

`preparer_deck_pertinent()` applique, dans cet ordre :

1. **Garde-fou repas** : boisson/dessert/sauce/garniture seuls hors deck
   repas (vin chaud, tiramisu), avec raison et routage fête/dessert.
2. **Sécurité + reconstitution avant swipe** : allergie, « jamais »,
   régime, grossesse, équipement manquant ou dégoût prédit au-dessus du
   seuil (p ≥ 0,75 et confiance ≥ 0,55) → substitut même emplacement,
   texture similaire ≥ 0,62, rôle et nutrition proches, allergènes
   recalculés en union. Aucun substitut assez proche = blocage honnête,
   jamais de fausse mention « adaptée ». Prédiction incertaine =
   carte originale, le swipe tranche.
3. **Complétude** : principal + féculent + légume, sauce/garniture
   seulement si le score v6 complet progresse nettement.
4. **Score de pertinence explicable** (voir §2), déduplication des
   repas identiques.
5. **Re-ranking diversité/nouveauté dosée** (MMR) : pertinence +
   `1,1 × nouveauté_cible × nouveauté` − ressemblance aux cartes déjà
   au deck. `nouveauté_cible` par défaut 0,25 : la découverte ne doit
   pas écraser la pertinence.

## 2. Score explicable, décomposé

`score_repas_v6()` rend `score`, `parties`, `raisons`, `alertes`,
bilan nutrition, prix et plan de cuisson. Parties :

| Partie | Contenu |
|---|---|
| `associations_catalogue` | associations apprises v5 entre composants |
| `equilibre_nutrition` | kcal/protéines/fibres/légumes vs cibles configurables, satiété indicative, couleurs |
| `gout_foyer_feedback` | aimés/pas aimés explicites + poids appris du feedback |
| `frigo_restes` | restes d'abord, péremption ≤ 1 jour, puis frigo |
| `saison` | bonus de saison, pénalité hors saison |
| `budget` | prix Open Prices ; inconnu affiché inconnu, jamais 0 € |
| `enfants` | piquant, texture difficile, amertume, légume discret |
| `fusion_coherence` | même famille, ou pont culinaire déclaré ; mélange sans pont pénalisé |
| `variete_semaine` | répétitions composants/principal/cuisine dans l'historique |
| `contexte_swipe` | heure, occasion, envie, fatigue, faim, conflit four |

Daily ne dit que les 2 raisons principales ; le détail complet reste
disponible pour debug et écran « pourquoi ce plat ? ».

## 3. Contexte swipe

`ContexteSwipe(heure, occasion, envie, fatigue, faim, nouveauté_cible,
déjà_vus)` :

- **midi** : rapide favorisé, très grosses assiettes pénalisées ;
- **soir de semaine** : peu de temps actif favorisé ;
- **week-end** : plats longs acceptés ;
- **invités/fête** : principal qui fait occasion, assiette composée ;
- **lunchbox** : rapide et pas liquide ;
- **envie** : réconfort, frais, crémeux, croustillant, épicé, léger,
  gourmand, via textures/saveurs ;
- **fatigue 0–3** : pénalise le temps actif au-delà de 12 min, pas la
  durée passive (un mijoté peut être reposant) ;
- **faim 0–3** : vise une satiété indicative proportionnée.

## 4. Nutrition d'assiette, sans promesse médicale

`bilan_nutrition()` : kcal, protéines, fibres, légumes (g), volume,
eau, couleurs, satiété indicative 0–100 (protéines, fibres, volume,
légumes, densité énergétique). Toute donnée manquante rend le total
concerné `None` et liste les inconnus : **jamais inventée**. Les cibles
(kcal 450–850, protéines ≥ 25 g, fibres ≥ 7 g, légumes ≥ 120 g par
défaut) sont des réglages d'assiette configurables par profil/régime,
pas un avis de santé. En réel : Ciqual sourcé + table 448 PR #4,
portions réelles des recettes composées.

## 5. Vraie vie : saison, budget, frigo, restes, équipements

- Saison par composant (`toute_annee` neutre).
- Budget : prix par portion, budget strict = prix inconnu rejeté.
- Frigo en portions, restes prioritaires avec péremption.
- Équipements disponibles = contrainte dure : un composant qui exige
  un four absent est substitué ou bloqué, jamais proposé tel quel.
- Temps total et temps actif max vérifiés sur le plan synchronisé.

## 6. Enfants et textures

Piquant 0–3, amertume, difficulté de texture, légume caché/discret.
Avec enfants, les seuils du foyer pénalisent piquant et texture
difficile ; ce sont des préférences d'assiette, pas des interdits
médicaux. La texture sert aussi à la substitution : vecteur texture,
similarité cosinus, rôle culinaire et proximité nutritionnelle.

## 7. Fusion cohérente

Chaque composant porte une famille de cuisine et des ponts déclarés
(ex. riz : indienne/mexicaine/maghrebine/familiale ; ratatouille :
italienne/maghrebine). Même famille = bonus ; familles reliées par un
pont = fusion acceptée, bonus si demandée ; mélange sans pont =
pénalité et alerte explicite. En réel, les ponts doivent être appris
du catalogue (cooccurrences de familles) et validés, pas libres.

## 8. Synchronisation des cuissons

`plan_cuisson()` planifie à rebours depuis le service : débuts décalés
pour que cuisson + repos finissent ensemble, fenêtre de maintien par
composant, durée totale, temps actif, instructions « à T+x min ».
Conflit de ressource signalé (deux longues cuissons four en même
temps) et pénalisé dans le score. En réel : températures four,
plaques disponibles, vaisselle et étapes référencées des recettes.

## 9. Semaine et variété

`composer_semaine()` est glouton jour par jour : l'historique s'allonge,
la variété (composants, principal, cuisine) et le budget restant
recalculé orientent le jour suivant. Reste à brancher : courses
agrégées moins frigo, restes planifiés d'un jour à l'autre, jours
enfants/invités, congélateur.

## 10. Apprentissage du feedback repas constitués

`ApprentissageFeedback` : swipe droite/gauche, favori, note cuisson
1–5, enfants acceptent/refusent, restes mangés, abandon cuisson.
Attribution diluée sur la carte entière, pleine si un composant est
visé ; confiance croissante avec les observations ; poids bornés
[−1,6 ; 1,6] ; bonus d'exploration décroissant. Un refus de carte
n'accuse pas chaque ingrédient et ne crée jamais un « jamais ».
L'abandon de cuisson doit pénaliser l'effort, pas les ingrédients
(à séparer côté app).

## 11. Évaluation offline et simulation swipe

`evaluer_offline()` : composant masqué (féculent/légume/sauce) prédit
depuis le principal, précision top-k ; deck constitué : cuisines
distinctes, nouveauté moyenne, couverture nutritionnelle, violations.
Démo catalogue 28 recettes : **précision top-3 = 0,985** (67/68),
violations 0. Chiffre de démo sur petit catalogue : à rejouer sur le
catalogue complet avec split train/test par recette, pas par paire.

`simuler_precision_swipe_droite()` : utilisateur synthétique déterministe
(aime crémeux, fatigue le soir, allergie gluten intermédiaire, dégoût
prédit curry), 30 tours × deck de 5 : **précision swipe-droite 0,49,
violations 0**. C'est une mesure de mécanisme, pas une promesse
utilisateur : en réel, mesurer sur vrais swipes, par contexte
(heure/occasion/fatigue), avec cartes reconstituées distinguées des
originales, et comparer deck pertinent vs deck catalogue brut.

## 12. À brancher par Claude

1. Métadonnées réelles : table 448 PR #4 (allergènes, rôles, textures),
   Ciqual (nutrition), Open Prices (prix datés), saisons, équipements,
   temps actif/passif/repos des recettes composées.
2. Historique réel par membre : swipes sur carte originale vs
   reconstituée, favoris, cuisson, notes smileys, enfants, restes.
3. Deck branché sur `preparer_deck_pertinent()` + badge
   « Reconstituée pour toi », actions Voir l'original / C'est juste /
   Pas vrai, écran « pourquoi ce plat ? » avec les parties du score.
4. Semaine + courses agrégées, restes planifiés, budget semaine.
5. Évaluation sur catalogue complet : top-k, diversité, nutrition,
   violations cible 0, précision swipe-droite réelle par contexte.
6. Feu vert Jérémy avant production. Rien ne publie sans reprise
   Claude dans le code principal.
