# Phase 9.3 • Anticiper les morsures et arbitrer entre boire et manger

[Suivi de la phase 9.2 à J40](mesures/plan92a-j40.html) · [Suivi de la phase 9.3 à J5](mesures/plan93c-j5.html) · [Mesures agrégées](mesures/risques-bilan.json) · [Entraînement](mesures/risques-entrainement.json)

**Décision** — Laisser la planification en observation par défaut. La fuite progresse dans des rencontres comparables et la soif critique baisse dans l’essai continu. Les morsures en vie libre augmentent. Avant une généralisation, il faut comprendre comment les agents entrent dans une zone dangereuse et pourquoi certains y restent.

## Ce que montre la session 9.2 terminée

Même graine 42, scénario Normal, 16 agents initiaux et consolidation au sommeil profond. Les moyennes portent sur les secondes vécues, y compris les vies interrompues. Les compteurs de morsures sont cumulatifs.

| Sur 40 jours | Sans planification | 9.2 active |
| --- | ---: | ---: |
| Vivants à J40 | 8 | 11 |
| Décès par faim / soif / attaque | 5 / 3 / 0 | 0 / 5 / 0 |
| Temps critique total | 4,30 % | 1,28 % |
| Faim critique | 2,62 % | 0,15 % |
| Soif critique | 1,31 % | 1,17 % |
| Morsures | 6 | 32 |
| Morsures pour 10 000 secondes vécues | 0,25 | 1,09 |
| Stress moyen | 28,33 % | 25,42 % |
| Valence moyenne | −0,151 | −0,005 |

Dans `plan92a`, la GRU a pris 294 304 décisions. Le planificateur a modifié 2 551 gestes sur 5 370 situations examinées. Les 338 mises à jour émotionnelles, 53 mises à jour motrices et 280 adaptations prédictives acceptées témoignent d’une activité de consolidation. Le dernier décès survient à J21. La diminution du temps critique entre les deux moitiés de la session (1,96 % puis 0,44 %) peut aussi refléter la sélection des survivants. Ces observations sur une carte ne prouvent ni une progression individuelle ni l’émergence de personnalités.

## Ce qui a changé

- **Mesure des blessures.** La collecte sauvegarde les observations après chaque geste, y compris le dernier avant décès. La remise à cinq secondes du compteur de blessure indique une morsure. Plusieurs morsures dans la même seconde forment un seul événement pour la cible binaire. Les bilans de vie utilisent les compteurs exacts d’Unity. Les trajectoires s’arrêtent au décès. Une fin de journée incomplète sans décès ne fournit aucune cible à cinq secondes.
- **Apprentissage hors ligne.** Trois réseaux prédisent une morsure à une seconde, au moins une morsure dans les cinq prochaines secondes et une hausse d’hydratation de plus de cinq points. Les entrées sont les perceptions locales, la mémoire GRU, la représentation LeWM et le premier geste. Les suites sont celles vécues pendant la collecte. Les causes des décès servent uniquement aux cibles et au contrôle. Aucun agent ne se met à jour au décès. La GRU et les prédicteurs de risque restent fixes en simulation, les modules adaptatifs existants continuent d’apprendre au sommeil.
- **Émotions.** Le risque prédit pour le geste réellement exécuté alimente l’appréhension dans Unity, après réduction selon le désaccord des réseaux et le tempérament. En observation seule, le comportement et les signaux transmis restent inchangés.
- **Gestes.** Le planificateur compare jusqu’à 22 possibilités avec les deux suites de cinq gestes de la phase 9.2. En présence d’un danger, il peut remplacer le geste initial par un déplacement qui réduit suffisamment le risque estimé. Il conserve le geste initial lorsque le gain est incertain. Les agents occupés ou endormis restent sous leur contrôleur habituel. Le coût d’une morsure dépend notamment de la peur courante et de la vigilance. Les poids, marges et seuils de décision sont expérimentaux.
- **Eau.** Sous 53 % d’hydratation avec un indice local, le modèle évalue les déplacements, la boisson au bord de l’eau et la gourde. Sous 32 %, la recherche de nourriture ne peut plus remplacer le geste initial en présence de cet indice. Une estimation empirique apprise par distance perçue ou état de la gourde distingue le démarrage de l’action du bénéfice à cinq secondes. Le moteur ne révèle pas si l’agent peut boire à sa position. Le choix initial de la GRU reste toujours possible.

## Qualité des prédictions

Sur RTX 5060 Laptop, 12 cartes d’apprentissage (92 351 décisions, dont 56 dernières transitions mortelles par attaque), 6 de validation et 6 de test. Les modèles retenus aux époques 5, 4 et 5 sur 20 minimisent la perte de validation. Les 50 775 décisions de test incluent 616 fenêtres positives pour la morsure à cinq secondes. Au seuil diagnostique de 20 %, 504 des 834 alertes sont suivies d’une morsure, soit 60,4 % de précision et 81,8 % de rappel. La simple visibilité du prédateur atteint 41,4 % et 76,5 %. Le risque moyen prédit vaut 1,39 % pour 1,21 % observé. Les 16 dernières transitions mortelles par attaque déclenchent une alerte, mais celle-ci peut arriver trop tard. Des fenêtres successives peuvent concerner une même attaque.

Sur 1 557 tentatives de boisson vérifiables des cartes de test, la table de démarrage en accepte 383, dont 380 démarrent effectivement. Les douze cartes d’apprentissage seules déterminent la table. Le seuil de confiance de 60 % et la répartition des distances ont été choisis pendant le développement. Ces chiffres restent exploratoires. L’action dure 1,5 s dans cette configuration. Une activité en cours à la seconde suivante signifie qu’elle a commencé, sans garantie qu’elle aboutisse.

## Essais continus à J5

| Mesure | 9.2 | 9.3 A | 9.3 B | 9.3 C |
| --- | ---: | ---: | ---: | ---: |
| Survivants sur 16 | 14 | 14 | 14 | 14 |
| Temps en soif critique | 3,42 % | 2,14 % | 0,34 % | 0,30 % |
| Temps en faim critique | 0,03 % | 0,46 % | 0 % | 0 % |
| Gestes de boisson sans démarrage | indisponible | 301 / 824 | 549 / 1 102 | 81 / 594 |
| Boissons terminées | 204 | 221 | 236 | 221 |
| Morsures | 15 | 21 | 24 | 23 |
| Décès par soif / attaque | 2 / 0 | 1 / 1 | 0 / 2 | 0 / 2 |
| Stress moyen | 26,16 % | 22,44 % | 21,53 % | 22,08 % |
| Valence moyenne | −0,045 | +0,098 | +0,133 | +0,115 |

La variante A ajoute les prédicteurs et l’arbitrage. B ajoute à A un coût lié aux obstacles et à l’endurance. C reprend A et estime le démarrage de la boisson. Ces variantes partagent les mêmes poids neuronaux. La variante C est le modèle de travail. Elle maintient le nombre de boissons terminées de A avec moins de gestes infructueux. À elle seule, la survie à J5 masque le déplacement des causes de décès. Dans C, deux victimes concentrent 22 des 23 morsures.

## Rencontres à exposition identique

[Résultats avec adaptations communes](mesures/risques-fuite-adaptatif.json) · [GRU seule](mesures/risques-fuite.json) · [Variante B avec GRU seule](mesures/mobilite-fuite.json)

Seize cartes séparées en seize espaces clos. Un prédateur commence à 2,5 à 4 cases de chaque agent. Même état initial, même graine et huit secondes par branche. La comparaison principale applique les corrections motrices et affectives communes du témoin à J5. Les vies synthétiques commencent sans mémoire privée. Le tableau compte les rencontres comportant au moins une morsure.

| Situation | Contrôleur adaptatif | Appréhension supplémentaire seule | 9.3 C active |
| --- | ---: | ---: | ---: |
| Terrain libre | 55 / 64 | 55 / 64 | 3 / 64 |
| Mur derrière l’agent | 58 / 64 | 58 / 64 | 43 / 64 |
| Faible endurance | 60 / 64 | 60 / 64 | 16 / 64 |
| Prédateur derrière l’agent | 56 / 64 | 56 / 64 | 12 / 64 |
| Ensemble | 229 / 256 | 229 / 256 | 74 / 256 |

Une alarme supplémentaire seule change légèrement la peur moyenne sans effet mesuré sur les morsures. Le gain apparaît quand le choix moteur peut changer. Le nombre moyen de contacts avec un obstacle passe de 0,46 à 0,82 par rencontre. Ces scènes n’évaluent ni l’entrée dans une zone dangereuse, ni le sommeil, ni la persistance du risque au-delà de huit secondes.

## Retour dans des mondes existants

Sur les copies de Normal 42, Normal 45 et Hunt 43, les poids sont figés, les perceptions et la mémoire récurrente évoluent. [J6](mesures/hydratation-transfert-j6.json) et [J11](mesures/hydratation-transfert-j11.json) repartent séparément des instantanés originaux. Les témoins sont identiques entre modèles. Les mêmes vies peuvent apparaître plusieurs fois.

| Six journées rejouées | Sans plan | 9.2 | 9.3 A | 9.3 B | 9.3 C |
| --- | ---: | ---: | ---: | ---: | ---: |
| Morsures | 1 | 12 | 11 | 12 | 27 |
| Décès | 3 | 2 | 1 | 1 | 2 |
| Repas | 116 | 169 | 152 | 152 | 152 |
| Soif critique | 0,14 % | 0,21 % | 0,16 % | 0,18 % | 0,15 % |
| Faim critique | 6,62 % | 0,85 % | 1,42 % | 1,43 % | 1,45 % |

Sur les copies de [J21 avec la variante C](mesures/hydratation-transfert-j21.json), 24 agents sur 25 survivent, avec 64 repas. Les 11 morsures et le décès par attaque concernent Hunt 43. En [phase 9.2 à J21](mesures/sequence-transfert-j21.json), les 25 agents survivent, avec 80 repas et une morsure. Il reste à déterminer si les déplacements, les réattaques, les obstacles ou les périodes d’inactivité expliquent la différence.

**Suite proposée** — Mesurer séparément la fréquence des rencontres, les réattaques par victime et le temps avant la sortie du danger. Comparer les détours près des murs, le choix du lieu de sommeil et les trajets vers l’eau sur de nouvelles graines. Vérifier si l’histoire personnelle module les réactions à état du corps et exposition comparables. Maintenir la phase 10 en attente.

## Reproduire

Depuis la racine du projet, avec le lecteur Unity et les poids locaux de la phase 9.2. Utiliser de nouveaux noms de répertoires pour les collectes et l’entraînement. Les graines et l’ordre des scénarios déterminent les groupes.

```powershell
.\.venv\Scripts\python.exe python\experience.py --run labels93bis --init runs/ppo/gru01/best.pt --maps 18 --seed 193000 --scenarios Hunt Hunt Drought
.\.venv\Scripts\python.exe python\experience.py --run test93bis --init runs/ppo/gru01/best.pt --maps 6 --seed 194000
.\.venv\Scripts\python.exe python\train_hazards.py --maps runs/lewm/labels93bis --test runs/lewm/test93bis --output runs/imagination/hazard04 --device cuda
.\.venv\Scripts\python.exe python\check_hazards.py
```

Pour A, ajouter `--no-drink-start`. Pour B, ajouter `--no-drink-start --mobility`. Les fichiers locaux des trois variantes sont dans `runs/imagination/hazard01`, `hazard02` et `hazard03`. Pour reproduire la simulation C, conserver `--execute-plan`. Le retirer pour observer les propositions sans les exécuter.

```powershell
.\.venv\Scripts\python.exe python\life.py --run essai93 --population 16 --days 5 --seed 42 --lewm runs/lewm/affects02/lewm-alert.pt --adapt-lewm --emotion-policy adaptive --planner runs/imagination/hazard03/planner.pt --execute-plan --risk-trace --open
.\.venv\Scripts\python.exe python\probe_escape.py --adaptive --output tmp/fuite93.json
.\.venv\Scripts\python.exe python\probe_food_transfer.py runs/life/adaptive40Normal42/day5.pt runs/life/adaptive40Normal45/day5.pt runs/life/adaptive40Hunt43/day5.pt --head runs/imagination/hazard03/planner.pt --output tmp/transfert93.json
```

Pour J11 et J21, utiliser les sauvegardes de J10 et J20. Le script `python/report_hazards.py` regroupe les mesures des sessions locales publiées ici et vérifie que les copies témoins de J6 et J11 correspondent entre variantes.