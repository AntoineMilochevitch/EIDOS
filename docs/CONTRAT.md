# Contrat LLAPI • EidosV1

Un pas de décision représente 0,1 seconde du monde. Chaque agent vivant demande simultanément une décision, dormeurs compris pour permettre le réveil. Utiliser les identifiants ML-Agents de la vie courante, jamais l'index de ligne d'un lot, pour rattacher une mémoire. Une mort produit une entrée terminale. Le monde redémarre avec la graine suivante à l'extinction en mode Python. En démonstration autonome, l'horloge s'arrête à l'extinction.

## Observation locale

Un seul vecteur de 36 flottants par individu. Indices à partir de zéro.

| Indices | Sens |
|---|---|
| 0–5 | Énergie, hydratation, santé, repos, endurance, sécurité |
| 6–7 | Stress et proxy de dopamine lié à la baisse d'inconfort |
| 8–11 | Âge / 100, facteur de forme, fruits / 4, bois / 5 |
| 12–15 | Luminosité, endormi, sommeil accumulé admissible ce cycle, durée de maladie restante / 100 |
| 16–17 | Eau |
| 18–19 | Fruits disponibles |
| 20–21 | Refuge |
| 22–23 | Prédateur |
| 24–25 | Autre individu vivant |
| 26–27 | Stock non vide du refuge local, rayon de perception / 14 |
| 28–31 | Sensibilité au danger, curiosité de base, force de base, sociabilité |
| 32–35 | Obstacle à une unité vers la droite, le haut, la gauche et le bas |

Chaque paire de coordonnées est le déplacement vers l'objet local le plus proche divisé par le rayon de perception. Sans cible, les deux valeurs sont nulles. Une cible exactement superposée à l'individu est ambiguë dans cette première version. Un futur contrat devra ajouter les masques de présence. Le contrôleur ne reçoit ni position absolue, ni identité numérique, ni état global.

## Action hybride

Deux flottants pour le mouvement X/Y, avec norme limitée à 1. Une branche discrète à onze choix.

| Valeur | Action |
|---|---|
| 0 | Marcher ou rester immobile avec mouvement nul |
| 1 | Courir si l'endurance suffit |
| 2 | Cueillir un fruit à proximité |
| 3 | Consommer un fruit porté |
| 4 | Boire près d'un point d'eau |
| 5 | Dormir, sauf réveil imposé par une blessure récente |
| 6, 7 | Déposer ou retirer un fruit dans le refuge proche |
| 8 | Donner un fruit au voisin proche |
| 9 | Couper un arbre proche pour obtenir du bois |
| 10 | Construire un refuge sur l'herbe avec trois unités de bois |

Une interaction impossible reste sans effet. Les stocks sont partagés. Une priorité tournante arbitre les conflits au même pas. La récompense provisoire est la baisse d'inconfort avec 0,0001 par pas vivant ou −2 au décès. Le calcul actuel est dans Unity. Le bonus de curiosité, le facteur d'actualisation et l'optimisation seront ajoutés côté entraînement.