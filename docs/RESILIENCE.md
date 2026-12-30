# Phase 9.6 • Revenir après une mauvaise expérience

[Normal 42](mesures/plan96a-j5.html) · [Normal 45](mesures/plan96Normal45-j5.html) · [Hunt 43](mesures/plan96Hunt43-j5.html) · [Mesures individuelles](mesures/resilience-bilan.json) · [Rejeu contrôlé](mesures/resilience-experience.json) · [Arène](mesures/resilience-fuite.json)

**Décision • Garder le mode facultatif.** La mémoire est révisable, et les fuites s’améliorent en arène. Les deux mondes normaux perdent davantage d’agents. L’expérience combine une modification de la mémoire et une modification de l’arbitrage moteur. Ces résultats ne permettent pas d’attribuer la survie à la seule mémoire.

## Ce que l’individu conserve

En mode `--resilience`, chaque lieu associé à un danger conserve la force de l’événement, soumise à l’oubli lent déjà présent, et une estimation séparée de la sécurité retrouvée. Le souvenir le plus alarmant à portée fournit une direction relative. Aucune position globale, carte des prédateurs ou expérience d’autrui ne traverse le [pont Unity](CONTRAT.md).

Pendant la veille, une présence sans menace perçue, sans échec et avec peu de douleur accumule des indices rassurants. Une action achevée avec un gain supérieur à 0,002 compte pour trois secondes supplémentaires. Le poids diminue avec la distance. La durée de référence est `safeRevisitSeconds`, réglée à 60 secondes. Rester au même endroit peut donc suffire. L’agent ne sait pas si un prédateur invisible se trouve à proximité.

À l’entrée en sommeil profond, l’indice accumulé comble au plus 60 % de la confiance manquante. La confiance réduit au plus de 70 % l’alarme liée au lieu. Un nouveau danger important invalide immédiatement cet apaisement, efface les indices en attente et divise par quatre la confiance antérieure au prochain sommeil profond. Un souvenir n’est jamais une interdiction d’action. L’alarme immédiate reste indépendante.

Le planificateur tient compte du coût d’approcher un lieu associé au danger. Un besoin urgent réduit ce coût. En présence d’un signal de prédateur, la direction perçue et les obstacles voisins prennent la priorité dans cet ajustement. Les pondérations spatiales sont des choix d’ingénierie. Le modèle prédictif estime les conséquences des gestes et les associations par geste continuent à évoluer pendant le sommeil. Aucun rôle ni trait de courage n’a été ajouté.

## Réversibilité à situation identique

Neuf paires d’expériences issues de cartes distinctes associent une course suivie d’une blessure et une course suivie d’un gain de sécurité, avec une peur initiale proche. Chaque séquence répète délibérément les mêmes extraits, avec consolidation après chaque extrait. Les répétitions ne constituent pas des observations indépendantes. Les autres paramètres sont gelés. Les tests utilisent 640 contextes de danger sur six cartes de test et quatre tirages communs par contexte. La référence sans association choisit de courir dans 54,7 % des cas.

| Historique cumulé | Course demandée | Mouvement orienté à l’opposé de la menace |
| --- | ---: | ---: |
| 3 blessures | 29,7 % | 71,6 % |
| Puis 1 réussite | 42,3 % | 71,4 % |
| Après 3 réussites au total | 63,8 % | 71,8 % |
| Après 6 réussites au total | 70,8 % | 72,3 % |
| Puis 1 nouvelle blessure | 66,4 % | 71,9 % |

La préférence pour la course évolue nettement. La direction varie peu. Une commande de course peut rester sans effet en cas d’épuisement. L’orientation est la projection du mouvement demandé sur l’axe opposé au signal, supérieure à 0,1. Ces mesures n’impliquent aucune réussite physique.

**Test du lieu.** À corps, affect et proposition de marche identiques, on place un souvenir synthétique de force locale 0,8 dans la direction de marche. Sur 537 contextes sans alerte avec besoin alimentaire ou hydrique, le mouvement retenu reste orienté vers ce lieu dans 16,6 %, 27,0 % puis 34,8 % des cas lorsque la confiance vaut 0, 0,6 puis 0,936. Sur 640 contextes avec alerte, la proportion reste à 38,6 % aux trois niveaux. Cette intervention isole l’effet direct dans le planificateur. En vie libre, les émotions évoluent également.

## Fuite et survie

Les 256 scènes de huit secondes reprennent les mêmes 16 graines que la [référence 9.4](mesures/regulation-fuite.json), avec des mémoires initialement vides. Les branches témoins reproduisent les mêmes résultats. Huit rencontres précédemment avec morsure se terminent sans morsure et aucune ne change en sens inverse.

| Au moins une morsure | Référence | 9.6 |
| --- | ---: | ---: |
| Terrain dégagé | 0/64 | 0/64 |
| Mur derrière l’agent | 43/64 | 40/64 |
| Endurance faible | 7/64 | 3/64 |
| Prédateur dans le dos | 5/64 | 4/64 |
| Ensemble | 55/256 | 47/256 |

Les vies libres partent de 16 individus par carte. Les valeurs de gauche viennent des sessions 9.5 avec l’arbitrage 9.4 A, celles de droite de la version 9.6. Même graine et mêmes paramètres de départ, puis les trajectoires divergent. La dernière colonne rapporte les morsures à 1 000 secondes vécues, pour tenir compte des décès précoces.

| J5 | Survivants | Morts par attaque | Morts de soif | Morsures | Taux |
| --- | ---: | ---: | ---: | ---: | ---: |
| Normal 42 | 15 → 14 | 0 → 2 | 0 → 0 | 29 → 32 | 0,61 → 0,70 |
| Normal 45 | 15 → 12 | 1 → 1 | 0 → 3 | 18 → 14 | 0,39 → 0,34 |
| Hunt 43 | 3 → 11 | 9 → 1 | 4 → 4 | 114 → 66 | 5,06 → 1,75 |

Sur Hunt, 58 des 66 morsures surviennent chez une personne déjà mordue, dont un individu mordu 23 fois au total. Ces compteurs ne distinguent pas deux rencontres d’une seule poursuite prolongée.

## Différences individuelles

Le fichier de mesures conserve les observations par individu et par jour, y compris les journées partielles. Les paires de nombres donnent le nombre de cas et le nombre d’occasions, sans imputation en l’absence d’occasion. Sur Hunt 43, pour au moins 30 occasions cumulées par personne, on observe les écarts suivants.

- Parmi 13 individus confrontés à une alerte en étant libres, la course représente 18,9 à 79,4 % des choix.
- Chez les 16 individus, la proportion de décisions sans annulation ni course pendant une occupation va de 68,6 à 86,0 %. Il s’agit d’un indice de persévérance. Une activité peut toujours échouer.
- Quand l’énergie et l’eau dépassent 50 % sans alerte ni occupation, la proportion de vitesses observées supérieures à 5 % de la vitesse de référence va de 36,5 à 67,3 %. La mobilité ne suffit pas à démontrer l’exploration de lieux nouveaux.

La curiosité observée et le paramètre de patience sont aussi archivés. Le paramètre de patience est hérité. Les situations rencontrées et la durée de vie diffèrent. On ne peut pas encore déduire une personnalité durable de ces écarts.

## Pourquoi trois décès par soif sur Normal 45 ?

[Diagnostic et trajectoires finales](mesures/resilience-soif.json) · [Tableau de bord avec recherche d’eau](mesures/plan96Water45-j5.html)

Les trois personnes mortes de soif à J5 dans la version complète n’ont vu aucune source pendant leurs 180 dernières secondes. Elles n’ont reçu aucune alerte et n’ont rappelé aucun lieu menaçant pendant cette fenêtre. Elles ont pourtant émis 49 commandes de boisson au total, y compris pendant des occupations. Une commande ne garantit pas une tentative effective.

Pour séparer les effets, on reprend les deux premiers jours de la même carte avec 16 agents. La mémoire seule modifie le rappel et le coût de s’approcher d’un lieu. La fuite seule ajoute le coût lié à l’orientation du mouvement et aux obstacles face à un signal actuel, avec la biographie historique. Les morsures sont cumulées. Le temps critique correspond à la part des secondes vécues avec un niveau d’eau inférieur à 15 %.

| Normal 45, J2 | Vivants | Morsures | Décès par soif | Temps critique | Boissons commencées / tentées |
| --- | ---: | ---: | ---: | ---: | ---: |
| Référence 9.5 | 15 | 18 | 0 | 0,64 % | 179 / 316 |
| Mémoire seule | 15 | 14 | 0 | 0,74 % | 211 / 299 |
| Fuite seule | 13 | 0 | 3 | 12,38 % | 158 / 326 |
| Mémoire et fuite | 14 | 4 | 2 | 14,40 % | 176 / 382 |
| Mémoire, fuite et recherche d’eau | 15 | 10 | 0 | 0,98 % | 215 / 268 |

L’ajustement de fuite est le principal suspect sur cette carte. La première commande différente de la référence apparaît à la seconde 34 pour l’individu 7. Les morts de soif touchent d’autres individus. Dans ce monde partagé, la divergence des trajectoires peut modifier les événements et les tirages ultérieurs. Ces observations ne suffisent pas à établir une causalité individuelle.

Avec la fuite seule, sur leurs 180 dernières secondes de vie, deux victimes n’ont perçu aucun indice d’eau. La troisième a perçu un signal directionnel pendant 108 secondes sans commander de mouvement aligné avec lui. Les nouvelles traces enregistrent aussi les contacts, l’indice directionnel et le contenu de la gourde. Les anciennes archives ne contiennent pas ces trois mesures.

L’option expérimentale `--water-search` ajoute une préférence de déplacement quand l’agent est libre, sans alerte actuelle, avec moins de 28 % d’eau, sans dose transportée ni source visible. Elle valorise le signal directionnel local, ou la poursuite d’une trajectoire en terrain dégagé en son absence. Elle tient compte des contacts et du coût de la course. Les risques de blessure restent dans le calcul et le geste initial reste possible. Ce biais est programmé et sa pertinence doit être vérifiée sur des cartes inédites.

### Recherche d’eau à J5 sur Normal 45

| Variante | Vivants sur 16 | Morts de soif | Morsures | Temps en soif critique |
| --- | ---: | ---: | ---: | ---: |
| Référence 9.5 | 15 | 0 | 18 | 0,36 % |
| 9.6 complète | 12 | 3 | 14 | 14,75 % |
| 9.6 avec recherche d’eau | 15 | 0 | 19 | 0,49 % |

Après une reprise depuis J2, la variante avec recherche retrouve la survie de référence. Elle subit cinq morsures supplémentaires par rapport à la 9.6 complète. Un décès par attaque survient dans chaque variante. La carte utilisée pour diagnostiquer le problème a également servi à tester le correctif. Ce résultat demande une validation indépendante.

## Reproduction

Compiler avec `Eidos.Editor.Build.WindowsResilience` depuis Unity en mode batch. La cible est `builds/Eidos96/Eidos.exe`. Le lecteur précédent reste disponible. Depuis la racine, pour une nouvelle session avec les poids locaux, utiliser un nom libre et adapter la graine et le scénario.

```powershell
.\.venv\Scripts\python.exe python/life.py --run essai96 --scenario Hunt --seed 43 --population 16 --days 5 --worker 185 --lewm runs/lewm/affects02/lewm-alert.pt --adapt-lewm --emotion-policy adaptive --planner runs/imagination/hazard03/planner.pt --coping --execute-plan --risk-trace --resilience
```

Le tableau de bord se trouve dans `runs/life/essai96/dashboard.html`. Les compteurs de rappel portent sur les décisions planifiées. Les mesures individuelles couvrent toutes les secondes vécues. Une commande vers un endroit n’atteste pas de l’arrivée. Pour reprendre la même session, utiliser `--run essai96 --resume --days 10` à la place des options de création.

Sur Normal 45, ajouter à la commande de création avec `--resilience` l’option `--resilience-mode memory` pour `plan96Memory45` ou `--resilience-mode escape` pour `plan96Escape45`. Utiliser `--days 2` pour ces deux essais. Pour le test de recherche d’eau, garder le mode complet, ajouter `--water-search` et utiliser `--run plan96Water45 --days 5`. Ces paramètres sont conservés dans le point de contrôle.

Les commandes de vérification ci-dessous utilisent les cartes et points de contrôle locaux. Le rapport compare les sessions `plan95Normal42`, `plan95Normal45`, `plan95Hunt43` à `plan96a`, `plan96Normal45`, `plan96Hunt43`.

```powershell
.\.venv\Scripts\python.exe python/check_resilience.py
.\.venv\Scripts\python.exe python/probe_resilience.py --output docs/mesures/resilience-experience.json
.\.venv\Scripts\python.exe python/probe_escape.py --adaptive --coping --resilience --output docs/mesures/resilience-fuite.json
.\.venv\Scripts\python.exe python/report_resilience.py
.\.venv\Scripts\python.exe python/probe_thirst.py
```