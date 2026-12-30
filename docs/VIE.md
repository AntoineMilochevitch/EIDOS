# EIDOS • Monde persistant et affects

Les phases 3 et 4 ont un pilote séparé, [life.py](../python/life.py). On peut conserver les mêmes poids pendant toute une session ou mener une expérience PPO en fin de journée. La [phase 5 avec LeWM + GRU](LEWM.md) ajoute des attentes affectives et la consolidation pendant le sommeil profond.

Les nouvelles sessions avec affects activent aussi les [profils individuels](PROFILS.md). Utiliser `--no-biography` à la création pour reproduire le fonctionnement antérieur. Les anciennes sauvegardes conservent automatiquement leur mode. L'option [`--emotion-policy personal`](DECISIONS.md) permet d'apprendre une modulation des verbes pendant le sommeil profond, en complément de la GRU gelée.

## Lancer depuis PowerShell

Utiliser le lecteur Windows compilé avec le comportement `EidosLife1`. Une nouvelle session commence ici avec les poids d'une GRU de survie entraînée depuis zéro. Les sauvegardes locales d'entraînement sont ignorées par Git. Sur une nouvelle installation, créer un modèle GRU en suivant le [guide GRU](GRU.md), ou retirer `--init` pour démarrer avec des poids aléatoires.

```powershell
.\.venv\Scripts\python.exe python\life.py --run vie01 --init runs/ppo/gru01/best.pt --days 30 --open
```

Le tableau se trouve dans `runs/life/vie01/dashboard.html`. La simulation démarre dans Normal avec 100 adultes. Jusqu'à 16 d'entre eux sont contrôlés par la GRU, les autres suivent la référence C#. Les options `--population` et `--learners` permettent de changer ces nombres au départ. Pour isoler le comportement issu du réseau, prendre 16 et 16.

Pour observer à vitesse réelle la journée suivante à partir du dernier instantané, ouvrir une seconde instance avec un autre worker. Elle ne modifie pas la sauvegarde. Ce mode rejoue une branche locale pendant au plus 600 secondes simulées. L'option `--show` affiche directement une session accélérée.

```powershell
.\.venv\Scripts\python.exe python\life.py --run vie01 --watch --worker 3
```

Pour reprendre après une interruption ou allonger la session, indiquer le nombre total de jours voulu. Le scénario, la graine, les effectifs initiaux, le mode d'apprentissage et l'activation des affects sont conservés.

```powershell
.\.venv\Scripts\python.exe python\life.py --run vie01 --resume --days 60 --open
```

Pour tester PPO comme méthode expérimentale d'adaptation, créer une session avec `--learn`. Les poids sont gelés pendant chaque journée. L'optimisation utilise le lot du jour à sa clôture si le monde vit encore, indépendamment du sommeil de chaque individu. L'option `--adapt-lewm` du mode prédictif utilise le sommeil de chaque individu pour ajuster les prévisions.

```powershell
.\.venv\Scripts\python.exe python\life.py --run adaptation01 --init runs/ppo/gru01/best.pt --learn --days 30 --open
```

Pour établir un témoin, reprendre la première commande sous un autre nom avec `--no-affect`. Cette option désactive les nouveaux signaux et leurs effets sur le monde entier. La physiologie de référence, y compris son stress et son signal de gain, reste en place.

## Continuité

À la fin du jour, Unity exporte le terrain, l'écologie, l'horloge, l'état aléatoire du monde, les habitants, leur activité en cours et leurs états affectifs. Python valide le jour, les identités et les effectifs. Il publie par remplacement atomique un seul fichier `state.pt` avec cet instantané, les poids, les mémoires récurrentes, l'état des générateurs PyTorch, l'historique et, si nécessaire, l'optimiseur. Conserver ce fichier pour une reprise. Un arrêt brutal pendant la journée perd au plus la journée non validée. Avant la première sauvegarde, relancer avec un nom neuf.

Le monde passe la frontière du jour par sérialisation et rechargement. Les premiers habitants vivants par ordre de création occupent les places. Les survivants retrouvent leurs deux états récurrents par identifiant de vie. Un nouvel entrant conserve son corps et ses expériences simulées par Unity mais reçoit une mémoire GRU vide. Si le groupe contrôlé disparaît avant la nuit, les autres habitants terminent la journée avec leur contrôleur C#. Si toute la population disparaît, l'expérience se termine avec le statut **Extinction**. Aucun nouvel adulte n'est créé pour compenser une mort.

Les sessions longues ne comportent encore ni naissance ni généalogie. Les fondateurs démarrent vers 18–25 jours avec un âge limite de 60 à 100 jours. Une population fermée finit donc par s'éteindre. Une durée demandée de 100 jours ne garantit pas une population vivante à J100.

## Inspecter les affects

Dans Unity, sélectionner un individu puis **Affect**. Le menu **EIDOS → Réglages du monde** centralise les durées, le rayon de la trace de danger et l'intensité de modulation. Recompiler après modification pour le lecteur Python. Les règles sauvegardées accompagnent chaque monde. Le commutateur de l'inspecteur règle le mode autonome. Le pilote Python choisit explicitement le mode avec ou sans affects.

| Signal | Déclencheur et rôle |
|---|---|
| Exploration | Curiosité individuelle, sécurité et disponibilité. Modifie la dispersion des choix. |
| Peur | Menace observée ou entendue et proximité du dernier lieu associé à un danger. La trace décroît plus vite en l'absence de danger sur place. |
| Frustration | Obstacles et échecs, pondérés par le besoin et l'impulsivité. Participe au signal défensif. |
| Soin | Détresse perçue du voisin, lien et sociabilité. Influence l'ouverture et le partage du contrôleur C#. |
| Séparation | Absence du voisin familier. Le lien décroît progressivement, la séparation peut augmenter le stress. |
| Jeu | Présence d'un voisin dans un contexte sûr, avec des besoins satisfaits. |
| Désir | Motivation potentielle de l'adulte réduite par le stress. |

Le modèle de lien est limité à un individu familier à la fois. Les contacts et le partage peuvent le renforcer. La perception d'un voisin transmet valence, activation, défense et ouverture, sans révéler son inventaire émotionnel privé. La valence est signée. Les états sont des hypothèses fonctionnelles réglables. Le jeu et le désir ne déclenchent encore aucune action dédiée. Le modèle ne simule ni soin parental complet ni expérience subjective.

Avec les affects, le signal de gain positif utilise l'écart de la réduction d'inconfort à sa moyenne récente. C'est un substitut à court terme. En mode `--lewm`, l'écart de valence à cinq secondes vient aussi moduler ce signal. La peur et l'exploration modulent la température du choix des verbes. Le stress agit sur le repos et l'apaisement atténue le ralentissement dû à la douleur. Les poids GRU importés reçoivent initialement des colonnes nulles pour les 24 nouvelles entrées. Les effets physiologiques et la modulation de température agissent dès le départ. L'exploitation directe des nouvelles entrées doit être apprise avec `--learn`.

## Contrôles

```powershell
.\.venv\Scripts\python.exe python\check_life.py --unity
.\.venv\Scripts\python.exe python\check_ppo.py --unity
```

Le premier test couvre le transfert, les masques, la température, la disparition du groupe contrôlé et la reprise avec des places vacantes. Le second contrôle le contrat historique. Les tests intégrés à Unity vérifient la perception locale, la trace de menace, le lien et le rejeu de l'état affectif. Voir [le contrat détaillé](CONTRAT.md).

## Essais locaux du 28 décembre 2026

Les trois essais utilisent la carte Normal, graine 42, et les poids initiaux de `gru01/best.pt`. Les fichiers de mesure contiennent les moyennes par journée de la cohorte contrôlée et la population totale vivante. Les deux premiers essais utilisent une population initiale de 16 individus tous confiés à la GRU, sans mise à jour des poids.

| Session | J1 | J5 | J10 | J20 | J30 | Décisions |
|---|---:|---:|---:|---:|---:|---:|
| [Affects actifs](mesures/vie-30j.json) | 15 | 13 | 10 | 8 | 8 | 173 372 |
| [Témoin](mesures/vie-temoin-30j.json) | 14 | 12 | 8 | 7 | 6 | 145 887 |

Les deux instantanés ont atteint 180 000 ticks. L'essai avec affects a repris après J3 et J8, le témoin après J1 et J6. Les jours incomplets lors de la mise au point ont été recalculés depuis la dernière sauvegarde valide après correction du traitement des places libérées. Sur trois jours, une exécution continue et une reprise après J1 ont produit le même monde sérialisé, les mêmes états GRU des 14 survivants et le même état aléatoire PyTorch. Une carte et une politique ne permettent pas d'attribuer un gain robuste aux affects. Le témoin désactive plusieurs mécanismes simultanément.

[L'expérience PPO à 100 habitants](mesures/vie-100.json) comptait 98, 94, 92, 89, 86 puis 83 vivants au terme des six journées. Elle a repris à J6 après une sauvegarde à J5. Il y a eu 56 588 décisions contrôlées. La cohorte a débuté chaque journée avec 16 places occupées. Les habitants 18 et 19 figurent parmi les mémoires individuelles conservées à J6. Les autres habitants utilisent la politique de référence. Ces résultats valident le fonctionnement du pont et de la reprise.
