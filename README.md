# EIDOS

Simulateur 2D de vie artificielle, Unity 6000.3.27f1 et Python 3.10.12. Le premier jalon est un monde exécutable avec deux contrôleurs de démonstration. Aucune politique n'est encore entraînée.

![La simulation interactive avec les données individuelles et les contrôles du monde](eidos-preview.png)

## Observer le monde

Depuis la racine du dépôt sous Windows, lancer `builds\Eidos\Eidos.exe`. Le dossier de données qui l'accompagne doit rester à côté du fichier. Dans Unity, ouvrir le dossier `EIDOS`, charger `Assets/Scenes/SampleScene.unity` et appuyer sur Play. La simulation est créée en mémoire au lancement de cette scène. La scène d'origine est conservée.

- Déplacer la carte avec le bouton droit et zoomer à la molette.
- Cliquer sur un individu en mode Inspecter. Maintenir F pour le suivre.
- Appuyer sur Espace pour suspendre ou reprendre. Les vitesses demandées dépendent des performances disponibles.
- Choisir Fruits, Prédateur, Déplacer ou Refuge et cliquer sur un terrain accessible. Déplacer concerne l'individu sélectionné. Revenir à Inspecter pour sélectionner un autre individu.
- Sauvegarder et Charger utilisent un unique emplacement local de démonstration, `eidos-demo-v1.json` sous `Application.persistentDataPath`. Une nouvelle sauvegarde remplace la précédente. Le fichier contient l'état physique, les stocks, l'horloge, le générateur pseudo-aléatoire et le journal d'interventions. Aucun modèle neuronal n'est inclus.

Une population de 100 jeunes adultes est créée par défaut. Pour changer la graine et l'effectif :

```powershell
.\builds\Eidos\Eidos.exe --population 250 --seed 123 -screen-fullscreen 0 -screen-width 1440 -screen-height 900
```

Le contrôleur C# de démonstration gère les besoins courants, la fuite et le sommeil. Les actions de stockage, de partage, de coupe et de construction sont exposées pour les futurs contrôleurs. La simulation utilise un terrain logique et des positions continues. Les obstacles bloquent le déplacement. La perception locale est radiale, sans occultation ni accès à la carte globale. Les individus peuvent se superposer.

## Tester le pont Python

L'environnement local est dans `.venv`. Utiliser PowerShell à la racine :

```powershell
.\.venv\Scripts\python.exe python\bridge.py --population 100 --steps 300 --device cuda
```

Ajouter `--show` pour ouvrir la vue de cette exécution pendant le test. Le lecteur est alors piloté par Python à vitesse libre. Il se ferme à la fin. Pour lancer une seconde instance du pont, choisir un autre `--worker`. Le mode autonome reste indépendant. Les journaux du pont sont sous `runs/`. Pour reproduire l'environnement sur un autre PC, installer CPython 3.10.12 x64, créer un environnement virtuel et y installer `python/requirements.txt`. La distribution PyTorch indiquée cible CUDA 12.8.

Le contrôleur PyTorch applique des règles vectorisées. Il vérifie le contrat LLAPI, les valeurs finies, les identifiants terminés et le rétablissement de la population au reset. Son débit ne mesure ni PPO ni LeWM. Les exécutions sans affichage et avec affichage sont deux modes de lancement distincts.

## Recompiler et contrôler

Avec Unity fermé pour ce dossier, depuis la racine :

```powershell
$editor = 'C:\Program Files\Unity\Hub\Editor\6000.3.27f1\Editor\Unity.exe'
& $editor -batchmode -nographics -quit -projectPath "$PWD\EIDOS" -executeMethod Eidos.Editor.Build.Windows -logFile "$PWD\build.log"
```

La commande vérifie la reproductibilité, le chargement, la cueillette, le sommeil et le décès avant de construire le lecteur Windows. Utiliser uniquement `Eidos.Editor.Build.Check` pour les contrôles sans compilation du lecteur.

## Architecture

- `EIDOS/Assets/Eidos/World.cs` définit le terrain et l'état sérialisable.
- `Ecology.cs` fait évoluer les corps, les ressources et les prédateurs.
- `Simulation.cs` orchestre les décisions, le temps et la sauvegarde.
- `Observer.cs` affiche le monde et gère les interventions.
- `EidosAgent.cs` expose les capteurs et les actions à ML-Agents.
- `python/bridge.py` pilote un lecteur Windows à travers les lots LLAPI.

Les décisions scientifiques, les options retenues et les étapes encore à développer figurent dans [le cadre expérimental](docs/CONCEPTION.md). Voir aussi [le contrat des observations et actions](docs/CONTRAT.md).

Les planches Tiny Town 1.1 et Tiny Dungeon 1.0 de Kenney sont distribuées sous CC0, avec les licences dans `EIDOS/Assets/Eidos`.
## Mémoire nocturne

Pour observer un cycle avec stockage des expériences :

```powershell
.\.venv\Scripts\python.exe python\bridge.py --population 16 --steps 6000 --collect
```

Le client publie dans `runs/replay-*/night-0001.npz` un lot après 6 000 pas du même monde. Les trajectoires retenues sont celles des individus ayant dormi au moins 10 secondes consécutives et celles des défunts. Une extinction redémarre le compteur du monde, en conservant les transitions en attente jusqu'à la prochaine nuit complète. Si le test se termine avant cette frontière, le lot en attente reste en mémoire puis est perdu. Les champs sont `life`, `obs`, `move`, `verb`, `reward`, `next_obs`, `done`. Regrouper les séquences par vie et les couper à chaque terminaison.

L'option est désactivée par défaut. La collecte garde les données en RAM avant publication. Commencer avec de petits effectifs, surtout si les extinctions se succèdent. La publication ne modifie aucun poids.
