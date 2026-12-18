# Reconstitution avant swipe — complément PR #9, spec pour Claude

Demande Jérémy (18 déc. 2026, 20 h 46) : « Fais passer les recettes
par la reconstitution avant le swipe. J'aimerais qu'il prédise ce que
tu n'aimes pas avant. S'il tombe juste il constitue la recette avant
le swipe en respectant la texture du plat. »

Prototype : `tools/reconstitution_preswipe.py` (v4, étend v1 goût,
v2 foyer/contexte, v3 substitution sans les modifier) +
`tools/test_reconstitution_preswipe.py` (**19 tests verts, 70 au
total** avec v1+v2+v3). Rien en production, moteur compacté intouché,
feu vert Jérémy avant production. Règles allergènes PR #4 inchangées :
certain exclusion, possible présence avertissement fort / exclusion
selon niveau, traces pictogramme, inconnu exclusion strict,
« possiblement » obligatoire, étiquette prime, aucune promesse
médicale. Une prédiction de goût n'est jamais présentée comme une
allergie, et ne crée jamais un « jamais » tout seul.

## Principe : le swipe montre déjà la bonne version

Chaque recette passe par `preparer_carte()` / `preparer_deck()`
**avant** d'entrer dans le deck swipe :

1. **Sécurité d'abord** (v3) : allergie, « jamais », régime, grossesse
   → adaptation sûre recalculée depuis zéro, ou blocage motivé. Si
   l'adaptation v3 casse la texture (rôle strict : thon → autre
   poisson), la v4 cherche un substitut texture-compatible hors rôle
   strict (thon → volaille émincée en salade), toujours repassé au
   filtre dur complet. Adaptation sûre mais dénaturée (texture
   < 0,55, ex. saumon → moules) : **hors deck**, on propose autre
   chose ; accessible en recherche/fiche avec avertissement, jamais
   poussée au swipe comme si c'était le plat d'origine.
2. **Prédiction des dégoûts** (`PredicteurDegouts`) : probabilité +
   confiance par ingrédient et par membre présent.
   - Attribution différentielle : rejets/aimés **avec** l'ingrédient
     comparés au taux de base **sans** lui. Le thon présent dans
     5 rejets et 0 plat aimé est suspect (p = 0,86, confiance 0,63) ;
     salade et tomate, présentes des deux côtés, ne le sont pas
     (p = 0,50) — on n'accuse pas les innocents du plat rejeté.
   - Lissage Beta(1,1) + profil appris v1 en appoint. **Un seul
     swipe gauche ne condamne rien** (confiance plafonnée à 0,35).
   - Explicite « je n'aime pas X » = fort (p = 0,90) ; « j'aime X »
     ou correction « pas vrai » = bloque toute reconstitution goût
     de X.
3. **Seuils de reconstitution goût** : probabilité ≥ 0,75 **et**
   confiance ≥ 0,55. En dessous : carte originale présentée telle
   quelle (`originale_incertaine`), le swipe tranche et apprend.
   Une fausse adaptation coûte plus cher qu'un swipe gauche de plus.
4. **Texture préservée ou rien** : similarité ≥ 0,70 entre ingrédient
   retiré et substitut — vecteur de texture canonique (floconneux /
   filandreux / fibreux = même axe, tendre / fondant / moelleux
   aussi) 55 %, rôle culinaire 20 %, forme 15 %, comportement à la
   cuisson 10 %. Exemples vérifiés : thon → poulet émincé 0,83,
   bœuf haché → poulet haché 0,99, crème → crème coco 1,00,
   tortilla → tortilla maïs certifiée 1,00, chapelure → panure sans
   gluten certifiée 1,00. Refusés : saumon fondant/gras → champignons
   spongieux 0,16, moules caoutchouteuses → cabillaud. Texture
   inconnue = proximité non prouvée = pas de reconstitution goût.
   Le substitut ne doit pas être lui-même probablement détesté
   (p < 0,50 avec preuves ; l'a priori 0,5 sans preuve n'est pas un
   dégoût), ni un « jamais », et le plat reconstitué repasse le
   filtre dur, le budget strict et le recalcul complet (allergènes
   union, nutrition, prix inconnu affiché jamais 0 €, courses,
   étapes nettoyées de l'ingrédient retiré).
5. **Conflit foyer** : un membre présent aime fort ce qu'un autre
   déteste → carte originale, Daily le dit, le foyer tranche au
   swipe. Pas de reconstitution silencieuse pour tout le monde.
6. **Dégoût explicite + texture non préservable** : plat écarté du
   deck avec raison (`a_eviter_sans_reconstitution`), plutôt qu'un
   plat dénaturé. Prédiction seulement inférée + texture non
   préservable : original présenté, on apprend.

## Transparence sur la carte

- Badge **« Reconstituée pour toi »**, titre déjà adapté
  (« Salade dinde émincée crudités »), ingrédients affichés = version
  reconstituée, allergènes/prix/courses recalculés.
- Phrase Daily au conditionnel, jamais une certitude sur le goût :
  « J'ai cru comprendre que tu aimes moins thon, alors je te propose
  … déjà reconstitué pour toi : dinde émincée à la place de thon,
  même texture. Si je me trompe, dis-le-moi, je remets l'original. »
- Actions : **Voir l'original**, **C'est juste**, **Pas vrai**.

## Confirmation / infirmation (`enregistrer_retour`)

| Retour | Effet |
|---|---|
| « C'est juste » | prédiction confirmée fort (poids 2), substitut aimé |
| « Pas vrai » | correction : plus jamais de reconstitution goût de cet ingrédient, explicite « j'aime » |
| Swipe droite sur reconstituée | confirmation **faible** (aimer l'adaptée ne prouve pas détester l'originale), substitut aimé, signal remplacement v2 |
| Swipe gauche sur reconstituée | **ambigu** (substitut ? type de plat ? autre ingrédient ?) : confiance légèrement baissée, substitut pénalisé faiblement, original pas accusé à tort |
| Swipe droite sur originale incertaine | infirmation nette du suspect (poids 2) |
| Swipe sur originale | observation normale, attribution différentielle |
| Voir l'original | aucun apprentissage, prédiction en attente |

## Simulation (utilisateur synthétique, dégoûts cachés thon + champignons)

Deck de 6 cartes : acceptées **2/6 avant → 6/6 après**
reconstitution pré-swipe, 4 cartes reconstituées goût, 2 originales,
**fausses adaptations 0, violations allergie 0, texture minimale des
reconstituées 0,83**. Banc d'essai déterministe, aucune donnée réelle.

## Branchement demandé à Claude

1. Table 448 (PR #4) : ajouter par aliment `texture_principale`,
   `textures_secondaires` (vecteur), `forme`, `comportement_cuisson`,
   en plus des rôles culinaires demandés en v3. Texture inconnue =
   pas de reconstitution goût pour cet aliment.
2. Historique réel par membre : observations swipe/cuisson/note avec
   ingrédients du plat **affiché** (reconstitué ou original, le
   distinguer), explicites aime/aime_pas, corrections. Allergies et
   « jamais » restent hors du prédicteur de goût (filtre dur séparé,
   confidentiel).
3. Deck swipe : appeler `preparer_deck()` avant affichage ; badge,
   phrase Daily, actions Voir l'original / C'est juste / Pas vrai ;
   retour branché sur `enregistrer_retour()` ; cartes bloquées ou à
   éviter hors deck avec raison, jamais en silence.
4. Écran « Mes goûts » : prédictions visibles et corrigeables
   (« Daily croit que tu n'aimes pas le thon — vrai / faux »), seuils
   0,75 / 0,55 / texture 0,70 réglables après mesure sur testeurs
   (taux de « pas vrai » = fausses adaptations à surveiller).
5. Rejouer les 70 tests + simulation sur catalogue complet, mesurer
   acceptation deck, fausses adaptations, texture moyenne, violations
   (cible 0), puis feu vert Jérémy. Rien en production avant.
