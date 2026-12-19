# Audit technique — PR #13

Date : 19 décembre 2026
Branche auditée : `muse/moteur-unifie`
Périmètre : prototype atelier uniquement. Aucun branchement applicatif,
aucune mise en production et aucune fusion.

## Défauts corrigés

1. Fusion des prédictions : la version initiale agrégeait séparément la
   probabilité, l'incertitude et la preuve directe. Elle pouvait donc
   fabriquer une preuve composite entre deux membres du foyer. Les
   observations sont maintenant conservées séparément et une décision
   automatique doit être justifiée par une seule observation cohérente.
2. Validation des profils : les champs de sécurité mal formés et les
   probabilités/incertitudes hors plage sont maintenant bloqués en
   fail-closed.
3. Priorité goût/prédiction : un aliment aimé ne contourne plus une
   prédiction qui nécessite confirmation ni une prédiction actionnable.
4. Budget : le plafond strict s'applique aussi aux compléments et au coût
   cumulé du repas ; un prix ou un budget inconnu bloque.
5. Feedback : le signal distingue désormais swipe positif et négatif.
6. Audit : une carte en attente de confirmation est explicitement
   non-auditable, et non déclarée sans erreur.
7. Complétude : un ajout ne peut pas réintroduire un ingrédient déjà
   présent sous un autre rôle.
8. Audit final : composition bien formée, confirmation absente d'une carte
   acceptée et union allergènes recalculée puis comparée au résultat annoncé.

## Vérification automatisée

Le workflow `.github/workflows/test-moteur-unifie.yml` lance les suites
du moteur unifié et des garde-fous de texture sous Python 3.12.
La première exécution a détecté deux défauts dans les attentes de test et
dans le comptage des confirmations du simulateur ; ils ont été corrigés.
La validation finale du dernier commit doit être confirmée dans GitHub
Actions avant de considérer la PR prête.

## Limites restantes — à attaquer ensuite

- Alimenter le pipeline avec la vraie source de vérité allergènes,
  étiquetage et prix de la PR #4 ; la table de substitution ne remplace
  pas les données fabricants.
- Mesurer le coût réel par portion (quantités, pertes, portions) plutôt
  que sommer des prix unitaires approximatifs.
- Valider les 448 profils texture par préparation avec le chef et
  documenter la provenance des valeurs.
- Calibrer les prédictions sur un jeu de swipes testeurs indépendant
  (Brier/ECE, couverture, faux positifs, faux négatifs).
- Tester des recettes réelles, les variantes de cuisson, les conflits
  entre membres et les cas de contamination croisée.
- Définir les contrats d'entrée/sortie entre ce prototype et le futur
  moteur applicatif, sans brancher l'app à ce stade.

## Décision de revue

La PR a progressé et les défauts de logique ci-dessus sont corrigés dans
la branche de travail. Elle ne doit pas être fusionnée tant que la CI du
dernier commit n'est pas verte, que la source de vérité allergènes/prix
n'est pas clarifiée et que les scénarios réels n'ont pas été validés.
