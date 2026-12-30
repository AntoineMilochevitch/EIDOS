# EIDOS • Évitement appris et équilibre affectif

[Explorer le tableau de bord à J10](mesures/menaces-j10.html) et l'onglet **Menaces**. Les trois premières courbes comptent les morsures, les décès par attaque et les morsures pendant le sommeil depuis le départ. Les indicateurs d'exposition et de consolidation sont journaliers. Les coefficients sont ceux de la fin de journée.

La [validation sur 40 jours](VALIDATION_40J.md) prolonge le suivi des deux conditions de la phase 8.1 sur trois cartes appariées.

## Trois conditions expérimentales

- **stable** reprend la phase 8 avec humeur lente, préférences et rejeu nocturne.
- **balanced** atténue le poids des petites baisses de réserves. Le soulagement et le jeu contribuent à la valence en proportion du confort et de la sécurité. La privation sévère conserve toute son importance. Le changement de préférence privée est multiplié par 1,65 avant consolidation et la mise à jour commune passe de 20 % à 10 % du changement proposé. Les réglages Unity sont `adaptiveMood` et `comfortGain`. Aucun objectif ne récompense la différence entre individus.
- **adaptive** ajoute à balanced un apprentissage moteur partagé. Le contraste entre ces deux dernières conditions isole l'ajout de cet apprentissage. Comparer directement stable à adaptive mélange plusieurs changements.

### Comment les agents apprennent

La GRU reste gelée. Le module moteur utilise la direction relative du prédateur visible ou la direction approximative d'un bruit de prédateur. La vue ne sert pas au module pendant le sommeil. Sans indice directionnel local, sa correction est nulle. Il n'accède ni à la position globale d'un prédateur ni aux compteurs de morsures. Les règles de chasse, les dégâts et la vitesse des animaux sont inchangés.

Le module mémorise les variations aléatoires de mouvement autour des actions attendues. À l'entrée en sommeil profond, il rapproche ces variations des changements de proximité perçue, de douleur et de santé à la seconde suivante. Une régression linéaire régularisée tient compte du risque initial, de la douleur et de la visibilité. Les trois coefficients, initialement nuls, ajustent la direction selon l'axe du signal, la tendance à se déplacer et la tendance à courir. Chaque correction est bornée. Aucun signe, verbe ou chemin de fuite n'est imposé. Le choix de cet axe et la définition du danger constituent des hypothèses de conception.

Chaque dormeur contribue à l'apprentissage commun à partir de sa propre expérience de veille. Les traces en attente sont limitées à 600 secondes par personne et supprimées au décès. Une attaque fatale ne déclenche aucun entraînement. Les agents peuvent profiter des acquisitions antérieures des autres. Une mort avant le premier sommeil peut donc priver le groupe de l'expérience la plus grave. Ce mécanisme porte sur l'évitement, sans nouvelle action de combat.

## Mesures à cinq jours

| Mesure à J5 | stable | balanced | adaptive |
|---|---:|---:|---:|
| Survivants | 46/80 | 43/80 | 51/80 |
| Morsures | 333 | 346 | 270 |
| Morsures pour 1 000 secondes vécues | 1,96 | 2,10 | 1,43 |
| Décès par attaque | 23 | 22 | 13 |
| Décès par faim | 2 | 4 | 6 |
| Décès par soif | 9 | 11 | 10 |
| Temps critique | 6,44 % | 6,83 % | 6,51 % |
| Stress | 30,51 % | 30,33 % | 30,30 % |
| Valence | −0,362 | −0,166 | −0,190 |
| Humeur en fin de journée | −0,198 | −0,111 | −0,107 |
| Désaccord entre survivants | 1,76 % | 2,34 % | 2,74 % |

Dans les cinq essais adaptive, la direction apprise favorise l'éloignement du signal à J5. Le taux de morsures par seconde vécue baisse de 32 % par rapport à balanced. Les décès par attaque passent de 22 à 13. Le détail par scénario nuance ce gain. Sur Hunt, adaptive conserve 17 survivants sur 32, contre 11 avec stable et 11 avec balanced. Sur Normal, adaptive en conserve 34 sur 48, contre 35 avec stable et 32 avec balanced. Les décès de faim augmentent. L'expérience ne permet pas de conclure qu'une fuite en est la cause.

Les comparaisons portent sur cinq configurations appariées, trois en scénario Normal (graines 42, 43, 44) et deux en Hunt (42, 43). Chaque monde a 16 adultes contrôlés. Les cinq configurations par mode correspondent à 80 vies initiales, avec interactions entre individus d'un même monde. Les conditions partagent la GRU et le LeWM de départ. Le tirage des actions et les expériences divergent en cours de vie. Il s'agit d'une expérience exploratoire avec trois graines distinctes.

Les moyennes de valence, de stress et de temps critique sont pondérées par les secondes vécues. L'humeur est la moyenne des moyennes des survivants le soir. Le désaccord compare les verbes dominants de toutes les paires de survivants sur 6 000 situations identiques, puis moyenne les résultats des cinq mondes. La correction motrice est désactivée pour ce test afin d'isoler les préférences apprises. Les groupes de survivants peuvent différer.

### Persistance à dix jours

Sur Normal 42 en mode adaptive, 10 des 16 agents initiaux survivent à J10. On observe six morsures, zéro décès par attaque, quatre morts de faim et deux de soif. Sur les mêmes dix personnes, le désaccord passe de 2,16 % à J5 à 2,95 % à J10. Six profils de J5 ont pour plus proche voisin leur propre profil à J10. La similarité moyenne avec soi-même atteint 0,603. La durée et les groupes diffèrent du bilan historique à J40.

### Limites avant la phase 9

Le coût moteur porte sur une seconde. Un prédateur qui sort du champ de vision peut paraître moins dangereux sans s'être éloigné. Le coût ne mesure pas directement la perte d'un accès à l'eau ou à la nourriture. L'humeur moyenne reste négative et la définition du signal affectif a changé. Il faut suivre les retours aux ressources après alerte sur des mondes plus longs, vérifier l'équilibre entre survie et diversité et tester sur des graines inédites.

## Reproduire les mesures

Avec le lecteur Unity recompilé et les poids locaux, lancer une session avec un nom libre depuis la racine du dépôt.

```powershell
.\.venv\Scripts\python.exe python\life.py --run adaptation45 --scenario Normal --seed 45 --population 16 --lewm runs/lewm/affects02/lewm-alert.pt --adapt-lewm --emotion-policy adaptive --days 10 --open
```

Pour isoler l'effet moteur, relancer avec la même graine, un autre nom et `--emotion-policy balanced`. Pour retrouver la phase 8, utiliser `--emotion-policy stable`. Les sauvegardes conservent le mode choisi à la création.

```powershell
.\.venv\Scripts\python.exe python\life.py --run adaptive81Normal42 --watch --worker 3
.\.venv\Scripts\python.exe python\check_threat.py
$sessions = Get-ChildItem runs/life -Directory -Filter '*81*' | ForEach-Object { $_.FullName }
.\.venv\Scripts\python.exe python\probe_threat.py @sessions
.\.venv\Scripts\python.exe python\probe_stability.py runs/life/adaptive81Normal42/state.pt
```

Les tests couvrent les effets inversés d'une même direction, l'absence de préférence initiale, les masques de verbes, le changement d'ordre des agents, l'entrée unique en sommeil profond et l'absence d'entraînement à la mort. La reprise de Normal 42 à J5 reproduit les profils et les mesures de J6 hors débit d'exécution.

[Mesures par monde et par mode à J5](mesures/menaces-j5.json) et [comparaison des profils à J10](mesures/adaptation-j10.json).