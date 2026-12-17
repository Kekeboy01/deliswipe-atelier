# Spec Claude — grossesse : cuisson à cœur, tous aliments → hashtags

17 décembre 2026. À implémenter dans les sources lisibles (jamais dans les
copies compactées `js/health.js` / `js/health-templates.js` de l'atelier),
en branche + Pull Request, rien en production sans relecture et feu vert
de Jérémy. Le programme et la table « tous aliments » n'étant pas encore
prêts, cette spec fixe le contrat : quand ils arriveront, ils devront
produire exactement les verdicts de `exemples-attendus-grossesse.json`.

## 1. Le problème corrigé

Règle actuelle (prototype + échantillon corrigé du 17/12) : viande,
poisson ou œufs sans phrase de cuisson à cœur explicite dans les étapes
⇒ hashtag grossesse refusé. Résultat sur l'échantillon de 30 recettes :
tous les wraps/burritos poulet, dinde, bœuf, saumon, œuf, thon sont
refusés, alors que « Fais cuire ou réchauffe filets de poulet » suffit à
cuire le poulet à cœur. La phrase manquante est un défaut de rédaction,
pas un danger du plat : l'app doit **ajouter l'avertissement**, pas
exclure le plat.

Nouvelle règle : on classe chaque aliment et chaque préparation, puis :

- **cuissable à cœur** sans dénaturer le plat ⇒ accordé, avec
  avertissement cuisson obligatoire injecté par l'app ;
- **cru par nature** ou **interdit strict** ⇒ refusé, aucun avertissement
  ne sauve ;
- **inconnu / ambigu** ⇒ refusé (fail-closed), raison affichable.

## 2. Les quatre verdicts

Chaque recette reçoit, pour la grossesse, exactement un verdict :

| Verdict | Hashtag `#grossesse` | Pool profil grossesse | Affichage |
|---|---|---|---|
| `accorde` | émis | incluse | badge grossesse |
| `accorde_avertissement` | émis, **jamais seul** : toujours accompagné de l'avertissement | incluse | badge + avertissement avant sélection, répété dans les étapes |
| `refuse` | non émis | exclue | si atteinte hors pool (recherche, favori, lien partagé) : bandeau refus + raison |
| `inconnu_refuse` | non émis | exclue | bandeau « à vérifier » + ce qui doit être qualifié |

Précisions :

- `accorde_avertissement` couvre trois familles d'avertissement :
  `cuisson_a_coeur` (viande/volaille/poisson/fruits de mer/œufs à cuire),
  `hygiene` (laver crudités, fruits, herbes ; enlever la croûte des
  fromages ; vérifier lait pasteurisé/étiquette), `limiter` (fréquence :
  thon, dorade, bar, foie…). Un plat peut cumuler plusieurs avertissements.
- Pour `limiter` seul (ex. wrap thon en conserve) : plat proposable avec
  avertissement de fréquence, mais **hashtag non émis** — le hashtag reste
  strict « ni interdit ni à limiter », comme décidé dans
  `doc-sante-pour-claude.md` §3. Le champ de sortie distingue donc
  `eligible_profil` et `hashtag_grossesse` (voir §5). Décision à confirmer
  par Jérémy (§10) ; par défaut, appliquer cette lecture.
- Le verdict du plat = **le pire** des verdicts de ses ingrédients,
  composants, sauces et produits tout-fait, dans l'ordre
  `refuse` > `inconnu_refuse` > `accorde_avertissement` > `accorde`.
  Jamais de compensation (« le citron cuit le poisson » : non, un ceviche
  reste refusé).

## 3. Table tous aliments : schéma

Source de vérité unique, un aliment par ligne, pour **tous** les aliments
du catalogue (448 ingrédients actuels de `data/ingredients.json` + ajouts
futurs), pas seulement les 20 du prototype. Champs grossesse à ajouter à
chaque ligne, en plus des champs existants (`al`, `al_possibles`,
`al_inconnu`, nutrition, prix, substitutions) :

```json
{
  "nom": "filets de poulet",
  "al": [], "al_possibles": [], "al_inconnu": false,
  "grossesse": {
    "statut": "cuisson_a_coeur",
    "raison": "Volaille : toujours bien cuite, sans partie rosée (Santé publique France).",
    "avertissement": "Cuis le poulet à cœur : chair blanche partout, jus clair, aucune partie rosée.",
    "conditions": ["cuisson_a_coeur"],
    "source": "spf_grossesse"
  }
}
```

`statut` ∈ `neutre` | `cuisson_a_coeur` | `limiter` | `interdit_strict` |
`inconnu`. Règles de remplissage :

- `inconnu` est la valeur par défaut de tout aliment non encore classé :
  jamais `neutre` par silence. Un aliment absent de la table vaut
  `inconnu` (fail-closed).
- `raison` et `source` obligatoires pour tout statut ≠ `neutre` ; source =
  repère officiel consulté (Santé publique France en priorité), avec la
  mention « sourcé, non relu médicalement » côté affichage.
- Les préparations sont des aliments distincts quand le statut change :
  `saumon` (frais, cuisson) ≠ `saumon fumé` (interdit) ≠ `thon en
  conserve` (limiter) ; `œufs` (cuisson, durs) ≠ mayonnaise maison à
  l'œuf cru (interdit) ; `gruyère` râpé soi-même (hygiène) ≠ `gruyère
  râpé` industriel en sachet (interdit). Ne jamais fusionner ces lignes.
- Les génériques non qualifiés restent `inconnu` : `lait végétal`,
  `fromage` sans précision, `jambon` sans cru/blanc, `mayonnaise` sans
  industrielle/maison, placeholders (`légumes`, `protéine principale`,
  `féculent`, `fruits`).
- Le classement aliment par aliment est dans
  `criteres-grossesse-interdits-stricts-vs-cuisson-requise.md` ; toute
  ligne de la table doit pouvoir s'y rattacher.

Correspondance avec la table livrée en parallèle
(`data/aliments-tous.json`, 448 aliments, `rapport-table.md`) — ses
classes dérivées alimentent les statuts, sans second vocabulaire :

| Classe table | Statut grossesse |
|---|---|
| `alcool = true` | `interdit_strict` |
| `cru_risque = true` et préparation prête à manger crue/fumée/salaison | `interdit_strict` |
| `cuisson_a_coeur_requise = true` | `cuisson_a_coeur` (accordé avertissement, sauf signal cru par nature dans la recette) |
| classe dans `classes_a_verifier` | `inconnu` jusqu'à qualification (fail-closed) |
| aucune classe, ligne qualifiée | `neutre` (hygiène si crudité/fromage/laitier transformé) |

Restent à ajouter à la table pour la grossesse : `limiter` (thon,
dorade, bar, foie), le refus soja du template (tofu ferme/soyeux,
edamame), et les lignes de préparation distinctes du §3 quand elles
manquent. Le programme livré (`tools/hashtags_aliments.py`) doit passer
`exemples-attendus-grossesse.json` ; en cas d'écart, ce sont les exemples
attendus qui font foi, pas l'inverse.

## 4. Détection côté recette

Le moteur lit, dans cet ordre, et additionne (union) :

1. **Ingrédients** (champ 4) résolus dans la table, y compris
   `méta.allege.ings` quand la version allégée est affichée.
2. **Composants et sauces** : `méta.sauces`, composants `plat_type`,
   groupes de substitutions appliqués, produit tout-fait choisi (avec son
   delta allergènes/statuts).
3. **Signaux de préparation dans le titre et les étapes**, uniquement
   comme signaux de **refus ou de qualification**, jamais pour accorder :
   - refus si le plat impose le cru ou le pas-cuit-à-cœur : `tartare`,
     `carpaccio`, `ceviche`, `sashimi`, `sushi` au poisson cru,
     `saignant`, `bleu` (viande), `rosé` appliqué à une viande/volaille,
     `jaune coulant`, `œuf mollet`, `œuf à la coque`, `mariné cru`,
     `fumé` appliqué à un poisson/viande prêt à manger ;
   - pas un refus : `légumes crus`, `crudités` (→ avertissement laver),
     `œufs durs` (→ cuisson satisfaite, avertissement dur à cœur),
     `bien cuit`, `à cœur` déjà présents (avertissement quand même
     affiché, il ne coûte rien) ;
   - ambigu ⇒ `inconnu_refuse` : `saumon` sans frais/fumé quand le
     contexte ne tranche pas, `jambon` sans précision, `fromage` sans
     précision dans un plat non cuit.
4. **Absence de phrase de cuisson** dans les étapes : **n'est plus un
   motif de refus**. Si l'aliment est `cuisson_a_coeur` et qu'aucun
   signal de cru ne s'y oppose, verdict `accorde_avertissement` et l'app
   injecte l'étape/avertissement de cuisson (voir affichage). C'est le
   cas du Wrap poulet César : « Fais cuire ou réchauffe filets de
   poulet » ⇒ accordé avec avertissement.

Garde-fous de détection :

- Un mot-clé ne doit jamais accorder ce que la table refuse : un tartare
  « bien assaisonné » reste refusé ; de l'alcool « flambé » ou « cuisiné
  longtemps » reste refusé (il en reste après cuisson, note du template).
- Les faux positifs connus sont en tests : crudités, œufs durs, tomate
  crue, « rosé » pour un vin (déjà refusé comme alcool, raison alcool),
  « fumé » pour un paprika fumé (épice, neutre si la table le dit).
- Toute détection incertaine tombe en `inconnu_refuse` avec la raison,
  jamais en accordé silencieux.

## 5. Contrat de sortie du programme

Pour chaque recette, le programme (et plus tard `health.js`) produit au
minimum :

```json
{
  "numero": 0,
  "titre": "Wrap poulet César",
  "grossesse": {
    "verdict": "accorde_avertissement",
    "eligible_profil": true,
    "hashtag_grossesse": true,
    "avertissements": [
      {"type": "cuisson_a_coeur", "aliment": "filets de poulet",
       "texte": "Cuis le poulet à cœur : chair blanche partout, jus clair, aucune partie rosée."},
      {"type": "hygiene", "aliment": "salade romaine",
       "texte": "Lave soigneusement la salade romaine avant de la servir."}
    ],
    "raisons_refus": [],
    "a_qualifier": []
  }
}
```

- `raisons_refus` : liste de `{aliment, statut, raison}` pour `refuse` ;
  `a_qualifier` : ce qui manque pour trancher en `inconnu_refuse`.
- Le hashtag du champ 3 (`sante_grossesse` dans le format actuel,
  `#grossesse` à l'affichage) est **dérivé** de `hashtag_grossesse`,
  jamais saisi à la main ; un tag présent mais faux = ERREUR du
  vérificateur, comme pour les autres tags santé.
- Même logique pour les autres hashtags maladies (union, fail-closed,
  seuils) : cette spec ne change que la grossesse, mais le contrat
  `verdict / eligible / hashtag / avertissements / raisons` doit être le
  même pour tous, pour que l'UI n'ait qu'un seul chemin d'affichage.
- Substitution, retrait, version allégée, tout-fait : **recalcul complet
  depuis zéro** du verdict et des avertissements, refiltrage de chaque
  option proposée par le même chemin que les recettes. Une substitution
  qui introduit un interdit strict fait basculer le plat en `refuse`
  avant d'être proposée (option masquée ou désactivée avec raison).

## 6. Côté profil grossesse dans `health.js`

- Interdits stricts et inconnus : `STRICT_EXCLUSION` réelle dans
  `decide()` ⇒ `exclude`, et `applyPool` / `phasePool` / `swipe` ne
  réintroduisent jamais une recette exclue. L'alcool du template passe
  d'AVOID (simple rétrogradation 0,15) à STRICT_EXCLUSION, avec ajout de
  `cidre` et `rhum` (absents du template actuel) et de tout alcool de la
  table.
- `cuisson_a_coeur` et `hygiene` : **pas une exclusion, pas une
  rétrogradation** — un avertissement via le chemin existant
  `warningBeforeSelection`, affiché avant la sélection dans le swipe et
  en tête de fiche. Ne pas pénaliser le classement : un poulet César
  accordé avec avertissement se propose comme les autres plats.
- `limiter` : avertissement de fréquence, rétrogradation douce permise,
  jamais exclusion silencieuse.
- « Appliquer d'un coup » (`gentleCount` / `applyGentle`) : appliquer ou
  afficher **tout**, y compris les STRICT_EXCLUSION grossesse et les
  aliments du repère absents de la table (`skipped` de `loadTemplate`).
  Comptes affichés avant clic, reste en « À vérifier pour moi » listé
  après clic. Aucun silence (bug vérifié le 17/12 : 13 AVOID grossesse
  dont les 4 alcools laissés en UNKNOWN).
- `recipeFoods()` étendu aux sauces, composants et tout-fait ; placeholder
  ou ingrédient non résolu + profil grossesse actif ⇒ `exclude` avec
  raison affichable.
- Statut des repères affiché « sourcés, non relus médicalement », jamais
  « vérifié » (voir `doc-sante-pour-claude.md` §9).

## 7. Exemples attendus (résumé)

Détail machine dans `exemples-attendus-grossesse.json`. Les deux cas qui
font foi :

- **Wrap poulet César** (échantillon n° 0, prototype recettes-entree) :
  `accorde_avertissement`, hashtag émis avec avertissement cuisson à cœur
  du poulet + laver la salade romaine + vérifier l'étiquette de la sauce
  yaourt. Était refusé avant cette spec.
- **Tartare de bœuf** (exemple construit, hors échantillon) : `refuse`,
  pas de hashtag, exclu du pool, raison « viande crue par nature, la
  cuisson à cœur dénaturerait le plat ».

Autres cas couverts : burrito haricots rouges (accordé), ratatouille
(accordé), velouté saumon (accordé avertissement cuisson), œufs durs
(accordé avertissement), wrap thon en conserve (proposable, avertissement
limiter, pas de hashtag), wrap tofu ferme (refusé, template soja), sauce
au vin blanc (refusé alcool même cuisiné), saumon fumé (refusé), jambon
cru/chorizo (refusé), fromage râpé industriel (refusé), mayonnaise maison
œuf cru (refusé), crudités (accordé avertissement laver), placeholder /
lait végétal générique / ingrédient absent de la table (inconnu refusé).

## 8. Tests obligatoires

1. Exemples attendus : chaque cas du JSON passe, verdict + hashtag +
   avertissements + raisons.
2. Union : ajouter un ingrédient interdit à un plat accordé le fait
   passer en `refuse` ; le retirer puis recalculer le ré-accorde ; aucune
   soustraction manuelle possible.
3. Substitution : remplacer le poulet par du jambon cru dans le César ⇒
   option refusée avant proposition ; remplacer par des pois chiches ⇒
   recalcul, avertissement cuisson disparu.
4. Pièges de détection : crudités ≠ refus, œufs durs ≠ refus, tartare
   « cuit à cœur » dans les étapes reste refusé (titre/préparation prime),
   alcool flambé refusé, paprika fumé non refusé si table neutre.
5. Fail-closed : ingrédient absent de la table, placeholder, générique
   non qualifié ⇒ `inconnu_refuse`, jamais accordé.
6. Profil : simulation grossesse dans l'app — pool sans aucun `refuse` /
   `inconnu_refuse`, avertissement visible avant sélection pour les
   `accorde_avertissement`, « Appliquer d'un coup » sans reste silencieux.
7. Catalogue : nombre de lignes et titres par numéro inchangés, comptages
   grossesse avant/après dans le rapport, échantillon de 30 en régression
   (le César et ses voisins poulet/dinde/bœuf/saumon/œuf basculent en
   accordé avertissement, le tofu reste refusé, le thon en limiter).

## 9. Ce que cette spec ne fait pas

- Elle ne réécrit pas les autres hashtags (diabète, cœliaque…) : règles
  existantes inchangées, seul le contrat de sortie est commun.
- Elle ne promet rien médicalement : repères sourcés Santé publique
  France, non relus médicalement, suivi avec sage-femme/médecin, cas
  particulier toxoplasmose renvoyé au médecin (note du template).
- Elle ne touche ni au moteur de Daily, ni aux scripts compactés, ni à la
  production.

## 10. Décisions à valider (Jérémy / Claude)

1. `limiter` (thon, dorade, bar, foie) : proposable avec avertissement
   sans hashtag (proposé ici) ou hashtag émis avec avertissement ?
2. Tofu/soja : maintien de l'exclusion du template (tofu ferme, tofu
   soyeux, edamame refusés ; sauce soja tolérée) ou assouplissement ?
3. Jambon blanc, pâtés, rillettes : exclusion stricte (template) ou choix
   éclairé affiché dans l'UI ? L'alcool, lui, reste strict dans tous les
   cas.
4. Œuf : jaune coulant / mollet / coque refusés (proposé ici, cohérent
   « œufs toujours bien cuits ») ; mayonnaise industrielle pasteurisée
   accordée avec avertissement étiquette ?
5. Germes de soja et graines germées crues, jus non pasteurisés : à
   classer dans la table sur source officielle avant tout accord.
6. Nom du tag champ 3 : garder `sante_grossesse` (format actuel) avec
   affichage `#grossesse`, ou migrer les noms de tags en une fois ?
