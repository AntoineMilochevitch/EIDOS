# EIDOS • Mémoire autobiographique et profils individuels

L'onglet **Profils** permet de comparer ce qui change chez un même agent au fil de sa vie. Les différences de départ, la réaction actuelle et l'effet durable des expériences sont enregistrés séparément. Consulter [l'essai interactif de cinq jours](mesures/profils-j5.html) sans lancer Unity, puis sélectionner un numéro d'agent pour afficher ses courbes sous le tableau.

## Lire le profil

Les quatre premières courbes décrivent les tendances de l'agent. Le point J0 donne les traits initiaux des adultes fondateurs. Les colonnes de variation sont exprimées en points par rapport à ces valeurs. Les autres courbes décrivent les états affectifs moyens sur les secondes vécues de chaque journée. Un agent peut être vigilant et passer une journée sans ressentir de peur.

| Tendance | Expériences qui la modifient | Effet dans la simulation |
| --- | --- | --- |
| Vigilance | Menace, blessure par un prédateur et retour en sécurité | Sensibilité au danger et réaction de stress |
| Exploration | Ressource utile, réussite, obstacle et danger | Envie d'explorer quand les besoins le permettent |
| Tolérance à la frustration | Action utile après un échec ou frustration encore présente dix secondes plus tard | Impulsivité, intensité de la frustration et retour au calme |
| Sociabilité | Évolution de la valence pendant une rencontre calme, aide reçue en fonction du besoin et de la répétition | Lien, soin, jeu et ouverture |

Le tableau suit les personnes confiées à la GRU grâce à leur identité de vie. Si un autre individu reprend une place au matin, il a ses propres courbes. Un † indique le dernier relevé d'une personne décédée. Tous les habitants du mode autobiographique ont leurs propres souvenirs, y compris les habitants pilotés par l'heuristique.

## Comment la mémoire agit

- **Acquisition** • Le corps enregistre un événement vécu et sa situation. Le rappel seul ne crée aucune nouvelle menace. Deux échecs proches pour la même action peuvent renforcer le même souvenir. Un succès local peut réduire la frustration associée à ce geste.
- **Rappel** • Un lieu associé à un danger peut susciter de la peur au retour. Des passages sûrs atténuent progressivement cette réaction. Un lieu où un besoin a été soulagé peut apporter du réconfort. L'aide reçue renforce la reconnaissance du donateur quand il est visible. Un voisin présent lors d'une attaque ne se voit attribuer aucune responsabilité.
- **Consolidation** • À l'entrée en sommeil profond, chaque agent ajuste ses quatre tendances personnelles autour de ses traits initiaux. Une situation répétée ou intense s'oublie plus lentement. Une transition de jour ou un décès ne déclenche aucune consolidation. La mise à jour privée des tendances est indépendante de l'adaptation facultative du prédicteur LeWM partagé.
- **Oubli** • La mémoire comporte 24 emplacements. À capacité atteinte, les six événements les plus récents restent protégés. Le plus faible des autres souvenirs cède sa place, avec une préférence pour la conservation des souvenirs consolidés. Retrouver 24 souvenirs chaque jour est donc compatible avec un renouvellement continu.

Dans Unity, ouvrir **Affect → Profil et souvenirs**. Les réglages sont dans **WorldSettings → Rules → Mémoire émotionnelle**. Le rayon de rappel vaut 5 unités. La demi-vie vaut 1 200 secondes simulées, multipliée par cinq après consolidation. La constante d'atténuation en sécurité vaut 60 secondes au centre du lieu. Le gain de rappel vaut 0,35, la plasticité 0,20 et l'écart maximal aux traits initiaux 0,25. Ce sont des hypothèses de simulation modifiables.

Le code de [mémoire individuelle](../EIDOS/Assets/Eidos/Biography.cs) traite l'expérience et le [moteur affectif](../EIDOS/Assets/Eidos/Affect.cs) calcule la réaction. La politique reçoit les dispositions courantes et les sensations locales, conformément au [contrat des observations](CONTRAT.md). Les règles de plasticité sont programmées. LeWM apprend les prédictions des conséquences corporelles et affectives. La stabilité des profils dans des situations inédites reste à tester.

## Lancer ou reprendre

Le lecteur Unity doit inclure la mémoire autobiographique. Pour une nouvelle installation, suivre le [guide LeWM](LEWM.md) pour produire les poids locaux. Une nouvelle session avec affects active automatiquement la mémoire autobiographique.

```powershell
.\.venv\Scripts\python.exe python\life.py --run profils04 --population 16 --seed 43 --lewm runs/lewm/affects02/lewm-alert.pt --adapt-lewm --days 5 --open
```

Le témoin garde les émotions, la GRU, LeWM actif et son adaptation pendant le sommeil. Il désactive les souvenirs autobiographiques et les changements durables des traits.

```powershell
.\.venv\Scripts\python.exe python\life.py --run profils04_temoin --population 16 --seed 43 --lewm runs/lewm/affects02/lewm-alert.pt --adapt-lewm --days 5 --no-biography --open
```

Pour observer une branche sans modifier la session locale de référence, puis pour la prolonger jusqu'au jour 30, utiliser les commandes suivantes séparément.

```powershell
.\.venv\Scripts\python.exe python\life.py --run profils03 --watch --worker 3
.\.venv\Scripts\python.exe python\life.py --run profils03 --resume --days 30 --open
```

Lors d'une reprise, la sauvegarde définit les modes actifs. Une session enregistrée avant cette phase conserve son fonctionnement antérieur. Les sessions locales de mise au point `profils01` et `profils02` utilisaient des règles provisoires. Utiliser `profils03` comme référence.

## Résultats et limites

Les tests Unity comparent des copies identiques avec le même corps et la même humeur initiale, en transférant uniquement l'histoire. Sur une échelle de 0 à 1, après trois secondes, la peur atteint 0,294 sur le lieu mémorisé contre 0 ailleurs et 0 chez le témoin. Après environ trois minutes de sécurité, elle retombe à 0,014. La confiance atteint 0,144 face au donateur reconnu contre 0,009 face à un inconnu. Ces tests vérifient les mécanismes programmés dans des conditions contrôlées.

Le scénario Normal avec la graine 42, 16 adultes et une politique GRU gelée a donné les résultats suivants. Les deux groupes utilisent la consolidation LeWM et l'anticipation active.

| Mesure à J5 | [Avec profils](mesures/profils-j5.html) | [Témoin](mesures/profils-temoin.json) |
| --- | ---: | ---: |
| Survivants | 12/16 | 13/16 |
| Stress moyen | 31,8 % | 33,4 % |
| Valence moyenne | −0,398 | −0,487 |
| Temps en état critique | 12,1 % | 6,7 % |

Chez les douze survivants, la tolérance à la frustration a progressé chez quatre personnes et diminué chez huit. L'agent 16 a gagné 5,6 points et l'agent 5 en a perdu 6,9. La sociabilité augmente ou reste stable chez tous les survivants sur cette carte. Il faudra vérifier si les expériences sociales sont assez variées et si les dispositions acquises prédisent de vraies différences de décision. La survie et le temps critique justifient aussi un suivi sur plusieurs graines. Cette paire seule ne permet pas de conclure à un bénéfice.

Une reprise après J2 et une exécution continue ont donné à J5 des états du monde, poids, souvenirs, historiques et états aléatoires identiques, hors vitesse d'exécution. Pour rejouer les contrôles unitaires, utiliser **EIDOS → Vérifier le simulateur** dans Unity et les tests Python ci-dessous.

```powershell
.\.venv\Scripts\python.exe python\check_life.py --unity
.\.venv\Scripts\python.exe python\check_lewm.py
.\.venv\Scripts\python.exe python\check_ppo.py --unity
```

Le [plan de développement](PLAN.md) décrit les prochaines expériences sur la personnalité, le sommeil et les relations avant les familles, le langage et l'extension du monde.
