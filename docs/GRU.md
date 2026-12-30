# PPO + GRU dans EIDOS

Le lecteur Unity actuel et les 120 entrées du réseau sont inchangés. Le MLP de référence reste le choix par défaut. La GRU ajoute un état interne qui peut retenir une observation après sa disparition. Elle ne reçoit aucune carte globale, aucune étiquette de danger futur et aucun compteur du tableau de bord.

## Poursuivre la validation locale

L'expérience `validation_gru` a reçu les poids de `survie01/best.pt` puis quatre mises à jour supplémentaires sur Normal. La commande suivante porte le total de cette seconde expérience à 50 mises à jour. Elle conserve les 16 agents, les deux jours de collecte et l'évaluation toutes les quatre mises à jour.

```powershell
.\.venv\Scripts\python.exe python\train.py --run validation_gru --resume --updates 50 --open
```

Pour observer la politique en temps réel, utiliser une autre instance de Unity avec un port distinct. Les poids sont chargés une fois au démarrage.

```powershell
.\.venv\Scripts\python.exe python\train.py --run validation_gru --watch --best --worker 3
```

## Démarrer une nouvelle expérience

Pour comparer l'apprentissage depuis zéro avec `survie01`, garder son scénario, sa fréquence d'évaluation et sa graine. Pour réutiliser ses connaissances dans une nouvelle expérience, ajouter `--init .\runs\ppo\survie01\best.pt` à cette commande et choisir un nom libre.

```powershell
.\.venv\Scripts\python.exe python\train.py --run gru01 --arch gru --scenario Normal --updates 100 --eval-every 5 --open
```

Les poids du MLP sont copiés lors du transfert. Les deux projections qui ajoutent l'information récurrente sont initialisées à zéro, ce qui conserve la politique et la valeur initiales. L'optimiseur repart de zéro. Une reprise avec `--resume` restaure au contraire l'optimiseur et les paramètres enregistrés. La sauvegarde Python v3 identifie la GRU, les formats v1 et v2 identifient les MLP. Le lecteur Unity reste EidosPPO2 pour les formats Python v2 et v3.

## Vérifier que la mémoire sert

Évaluer exactement la même sauvegarde deux fois. La seconde commande efface l'état avant chaque décision. Elle conserve l'observation courante et les poids appris. Les résultats sont enregistrés séparément dans `test.json` et `test-reset.json`. Ajouter `--best` aux deux commandes pour tester le meilleur modèle au lieu du dernier.

```powershell
.\.venv\Scripts\python.exe python\train.py --run validation_gru --test --eval-maps 8
.\.venv\Scripts\python.exe python\train.py --run validation_gru --test --eval-maps 8 --reset-memory
```

Le [test de sécheresse](SURVIE.md) accepte aussi la GRU. Il compare le meilleur modèle avec et sans le préavis de pénurie. Il mesure notamment le nombre de gourdes contenant de l'eau au début de la sécheresse.

```powershell
.\.venv\Scripts\python.exe python\probe_drought.py --run validation_gru --maps 8
```

## Entraînement récurrent

- L'acteur et le critique ont chacun une GRU de 64 unités après leur encodeur de 128 unités. Les poids sont partagés entre individus. Chaque individu a deux états privés rattachés à son identité ML-Agents.
- La mémoire persiste pendant le sommeil et le passage d'un jour à l'autre sur la même carte. Elle est remise à zéro au décès et au changement de carte. L'estimation de valeur à la fin de la collecte utilise l'état du survivant.
- L'avantage GAE est calculé sur la vie avant découpage. Les séquences d'un même individu sont ensuite découpées en tronçons de 128 décisions par défaut, soit 128 secondes simulées. Ce chiffre limite la rétropropagation. L'inférence conserve l'état sur toute la vie observée.
- Chaque tronçon repart de l'état détaché enregistré pendant la collecte. Les tronçons sont mélangés en conservant l'ordre interne. Les fins incomplètes sont masquées pour les distributions, les pertes, la normalisation et les statistiques. Avec `--batch-size 512 --seq-len 128`, un mini-lot contient au plus quatre séquences.
- La mémoire récurrente est entraînée par PPO à la fin de la collecte. La consolidation individuelle durant le sommeil et LeWM restent distincts.

Les contrôles de rejeu, de réordonnancement, de mortalité, de propagation des gradients et du pont réel s'exécutent avec `.\.venv\Scripts\python.exe python\check_ppo.py --unity`.

## Résultats sur Normal

Sur les trois cartes de suivi de `survie01`, entre les mises à jour 0 et 100, la survie à J2 passe de 7/48 à 39/48, le temps critique de 41,5 % à 7,1 % et les pertes de 8,71 à 1,21 portion par journée vécue. Le meilleur score de sélection vient de la mise à jour 90 avec 41/48 survivants. Sur les vingt dernières mises à jour, la KL moyenne vaut 0,0040 et 5,4 % des ratios sortent de l'intervalle de PPO.

Les deux prolongements partent de ce meilleur modèle avec un nouvel optimiseur. Les deux réévaluations initiales donnent 40/48 sur les cartes de suivi, soit un survivant de moins que lors de la sélection historique. Après quatre mises à jour sur les graines 42 à 45, le MLP atteint 39/48 et la GRU 42/48. Les trajectoires peuvent diverger même avec les mêmes graines de carte. La comparaison ci-dessous utilise les **derniers** poids de chaque prolongement sur les huit mêmes cartes de test, des graines 11 000 000 à 11 000 007.

| Modèle | Vivants à J2 | Temps critique | Pertes/j | Sommeils/j | Durée moyenne |
|---|---:|---:|---:|---:|---:|
| [PPO initial, meilleur à 90](mesures/normal-best.json) | 109/128 | 7,64 % | 1,53 | 9,96 | 22,9 s |
| [PPO initial, dernier à 100](mesures/normal-last.json) | 108/128 | 9,24 % | 1,08 | 12,75 | 17,8 s |
| [PPO témoin, +4](mesures/normal-mlp.json) | 106/128 | 7,13 % | 1,20 | 9,11 | 24,6 s |
| [GRU, +4](mesures/normal-gru.json) | 113/128 | 4,76 % | 1,32 | 10,60 | 22,7 s |
| [Même GRU, mémoire effacée à chaque pas](mesures/normal-gru-reset.json) | 102/128 | 7,44 % | 1,28 | 10,44 | 22,4 s |

La GRU conserve sept survivants de plus que le témoin et onze de plus que sa propre variante sans historique. Elle gaspille un peu plus que le témoin. Le sommeil reste fragmenté. Le temps de vie moyen plafonné à deux jours varie peu entre la GRU et le témoin (1 107 contre 1 105 secondes). Les 16 individus d'une même carte partagent leur environnement. Il s'agit de huit cartes et d'un seul entraînement par variante, ce qui limite les conclusions. Effacer l'état à chaque pas modifie les entrées internes d'un modèle entraîné avec mémoire. Ce test indique qu'il utilise l'historique, sans établir ce qu'il retient.

[Suivi sur 100 mises à jour](mesures/normal-suivi.json) · [Suivi du témoin](mesures/normal-mlp-suivi.json) · [Suivi de la GRU](mesures/normal-gru-suivi.json)

### Préparation à la sécheresse

Sur les [quatre cartes Drought](mesures/normal-gru-secheresse.json), le modèle GRU à la mise à jour 4 compte 57 survivants sur 64 à J1 avec préavis, contre 51/64 quand le préavis est masqué. Au début de la pénurie, 23 des 63 vivants ont une réserve avec préavis, contre 23 sur 62 sans préavis. L'agent sait parfois conserver de l'eau. Cet essai ne montre pas de constitution supplémentaire de réserves en réponse au signal.