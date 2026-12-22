# EIDOS • Survie, gaspillage et anticipation

Le menu **EIDOS → Réglages du monde** centralise les paramètres dans [WorldSettings.asset](../EIDOS/Assets/Eidos/Resources/WorldSettings.asset). Modifier les réglages avant Play et recompiler le lecteur pour Python. Les chiffres ci-dessous décrivent des règles de simulation expérimentales.

## Quand consommer

L'agent reçoit ses réserves, son inventaire, les indices sensoriels et les effets de ses actions. Quand il est libre, il peut toujours essayer de manger ou de boire, même à satiété, sans fruit ou loin de la rive. Une tentative impossible échoue sur place. La jauge de faim, la présence de poisson et la proximité de l'eau ne déclenchent plus d'autorisation dans les cases « manger » et « boire ». Pour éviter que les actions voisines révèlent indirectement une rive, remplir demande uniquement la possession de la gourde dans le masque, et pêcher une place libre dans le sac. Le simulateur vérifie toujours la rive et les ressources au moment de l'action. Le panneau Objets reste destiné à l'observateur humain.

| Paramètre de Rules | Valeur | Conséquence |
|---|---:|---|
| Energy Comfort / Water Comfort / Rest Comfort | 68 / 70 / 65 % | Seuil au-delà duquel la composante d'inconfort correspondante est nulle |
| Digestion Rate | 0,011/s | Un fruit de 0,34 demande environ 31 secondes sans nausée. La moitié de l'énergie en digestion entre déjà dans la satiété perçue |
| Drink Portion / Sip | 0,45 / 0,55 | Eau disponible par prise à la rive ou à la gourde |
| Waste Penalty | 0,12 | Coût irréversible par équivalent de portion gaspillée, y compris les aliments périmés dans le sac |
| Failed Attempt Cost | 0,001 | Coût d'une tentative physique impossible |

À 90 % d'énergie et sans aliment en digestion, un fruit de 0,34 ne laisse que 0,10 à assimiler. La part perdue vaut 0,24 / 0,34, soit environ 71 % du fruit. La pénalité est d'environ 0,085, en plus de la nausée qui ralentit la digestion et les déplacements. La perte d'une portion est imputée à la fin de l'action. Une annulation avant la fin ne donne rien et ne consomme rien.

## Dormir

- Les cinq premières secondes sont une phase d'endormissement sans récupération. Le sommeil léger restaure ensuite 23 % du débit de repos normal pendant 20 secondes.
- Le sommeil profond rembourse la dette, accélère la guérison et permet la récupération de santé. La dette ralentit la récupération d'endurance et augmente les risques de maladie.
- L'inertie au réveil réduit temporairement la marche et la portée visuelle. Elle dure jusqu'à neuf secondes après le sommeil profond. Un lit, un feu et un toit améliorent la récupération, tandis que la pluie pénalise le sommeil à découvert.
- Quand la dette est au plus de 12 %, l'agent ne peut pas se rendormir à partir de 86 % de repos et se réveille naturellement à 98 %. Le jour et la nuit restent des occasions de dormir librement.

Le modèle reçoit un biais initial de persistance du sommeil, indépendant du besoin. Vérifier la durée et le nombre de périodes en plus du pourcentage total. Les compteurs de diagnostic ne sont jamais fournis au réseau.

## Prévoir une pénurie

L'assèchement commence à se percevoir 90 secondes avant la baisse des eaux. L'heure varie avec le jour et la graine. Le moteur communique une intensité locale, sans carte ni coordonnées. Au maximum, la demande en eau est multipliée par 1,35 et la repousse végétale est réduite de 95 %. Les petites sources deviennent inutilisables, mais la rivière et les lacs restent accessibles sauf dans Drought. Les zones brunes restent infranchissables. La ressource revient en fin de phase.

| Profil | Phase sèche par défaut | Ressource de secours |
|---|---:|---|
| Eden | 82,5 s | Eau permanente et gourde |
| Normal, Hunt, LongNight, Scarcity, Famine, Crowd | 150 s | Eau permanente et gourde |
| Drought | 247,5 s | Réserve portée, aucune rive exploitable pendant la phase |

Le test Unity oppose deux individus au même endroit et au même niveau d'hydratation. L'un remplit sa gourde pendant le préavis, puis boit une dose. L'autre reste immobile. Seul le premier survit au test. Ce test prouve l'utilité de la préparation. Pour établir que PPO anticipe, comparer ensuite sur des graines réservées la politique complète à la même politique privée du signal d'assèchement.

## Contrôles et résultats

Les [mesures quotidiennes](mesures/survie-final.csv) et [réglages](mesures/survie-final.json) utilisent le contrôleur C# sur les graines 13 001 000 à 13 001 002. Les résultats à deux jours indiquent que les mondes permettent la survie avec une stratégie adaptée.

| Scénario | Vivants à J2 | Repas/j | Boissons/j |
|---|---:|---:|---:|
| Eden | 48/48 | 2,48 | 2,59 |
| Normal | 43/48 | 2,50 | 2,62 |
| Drought | 41/48 | 2,56 | 3,90 |
| Famine | 42/48 | 2,13 | 2,76 |
| Hunt | 25/48 | 2,60 | 2,62 |
| LongNight | 41/48 | 2,53 | 2,61 |
| Scarcity | 42/48 | 2,36 | 2,73 |
| Crowd | 287/300 | 2,53 | 2,67 |

Le contrôle Python avec 16 agents immobiles sur la graine 34 donne une extinction au premier jour, avec 488 secondes de vie moyenne. Les identifiants réutilisés au redémarrage ne prolongent aucune de ces trajectoires. Le test vérifie les récompenses terminales, le nouveau reset et le traitement des verrous Windows sur le tableau de bord.

## Essai PPO sur le nouveau monde

L'essai [validation_survie](mesures/ppo-survie.json) a démarré sans reprendre de poids, avec 16 agents en Eden sur CPU. Il a repris après huit mises à jour puis terminé à 24, soit 335 087 décisions collectées pour l'entraînement. Les évaluations de suivi utilisent deux cartes fixes. Les [quatre cartes de test](mesures/ppo-survie-test.json) servent uniquement à mesurer le meilleur modèle sélectionné à la mise à jour 24.

| Mesure | Suivi initial | Suivi après 24 mises à jour | Test séparé |
|---|---:|---:|---:|
| Survie à J2 | 9/32 | 28/32 | 51/64 |
| Temps critique | 39,7 % | 19,7 % | 19,1 % |
| Portions perdues par journée vécue | 10,57 | 2,26 | 2,25 |
| Temps de sommeil | 13,2 % | 31,5 % | 32,2 % |
| Dont sommeil profond, en part du temps vécu | 9,2 % | 20,6 % | 21,0 % |

Les moyennes par journée vécue sont calculées sur chaque carte avant agrégation. La progression a fluctué, avec seulement 2 survivants sur 32 à la huitième mise à jour. Cet essai isolé ne permet pas de mesurer la variabilité entre entraînements.

### Le modèle a-t-il appris à prévoir la sécheresse ?

Le [test apparié](mesures/ppo-secheresse.json) reprend le modèle Eden et le fige pendant une journée sur quatre cartes Drought, graines 12 000 000 à 12 000 003. Sur chaque carte, le second essai masque le préavis en remplaçant l'entrée 118 par l'état courant de la pénurie, entrée 119. La météo, les autres sensations et la graine initiale de tirage des actions sont conservées.

| Condition | Avec une réserve à la coupure, parmi les vivants | Survivants à J1 |
|---|---:|---:|
| Préavis visible | 3/60 | 37/64 |
| Préavis masqué | 3/60 | 31/64 |

Le modèle stocke rarement de l'eau. L'écart de survie sur quatre cartes ne suffit pas à établir un effet fiable du préavis. Les agents d'une carte partagent le même environnement. Les prochaines comparaisons devraient répéter l'entraînement et augmenter le nombre de cartes, en suivant aussi l'hydratation au début de la pénurie.

Pour refaire ce test sur un modèle PPO2, remplacer le nom de l'expérience si nécessaire. Le script écrit `drought.json` dans le dossier du modèle sans modifier les poids.

```powershell
.\.venv\Scripts\python.exe python\probe_drought.py --run validation_survie --maps 4
```


Pour réexécuter les contrôles du moteur dans Unity, ouvrir **EIDOS → Vérifier le simulateur**. Pour le pont, lancer `.\.venv\Scripts\python.exe python\check_ppo.py --unity`. Le message de verrouillage dans ce dernier essai est volontaire. Le [guide PPO](PPO.md) détaille les commandes d'entraînement, de transfert et de reprise.