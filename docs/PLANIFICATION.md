# Phase 9.2 • Planifier cinq gestes avec LeWM

[Tableau de bord de la simulation active à J5](mesures/planification-j5.html) · [Entraînement et calibration](mesures/sequence-entrainement.json) · [Référence 9.1](IMAGINATION.md)

**Décision expérimentale** — Garder l’observation seule par défaut. Les agents accèdent mieux à la nourriture que le groupe sans planification. Sur la première carte suivie cinq jours, les morsures et la soif critique augmentent. L’activation reste réservée aux essais.

## Ce qui change dans une décision

1. La GRU de survie et les préférences individuelles produisent le geste initial. En cas de faim avec un indice alimentaire local, le module 9.1 compare ce geste à 19 propositions. Le masque réel autorise ou exclut chaque premier geste.
2. À partir de l’état courant, LeWM fait avancer son état latent cinq fois. Trois prédicteurs récurrents estiment les conséquences pour le corps, les affects, les réserves et les menaces. Ils proposent aussi les gestes suivants et leur faisabilité. Au deuxième geste, le planificateur essaie les deux verbes admissibles les plus probables, puis le plus probable à chaque pas. Si un seul verbe est disponible, les suites coïncident.
3. Le score alimentaire est complété par la moyenne pondérée des variations prévues, avec une actualisation de 0,88 par seconde. La faim, la soif, le tempérament et l’état affectif modulent les coûts. Les pondérations sont des choix d’ingénierie. Chaque variable reçoit un poids de confiance égal à la racine du gain de validation borné entre 0 et 1 à cet horizon. La sécurité subjective est donc ignorée à partir de la deuxième seconde.
4. Le score perd 1,25 écart-type de désaccord entre prédicteurs. Une alternative exige une dispersion inférieure à 0,10, un risque perçu maximal inférieur à 12 %, au plus 2,5 points de plus que le geste initial, et un avantage supérieur à 0,025 plus sa dispersion. Douleur, peur ou insécurité peuvent aussi interdire toute substitution. Ces seuils restent expérimentaux.
5. Le mode actif exécute uniquement le premier geste, puis recommence avec la perception suivante. La mémoire prédictive reçoit l’action exécutée. Les fenêtres d’apprentissage émotionnel qui incluent une substitution sont écartées et le geste remplacé est exclu de l’apprentissage moteur. Le modèle de survie PPO reste gelé.

## Entraînement sur GPU

Trois prédicteurs GRU entraînés pendant 24 époques chacun sur la RTX 5060 Laptop. Les poids retenus aux époques 7, 8 et 13 minimisent l’erreur de validation de chaque membre. LeWM et le modèle alimentaire restent gelés pendant cet entraînement hors ligne.

Les 67 322 fenêtres d’entraînement proviennent de 30 cartes. Elles exigent un sommeil profond ultérieur dans la même vie. Les actions vécues sont fournies pendant l’entraînement et l’évaluation prédictive. Les perceptions futures servent uniquement de cibles. En simulation, le planificateur doit lui-même proposer les gestes suivants. Les prédicteurs de trajectoire restent fixes en vie libre, où la consolidation au sommeil continue pour les modules adaptatifs existants.

Validation sur 3 cartes (10 219 fenêtres), test interne sur 3 autres, test externe sur 6 autres (21 788 fenêtres). À cinq secondes, le gain correspond à la réduction de l’erreur quadratique par rapport à la répétition de l’état actuel.

| Cible sur les cartes externes | Gain à 5 s |
| --- | ---: |
| Satiété | 81,0 % |
| Hydratation | 51,5 % |
| Valence | 49,7 % |
| Soulagement | 42,8 % |
| Douleur | 35,6 % |
| Stress | 22,0 % |
| Perception de menace | 14,4 % |
| Peur | 7,5 % |
| Sécurité subjective | −10,2 % |

À cinq secondes, les menaces **perçues** sont prévues à 6,90 % en moyenne et observées à 6,80 %. L’erreur de calibration pondérée sur dix intervalles vaut 0,69 point, le score de Brier 0,0314. Ces mesures concernent les actions enregistrées. Une trajectoire risquée peut rester invisible aux sens de l’agent. Les fenêtres interrompues par un décès ne fournissent aucune cible à cinq secondes.

## Essais Unity

### Cinq jours continus avec consolidation

Même graine 42, scénario Normal, 16 agents au départ. Le monde, la mémoire GRU et l’état du générateur aléatoire du groupe observateur à J5 correspondent exactement à la sauvegarde de référence `adaptive40Normal42`. La simulation active a été arrêtée à J2 puis reprise jusqu’à J5 avec le planificateur sauvegardé.

| Mesure | Observation seule | Plan actif |
| --- | ---: | ---: |
| Vivants à J5 | 11 | 14 |
| Repas | 141 | 183 |
| Prises de boisson | 269 | 204 |
| Temps en faim critique | 3,95 % | 0,03 % |
| Temps en soif critique | 2,76 % | 3,42 % |
| Temps critique total | 7,39 % | 4,04 % |
| Stress moyen | 30,03 % | 26,16 % |
| Morsures | 4 | 15 |
| Décès par soif | 1 | 2 |

Sur 43 946 décisions, 697 situations ont été examinées et 350 gestes remplacés. Le choix diffère de la proposition 9.1 dans 209 situations, refus compris. Les taux sont pondérés par les secondes vécues. Les totaux dépendent aussi du nombre d’agents encore vivants. Les résultats d’une seule carte ne suffisent pas à conclure sur la survie.

### Copies des populations existantes

Les sauvegardes de Normal 42, Normal 45 et Hunt 43 sont rejouées sur une journée, avec les mêmes conditions initiales et des poids gelés. À chaque date, on repart de la sauvegarde originale. Les mêmes individus peuvent donc être comptés plusieurs fois. [Mesures J6](mesures/sequence-transfert-j6.json) et [J11](mesures/sequence-transfert-j11.json).

| Six paires à J6 et J11 | Sans plan | Phase 9.1 | Phase 9.2 |
| --- | ---: | ---: | ---: |
| Récoltes | 19 | 72 | 92 |
| Repas | 116 | 170 | 169 |
| Tentatives de manger à vide | 241 | 79 | 54 |
| Temps en faim critique | 6,62 % | 1,11 % | 0,85 % |
| Temps en soif critique | 0,14 % | 0,21 % | 0,21 % |
| Morsures | 1 | 9 | 12 |
| Décès | 3 | 1 | 2 |

Les 12 morsures de la phase 9.2 sont concentrées à J6 sur Hunt 43 avec un décès par attaque. La planification a proposé une fois de manger sans provisions.

À J21, les trois copies totalisent 25 agents. Tous survivent à la journée. On compte 61 repas sans planification, 76 en [phase 9.1](mesures/imagination-transfert-j21.json) et 80 en [phase 9.2](mesures/sequence-transfert-j21.json). Les deux versions atteignent 0,26 % de faim critique contre 1,81 % pour le témoin. En 9.2, une morsure est relevée sur Hunt 43, contre zéro dans les deux autres branches.

### Détours et contrôles

[24 cartes Unity](mesures/sequence-unity.json), 16 agents par carte et 48 essais par condition, comparés à [la phase 9.1](mesures/imagination-unity-v4.json). En quinze secondes, face à une barrière d’eau, les contacts moyens passent de 1,06 à 0,48 mais les repas passent de 29 à 21 sur 48. Avec une ressource visible, les repas passent de 37 à 29. Avec des provisions, ils passent de 29 à 31. Aucun changement de geste initial en absence de signal alimentaire, à satiété ou en cas de soif urgente. Éviter les contacts ne démontre donc pas la maîtrise des détours.

## Reproduire

Depuis la racine du projet, avec les traces et les modèles locaux de la phase 9.1. Le répertoire de sortie doit être neuf.

```powershell
.\.venv\Scripts\python.exe python\check_sequence.py
.\.venv\Scripts\python.exe python\train_sequence.py --output runs/imagination/sequence02 --device cuda --epochs 24 --members 3
```

Le modèle entraîné pour les mesures est `runs/imagination/sequence01/planner.pt`. Pour comparer, utiliser deux noms de sessions distincts et retirer `--execute-plan` du témoin.

```powershell
.\.venv\Scripts\python.exe python\life.py --run essai92 --population 16 --seed 42 --days 5 --lewm runs/lewm/affects02/lewm-alert.pt --adapt-lewm --emotion-policy adaptive --planner runs/imagination/sequence01/planner.pt --execute-plan --open
.\.venv\Scripts\python.exe python\probe_imagination.py --head runs/imagination/sequence01/planner.pt --worlds 24 --seed 92000 --output tmp/arenes92.json
.\.venv\Scripts\python.exe python\probe_food_transfer.py runs/life/adaptive40Normal42/day5.pt runs/life/adaptive40Normal45/day5.pt runs/life/adaptive40Hunt43/day5.pt --head runs/imagination/sequence01/planner.pt --output tmp/transfert92.json
```

Pour les autres dates, remplacer les trois `day5.pt` par `day10.pt` ou `day20.pt`. L’onglet Imagination distingue les variations affectives anticipées des conséquences alimentaires observées. Les prévisions d’une suite complète ne peuvent être assimilées à ce qui se produit après plusieurs réévaluations.

**Avant toute généralisation** — Mesurer séparément le risque de morsure et la menace perçue, intégrer les événements terminaux aux cibles de danger, tester un arbitrage eau/nourriture et comparer sur plusieurs vies entières la survie et la diversité des préférences.