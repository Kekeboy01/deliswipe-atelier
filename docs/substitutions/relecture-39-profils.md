# Relecture des 39 profils de référence — table textures 448

Prototype, rien branché. Relecture du 19 décembre 2026, à valider par Jérémy et le chef.

> **Mise à jour audit profils (19 déc. 2026, soir)** : les anomalies
> ⚠ ci-dessous marquées « à sortir / à séparer » pour poireaux, laitue,
> pommes de terre, beurre, chocolat et tomates fraîches sont corrigées
> (18 profils, 4 nouveaux profils, gate `tools/audit_profils_ingredients.py`
> à 0 erreur, écarts bons du jeu d'essai 21 → 6). Détail :
> `docs/substitutions/audit-profils-19-dec.md`. Restent ouverts :
> farine_poudre, miel/sirop, panure, feta ≠ mozzarella. Le tableau
> ci-dessous décrit l'état **avant** correction (39 profils ; 43 après).

| Profil | Nb | Exemples | Verdict / anomalie |
|---|---:|---|---|
| fruit_juteux | 41 | abricots, ananas, avocat, banane | ⚠ pommes de terre classée fruit_juteux (mot « pommes ») : à sortir vers feculent_racine/puree. Idem vérifier avocat (fondant, pas juteux). |
| legume_cuit_tendre | 34 | ail, asperges blanches, asperges vertes, aubergine | oignon/ail/carottes crus sont croquants : couverts par les vecteurs par préparation (40 pivots). |
| liquide | 32 | bière brune, bouillon de bœuf, bouillon de légumes, bouillon de poisson | ⚠ poireaux et laitue classés liquide : à sortir vers legume_cuit_tendre / legume_feuille. C'est l'écart le plus visible du jeu d'essai. |
| epice | 23 | anis étoilé, cannelle, cardamome, cinq épices | épices poudre entre elles score 1,00 : texture identique, goût différent — le goût/frigo décide, pas la texture. Ne pas présenter comme équivalence culinaire. |
| farine_poudre | 21 | agar-agar, cacao, farine, farine de maïs précuite | ⚠ sucre, sel, levure, cacao mélangés aux farines : séparer sucrant, assaisonnement poudre, liant. Substitution farine→sucre ne doit jamais scorer haut. |
| herbe | 19 | aneth, basilic, cerfeuil, ciboule | herbes fraîches ≠ épices poudre : scores croisés bas, correct ; ciboule proche ciboulette, pas un mauvais remplaçant texture. |
| sauce | 17 | concentré de tomate, coulis de tomate, houmous, ketchup | sauces très hétérogènes (soja liquide vs tahini pâteux) : sous-profils liquide/pâteux à prévoir. |
| feculent_grain | 16 | avoine, biscuits à l’avoine, boulgour, flocons de sarrasin | cohérent en première lecture, à confirmer sur cas réels |
| pain | 15 | baguettes, muffins anglais, pain, pain complet | cohérent en première lecture, à confirmer sur cas réels |
| legume_cru_croquant | 15 | carottes, chou blanc, chou rouge, choucroute crue | endive braisée devient fondante : vecteur par préparation, pas un second profil. |
| viande_mijotee | 14 | blanquette de veau, bœuf à braiser, chapon, cuisses de canard | cohérent en première lecture, à confirmer sur cas réels |
| fromage_frais | 14 | cottage cheese, fromage blanc, fromage blanc 0 %, fromage de chèvre frais | cohérent en première lecture, à confirmer sur cas réels |
| fromage_fondant | 13 | beaufort, beurre, cheddar, chocolat | ⚠ beurre et chocolat en fromage_fondant : créer gras_fondant et chocolat ; feta (granuleuse) ≠ mozzarella (élastique). |
| legumineuse | 13 | edamame surgelés, falafels, fèves cuites, haricots blancs | cohérent en première lecture, à confirmer sur cas réels |
| poisson_floconneux | 12 | bar, cabillaud, colin, dorade | thon/cabillaud/colin cohérents ; thon frais mi-cuit ≠ thon en conserve émietté (vecteurs préparation). |
| puree | 11 | beurre de cacahuète, compote de coings, compote de poires, compote de pommes | ⚠ miel en puree : créer sucrant_liquide ; compotes OK en purée. |
| legume_feuille | 11 | blettes, chicorée frisée, cresson, groseilles | cohérent en première lecture, à confirmer sur cas réels |
| viande_grillee | 11 | bœuf émincé, côte de porc, filet mignon de porc, morceaux de porc | cohérent en première lecture, à confirmer sur cas réels |
| saucisse | 11 | boudin blanc, boudin noir, chipolatas de porc, merguez | cohérent en première lecture, à confirmer sur cas réels |
| pates | 10 | cannelloni, gnocchis, nouilles de blé, nouilles de riz | cohérent en première lecture, à confirmer sur cas réels |
| pate_croute | 9 | feuilles de brick, feuilles de lasagne, pâte brisée, pâte brisée allégée | cohérent en première lecture, à confirmer sur cas réels |
| creme | 8 | béchamel toute prête, crème de marrons, crème fraîche, crème fraîche épaisse | crème fraîche → lait de coco 0,91 validé ; mayonnaise proche en texture mais rôle différent, garde-fou groupe. |
| charcuterie | 7 | bacon, chorizo, jambon blanc, jambon cru | cohérent en première lecture, à confirmer sur cas réels |
| biscuit | 7 | biscuits secs, biscuits à la cuillère, chapelure, flocons d’avoine | ⚠ flocons d'avoine en biscuit : c'est une panure/grain, pas un biscuit ; chapelure idem à reclasser panure. |
| fromage_rape | 7 | cheddar râpé, comté râpé, emmental râpé, fromage râpé allégé | cohérent en première lecture, à confirmer sur cas réels |
| volaille_emincee | 7 | dinde émincée, escalope de dinde, escalopes de dinde, filets de poulet | filets de poulet → thon score 0,82 mais dénaturé en goût/rôle : la texture seule ne suffit pas, groupe culinaire en garde-fou (jeu d'essai). |
| fruit_sec | 6 | abricots secs, algues wakamé séchées, figues séchées, raisin sec | cohérent en première lecture, à confirmer sur cas réels |
| oleagineux | 6 | amandes, cacahuètes, noisettes, noix | cohérent en première lecture, à confirmer sur cas réels |
| poisson_ferme | 6 | anchois, maquereau, pavés de saumon, sardines | saumon cru/fumé/cuit très différents : vecteurs préparation. |
| viande_hachee | 6 | bœuf haché, citronnelle hachée, dinde hachée, haché de sanglier | cohérent en première lecture, à confirmer sur cas réels |
| graine | 6 | graines de chia, graines de courge, graines de lin, graines de pavot | cohérent en première lecture, à confirmer sur cas réels |
| oeuf | 4 | blancs d’œufs, jaune d’œuf, nouilles aux œufs, œufs | cohérent en première lecture, à confirmer sur cas réels |
| huile | 4 | huile de colza, huile de sésame, huile de tournesol, huile d’olive | cohérent en première lecture, à confirmer sur cas réels |
| fruit_mer | 3 | crevettes, noix de Saint-Jacques, wontons aux crevettes surgelés | crevettes élastiques : poulet émincé 0,55 = confirmation seulement, écart assumé. |
| tofu_ferme | 3 | halloumi, paneer, tofu ferme | cohérent en première lecture, à confirmer sur cas réels |
| champignon | 2 | champignons de Paris, sauce aux champignons toute prête | 2 aliments seulement, profil unique spongieux : c'est ce qui fait refuser thon→champignon (0,27) et saumon→champignon (0,29). À garder tel quel. |
| conserve_tomate | 2 | tomates, tomates concassées | ⚠ tomates fraîches et tomates concassées même profil : séparer frais juteux / concassé cuit. |
| mollusque | 1 | moules | 1 aliment (moules) : aucun bon remplaçant ≥0,70 dans le même profil, confirmation/refus honnête plutôt que fausse adaptation. |
| tofu_soyeux | 1 | tofu soyeux | 1 aliment : ne doit pas remplacer une protéine ferme (score bas, correct). |

## Cas de Jérémy (non-régression)

- « Le thon ne devient jamais champignon » : thon → champignons de Paris score 0,27, refusé ; saumon → champignons 0,29, refusé. Le profil champignon spongieux unique protège ce cas.
- Endives aimées, haricots rouges adorés : favoris conservés, aucune reconstitution déclenchée.
- thon → poulet émincé 0,82 accepté en texture, mais filets de poulet → thon (0,82) jugé mauvais au jeu d'essai : asymétrie goût/rôle à traiter par le groupe culinaire, pas par le seul score.

## Corrections proposées avant branchement (par gravité)

1. Sortir poireaux/laitue de liquide, pommes de terre de fruit_juteux (écarts du jeu d'essai).
2. Séparer farine_poudre (farines / sucrants / assaisonnements / liants) et fromage_fondant (beurre, chocolat, feta).
3. Reclasser flocons d'avoine/chapelure en panure, miel en sucrant liquide, tomates fraîches hors conserve.
4. Brancher les 40 vecteurs par préparation, puis remesurer le jeu d'essai : objectif écarts bons < 5, mauvais toujours 0.
