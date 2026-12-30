# Entraîner un premier groupe dans EIDOS

Le lecteur Windows et l'environnement `.venv` du projet sont prêts à l'emploi sur cette machine. Sur une autre machine, installer les dépendances et reconstruire le lecteur selon le [README](../README.md). Le comportement attendu est `EidosPPO2`.

## Choisir la politique

Par défaut, le réseau MLP décide en fonction des perceptions actuelles. L'option `--arch gru` ajoute une mémoire par individu. Voir [PPO + GRU](GRU.md) pour transférer des poids, reprendre une expérience et mesurer l'effet de la mémoire. Le tableau de bord affiche l'architecture et la longueur des séquences d'apprentissage pour les nouvelles sessions.

## Démarrer

Depuis la racine du dépôt dans PowerShell, commencer avec Eden, 16 habitants et les 16 places contrôlées par la politique commune.

```powershell
.\.venv\Scripts\python.exe python\train.py --run survie01 --updates 50 --eval-every 5 --open
```

Le navigateur ouvre `runs/ppo/survie01/dashboard.html`. Le tableau fonctionne hors ligne avec le fichier voisin `metrics.js` et relit les mesures toutes les quatre secondes. Le même dossier contient `metrics.json` pour l'analyse, le journal Unity, `last.pt` pour la reprise et `best.pt` pour le meilleur modèle évalué. Conserver les fichiers du tableau ensemble. Le premier démarrage de PyTorch et la première optimisation CUDA peuvent prendre plus de temps.

Une mise à jour collecte normalement deux journées consécutives sur la même carte, soit 1 200 décisions par agent et jusqu'à 19 200 pour 16 individus. Régler la durée avec `--train-days`. La physique tourne à 10 Hz. Pendant la collecte, les poids sont gelés. À la fin du cycle, PPO effectue quatre passages sur les données, avec arrêt anticipé possible. La carte change à la prochaine collecte. Les courbes d'évaluation sont complétées avant l'entraînement, toutes les cinq mises à jour dans la commande proposée et à la fin.

Les options `--population 100 --learners 16` placent les 16 apprenants parmi 84 habitants à heuristique. La limite est de 500 habitants et 16 places contrôlées. L'option `--device auto` utilise CUDA pour l'optimisation si disponible, sinon le CPU. Les décisions des petits lots sont calculées sur CPU. Utiliser `--device cpu` pour comparer les performances. L'option `--show` affiche le lecteur pendant l'entraînement accéléré.

## Lire les courbes

**Commencer par l'onglet Évaluation.** Les trois cartes par défaut utilisent des graines réservées, identiques à chaque mesure, avec un flux d'échantillonnage reproductible. La politique reste stochastique. Le point 0 représente le réseau avant la première mise à jour. Pour comparer à une autre expérience, garder le même scénario, la même population et la même durée.

| Mesure | Comment l'interpréter |
|---|---|
| Survie à J2 | Proportion des agents contrôlés encore vivants après deux jours. Chercher une hausse durable sur plusieurs évaluations. |
| Temps critique | Part des observations des vivants avec énergie ou eau sous 15 %, santé sous 25 % ou repos sous 10 %. Une baisse indique moins de temps en difficulté. La lire avec la survie, car un mort ne contribue plus aux observations. |
| Retour moyen | Somme des récompenses divisée par le nombre initial de places contrôlées, décès compris. Chercher une hausse à durée identique. Un retour négatif qui devient moins négatif est une amélioration. |
| Temps de vie observé | Durée moyenne avant décès ou fin de l'évaluation, plafonnée à 1 200 s pour deux jours. La précision est d'une seconde. |
| Eau, énergie et sommeil | Détecter un besoin sacrifié pour optimiser les autres. Le sommeil de 20 à 35 % est un repère de l'heuristique, sans bonus explicite dans PPO. |

Les courbes de repas, de prises d'eau, de portions perdues et d'endormissements sont normalisées par journée réellement vécue, puis moyennées par carte. Les durées de sommeil proviennent des compteurs physiques de Unity. Elles distinguent l'endormissement, le sommeil léger et le sommeil profond. Voir [le protocole de survie](SURVIE.md).

L'onglet **Entraînement** suit chaque lot sur une nouvelle carte. Des oscillations sont normales. Les décisions par seconde indiquent le débit cumulé des agents, collecte et optimisation comprises, hors évaluation.

L'onglet **Santé de PPO** sert au diagnostic.

- **KL approchée** indique le changement de politique. Le seuil d'arrêt des passages supplémentaires est de 0,015 en moyenne sur un passage. La valeur affichée est la moyenne des mini-lots de la mise à jour.
- **Ratios hors intervalle** donne la fraction des ratios de probabilités inférieurs à 0,8 ou supérieurs à 1,2. Une fraction élevée avec une KL élevée et une survie en baisse invite à essayer un taux d'apprentissage plus faible dans une nouvelle expérience.
- **Entropie** mesure la diversité des verbes et du déplacement avant la transformation tanh. Une chute rapide avec de mauvaises performances peut signaler une exploration insuffisante. Les masques disponibles influencent aussi cette valeur.
- **Variance expliquée** compare les valeurs prédites avant optimisation aux cibles du lot. Une valeur négative indique un critique moins précis que la moyenne du lot. La perte de l'acteur seule ne permet pas de choisir le meilleur modèle.

## Arrêter, reprendre et observer

Interrompre avec Ctrl+C. La reprise repart de la dernière mise à jour entièrement enregistrée. Un lot interrompu est recalculé. Attendre la création de `last.pt` après l'évaluation initiale avant la première interruption. Choisir un autre nom pour une expérience neuve.

```powershell
.\.venv\Scripts\python.exe python\train.py --run survie01 --resume --updates 100 --open
```

La valeur 100 est l'objectif total. La reprise récupère le modèle, l'optimiseur, les générateurs de PyTorch, l'historique et les réglages de la session. Le périphérique et le port restent sélectionnables. Une seconde instance peut observer le meilleur modèle à vitesse réelle avec un autre worker.

```powershell
.\.venv\Scripts\python.exe python\train.py --run survie01 --watch --best --worker 3
```

Le spectateur charge un instantané au démarrage. Appuyer sur F pour suivre l'individu sélectionné et V pour inspecter ses sens. Ajouter `--watch-seconds 60` pour une minute. Sans `--best`, le modèle le plus récent est utilisé. Le classement du meilleur modèle privilégie la survie, puis la durée de vie moyenne, puis le temps critique le plus faible.

## Compatibilité des sauvegardes

Le lecteur courant utilise `EidosPPO2`. Pour garder les poids de l'ancien monde, démarrer une nouvelle expérience. Les neuf nouvelles entrées sont initialisées avec des poids nuls. Les anciennes performances ne sont pas directement comparables, car le sens du masque, les coûts et le monde ont changé.

```powershell
.\.venv\Scripts\python.exe python\train.py --run migration01 --init .\runs\ppo\eden01\best.pt --updates 50 --open
```

La reprise, le test ou le visionnage direct d'une session V1 utilisent le lecteur archivé localement dans `builds/EidosV1/Eidos.exe` et ses 111 observations. Les nouvelles expériences utilisent le lecteur actuel. Les deux versions gardent leurs propres sauvegardes de démonstration.

Chaque fichier du tableau de bord est remplacé avec plusieurs tentatives si Windows le verrouille. En cas d'échec persistant, les calculs continuent et le fichier est réessayé au relevé suivant. Une erreur de sauvegarde des poids reste bloquante. Une exception pendant la collecte ou l'optimisation laisse une trace dans `error.log` si le dossier reste accessible.

## Tester la généralisation et changer de monde

Les cartes du tableau de bord servent au choix du modèle. Après avoir choisi le modèle, le tester séparément sur des cartes inédites. Les résultats s'affichent dans la console et remplacent le fichier `test.json` de la session.

```powershell
.\.venv\Scripts\python.exe python\train.py --run survie01 --test --best --eval-maps 10 --eval-days 2 --worker 4
```

Si la survie à J2 progresse et le temps critique diminue sur plusieurs évaluations, tester aussi une durée plus longue. Pour démarrer Normal avec les compétences acquises dans Eden, conserver les poids et créer un nouvel optimiseur et un nouvel historique.

```powershell
.\.venv\Scripts\python.exe python\train.py --run normal01 --scenario Normal --init .\runs\ppo\survie01\best.pt --updates 100 --open
```

## Essai historique du monde précédent

Le premier essai CUDA a effectué trois mises à jour puis repris jusqu'à cinq, avec 16 agents en Eden et 48 000 décisions d'entraînement. Sur les deux cartes de suivi, la survie à J2 est passée de 13/32 à 27/32 et le temps critique de 44,5 % à 6,5 %. Le meilleur modèle a ensuite atteint 56/64 sur quatre cartes de test. L'échantillon est restreint et Eden ne contient aucun prédateur. La généralisation à Normal et la survie à long terme restent à mesurer.

[Historique complet](mesures/ppo-verification.json) · [Test séparé](mesures/ppo-test.json)

![Tableau de bord après cinq mises à jour](mesures/ppo-verification.png)

## Détails expérimentaux

- Le modèle MLP de référence utilise PPO partagé avec 120 entrées locales, deux réseaux distincts acteur et critique, chacun avec deux couches de 128 unités tanh. Aucun préentraînement par imitation. Manger, boire et tenter de dormir sont proposés indépendamment du besoin quand l'agent est libre. Les seuls ordres disponibles pendant un travail ou le repos sont continuer, annuler ou fuir. La poursuite d'une tâche reçoit un biais de 4 logits. Pour représenter une décision de dormir plus durable qu'un pas de marche, l'entrée en repos reçoit un biais de −3 et le maintien du repos de +4,9. Ce sont des choix de conception indépendants des jauges et modifiables par l'apprentissage.
- Les mouvements sont échantillonnés selon deux gaussiennes puis bornés par tanh. Ils contribuent au ratio uniquement pour marcher ou courir. Les trajectoires suivent les identités de vie ML-Agents, indépendamment de l'ordre des lignes.
- L'actualisation vaut exp(−1/180) par seconde, avec GAE λ = 0,97, Adam à 0,0003, mini-lots de 512, coefficient d'entropie 0,005, écrêtage PPO de 0,2 et norme de gradient plafonnée à 0,5. Une fin de fenêtre conserve l'estimation de valeur future. Un décès annule cette valeur.
- En cas d'extinction avant la fin du jour, les trajectoires restent en attente jusqu'à une fenêtre de collecte complète sur une autre carte. Après huit extinctions consécutives, le programme signale le blocage. Cette référence PPO utilise tous les agents à la frontière nocturne. La consolidation individuelle, LeWM et la curiosité prédictive restent des travaux distincts.
- Les cartes d'entraînement commencent à la graine 42, les évaluations périodiques à 9 000 000, les tests séparés à 11 000 000. Répéter une commande de test réutilise les mêmes cartes.

Pour vérifier les masques, la GAE, les trajectoires, les graines et le pont réel, exécuter `.\.venv\Scripts\python.exe python\check_ppo.py --unity`. Les tests mathématiques seuls fonctionnent sans `--unity`.