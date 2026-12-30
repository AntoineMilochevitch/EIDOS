# EIDOS • Humeur, préférences et sommeil

[Explorer les quarante jours de stable01](mesures/sommeil-j40.html) dans un navigateur. L'onglet **Sommeil** montre les souvenirs rejoués, les refus et les changements de décision. **Profils** suit les individus. Les cartes en haut du tableau indiquent le dernier jour. Les moyennes ci-dessous couvrent toute la période.

La [phase 8.1](MENACES.md) prolonge ces travaux avec un groupe témoin et un groupe qui apprend à ajuster sa locomotion face au danger.

## Bilan expérimental

Une simulation de 40 jours par méthode, scénario Normal, graine 42, même politique GRU initiale, même LeWM de départ et 16 adultes contrôlés. Les trajectoires divergent dès que les choix changent. Les deux groupes de survivants diffèrent.

| Indicateur | Ancien mode personal | Nouveau mode stable |
|---|---:|---:|
| Survivants à J5 puis J40 | 12 puis 6 | 13 puis 5 |
| Décès par soif / faim / attaque à J40 | 6 / 2 / 2 | 2 / 3 / 6 |
| Secondes vécues par le groupe | 194 120 | 205 375 |
| Temps critique | 3,34 % | 2,41 % |
| Stress moyen | 26,49 % | 27,70 % |
| Valence moyenne | −0,263 | −0,322 |
| Verbe dominant modifié sur les décisions admissibles | 14,67 % | 6,56 % |
| Désaccord entre deux survivants à J5 puis J40 | 3,30 % → 7,72 % | 2,47 % → 4,70 % |
| Similarité moyenne de la personne avec elle-même entre J5 et J40 | 0,221 | 0,892 |
| Identités retrouvées par plus forte similarité | 0 sur 6 | 3 sur 5 |
| Erreur pondérée LeWM à J5 puis J40, plus bas est préférable | 0,59583 → 0,60165 | 0,59591 → 0,59959 |

**Interprétation.** Les préférences apprises persistent davantage, mais les agents se distinguent moins entre eux. À J40, les individus 7, 8 et 9 sont correctement reconnus. Les deux autres présentent des préférences proches. L'humeur moyenne en fin de journée reste négative sur les 40 jours, entre −0,277 et −0,052. Il faut vérifier si le mécanisme entretient un biais négatif. L'erreur de LeWM augmente encore légèrement sur 47 984 fenêtres de test. L'oubli reste possible.

Sur la **graine 43**, la comparaison directe s'arrête à J5. Il reste 10 survivants avec stable contre 12 avec personal, avec 11,47 % de temps critique contre 6,25 %. Deux agents meurent de soif contre zéro. À J10, stable conserve 8 agents et on retrouve 7 de leurs préférences de J5. Le gain de survie ne se généralise donc pas à ce stade.

**Décision.** Conserver ce mode comme expérience. Avant la phase 9, comparer sur plusieurs graines appariées la politique précédente, la mémoire lente seule, puis l'ajout du rejeu et celui de la modulation par les réserves. Examiner les secondes précédant une attaque ou une déshydratation, le sommeil en zone dangereuse et la distribution des humeurs. Vérifier que la stabilité se maintient sans réduire excessivement la diversité ni dégrader la survie. L'imagination puis les relations sociales restent à évaluer ultérieurement.

## Ce qui change

### Phase 7.2 • Plusieurs échelles de temps

- Les affects réagissent en quelques secondes. Unity intègre la tonalité affective dans une humeur personnelle sur environ 150 secondes simulées. L'humeur influe sur la colère, l'exploration et la valence avec un gain de 0,18. Au sommeil, elle revient vers zéro, deux fois plus vite en sommeil profond.
- Les traits autobiographiques évoluent à l'entrée en sommeil profond. La vitesse d'adaptation passe de 0,20 à 0,025 dans ce mode. Les réglages Unity se trouvent dans `WorldSettings` sous `longMemory`, `moodSeconds`, `moodGain` et `slowPlasticity`.
- Une correction privée associe 45 % d'habitude récente et 55 % de préférence lente. À chaque adaptation acceptée, l'habitude se rapproche de 12 % de la préférence lente avant d'intégrer l'expérience. La vitesse lente décroît avec le nombre d'adaptations, jusqu'à 2 %. La composante commune reçoit 20 % du changement proposé. Ces coefficients sont expérimentaux.
- Quand les réserves baissent, la correction émotionnelle des verbes s'efface progressivement. Elle est nulle à 40 % d'eau ou 25 % d'énergie et retrouve toute son amplitude à 70 % et 50 % si les autres conditions le permettent. La GRU reste libre de choisir. Elle ne reçoit aucune localisation globale des ressources.

### Phase 8 • Rejouer et protéger

Les mises à jour se font à l'entrée en sommeil profond si l'agent a assez d'expérience. La GRU de survie reste gelée. LeWM adapte seulement sa tête de prédiction. Aucune mise à jour au décès.

Chaque individu dispose de deux archives distinctes, pour les choix et pour LeWM. Chacune garde au plus 48 exemples prioritaires et 48 autres tirés au hasard. La priorité tient compte des changements affectifs, de la surprise et des conséquences corporelles. Elle perd 6 % à chaque nouvel essai. Les exemples anciens ajoutés représentent au plus la moitié du nombre de nouveaux exemples. Les tirages utilisent un générateur indépendant. Les archives privées disparaissent après le décès.

Les premières expériences de contrôle fournissent jusqu'à 48 exemples réservés par archive. Elles restent hors des gradients. Une proposition doit progresser sur des données récentes réservées. Les décisions sont aussi contrôlées sur leur avantage physiologique. Pour LeWM, à partir de la deuxième tentative, on surveille l'erreur globale, l'énergie avec l'eau et la santé, et l'eau séparément. La limite la plus stricte entre +0,5 % par rapport au modèle courant et +2 % par rapport à la référence initiale s'applique avec une tolérance numérique. Ces contrôles locaux ne garantissent pas la survie. La partie commune peut encore changer pendant le sommeil d'un autre agent.

Sur stable01, 278 propositions sur 677 ont modifié la politique et 271 sur 729 ont modifié LeWM. Les contrôles supplémentaires ont rejeté 61 propositions de choix sur 339 examinées et 386 propositions LeWM sur 714. Les autres filtres expliquent les écarts. Les lots ont reçu 25 198 exemples anciens de décision et 40 574 exemples anciens de prédiction, répétitions comprises. La variation totale moyenne après une adaptation de choix acceptée atteint 0,74 % sur les mêmes observations réservées.

## Reproduire et observer

Utiliser le lecteur Unity recompilé avec la prise en charge de `--long-memory`. Depuis la racine du dépôt, avec les poids locaux et un nom de session libre, exécuter dans PowerShell

```powershell
.\.venv\Scripts\python.exe python\life.py --run stable02 --population 16 --seed 44 --lewm runs/lewm/affects02/lewm-alert.pt --adapt-lewm --emotion-policy stable --days 40 --open
```

Le mode stable active la mémoire longue. Il requiert les affects et la biographie sans `--learn`. Avec `--init` seul, les choix peuvent s'adapter mais le rejeu prédictif requiert `--lewm` et `--adapt-lewm`. Les sauvegardes personal et shared conservent leur mode initial. Démarrer une nouvelle vie pour tester stable.

Observer une journée depuis la sauvegarde locale sans la modifier

```powershell
.\.venv\Scripts\python.exe python\life.py --run stable01 --watch --worker 3
```

Pour prolonger une session, utiliser `--resume --days 50` avec son nom. La durée est le jour final. Un instantané `day5.pt` est conservé à J5 dans le mode stable. Une reprise à J2 a reproduit exactement la sauvegarde de J5 hors débit d'exécution.

### Mesurer la persistance

```powershell
.\.venv\Scripts\python.exe python\check_sleep.py
.\.venv\Scripts\python.exe python\probe_stability.py runs/life/stable01/state.pt
.\.venv\Scripts\python.exe python\probe_stability.py runs/life/impact01/state.pt --early runs/life/impact01_continu/state.pt
```

La sonde vérifie la continuité de l'historique et l'identité des poids GRU. Pour chaque expérience, elle conserve les mêmes survivants aux deux dates. Sur 6 000 situations de veille issues de six cartes de référence, chaque agent reçoit exactement les mêmes observations et états GRU. Le désaccord est la fréquence moyenne, par paire, de verbes les plus probables différents. Pour mesurer la persistance, la sonde soustrait à chaque date les probabilités moyennes du groupe, puis compare les écarts par similarité cosinus. Une identité est retrouvée si son propre profil tardif est le plus proche de son profil précoce, sans égalité. La référence aléatoire est de 1 sur 5 pour stable01. Cette sonde isole les corrections apprises des verbes. Elle ne mesure ni toute la personnalité ni les agents morts avant la fin.

Les mesures de survie portent sur toute la population. Le temps critique, le stress et la valence sont pondérés par les secondes vécues. La fréquence de changement de verbe utilise seulement les décisions admissibles, dont le nombre dépend du mode.

Résultats détaillés pour [stable01](mesures/stabilite-j40.json), [impact01](mesures/stabilite-impact-j40.json) et [stable43](mesures/stabilite-43-j10.json).