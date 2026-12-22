# Contrat LLAPI • EidosV2

Une décision représente 0,1 seconde du monde. De 1 à 16 places au début de la population sont pilotées par Python. Les autres individus suivent la référence locale C#. Les dormeurs restent dans les lots pour permettre le réveil. Utiliser les identifiants de vie ML-Agents, indépendamment de l'ordre des lignes. Une mort produit une entrée terminale. Le monde redémarre avec la graine suivante lorsque la dernière place contrôlée meurt, même si d'autres habitants restent en vie. En démonstration autonome, l'horloge s'arrête à l'extinction.

## Observation locale

Un seul vecteur de **111 flottants** par individu. Indices à partir de zéro. Les anciens lots de 36 valeurs ne sont pas compatibles.

| Indices | Sens |
|---|---|
| 0–5 | Énergie, hydratation, santé, repos, endurance, sécurité |
| 6–7 | Stress et proxy de dopamine lié à la baisse d'inconfort |
| 8–11 | Âge / 100, forme, fruits / capacité, bois / 6 |
| 12–15 | Luminosité, endormi, sommeil admissible ce cycle, fraction de maladie restante |
| 16–25 | Cinq couples X/Y vers eau, fruits, refuge, prédateur, voisin |
| 26–27 | Stock non vide du refuge visible, rayon de perception / 14 |
| 28–31 | Sensibilité au danger, curiosité de base, force de base, sociabilité |
| 32–35 | Obstacle à une unité vers la droite, le haut, la gauche et le bas |
| 36–40 | Présence visuelle pour les cinq couples 16–25 |
| 41–48 | Directions X/Y sur huit secteurs pour bruit de prédateur, activité humaine, odeur de fruit et proximité d'eau |
| 49–50 | X/Y vers l'herbivore visible le plus proche |
| 51–54 | Cap X/Y, vitesse X/Y divisée par 7 |
| 55–60 | Contact obstacle, douleur, tâche en cours, progression, action / 23, herbivore visible |
| 61–65 | Pierre / 5, fibres / 5, herbes / 3, poisson / capacité, fraction de gourde |
| 66–69 | Possession de gourde, hache, panier, durée de blessure / 5 |
| 70–75 | Biome local en codage exclusif, prairie, forêt, rive, hauteurs, marais, grotte |
| 76–78 | Météo en codage exclusif, clair, pluie, canicule |
| 79–86 | Distance libre / portée, huit rayons du bord droit au bord gauche du champ de vision |
| 87–110 | Disponibilité courante des 24 verbes, dans l'ordre ci-dessous |

Les déplacements visuels sont relatifs à l'individu, divisés par la portée et exprimés dans les axes du terrain. Les indicateurs de présence distinguent une superposition d'une absence. Arbres et rochers occultent la vue. La perception de proximité à portée de main s'étend derrière l'individu. Les rayons mesurent la traversabilité, donc s'arrêtent aussi à l'eau. L'audition et les indices de nourriture et d'eau donnent une direction approximative sans distance. Au sommeil, les cibles visuelles disparaissent et l'alerte sonore de prédateur reste active. Les capteurs de contact, l'état du corps et les conditions locales restent accessibles.

## Action hybride

Deux flottants pour le mouvement X/Y, avec norme limitée à 1. Une branche discrète à **24 choix**. Le vecteur de disponibilité est une observation. Une future politique devra appliquer elle-même le masque aux logits si elle souhaite exclure les actions impossibles.

| Valeur | Action et conditions par défaut |
|---|---|
| 0, 1 | Marcher ou rester immobile, courir si l'endurance suffit |
| 2, 3, 4 | Cueillir un fruit, manger le poisson en priorité puis un fruit, boire à la rive |
| 5 | Dormir en l'absence de blessure récente |
| 6, 7, 8 | Déposer ou retirer un fruit au refuge, offrir un fruit à un voisin |
| 9, 10, 11 | Couper un arbre, bâtir un refuge sur l'herbe avec 3 bois, extraire une pierre |
| 12 | Glaner des fibres et éventuellement une herbe, avec risque d'intoxication |
| 13, 14, 15 | Fabriquer une gourde avec 2 fibres, remplir à la rive, boire une dose |
| 16, 17 | Fabriquer une hache avec 1 bois et 1 pierre, tresser un panier avec 3 fibres |
| 18, 19 | Pêcher à la rive si le stock le permet, se soigner avec une herbe |
| 20, 21, 22 | Au refuge, allumer un feu avec 1 bois, poser un lit avec 3 fibres, installer un coffre avec 2 bois |
| 23 | Interrompre la tâche ou se réveiller |

Une tâche immobilise l'individu jusqu'à son terme. Seuls une course, une annulation, une attaque ou la perte des conditions nécessaires l'interrompent. La cible est contrôlée à chaque pas. La consommation et les gains interviennent à la fin. Une priorité tournante arbitre les conflits. Le sommeil est maintenu par le verbe 5 à chaque pas et peut être quitté librement.

La récompense provisoire est la baisse d'inconfort avec 0,0001 par pas vivant ou −2 au décès par défaut. Les coefficients sont réglables dans Unity. Le bonus de curiosité, le facteur d'actualisation et l'optimisation restent à développer côté entraînement.