# Phase 9.1 • Anticiper un repas avec LeWM

[Consulter l'onglet Imagination sur cinq jours](mesures/imagination-j5.html). Les sessions persistantes proposent un diagnostic facultatif. Seules les copies expérimentales exécutent les gestes proposés.

## Bilan

**La planification alimentaire améliore l'accès aux fruits dans ces expériences. La sécurité reste à travailler.** Les morsures sont concentrées sur Hunt 43, qui demande un arbitrage entre les ressources et les prédateurs. La phase suivante doit aussi vérifier les détours et la consommation d'eau avant une activation durable.

### Test sur trois populations existantes

Deux instantanés par population, à J5 puis J10, servent à rejouer séparément J6 et J11. Chaque essai démarre deux fois avec les mêmes personnes, souvenirs, stocks, états GRU, poids LeWM, préférences, coefficients moteurs et état initial du générateur aléatoire. Le premier groupe conserve sa politique. Le second réévalue ses gestes alimentaires chaque seconde. Les poids neuronaux restent figés dans les deux copies pendant la journée, y compris au sommeil. L'état du corps, les affects, la mémoire récurrente et les souvenirs Unity évoluent normalement. Aucun des mondes d'origine n'est modifié.

| Mesure cumulée sur les six paires | Témoin | Avec propositions actives |
|---|---:|---:|
| Récoltes réussies | 19 | 72 |
| Repas enregistrés par Unity | 116 | 170 |
| Demandes de repas sans provisions | 241 | 79 |
| Temps avec moins de 15 % d'énergie | 6,62 % | 1,11 % |
| Temps avec moins de 15 % d'eau | 0,14 % | 0,21 % |
| Prises de boisson | 232 | 197 |
| Morsures | 1 | 9 |
| Décès par faim | 3 | 1 |

La durée observée atteint 34 576 secondes vécues pour le témoin et 35 125 avec le module actif. Les taux sont pondérés par ces durées. Les six paires réutilisent des personnes et des lieux. J11 part de la sauvegarde originale à J10 et ne prolonge pas l'expérience active de J6. Les trois populations ne permettent pas d'estimer un gain de survie général.

Les [résultats de J6](mesures/imagination-transfert-v4.json) et [ceux de J11](mesures/imagination-transfert-j11.json) donnent les causes des décès par branche. Sur Hunt 43, les morsures passent de 1 à 8 à J6 et de 0 à 1 à J11. Aucun décès par attaque dans ces copies. Les détours vers les ressources peuvent modifier l'exposition ultérieure même si le module s'abstient en présence d'un signal de danger. Ce mécanisme reste à vérifier.

### Expériences contrôlées dans Unity

24 nouvelles cartes de test, graines 92000 à 92023, chacune avec 16 agents en espaces séparés. Huit conditions, deux individus par condition et par carte. Les modèles démarrent ici sans vécu individuel, avec les traits de départ issus de la même population. Ce banc mesure une tâche courte dans un environnement simplifié. La rareté des repas du témoin en quinze secondes ne représente pas sa performance en vie libre.

| Situation initiale | Repas en 15 s, témoin | Repas avec planification | Classement des actions |
|---|---:|---:|---:|
| Fruits visibles et accessibles | 0/48 | 37/48 | 74,8 % |
| Fruits visibles derrière une case d'eau | 0/48 | 29/48 | 45,9 % |
| Fruits cachés par un rocher, odeur perceptible | 0/48 | 33/48 | 54,0 % |
| Fruits à portée | 0/48 | 35/48 | 72,5 % |
| Nourriture déjà portée | 1/48 | 29/48 | 66,8 % |

Les trois conditions de contrôle, absence de signal alimentaire, satiété et soif urgente, n'ont produit aucune substitution initiale. La carte avec barrière reste difficile. Le module actif entraîne en moyenne 1,06 contact avec un obstacle en quinze secondes, contre 0,17 chez le témoin.

Deux mesures distinctes sont réalisées. Pour le classement, chaque alternative est exécutée comme premier geste depuis le même état Unity. La GRU reprend la main pour quatre secondes avec les mêmes tirages initiaux. On compare les paires d'actions dont le score observé diffère de plus de 0,025. Pour les repas, le modèle peut réviser son choix chaque seconde sur quinze secondes. Une mauvaise première décision peut donc être corrigée. Toutes les [branches de test](mesures/imagination-unity-v4.json) détaillent le nombre de comparaisons et les effets mesurés.

## Architecture et limites

- **Prévision.** À partir de l'observation locale, de la mémoire GRU et d'une action, LeWM fait avancer son état latent d'un pas. Une tête auxiliaire combine ces représentations avec des indices locaux, notamment l'orientation, les distances, le stock et les rayons de collision. Elle estime la proximité visible et le contact à une seconde, puis la possibilité de cueillir, une hausse de stock et un apport alimentaire dans les cinq secondes. Un apport désigne ici une hausse supérieure à cinq points d'énergie avec la digestion, et non le simple envoi du verbe manger.
- **Apprentissage.** La tête est entraînée hors ligne sur 67 322 fenêtres archivées de 30 cartes. Seules les expériences de veille suivies d'un sommeil profond dans la même vie entrent dans le rejeu. Les poids de la GRU et de LeWM restent inchangés. Cette tête demeure fixe pendant les sessions. Le mécanisme habituel de consolidation au sommeil peut continuer pour les autres modules. Trois cartes sont réservées à la sélection de l'époque et trois autres au test interne.
- **Contrôle indépendant.** Sur 21 788 décisions de six autres cartes, la réduction d'erreur quadratique par rapport à la moyenne d'entraînement atteint 66,6 % pour la proximité, 64,4 % pour le contact, 47,3 % pour la portée de cueillette, 21,0 % pour le stock et 17,2 % pour le repas. Ces gains prédictifs ne sont pas des taux de réussite. Voir les [mesures du modèle](mesures/imagination-modele.json).
- **Choix.** Jusqu'à vingt propositions regroupent l'action échantillonnée par la politique, huit directions en marchant, huit en courant, une attente et deux interactions alimentaires. Le score privilégie l'apport anticipé et les occasions de récolter selon le besoin, avec des termes de valence, santé, eau, douleur, peur et contact. Les coefficients, les candidats et les seuils de prudence sont des choix d'ingénierie. Aucun trajet ni ordre de gestes n'est imposé. Seule la première action est évaluée explicitement. Les plans composés de plusieurs actions futures restent à développer.
- **Échec immédiat.** Une [première version](mesures/imagination-transfert.json) améliorait les récoltes mais produisait 425 tentatives de manger à vide à J6. Les expériences archivées montrent 290 refus sur 290 essais à vide. Le module estime donc aussi, selon le verbe et le stock, la probabilité qu'une activité ne démarre pas. Cette estimation utilise la durée actuelle de la cueillette et du repas, toutes deux supérieures à une seconde. Elle réduit le score d'un geste risqué sans retirer le verbe. À J6, les tentatives à vide sont passées à 33. Les [premières arènes](mesures/imagination-unity.json) emploient d'autres graines que le test final.
- **Observation seule.** Sur la graine 42, le diagnostic analyse 6 903 situations en cinq jours et propose 5 259 changements. Les prévisions de 6 798 gestes exécutés disposent de cinq secondes de suivi sans décès ni frontière de jour. Par comparaison à la précédente session sans diagnostic, l'état Unity, les poids, les mémoires, le générateur et les mesures communes sont identiques à J5, hors vitesse d'exécution. L'onglet Imagination ne présente pas le gain hypothétique comme un gain observé.

## Reproduire localement

Depuis la racine du projet, avec le lecteur Unity, les traces et les modèles locaux, exécuter dans PowerShell. Le fichier `runs/imagination/food-v4.pt` est déjà entraîné. Donner un autre nom de destination pour conserver le modèle précédent.

```powershell
.\.venv\Scripts\python.exe python\check_imagination.py
.\.venv\Scripts\python.exe python\food_model.py --extra runs/lewm/affects01 --output runs/imagination/food-reproduction.pt
```

Démarrer une nouvelle vie en observation seule. Le modèle additionnel est embarqué dans la sauvegarde, y compris pour la reprise avec `--resume`.

```powershell
.\.venv\Scripts\python.exe python\life.py --run imagination04 --population 16 --seed 46 --lewm runs/lewm/affects02/lewm-alert.pt --adapt-lewm --emotion-policy adaptive --imagine-food runs/imagination/food-v4.pt --days 10 --open
```

Rejouer les tests actifs dans des copies temporaires, sans modifier la simulation persistante. Pour J11, employer les trois fichiers `day10.pt` du même ensemble.

```powershell
.\.venv\Scripts\python.exe python\probe_imagination.py --worlds 24 --seed 92000 --output tmp/arenes.json
.\.venv\Scripts\python.exe python\probe_food_transfer.py runs/life/adaptive40Normal42/day5.pt runs/life/adaptive40Normal45/day5.pt runs/life/adaptive40Hunt43/day5.pt --output tmp/transfert.json
```