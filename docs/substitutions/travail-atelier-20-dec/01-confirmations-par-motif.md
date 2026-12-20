# 1. Confirmations par motif — tableau à trancher (20 déc. 2026)

Prototype atelier PR #14 : rien branché à l'app, rien en production,
aucune fusion. Décisions proposées à valider par Jérémy et le chef,
groupe par groupe, jamais paire par paire.

## Base reconstruite, honnêtement

Le CSV « 1 151 confirmations / 4 199 » relu par Claude n'est pas
présent localement (recherché dans l'audit catalogue, les cas
limites et le message PR #14 : aucune trace des deux nombres).
Aucune base locale ne le reproduit :

- toutes paires ordonnées de la table 448 (448 x 447 = 200 256) :
  7486 automatiques, **10877 confirmations**, 181893 refusées ;
- les 100 ingrédients du jeu d'essai x table : 1 482 automatiques,
  2 611 confirmations (4 093 non refusées, proche de 4 199 mais
  pas 1 151 confirmations) ;
- le jeu d'essai étiqueté lui-même : 295 bons / 300 mauvais,
  94 + 26 confirmations voulues après les décisions du 20 déc.

Le 4 199 vient donc vraisemblablement d'un menu de candidats
restreint côté gros moteur (non accessible ici). La base retenue
pour trancher par motif est la base complète 448 x 447 : elle
couvre toutes les confirmations que le moteur d'atelier peut
produire, sans profil foyer (allergènes/régimes/grossesse restent
fail-closed en amont, non testables sur la table 448 seule).
Les nombres sont donc des plafonds de paires possibles, pas des
fréquences d'affichage réelles.

## Tableau par motif

| Motif | Nombre | Part | Scores | Décision proposée | 3 exemples (max / médian / min) | Raison |
|---|---:|---:|---|---|---|---|
| `similarite_texture` | 5661 | 52.0 % | 0.550-0.697 | Jamais auto en l'état ; auto seulement en contexte précis à valider (même fonction ET même profil, plat mijoté/soupe où la texture finale est fondante, titre et quantité recalculés) | anchois -> blanquette de veau (0.697) ; mascarpone -> compote d’ananas (0.602) ; épaule d’agneau -> saucisses fumées de porc (0.550) | Score 0,55-0,70 : sous le seuil auto par construction. Le groupe mélange protéines entre elles, légume<->protéine, pâtes<->protéine, sauce<->fromage frais : la texture seule ne dit ni le goût, ni le régime, ni le rôle. Baisser le seuil en bloc ferait passer anchois -> blanquette de veau (0,697). |
| `aromate_dosage_a_confirmer` | 1652 | 15.2 % | 0.060-1.000 | Jamais auto ; et refus (pas confirmation) quand le score est < 0,55 | ail -> asperges blanches (1.000) ; merlu -> gingembre (0.429) ; échalote -> tortillas (0.060) | Un aromate dosé en cc/pièce (ail, gingembre, échalote, citronnelle) n'a pas le volume d'un ingrédient principal, et inversement. 1 652 paires incluent des scores jusqu'à 0,06 (ail -> baguettes) : proposer ça en confirmation pollue le menu, il faut refuser sous le seuil au lieu de forcer la confirmation. |
| `famille_legume_croquant_feuille_confirmation` | 1266 | 11.6 % | 0.467-0.723 | Jamais auto (décision 4 du 20 déc. déjà tranchée) | blettes -> ail (0.723) ; oseille -> kimchi (0.594) ; épinards -> champignons de Paris (0.467) | Croquant/feuille cru vers légume à cuire (ou inverse) change la cuisson, l'eau rendue et la tenue. Même profil cru/feuille reste évaluable en auto, ce groupe-ci est le changement de profil. |
| `saveur_differente_a_confirmer` | 1068 | 9.8 % | 0.707-1.000 | Jamais auto ; auto en contexte précis seulement pour ail <-> échalote en base cuite dosée, si le chef le valide | ail -> gingembre (1.000) ; paprika -> herbes de Provence (1.000) ; épices tandoori -> poudre de noisettes (0.707) | Épice->épice et herbe->herbe gardent la texture (score souvent 1,00) mais changent la saveur dominante du plat : c'est exactement ce que l'utilisateur doit trancher. Cacahuète <-> pistache ajoute un allergène différent. |
| `meme_fonction_confirmation` | 573 | 5.3 % | 0.510-0.549 | Jamais auto | anchois -> moules (0.549) ; sauté de chevreuil -> wontons aux crevettes surgelés (0.534) ; champignons de Paris -> poivrons (0.510) | Même fonction mais score 0,50-0,55, sous le seuil de confirmation ordinaire : surtout des protéines entre elles (charcuterie <-> viande grillée, poisson <-> mollusque). La confirmation explicite est déjà le rattrapage, pas une marche vers l'auto. |
| `famille_fromage_frais_fondant_confirmation` | 420 | 3.9 % | 0.555-0.587 | Jamais auto (décision 3 du 20 déc. déjà tranchée) | beaufort -> cottage cheese (0.587) ; sauce yaourt -> maroilles (0.587) ; yaourt grec -> mozzarella allégée râpée (0.555) | Frais <-> fondant/râpé/salé : tenue à la cuisson, eau, sel et gratinage différents, scores 0,555-0,587 seulement. |
| `meme_ingredient_transforme` | 206 | 1.9 % | 0.302-1.000 | Auto en contexte précis uniquement sur liste blanche de vraies mêmes bases (tomates -> coulis/concentré, pomme -> compote…) avec quantité ajustée affichée ; jamais auto sur le motif brut | betterave rouge -> oignons rouges (1.000) ; pâte à gyoza -> pâtes cuites (0.420) ; pâte de curry rouge -> oignons rouges (0.302) | Le motif se déclenche sur un mot partagé : betterave rouge -> oignons rouges, mozzarella râpée -> noix de coco râpée (score 1,00 !). Sans liste blanche, l'auto serait dangereux ; avec, tomates -> coulis est un vrai bon cas. |
| `fromage_fonction_differente` | 28 | 0.3 % | 1.000-1.000 | Jamais auto | beaufort -> feta (1.000) ; mozzarella -> roquefort (1.000) ; roquefort -> reblochon (1.000) | Fondant doux <-> salé émietté (feta, roquefort) à score 1,00 : sel et caractère changent complètement le plat. |
| `cas_particulier_confirmation_chef` | 3 | 0.0 % | 0.406-0.639 | Jamais auto (décision 8 du 20 déc. déjà tranchée) | œufs -> tofu soyeux (0.639) ; tofu ferme -> champignons de Paris (0.577) ; lait -> lait de coco (0.406) | Lait -> lait de coco, œufs -> tofu soyeux, tofu ferme -> champignons : goût, liaison et protéines changent, l'utilisateur tranche. |

**Total : 10877 confirmations sur 200 256 paires ordonnées**
(7486 automatiques, 181893 refusées).

## Ce que le regroupement révèle, au-delà des décisions déjà prises

1. **`aromate_dosage_a_confirmer` force des confirmations absurdes**
   (score jusqu'à 0,06) : le garde-fou écrase le refus par score.
   Proposition : confirmation seulement si score >= 0,55, refus
   en dessous. Même remarque, plus douce, pour
   `famille_legume_croquant_feuille_confirmation` (min 0,467) et
   `meme_ingredient_transforme` (min 0,302).
2. **`meme_ingredient_transforme` est un motif lexical, pas
   culinaire** : mot partagé = faux positifs à score 1,00
   (mozzarella râpée -> noix de coco râpée). Liste blanche de
   vraies mêmes bases ou rien en auto.
3. **Le plus gros groupe (`similarite_texture`, 5 661) n'a aucun
   garde-fou** : c'est la zone 0,55-0,70 brute, dominée par
   protéine->protéine (2 161), légume<->protéine (760),
   pâtes<->protéine (528), sauce<->fromage frais (436). Aucun
   abaissement de seuil global n'est défendable ; seuls des
   contextes précis (même fonction + même profil + plat mijoté)
   pourraient passer en auto, à tester sur recettes (tâche 2).
4. Les motifs déjà tranchés le 20 déc. (fromages frais/fondant,
   légume croquant/feuille, 3 cas particuliers) représentent
   420 + 1 266 + 3 = 1 689 paires : jamais auto, sans rouvrir.

Reproduction : `python3 script-taches-1-2.py` régénère ce
tableau et le CSV jumeau depuis le moteur et la table de l'audit
catalogue local. Limite : sans le menu de candidats du gros
moteur ni profil foyer, ces nombres ne prédisent pas ce qui
s'affiche chez un testeur.
