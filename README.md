# EIDOS

Simulateur 2D de vie artificielle, Unity 6000.3.27f1 et Python 3.10.12. Le monde dispose de deux contrôleurs de démonstration et d'un entraînement PPO partagé avec tableau de bord local. La simulation autonome utilise toujours l'heuristique C#.

![La simulation interactive avec les données individuelles et les contrôles du monde](eidos-preview.png)

## Entraîner PPO

Dans PowerShell à la racine du dépôt, avec le lecteur compilé et l'environnement Python installé, lancer une première expérience de 50 mises à jour.

```powershell
.\.venv\Scripts\python.exe python\train.py --run survie01 --updates 50 --eval-every 5 --open
```

Le navigateur affiche automatiquement les résultats. Le nouveau monde simule la digestion, la perte des portions excédentaires, la dette de sommeil et une pénurie d'eau annoncée par l'assèchement du terrain. Le réglage initial collecte deux journées consécutives avant chaque mise à jour. Voir [les règles de survie et leurs essais](docs/SURVIE.md). Voir [le guide PPO](docs/PPO.md) pour la reprise, le mode spectateur et les métriques. Les fichiers restent dans `runs/ppo/survie01/`.

## Observer le monde

Depuis la racine du dépôt sous Windows, lancer `builds\Eidos\Eidos.exe`. Le dossier de données qui l'accompagne doit rester à côté du fichier. Dans Unity, ouvrir le dossier `EIDOS`, charger `Assets/Scenes/SampleScene.unity` et appuyer sur Play. La simulation est créée en mémoire au lancement de cette scène. La scène d'origine est conservée.

- Déplacer la carte avec le bouton droit et zoomer à la molette.
- Cliquer sur un individu en mode Inspecter. Appuyer sur F pour activer ou quitter le suivi.
- Dans **Corps**, lire les besoins, le stress et la douleur. La barre sous le nom indique la progression de la tâche.
- Dans **Sens** ou avec V, voir les huit rayons de traversabilité, les distances visibles et les directions des sons et odeurs. La carte reste visible à l'observateur.
- Dans **Objets**, inspecter le sac et cliquer sur un verbe disponible. L'ordre est appliqué au prochain pas et l'heuristique reprend ensuite. En pause, seul le dernier ordre saisi est retenu. **Bilan** affiche les décès par cause et les flux de nourriture.
- Appuyer sur Espace pour suspendre ou reprendre. Les vitesses demandées dépendent des performances disponibles.
- Choisir Fruits, Prédateur, Déplacer ou Refuge et cliquer sur un terrain accessible. Déplacer concerne l'individu sélectionné. Revenir à Inspecter pour sélectionner un autre individu.
- Sauvegarder et Charger utilisent un unique emplacement local de démonstration, `eidos-demo-v3.json` sous `Application.persistentDataPath`. Une nouvelle sauvegarde remplace la précédente. Le fichier contient l'état physique, les stocks, l'horloge, le générateur pseudo-aléatoire et le journal d'interventions. Aucun modèle neuronal n'est inclus.

Une population de 100 jeunes adultes est créée par défaut. Le scénario, la graine et l'effectif peuvent être choisis au lancement.

```powershell
.\builds\Eidos\Eidos.exe --scenario LongNight --population 250 --seed 123 -screen-fullscreen 0 -screen-width 1440 -screen-height 900
```

Le contrôleur de démonstration C# gère les besoins courants, la fuite, le sommeil, la mémoire d'une rive, la gourde, la pêche et certaines interactions sociales. La construction et la majorité des équipements sont disponibles via les ordres ou le pont. Les obstacles bloquent le déplacement. Les individus peuvent se superposer.

## Équilibrer dans Unity

1. Ouvrir **EIDOS → Réglages du monde**. L'inspecteur sélectionne [WorldSettings.asset](EIDOS/Assets/Eidos/Resources/WorldSettings.asset). Régler le scénario actif, la graine, la population et les paramètres de simulation avant Play. Chaque exécution prend une copie. Recompiler le lecteur pour qu'il embarque les changements.
2. Déplier **Rules** pour modifier la perception, le métabolisme, les durées, les équipements ou les seuils de la référence. Déplier **Profiles** pour régler les ressources, animaux, conditions météo et durée du jour propres à chaque environnement. Garder une entrée par scénario.
3. Définir **First Seed**, **Seed Count** et **Days** puis lancer **Comparer les scénarios et exporter les résultats**. Le calcul utilise un instantané en arrière-plan. Le résumé apparaît dans l'inspecteur et dans la console. Les fichiers `runs/balance.csv` et `runs/balance.json` sont remplacés à chaque comparaison. Le banc utilise par défaut 16 agents en C#, sauf surcharge de population du profil.
4. Consulter [les résultats actuels](docs/SURVIE.md) et [la méthode du banc initial](docs/EQUILIBRAGE.md) pour reproduire les tests du lecteur et interpréter les métriques.

## Tester le pont Python

L'environnement local est dans `.venv`. Depuis la racine, lancer en PowerShell une population de 100 dont 16 individus pilotés par Python.

```powershell
.\.venv\Scripts\python.exe python\bridge.py --population 100 --learners 16 --steps 300 --device cuda
```

Ajouter `--show` pour ouvrir la vue de cette exécution pendant le test. Le lecteur est alors piloté par Python à vitesse libre. Il se ferme à la fin. Pour lancer une seconde instance du pont, choisir un autre `--worker`. Le mode autonome reste indépendant. Les journaux du pont sont sous `runs/`. Pour reproduire l'environnement sur un autre PC, installer CPython 3.10.12 x64, créer un environnement virtuel et y installer `python/requirements.txt`. La distribution PyTorch indiquée cible CUDA 12.8.

Le contrôleur PyTorch applique des règles vectorisées. Il vérifie le contrat LLAPI, les valeurs finies, les identifiants terminés et le rétablissement de la population au reset. Son débit ne mesure ni PPO ni LeWM. Les exécutions sans affichage et avec affichage sont deux modes de lancement distincts.

## Recompiler et contrôler

Fermer Unity pour ce dossier avant de lancer cette commande depuis la racine.

```powershell
$editor = 'C:\Program Files\Unity\Hub\Editor\6000.3.27f1\Editor\Unity.exe'
& $editor -batchmode -nographics -quit -projectPath "$PWD\EIDOS" -executeMethod Eidos.Editor.Build.Windows -logFile "$PWD\build.log"
```

La commande vérifie la reproductibilité, le chargement, la cueillette, le sommeil et le décès avant de construire le lecteur Windows. Utiliser uniquement `Eidos.Editor.Build.Check` pour les contrôles sans compilation du lecteur.

## Architecture

- `EIDOS/Assets/Eidos/World.cs` définit le terrain et l'état sérialisable.
- `WorldSettings.cs` et `Bench.cs` définissent les configurations et le banc de comparaison.
- `Senses.cs`, `Activities.cs` et `ReferencePolicy.cs` séparent les perceptions, les interactions et le comportement de référence.
- `Physiology.cs` gère les consommations, le sommeil et les phases sèches.
- `Ecology.cs` fait évoluer les corps, les ressources et les prédateurs.
- `Simulation.cs` orchestre les décisions, le temps et la sauvegarde.
- `Observer.cs` et `ObserverPanel.cs` affichent le monde et gèrent les interventions.
- `EidosAgent.cs` expose les capteurs et les actions à ML-Agents.
- `python/bridge.py` pilote un lecteur Windows à travers les lots LLAPI.
- `python/train.py`, `python/ppo.py` et `python/rollout.py` gèrent l'entraînement, le modèle et la collecte PPO.
- `python/dashboard.html` fournit le tableau de bord de chaque expérience.

Les décisions scientifiques, les options retenues et les étapes encore à développer figurent dans [le cadre expérimental](docs/CONCEPTION.md). Voir aussi [le contrat des observations et actions](docs/CONTRAT.md).

Les planches Tiny Town 1.1 et Tiny Dungeon 1.0 de Kenney sont distribuées sous CC0, avec les licences dans `EIDOS/Assets/Eidos`.

## Mémoire nocturne

La commande suivante conserve les expériences d'un cycle.

```powershell
.\.venv\Scripts\python.exe python\bridge.py --population 16 --steps 6000 --collect
```

Le client publie dans `runs/replay-*/night-0001.npz` un lot après 6 000 pas du même monde. Les trajectoires retenues sont celles des individus ayant dormi au moins 10 secondes consécutives et celles des défunts. Une extinction redémarre le compteur du monde, en conservant les transitions en attente jusqu'à la prochaine nuit complète. Si le test se termine avant cette frontière, le lot en attente reste en mémoire puis est perdu. Les champs sont `life`, `obs`, `move`, `verb`, `reward`, `next_obs`, `done`. Regrouper les séquences par vie et les couper à chaque terminaison.

L'option est désactivée par défaut. La collecte garde les données en RAM avant publication. Commencer avec de petits effectifs, surtout si les extinctions se succèdent. La publication ne modifie aucun poids.