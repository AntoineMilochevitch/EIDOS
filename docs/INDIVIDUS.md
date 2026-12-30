# Phase 9.5 • Le vécu influence-t-il les choix ?

[Tableau de bord interactif](mesures/individus.html) · [Données individuelles](mesures/individus.json) · [Expériences rejouées](mesures/individus-experience.json)

**Résultat principal.** À état présent identique, la mémoire individuelle modifie les gestes face au danger. Les différences persistent entre J5 et J10 sur deux cartes normales. Elles portent principalement sur la vitesse de déplacement. Dans les rencontres Unity contrôlées, ce changement de comportement procure peu de différence sur le nombre de personnes mordues. L’existence d’une personnalité générale reste à étudier.

## Une seule expérience modifiée

Deux copies du même contrôleur partent d’associations neutres. La première consolide une course suivie d’une hausse de la sécurité perçue sans blessure. La deuxième consolide une course suivie d’une blessure. Un troisième témoin garde ses associations à zéro. L’évaluation utilise les mêmes perceptions, tempérament, état GRU, besoins, tirages aléatoires et paramètres communs pour chaque copie.

| Trace rejouée | Fréquence du choix de courir face au danger |
| --- | ---: |
| Retour à la sécurité | 62,29 % |
| Aucune association privée | 55,12 % |
| Blessure | 45,06 % |

L’écart moyen atteint **17,23 points**. Il est de même signe dans les neuf paires. Le geste ou sa direction change dans 17,57 % des comparaisons entre les deux vécus. Ce test isole le mécanisme de la [phase 9.4](REGULATION.md). La règle qui renforce ou atténue l’hésitation est conçue dans le simulateur. La réponse motrice dépend ensuite de la politique apprise et des prédictions de risque. Aucun rôle, niveau de courage ou nom de personnalité n’est attribué.

Les épisodes de départ viennent de 18 cartes Unity enregistrées. Chaque course commence avec une peur supérieure à 40 %, une sécurité inférieure à 85 % et cinq secondes de locomotion observables avant un sommeil profond ultérieur dans la même vie. On conserve une paire par carte quand les deux issues sont disponibles et que l’écart initial de peur ne dépasse pas cinq points. Les fenêtres d’une même vie ne se chevauchent pas dans une paire. La sélection minimise cet écart sans consulter les choix futurs du test. Seul le résultat du premier geste est rejoué, suivi d’une entrée en sommeil profond. Les paramètres restent inchangés avant consolidation. Les 640 situations de danger proviennent de six autres cartes, avec quatre tirages par situation. Les 2 560 décisions par paire partagent donc des situations communes.

## Des vies entières jusqu’à J10

Trois populations commencent avec 16 agents en variante 9.4 A, sur deux cartes normales et une carte Hunt. Pour Normal 42, la reprise utilise une copie de la sauvegarde de J5. L’original est conservé. Les autres sessions démarrent à J1. LeWM et les préférences adaptatives se consolident pendant le sommeil. Les comparaisons ultérieures sont réalisées à poids gelés.

| Population | Vivants à J5 | Vivants à J10 | Morsures cumulées à J10 | Décès par attaque |
| --- | ---: | ---: | ---: | ---: |
| Normal 42 | 15 | 14 | 41 | 1 |
| Normal 45 | 15 | 14 | 18 | 1 |
| Hunt 43 | 3 | 1 | 135 | 11 |

Sur Hunt 43, les quatre autres décès sont dus à la soif. Un seul survivant rend impossible la comparaison entre plusieurs individus à J10. La suite concerne les 28 survivants des deux cartes normales. Cette sélection limite la généralisation des résultats.

## Échanger les paramètres individuels

La même politique commune de Normal 42 à J5 est utilisée pour tous les individus et toutes les dates. À contexte fixé, seules varient les préférences émotionnelles privées et les associations par geste consolidées au sommeil. La mémoire GRU antérieure appartient à la situation de référence. La biographie spatiale complète, le tempérament héréditaire et les paramètres communs ne sont pas échangés. Le test ne mesure donc pas leur effet individuel.

Le panel contient 1 177 situations, dont 320 menaces sans besoin local identifié par le planificateur, 320 conflits entre danger et besoin, 217 situations de peur élevée sans menace immédiate et 320 situations de besoin avec faible peur. Quatre tirages communs sont utilisés par état. Ils permettent de comparer les décisions sans confondre l’effet de la mémoire et le bruit d’échantillonnage. La proportion des situations a été choisie pour le diagnostic. Elle ne représente pas leur fréquence dans le monde.

| Part des gestes ou directions modifiés à J10 | Normal 42 | Normal 45 |
| --- | ---: | ---: |
| Retrait des préférences émotionnelles privées | 0,51 % | 0,44 % |
| Retrait des associations par geste | 2,70 % | 2,98 % |
| Retrait des deux composantes | 3,20 % | 3,42 % |
| Échange entre toutes les paires, tous contextes | 5,32 % | 5,12 % |
| Échange en présence de danger | 8,53 % | 8,20 % |
| Échange en situation calme | 0,31 % | 0,23 % |

Les effets des retraits ne sont pas additifs. La faible influence au calme est cohérente avec l’architecture, qui pondère les associations par l’intensité de la peur. Les écarts ne prouvent pas qu’un événement précis de la vie d’un agent a causé ses choix. Le premier test, avec copies et intervention sur une seule association, apporte une preuve plus ciblée.

## Stabilité au cours du temps

| Désaccord entre J5 et J10 | Normal 42 | Normal 45 |
| --- | ---: | ---: |
| Même individu | 0,86 % | 1,01 % |
| Deux individus différents de la même population | 4,90 % | 4,82 % |
| Avantage du même individu | 4,04 points | 3,82 points |

Le calcul compare les mêmes 14 survivants par monde, sur les mêmes perceptions et avec les mêmes tirages. Les 4 999 permutations réaffectent les identités entières à J10. Aucune n’atteint un désaccord aussi faible que l’appariement réel sur ces deux cartes. Une partie de cette stabilité peut venir d’associations très peu révisées entre les deux dates.

En comparant cette fois les choix de course à J5 sur trois cartes de test et ceux de J10 sur les trois autres, la corrélation des écarts au témoin vaut 0,98 et 0,95. Deux exemples illustrent l’amplitude des écarts sur Normal 42 à J10. L’agent 3 court dans 29,45 % des décisions face au danger et l’agent 14 dans 65,35 %. Pour les deux, le contrôleur sans paramètres privés court dans 55,20 % des cas sur ce panel. La course seule ne renseigne ni sur la direction du mouvement, ni sur la prise de risque.

## Vérification en simulation

[Rencontres de Normal 42](mesures/individus-Normal42.json) · [Rencontres de Normal 45](mesures/individus-Normal45.json)

Chaque donneur de mémoire de J10 est évalué quatre fois dans chacune des quatre situations de la phase 9.3. Les branches repartent de la même scène, avec un corps commun, sans historique GRU initial, pendant huit secondes. L’échange suit une rotation sans point fixe. Les deux populations utilisent les mêmes arènes. Les 448 comparaisons sont donc répétées et ne constituent pas 448 observations indépendantes.

| Sur 224 rencontres par population | Normal 42 | Normal 45 |
| --- | ---: | ---: |
| Trajectoires modifiées après échange | 57 | 57 |
| Trajectoires modifiées après retrait des deux composantes | 44 | 39 |
| Trajectoires modifiées après retrait des associations seules | 19 | 19 |
| Rencontres avec morsure, paramètres propres | 47 | 47 |
| Rencontres avec morsure, mémoires échangées | 47 | 46 |
| Rencontres avec morsure, deux composantes retirées | 47 | 47 |

Dans ces scènes, le premier geste est toujours identique entre branches. Les différences apparaissent au cours de l’interaction. Une trajectoire est comptée comme modifiée lorsqu’au moins un verbe ou un vecteur de déplacement envoyé à Unity change. Modifier la trajectoire ne signifie pas échapper au prédateur.

## Reproduction

Les commandes utilisent les sauvegardes et les cartes locales. Elles ne réentraînent aucun modèle. Le dossier de résultats contient les données affichées dans le tableau de bord. Pour relancer les mesures dans un autre dossier, remplacer les sorties et adapter le répertoire du générateur de rapport.

```powershell
.\.venv\Scripts\python.exe python\check_individuals.py
.\.venv\Scripts\python.exe python\probe_experience.py --output docs/mesures/individus-experience.json
.\.venv\Scripts\python.exe python\probe_individuals.py runs/life/plan95Normal42 runs/life/plan95Normal45 runs/life/plan95Hunt43 --output docs/mesures/individus.json
.\.venv\Scripts\python.exe python\probe_history_unity.py runs/life/plan95Normal42/day10.pt --output docs/mesures/individus-Normal42.json
.\.venv\Scripts\python.exe python\probe_history_unity.py runs/life/plan95Normal45/day10.pt --output docs/mesures/individus-Normal45.json
.\.venv\Scripts\python.exe python\report_individuals.py
```

**Prochaine expérience** — Tester la réversibilité d’une association après une série d’expériences contradictoires. Mesurer les directions choisies, les réattaques et la sortie des zones à risque sur Hunt. Rechercher ensuite si les mêmes différences se manifestent aussi hors danger.