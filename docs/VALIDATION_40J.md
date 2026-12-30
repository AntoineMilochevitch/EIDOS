# EIDOS • Évitement appris sur quarante jours

[Explorer le bilan interactif](mesures/validation-j40.html) ou [ouvrir les résultats chiffrés](mesures/validation-j40.json). Les boutons permettent de séparer les cartes et de comparer les causes de décès, le retour aux ressources et la persistance des préférences.

## Décision pour la phase 9

**Conserver l’évitement appris et traiter l’accès à la nourriture avant de confier de nouveaux choix à LeWM.** À J40, six agents supplémentaires survivent avec l’apprentissage moteur. Le bénéfice varie selon la carte. La survie est identique sur la nouvelle carte normale 45 et les situations de faim critique sont plus fréquentes dans le groupe adaptatif sur l’ensemble de la période.

| Sur 40 jours | Adaptatif | Témoin |
|---|---:|---:|
| Survivants à J40 | 17/48 | 11/48 |
| Décès par attaque | 10 | 19 |
| Décès par faim | 10 | 6 |
| Décès par soif | 11 | 12 |
| Morsures pour 1 000 secondes vécues | 0,349 | 0,632 |
| Temps critique | 3,90 % | 2,72 % |
| Temps avec moins de 15 % d’énergie | 2,48 % | 1,54 % |
| Temps avec moins de 15 % d’eau | 1,40 % | 1,30 % |

### 1. Les préférences individuelles persistent-elles ?

On retrouve à J40 **10 des 17 survivants adaptatifs à partir de J5** et 15 à partir de J30. En choisissant au hasard parmi les survivants de chaque monde, on attend en moyenne trois correspondances au total. Sur la carte 45, on ne retrouve toutefois que deux profils sur six à partir de J5. Le désaccord entre survivants sur cette carte passe de 1,64 % à 3,86 %. Les signatures se différencient et certaines changent au fil du temps. Le témoin compte lui aussi des profils reconnaissables. La sonde isole les préférences de verbes et ne démontre pas une personnalité complète.

### 2. L'avantage face aux attaques dure-t-il ?

Entre J6 et J40, la fréquence des morsures atteint 0,136 pour 1 000 secondes vécues chez les adaptatifs et 0,326 chez les témoins. Sur Normal 42, les adaptatifs subissent deux morsures après J5 contre 84. Sur Normal 45, aucun groupe n’en subit après J5. Sur Hunt 43, les adaptatifs subissent 64 morsures contre 35, mais survivent plus longtemps. Leurs taux respectifs y sont proches, 0,571 contre 0,626. La protection est partielle. L’évolution peut aussi refléter la disparition précoce des agents les plus vulnérables.

### 3. La peur empêche-t-elle de se nourrir ?

Dans les situations appariées du groupe adaptatif, un apport alimentaire suit 38 alertes sur 98 en moins d’une minute, contre 42 sur 98 dans les moments comparables. L’hydratation remonte dans 76 cas sur 132 contre 71. La carte Hunt 43 fournit à elle seule 87 des 98 appariements alimentaires. Tous les décès par faim surviennent sur les deux cartes normales.

Aucun des 10 agents adaptatifs morts de faim ne reçoit de signal directionnel de menace au cours des 600 dernières secondes. Dans les 180 dernières secondes, huit voient des fruits, tous demandent à manger et aucun ne demande à cueillir. La proximité immédiate d’un prédateur explique donc mal ces décès. Une décision de fuite plus ancienne ou un effet indirect des interactions reste possible.

### Vérification de la cueillette

J'ai rejoué les cinq premiers jours de Normal 42 et les douze premiers jours de Normal 45 en ajoutant des mesures locales de distance et de stock. Les historiques reproduisent les originaux hors débit d'exécution. Ces [six décès documentés](mesures/cueillette.json) représentent une partie des dix morts de faim adaptatives.

Sur les 180 dernières secondes de chaque vie, les quatre agents de la carte 42 voient des fruits. Leur distance minimale respective reste comprise entre 3,14 et 6,11 unités pour une portée de cueillette de 1,55. Les deux agents de la carte 45 ne voient aucun fruit. Au total, les six agents demandent à manger 82 fois avec des réserves transportées vides. Aucun n’a l’option de cueillir sur ces pas de décision. Le masque Unity rend la cueillette disponible à portée et permet de tenter de manger à vide.

**Prochaine expérience.** Distinguer recherche, approche et gestion du stock. Comparer un même individu avec des fruits visibles accessibles, des fruits visibles derrière un obstacle et aucune source visible. Mesurer le temps avant l'entrée à portée, les récoltes, les vrais repas et les tentatives à vide. Laisser les décisions libres et vérifier simultanément l'évitement des prédateurs.

## Protocole et limites

Chaque paire part de la même carte, avec 16 adultes et les mêmes modèles initiaux. Les deux groupes adaptent leur humeur, leur prédiction et leurs préférences pendant la vie. Seul le mode `adaptive` apprend aussi le mouvement face au danger. Le témoin `balanced` conserve le réglage de l'humeur et des préférences de la phase 8.1. La GRU de survie reste gelée. La graine 45 en scénario Normal complète les deux configurations déjà testées. La collecte est passive. Les quatre trajectoires disposant d'un précédent reproduisent l'historique de J5 hors temps de calcul.

- **Survie.** On suit les mêmes personnes jusqu'à leur décès ou la fin de J40. Le taux de morsures divise les occurrences par le temps total vécu. Un groupe qui survit plus longtemps peut accumuler plus de morsures. Les moyennes physiologiques sont pondérées par le nombre de secondes effectivement vécues.
- **Ressources.** Un épisode commence en veille à la perception d'une direction de menace après 30 secondes sans indice, ou dès la première observation si elle est menaçante. Les débuts retenus sont espacés de plus de 60 secondes. Sous 68 % de réserve alimentaire, digestion comprise, ou 70 % d'eau, on cherche un apport supérieur à 5 points en une seconde, dans les 60 secondes suivantes. Un décès avant l'apport reste un échec. La dernière minute de J40 est exclue.
- **Comparaison locale.** Pour chaque épisode on cherche un instant sans signal au départ ni dans les 30 secondes précédentes, chez la même personne, avec la même visibilité initiale de l'eau ou d'un buisson, à 8 points de réserve et 60 secondes d'heure simulée près. Les fenêtres témoins pour une même ressource ne se chevauchent pas entre elles. Une menace ultérieure reste possible. Les alertes sans témoin sont comptées séparément. Ce rapprochement ne contrôle pas la position, les stocks ni la disponibilité réelle des ressources.
- **Persistance.** La [sonde de préférences](SOMMEIL.md) présente 6 000 situations identiques aux survivants du dernier jour. Les mêmes individus sont comparés à J5, J10, J20 et J30. La correction motrice est désactivée pour isoler les choix de verbes. Le plus proche profil de J40 doit être celui de l'individu lui-même sans égalité. Sous trois survivants, le centrage des profils ne permet pas une comparaison informative. Le test ne mesure ni les disparus ni toute la personnalité.
- **Portée.** Les trois mondes constituent trois comparaisons appariées. Les habitants d'un même monde interagissent, les situations répétées chez le même individu ne sont pas indépendantes et la composition des groupes change avec les décès. Ces observations ne démontrent pas une amélioration générale.

## Reproduire

Depuis la racine, avec le lecteur Unity et les poids locaux, utiliser un nom de session libre. L'option `--risk-trace` archive les perceptions locales et les actions pour chaque jour et garde un instantané tous les dix jours en plus de J5. Elle doit être activée dès J1 avec tous les habitants sous contrôle de la GRU. La reprise conserve cette option. Les traces restent dans le dossier local de la session.

```powershell
.\.venv\Scripts\python.exe python\life.py --run validation46 --days 40 --risk-trace --population 16 --scenario Normal --seed 46 --lewm runs/lewm/affects02/lewm-alert.pt --adapt-lewm --emotion-policy adaptive --open
```

Pour créer le témoin, employer le mode `balanced` avec la même graine et un nom différent. Pour recalculer les résultats des six essais locaux ou observer le lendemain dans Unity sans modifier la sauvegarde, utiliser les commandes suivantes.

```powershell
$sessions = Get-ChildItem runs/life -Directory | Where-Object { $_.Name -match '^(adaptive|balanced)40(Normal42|Normal45|Hunt43)$' } | ForEach-Object { $_.FullName }
.\.venv\Scripts\python.exe python\probe_long_life.py @sessions --output tmp/validation-j40.json
.\.venv\Scripts\python.exe python\life.py --run adaptive40Normal42 --watch --worker 3
```