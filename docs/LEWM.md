# EIDOS • Apprendre à anticiper ses émotions

Le premier objectif est de vérifier si un agent peut prévoir comment il va se sentir à partir de ce qu'il perçoit et de son vécu. Le second est de mesurer comment cette anticipation change sa conduite. La survie reste une contrainte. Une vie plus longue peut aussi s'accompagner de davantage de stress.

## Explorer les sessions locales

Le lecteur Windows doit reconnaître [EidosMind1](CONTRAT.md). Les sauvegardes et les poids dans `runs/` sont locaux et ignorés par Git. Depuis la racine du projet, ouvrir le tableau de bord de l'essai avec consolidation en sommeil profond.

```powershell
Start-Process .\runs\life\sommeil01\dashboard.html
```

Dans **Affects**, suivre la valence (désagréable ou agréable), l'activation, la peur, la frustration, le soin et la séparation. Dans **Anticipation**, regarder d'abord le gain de valence, son erreur absolue et les consolidations retenues. Une forte surprise indique un écart entre attente et état obtenu. Son amplitude seule ne dit pas si l'expérience était agréable.

Pour observer un individu, choisir son onglet **Affect** dans Unity. Cette commande simule une journée à partir de la dernière sauvegarde, sans la modifier.

```powershell
.\.venv\Scripts\python.exe python\life.py --run sommeil01 --watch --worker 3
```

Pour prolonger la session active jusqu'au jour 30, utiliser la reprise. Le modèle prédictif, les mémoires, le mode de consolidation et le monde sont restaurés.

```powershell
.\.venv\Scripts\python.exe python\life.py --run sommeil01 --resume --days 30 --open
```

Pour une nouvelle paire d'essais avec une autre graine, utiliser deux noms libres et les mêmes conditions initiales. Le témoin calcule les prévisions et consolide ses expériences. Il envoie des signaux prédictifs nuls au corps. Les émotions liées aux sensations restent actives.

```powershell
.\.venv\Scripts\python.exe python\life.py --run actif43 --seed 43 --population 16 --lewm runs/lewm/affects02/lewm-alert.pt --adapt-lewm --days 5 --open
.\.venv\Scripts\python.exe python\life.py --run temoin43 --seed 43 --population 16 --lewm runs/lewm/affects02/lewm-alert.pt --adapt-lewm --days 5 --shadow --open
```

Retirer `--adapt-lewm` pour figer le prédicteur. L'option indépendante `--learn` active l'expérience PPO à la fin de chaque journée. Elle est restée désactivée pour ces comparaisons. La politique de survie initiale a été entraînée avec PPO. Sa GRU garde une mémoire distincte par individu.

## Ce qui est appris

1. Chaque seconde, l'acteur choisit une action. LeWM reçoit les 144 valeurs locales, les 64 valeurs de mémoire GRU précédant la décision et l'action choisie. Il ignore les coordonnées absolues, les identifiants et les actions futures.
2. Une adaptation vectorielle de [LeWorldModel](https://arxiv.org/abs/2603.19312) encode la perception et la mémoire dans un espace partagé à 32 dimensions. La dynamique prédit deux transitions latentes pendant le préentraînement. SIGReg utilise 64 projections aléatoires. EIDOS ajoute une tête supervisée pour les variations à cinq secondes de sept variables corporelles et neuf variables affectives. La première transition suffit à la tête de prévision. Il n'y a pas encore de comparaison entre actions imaginées.
3. La fonction de coût additionne l'erreur latente, 0,05 fois SIGReg, l'erreur affective et 0,35 fois l'erreur corporelle. Les variations sont normalisées sur les cartes d'entraînement. La validation sélectionne le modèle avec la plus faible somme pondérée des erreurs affective et corporelle.
4. LeWM transmet au corps l'appréhension, la variation attendue de valence, la sollicitude anticipée et l'écart signé entre la valence vécue et celle prévue cinq secondes plus tôt. Un écart positif indique une expérience meilleure que prévu. Unity lisse ces signaux et module la peur, le soin, l'exploration, la valence et la dopamine. Le réglage Unity `predictionGain` vaut 0,30 par défaut.
5. Les règles de base des émotions restent définies dans [Affect.cs](../EIDOS/Assets/Eidos/Affect.cs). Ce qui s'apprend ici est la relation entre une situation, une action, l'historique individuel et les évolutions corporelles et affectives observées. Ces tests ne démontrent ni émergence spontanée des émotions ni expérience consciente.

### Fiabilité et mémoire

Chaque variation prédite est réduite de l'erreur absolue moyenne de validation, jusqu'à zéro. Un canal dont le gain de validation est inférieur à 0,10 est coupé. Au-dessus du seuil, son poids vaut le gain divisé par 0,35, plafonné à 1. La peur directe reste coupée avec ce modèle. Une hausse anticipée de douleur ou une baisse anticipée de santé peut susciter de l'appréhension.

Avec `--adapt-lewm`, à l'entrée en sommeil profond, le dormeur rejoue ses souvenirs des 600 dernières secondes au maximum. Il faut au moins 100 observations de veille. Les trois premiers quarts de la veille servent à proposer une mise à jour et le dernier quart à la contrôler. Chaque fenêtre couvre six observations consécutives éveillées, sans franchir la séparation entre les deux lots. Il faut au moins 64 fenêtres d'apprentissage et 16 de contrôle.

L'encodeur et la dynamique restent fixes. La mise à jour de la tête partagée est retenue si l'erreur affective normalisée et l'erreur totale pondérée diminuent sur le lot réservé. Chaque tentative consomme les souvenirs utilisés. Les agents partagent les améliorations du prédicteur. Leurs souvenirs bruts, leurs attentes en cours et leurs états GRU restent individuels. Ils passent d'une journée à la suivante et sont supprimés au décès. Une disparition ne déclenche aucun entraînement.

## Mesures

Ces mesures précèdent la [mémoire autobiographique](PROFILS.md). Ajouter `--no-biography` lors de la création des sessions avec `life.py` pour reproduire le protocole historique.

Le modèle a vu 249 272 fenêtres sur 30 cartes. Trois autres cartes servent à la validation, puis trois à un premier test. L'époque 8 a été retenue. Sur six cartes supplémentaires jamais vues, on obtient 47 984 fenêtres vérifiables. Le rang effectif latent est de 29,77 sur 32. Ce diagnostic permet de surveiller un éventuel effondrement des représentations.

Le **gain relatif** vaut 1 − erreur quadratique moyenne du modèle / erreur quadratique moyenne d'une prévision qui conserve l'état courant. Un gain de 0,40 signifie une réduction de 40 % de l'erreur quadratique. Une valeur négative indique que maintenir la valeur actuelle aurait mieux prédit la suite. Quand un état varie à peine, consulter aussi l'erreur absolue.

| Variable à cinq secondes | Réduction d'erreur sur les six cartes |
| --- | ---: |
| Exploration | 70,1 % |
| Douleur | 44,3 % |
| Valence | 40,9 % |
| Frustration | 35,2 % |
| Activation | 27,0 % |
| Séparation | 24,5 % |
| Stress | 18,7 % |
| Soin | 16,4 % |
| Peur | 8,3 % |

Le détecteur dédié aux montées de peur reste en observation seule. Sur 43 040 fenêtres commençant avec une peur inférieure à 0,10, 526 présentent une hausse d'au moins 0,15 cinq secondes plus tard. Le détecteur émet 887 alertes, dont 72 confirmées. Sa précision atteint 8,1 % et son rappel 13,7 %. Les fenêtres se chevauchent et plusieurs alertes peuvent concerner un même événement.

### Expérience en boucle fermée

Scénario Normal, graine 42, 16 adultes contrôlés par la GRU, consolidation en sommeil profond dans les deux groupes. Les moyennes quotidiennes sont pondérées par le temps vécu des agents contrôlés.

| Indicateur | Anticipation active | Témoin |
| --- | ---: | ---: |
| Vivants à la fin de J5 | 13/16 | 11/16 |
| Valence moyenne à J5 | −0,487 | −0,272 |
| Stress moyen à J5 | 33,4 % | 25,2 % |
| Temps critique à J5 | 6,7 % | 0,0 % |
| Consolidations retenues sur les cinq jours | 114/142 | 87/123 |

La carte active conserve deux adultes supplémentaires. Les survivants et leurs trajectoires diffèrent entre groupes, et les indicateurs affectifs sont moins favorables à J5. Une seule paire ne suffit pas pour attribuer un effet à l'anticipation. La suite utile consiste à répéter les paires sur plusieurs graines, puis à mesurer par individu la montée de peur, le retour au calme après disparition du danger et l'effet de la présence d'un proche.

Les mesures de la boucle utilisent les prévisions effectivement émises en cours de simulation. Les fenêtres incomplètes à la mort ou à la frontière du jour sont exclues des scores quotidiens. Les attentes en cours restent utilisables au réveil de la simulation. Une reprise à J3 a reproduit à J5 le monde, le modèle, les souvenirs, les états aléatoires et les indicateurs de l'exécution continue, hors débit.

Consulter les fichiers de [validation](mesures/lewm-validation.json), de [test indépendant](mesures/lewm-test.json), du [groupe actif](mesures/lewm-actif.json) et du [témoin](mesures/lewm-temoin.json).

## Reproduire le préentraînement

Sur une installation neuve, compiler le lecteur Unity comme indiqué dans le [README](../README.md) et entraîner la [GRU de survie](GRU.md). Les noms ci-dessous correspondent aux expériences archivées. Choisir des dossiers libres pour recommencer. Chaque carte contient une journée avec 16 agents. La collecte alterne Normal, Hunt et Drought.

```powershell
.\.venv\Scripts\python.exe python\experience.py --run affects01 --init runs/ppo/gru01/best.pt --maps 18 --seed 130000 --worker 25
.\.venv\Scripts\python.exe python\experience.py --run affects02 --init runs/ppo/gru01/best.pt --maps 18 --seed 134000 --worker 25
.\.venv\Scripts\python.exe python\train_lewm.py runs/lewm/affects02 --extra runs/lewm/affects01 --epochs 10 --device cpu
.\.venv\Scripts\python.exe python\experience.py --run test_affects --init runs/ppo/gru01/best.pt --maps 6 --seed 138000 --worker 25
.\.venv\Scripts\python.exe python\warnings_lewm.py runs/lewm/affects02 --extra runs/lewm/affects01 --test runs/lewm/test_affects
```

Le fichier `lewm.pt` suffit pour simuler l'anticipation. Le fichier `lewm-alert.pt` ajoute le détecteur passif et ses indicateurs. Pour contrôler le pont et les règles de mémoire, exécuter les tests suivants.

```powershell
.\.venv\Scripts\python.exe python\check_lewm.py
.\.venv\Scripts\python.exe python\check_life.py --unity
.\.venv\Scripts\python.exe python\check_ppo.py --unity
```