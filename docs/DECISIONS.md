# EIDOS • Quand les émotions influencent les choix

[Ouvrir les courbes des cinq premiers jours](mesures/impact-j5.html) et sélectionner **Décisions**. Cette archive locale fonctionne sans Unity. L'expérience reprend la question du [bilan à J30](mesures/profils-j30.html) sur le lien entre le vécu et les décisions. Elle utilise de nouvelles populations.

Le [mode stable des phases 7.2 et 8](SOMMEIL.md) ajoute une humeur lente et deux mémoires de préférences. Son évaluation à J40 utilise la session personnelle ci-dessous comme référence.

## Reprendre l'expérience

Depuis la racine du dépôt, poursuivre la session locale `impact01` au-delà des quarante jours déjà enregistrés. Elle contient quarante journées, une politique GRU de survie gelée, LeWM actif et les adaptations commune et individuelle.

```powershell
.\.venv\Scripts\python.exe python\life.py --run impact01 --resume --days 50 --open
```

Pour observer une journée depuis la dernière sauvegarde sans modifier l'expérience, ouvrir une branche indépendante.

```powershell
.\.venv\Scripts\python.exe python\life.py --run impact01 --watch --worker 3
```

Pour une nouvelle installation, suivre d'abord le [guide LeWM](LEWM.md) pour le lecteur Unity et les poids. Pour comparer une nouvelle paire sur la graine 44, utiliser les deux lignes suivantes.

```powershell
.\.venv\Scripts\python.exe python\life.py --run impact44 --seed 44 --population 16 --lewm runs/lewm/affects02/lewm-alert.pt --adapt-lewm --emotion-policy personal --days 5 --open
.\.venv\Scripts\python.exe python\life.py --run impact44_temoin --seed 44 --population 16 --lewm runs/lewm/affects02/lewm-alert.pt --adapt-lewm --days 5 --open
```

| Configuration à la création | Effet |
| --- | --- |
| Sans `--emotion-policy` | Conserve le comportement précédent, avec la modulation de température de la GRU et les effets corporels |
| `--emotion-policy shared` | Apprend une correction des choix partagée par tous les agents contrôlés |
| `--emotion-policy personal` | Ajoute une correction privée, conservée par identité de vie |
| `--adapt-lewm` | Adapte séparément la prévision de LeWM pendant le sommeil |

L'adaptation des choix nécessite une politique de départ avec `--lewm` ou `--init`, des affects actifs et l'absence de `--learn`. Cette dernière option reste réservée au PPO global de fin de journée. La reprise conserve le mode enregistré. Les anciennes sessions comme `profils03` continuent avec leurs réglages d'origine.

## Ce qui change

La [couche émotionnelle](../python/emotional_policy.py) intervient juste avant le tirage du verbe. Elle prend les 19 valeurs affectives des indices 120 à 138, ainsi que quatre interactions entre états et traits individuels. Elle ne reçoit ni identifiants, ni coordonnées, ni informations sur les autres agents au-delà de leur signal visible. Elle corrige les scores des 24 verbes, sans démasquer une action interdite ni toucher à la distribution de direction. Les nouvelles matrices commencent à zéro, donc la toute première décision a exactement la distribution de départ.

La correction totale est bornée à ±0,55 par score. L'agent retrouve sa politique de référence pendant le sommeil, l'endormissement, une tâche en cours et en situation de réserve critique. La correction s'atténue progressivement quand la plus faible valeur entre énergie, hydratation, repos et santé diminuée de 0,10 descend de 0,35 à 0,15.

### Comment l'agent apprend

1. Chaque personne conserve au plus 600 secondes récentes. L'historique inclut les probabilités utilisées pour choisir, les récompenses corporelles, les états affectifs et les valeurs estimées par le critique gelé.
2. À l'entrée en sommeil profond, chaque dormeur peut proposer une mise à jour après au moins 80 secondes de veille. Les trois premiers quarts de la veille servent à l'apprentissage, le dernier au contrôle. Chaque cible couvre six secondes consécutives de veille, sans traverser la séparation. Le minimum est de 32 décisions admissibles pour apprendre et 10 pour vérifier.
3. Le signal utilise le retour physiologique actualisé sur six secondes avec estimation finale du critique, moins la valeur initiale. Un terme supplémentaire vaut 0,10 fois la variation de la valence diminuée d'un quart du stress, bornée entre −0,5 et +0,5 avant multiplication. Ce choix expérimental limite son amplitude à 0,05 par fenêtre. Aucun verbe précis ne reçoit de bonus social.
4. Trois pas d'optimisation utilisent un objectif de type PPO avec un rapport de probabilités écrêté à 0,85–1,15. Une mise à jour commune et, en mode individuel, une mise à jour privée sont acceptées ensemble si le critère du dormeur s'améliore sur ses expériences réservées. Les exemples sont consommés après la tentative. La couche commune change aussi les prochaines décisions des autres agents.
5. Les poids privés, les transitions récentes et l'état de sommeil sont sauvegardés par vie. Ils sont retirés au décès. Une disparition ne déclenche aucun entraînement.

Les seuils, le poids du signal affectif et l'horizon sont des hypothèses d'ingénierie. Le critère de contrôle local ne garantit pas de bénéfice pour les autres agents ou sur la durée. L'apprentissage exclut les trajectoires terminées avant le sommeil, ce qui peut favoriser les stratégies des survivants. Le mécanisme préexistant d'adaptation des prévisions LeWM reste distinct.

## Premiers résultats

Scénario Normal, 16 adultes, cinq jours, références de départ identiques pour chaque graine. Stress, valence et temps critique sont pondérés par les secondes vécues. Le témoin de la graine 42 reprend les cinq premiers jours de `profils03`.

| Graine et session | Adaptation | Survie à J5 | Temps critique | Stress | Valence |
| --- | --- | ---: | ---: | ---: | ---: |
| 42 · profils03 | Témoin | 12/16 | 7,40 % | 30,31 % | −0,368 |
| 42 · impact_commun | Commune | 12/16 | 6,58 % | 29,38 % | −0,331 |
| 42 · impact01 | Commune et privée | 12/16 | 4,81 % | 28,35 % | −0,317 |
| 43 · impact_temoin43 | Témoin | 10/16 | 7,58 % | 32,99 % | −0,389 |
| 43 · impact43 | Commune et privée | 12/16 | 6,25 % | 29,91 % | −0,360 |

Sur `impact01`, 57 adaptations sur 122 ont été acceptées. Le verbe dominant change sur 7,17 % des 16 594 décisions admissibles de la session. Cette comparaison en cours de vie utilise la référence gelée à la même observation et au même état GRU. La distance de variation totale vaut la moitié de la somme des écarts absolus entre probabilités. Ces mesures décrivent une influence. Le tirage des actions reste aléatoire.

### Rejouer les décisions hors simulation

```powershell
.\.venv\Scripts\python.exe python\probe_emotions.py runs/life/impact01/state.pt
.\.venv\Scripts\python.exe python\probe_emotions.py runs/life/impact43/state.pt
```

Le test utilise les cartes 138000 à 138005 du [jeu de référence LeWM](LEWM.md). Il rejoue 1 000 observations de veille sans tâche par carte avec la mémoire GRU enregistrée. Les 12 agents survivants de chaque expérience évaluent les 6 000 mêmes situations. Ces 72 000 comparaisons par groupe incluent les décisions où la correction est désactivée par précaution. Les cartes servent à la mesure seule. Les résultats suivants correspondent aux poids à J5.

| Manipulation | Verbe dominant différent, graine 42 | Graine 43 |
| --- | ---: | ---: |
| Couche complète contre GRU seule | 4,59 % | 6,21 % |
| Retrait de la partie privée | 2,39 % | 1,75 % |
| Permutation des émotions reçues par la couche | 2,26 % | 2,76 % |
| Retrait de la valence | 0,97 % | 0,96 % |
| Retrait de la frustration | 0,23 % | 0,36 % |
| Retrait de la confiance | 0,018 % | 0,011 % |
| Retrait du soin | 0,013 % | 0,006 % |

Les permutations et retraits gardent la sortie de référence identique, y compris sa température. Ce sont des tests de sensibilité instantanée. Une permutation peut créer une combinaison irréaliste entre émotions et sensations. Le test historique à J30 remplaçait seulement les traits initiaux par leurs valeurs finales. Son pourcentage ne se compare pas directement à ces nouvelles mesures.

Le poids des émotions sociales reste faible. Il faudra comparer la réponse à un donateur familier et à un inconnu à besoins et visibilité identiques. La comparaison de deux graines ne suffit pas pour conclure à un effet sur la survie. Avant d'augmenter les coefficients, mesurer également l'effet d'un échec sur la persévérance et celui d'un danger passé sur l'évitement, avec des témoins sans correction et sans mémoire personnelle.

### Contrôles

```powershell
.\.venv\Scripts\python.exe python\check_emotions.py
.\.venv\Scripts\python.exe python\check_life.py --unity
.\.venv\Scripts\python.exe python\check_lewm.py
.\.venv\Scripts\python.exe python\check_ppo.py --unity
```

Une reprise après J2 et une exécution continue ont produit à J5 les mêmes sauvegardes, y compris les poids personnels et les transitions en attente, hors vitesse d'exécution.