# Affichage profil grossesse — textes et emplacements

17 décembre 2026. Textes proposés à valider par Jérémy (et le chef pour
les visuels) avant intégration. Principe : l'avertissement fait partie de
l'accord — un plat accordé avec avertissement ne s'affiche jamais sans
lui, et le hashtag `#grossesse` ne s'affiche jamais seul quand un
avertissement s'applique. Aucune promesse médicale, avertissement
allergènes non affaibli, repères « sourcés, non relus médicalement ».

## 1. Carte swipe (profil grossesse actif)

- `accorde` : badge discret « Grossesse » (icône + texte, jamais la
  couleur seule).
- `accorde_avertissement` cuisson/hygiène : badge « Grossesse — cuisson
  à cœur » (ou « — à laver », « — étiquette à vérifier » selon
  l'avertissement principal). Le plat se propose normalement, sans
  rétrogradation : l'avertissement informe, il ne punit pas.
- `limiter` : badge « Grossesse — à limiter », pas de hashtag.
- `refuse` / `inconnu_refuse` : **absents du pool swipe**. Aucune carte
  grisée dans le swipe, on ne fait pas défiler des interdits.
- Avant la sélection (chemin existant `warningBeforeSelection`) : si le
  plat a un avertissement cuisson, la confirmation affiche le texte
  complet, ex. pour le Wrap poulet César :

  > **Cuisson à cœur** — Cuis le poulet à cœur : chair blanche partout,
  > jus clair, aucune partie rosée. Lave soigneusement la salade
  > romaine. Vérifie sur l'étiquette que la sauce yaourt est au lait
  > pasteurisé.
  > [Je cuis à cœur, je garde] [Passer]

  Un seul écran, tous les avertissements du plat, pas un écran par
  aliment. Le libellé du bouton dit l'engagement, pas juste « OK ».

## 2. Fiche recette

En tête de fiche, avant les ingrédients, bandeau selon le verdict :

- `accorde_avertissement` :

  > **Grossesse — accordé avec cuisson à cœur**
  > Cuis le poulet à cœur : chair blanche partout, jus clair, aucune
  > partie rosée. Lave soigneusement la salade romaine. Vérifie sur
  > l'étiquette que la sauce yaourt est au lait pasteurisé.
  > Repères Santé publique France, sourcés, non relus médicalement.
  > Suis l'avis de ta sage-femme ou de ton médecin.

- `limiter` :

  > **Grossesse — à limiter**
  > Thon : poisson à limiter pendant la grossesse (polluants). Pas tous
  > les jours, varie les poissons.

- `refuse` (atteint hors pool : recherche, favori d'avant le profil,
  lien partagé, semaine déjà planifiée) :

  > **Grossesse — pas proposé avec ton profil**
  > Tartare de bœuf : viande crue par nature, la cuisson à cœur
  > dénaturerait le plat.
  > [Voir une alternative] — alternatives refiltrées par le même chemin
  > santé, jamais une substitution non vérifiée.

  Le bouton « Cuisiner maintenant » reste accessible seulement après
  lecture du bandeau et confirmation explicite (« Je sais, je cuisine
  quand même ») : on informe, on ne verrouille pas la cuisine de
  l'utilisatrice, mais on ne laisse jamais croire que le plat est
  accordé. Aucun badge grossesse, aucun hashtag sur ces fiches.

- `inconnu_refuse` :

  > **Grossesse — à vérifier**
  > [Aliment] n'est pas encore qualifié dans la base, donc ce plat
  > n'est pas proposé avec ton profil grossesse. Vérifie l'étiquette et
  > la composition avant de décider.

## 3. Étapes de préparation

- L'étape de cuisson existante est complétée, pas remplacée en silence :
  « Fais cuire ou réchauffe filets de poulet. » devient « Fais cuire les
  filets de poulet **à cœur : chair blanche partout, jus clair, aucune
  partie rosée**. » Si aucune étape de cuisson n'existe, une étape est
  injectée avant l'assemblage, marquée visuellement comme ajout
  grossesse (même style que le bandeau, icône + texte).
- Mode cuisson pas à pas : l'avertissement cuisson réapparaît sur
  l'étape concernée, pas seulement en tête de fiche.
- Retrait/remplacement d'ingrédient (⇄) : recalcul immédiat du bandeau
  et des étapes injectées ; si le remplacement fait basculer en refusé,
  l'option est désactivée avec la raison avant le choix, pas après.

## 4. Hashtag et listes

- `#grossesse` affiché uniquement si `hashtag_grossesse = true`, et
  toujours collé à son avertissement quand il y en a un :
  « #grossesse · cuisson à cœur », jamais le hashtag seul dans une liste
  de hashtags générique.
- Libellé encadré partout où la place le permet : « compatible avec les
  repères grossesse de l'app », jamais « bon pour les femmes enceintes »,
  jamais « sans risque ».
- Filtre/recherche grossesse : ne renvoie que `accorde` et
  `accorde_avertissement` ; les `limiter` seulement si le filtre
  « inclure les plats à limiter » est activé explicitement.
- Semaine planifiée avant activation du profil : les plats devenus
  refusés sont signalés dans la semaine avec raison et alternative
  refiltrée, jamais retirés en silence.

## 5. Panneau profil grossesse

- Sous-titre : « Repères sourcés (Santé publique France), non relus
  médicalement », note du template affichée en entier (viandes, poissons
  et œufs toujours bien cuits ; laver fruits, légumes et herbes ; enlever
  la croûte des fromages ; pas d'alcool même cuisiné ; limiter foie ;
  éviter espadon, marlin, siki, requin, lamproie ; toxoplasmose : voir
  avec son médecin).
- « Appliquer d'un coup » affiche les comptes complets avant clic, ex.
  « Appliquer : 11 à favoriser, 5 à limiter, 13 à exclure strictement »,
  et après clic la liste de ce qui reste en « À vérifier pour moi » avec
  la raison. Aucun aliment du repère ne disparaît en silence, y compris
  ceux absents de la table.
- Chaque aliment du panneau dit son statut en mots : « à exclure »,
  « cuisson à cœur », « à limiter », « à vérifier » — pas seulement une
  couleur ou une icône.

## 6. Accessibilité et cohérence

- Jamais la couleur seule : icône + texte court sur chaque badge et
  bandeau ; contraste suffisant ; texte lisible par lecteur d'écran avec
  le verdict en premier (« Grossesse, accordé avec cuisson à cœur : … »).
- Daily peut porter l'avertissement dans sa voix douce (« Un appui, et je
  suis là »), mais le texte de sécurité reste identique mot pour mot
  partout : pas de reformulation créative d'un avertissement santé.
- L'avertissement allergènes reste affiché à sa place habituelle, non
  affaibli : « L'application fait attention mais n'est pas infaillible :
  vérifie toujours les étiquettes. »
