# Photos des plats — plan d'action OVH (17 décembre 2026)

État connu ici, sans inventer l'OVH : `assets/photos` = 4 fichiers webp, index 6 clés,
**6 titres couverts sur 3 429** du catalogue03 local (0,17 %). La liste OVH
(table Supabase `photos_plats`, bucket public `photos`) n'est pas accessible depuis
cet audit : **on ne sait pas quelles recettes ont une photo OVH, ni si elle correspond
au plat**. Tout ce qui suit sert à produire cette liste, pas à la deviner.
Fichier de travail : `photos-action-ovh.csv` (9 lignes connues pré-remplies, à étendre
à tout le catalogue après l'export).

## Ordre d'affichage (js/photos-pro.js, relu)
1. Photo de l'utilisateur.
2. `assets/photos/<slug du titre, 80 caractères>.webp` via `assets/photos/index.json`
   (une photo peut servir à plusieurs variantes).
3. Photo OVH Supabase `photos/<slug tronqué à 70 caractères>.webp`, liste dans la
   table `photos_plats` (colonnes lues par l'app : `slug`, `maj`).
4. Dessin. Un plat assemblé sans photo à son nom reprend la photo du plat classique
   (risque générique : l'assiette montrée peut contenir un autre ingrédient principal).

## Les 6 titres couverts par les assets (4 fichiers)
| N° | Titre | Fichier | Classe provisoire |
|---|---|---|---|
| 99 | Pavés de saumon, riz et brocoli au curry | paves-de-saumon-riz-et-brocoli-au-curry.webp | douteuse (non vue) |
| 5280 | Stoemp aux carottes et chipolatas | stoemp-aux-carottes-et-saucisses.webp | **générique** (partagée) |
| 5322 | Stoemp aux carottes et saucisses de poulet | stoemp-aux-carottes-et-saucisses.webp | **générique** (partagée) |
| 5323 | Stoemp aux carottes et saucisses de dinde | stoemp-aux-carottes-et-saucisses.webp | **générique** (partagée) |
| 5432 | Riz cantonais au poulet | riz-cantonais-au-poulet.webp | douteuse (non vue) |
| 5536 | Poulet à la crème et aux champignons, riz | poulet-a-la-creme-et-aux-champignons-riz.webp | douteuse (non vue) |

Le stoemp est le cas d'école : **une même photo pour chipolatas, saucisses de poulet
et saucisses de dinde** — au mieux générique, au pire incohérente pour 2 des 3 viandes.
À trancher visuellement par Jérémy : soit 3 photos, soit assumer une photo générique
« stoemp aux carottes » sans viande identifiable.

## Voisins non couverts par les assets (OVH inconnu)
| N° | Titre | Classe provisoire | Note |
|---|---|---|---|
| 5324 | Stoemp aux carottes et saucisses de bœuf | absente (assets) | vérifier le slug OVH avant de conclure |
| 5325 | Stoemp aux carottes et merguez | absente (assets) | idem |
| 5462 | Riz cantonais au saumon et petits pois | absente (assets) | ne pas réutiliser la photo « poulet » : incohérente |

## Classes à utiliser pour tout le catalogue
- **absente** : ni asset, ni slug OVH, ni photo du plat classique (dessin affiché).
- **générique** : photo partagée entre variantes ou reprise du plat classique assemblé,
  ingrédient principal possiblement différent de l'assiette.
- **incohérente** : photo présente mais montrant un autre plat/ingrédient principal
  (constat visuel, jamais déduit du seul slug).
- **douteuse** : slug présent mais correspondance non vérifiée visuellement,
  ou titre long tronqué à 70 caractères avec risque de collision entre variantes.

## Procédure d'export des slugs OVH (Claude/Jérémy, avec leurs accès)
1. Exporter la table, en lecture seule, paginé (l'app lit par pages de 1 000) :
   `select slug, maj from photos_plats order by slug;`
   → CSV `slug,maj`. Noter le nombre total et la date d'export.
2. Lister aussi les objets du bucket storage `photos` (noms de fichiers `.webp`)
   pour repérer les orphelins : fichier sans ligne `photos_plats`, et ligne sans fichier.
3. Depuis le catalogue complet (pas l'échantillon) : pour chaque recette active,
   calculer slug assets (80 car.) et slug OVH (70 car., tronqué puis tiret final retiré,
   comme `photos-pro.js`), puis croiser avec l'index assets et l'export OVH.
4. Signaler les **collisions slug 70** : titres différents qui ne diffèrent qu'après le
   70e caractère partagent la même photo OVH (10 titres > 70 caractères sur l'ancien
   catalogue, 0 collision constatée alors ; à re-vérifier sur le catalogue actuel).
5. Remplir `photos-action-ovh.csv` étendu à tout le catalogue, classer chaque ligne
   (absente/générique/incohérente/douteuse), puis **contrôle visuel par échantillon**
   stratifié (toutes les génériques partagées, toutes les collisions, échantillon des
   douteuses) avant de déclarer une photo incohérente.
6. Jérémy fait la recherche/génération de photos sur OVH à partir de la liste classée
   (absentes d'abord, puis génériques à variante de viande, puis incohérentes),
   Claude ré-exporte et re-croise pour vérifier qu'aucun slug n'est écrasé.
   Ne jamais publier de clé d'accès dans un fichier partagé ; export en lecture seule.

## Colonnes du CSV
`numero, titre, type, slug_assets_80, slug_ovh_70, source_photo_effective,
fichier_ou_slug_photo, classe, statut_verification, action, responsable, notes`
— une ligne par recette, `statut_verification` passe de `non_verifie_visuellement`
à `verifie_visuellement` + date seulement après contrôle réel de l'image.
