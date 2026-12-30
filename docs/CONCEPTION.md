# EIDOS • Cadre expérimental

## Orientation du 28 décembre 2026

L'architecture cible combine LeWM partagé et mémoire GRU individuelle. PPO sert de référence expérimentale. La [première version des phases 3 et 4](VIE.md) introduit les mondes persistants et les affects fonctionnels. La [phase 5](LEWM.md) relie les prédictions de LeWM aux affects et adapte la lecture des états latents pendant le sommeil profond. La [phase 6](PROFILS.md) introduit les profils individuels et la mémoire autobiographique. Le [plan de développement](PLAN.md) précise les expériences à conduire avant d'étendre le monde. Les familles, le développement des enfants et le double héritage précéderont le proto-langage. Un premier signal affectif non verbal est disponible dès la phase 4.

## Décisions du 22 décembre 2026

Le projet poursuit trois objectifs conjointement. Il doit donner à voir une société simulée, permettre l'entraînement accéléré et tester des hypothèses sur les affects. Les comportements d'un contrôleur écrit à la main ne constituent pas une preuve d'apprentissage.

### Monde et temps

Le monde mesure 128 × 128 unités avec des positions continues. La population initiale comprend 100 jeunes adultes. La cible expérimentale va jusqu'à 500 agents. Le pont contrôle simultanément 16 individus au maximum. Les autres habitants utilisent une heuristique locale. Une graine reproduit le terrain et les conditions initiales. L'horloge avance par pas de 0,1 seconde simulée. Dans le profil Normal, un cycle de 600 secondes comprend 30 secondes d'aube, 360 de jour, 30 de crépuscule et 180 de nuit. Les actions de sommeil sont libres à toute heure. Les dangers et le rayon de perception varient avec la lumière.

Les ressources se régénèrent et les individus peuvent se les disputer, les transporter, les partager et les stocker. Les arbres se transforment en bois, puis en abris. Étendre ensuite l'artisanat sans prescrire les métiers. Les interventions humaines sont enregistrées et doivent être exclues des comparaisons contrôlées. L'utilisateur doit pouvoir ralentir une simulation active ou ouvrir une seconde instance sur les derniers poids publiés.

### Organisme et développement

L'énergie, l'hydratation, l'intégrité, le repos, l'endurance et la sécurité interagissent. Les déficits affectent la récupération, la mobilité, la vulnérabilité et le risque de maladie. Les constantes actuelles sont des paramètres expérimentaux, sans calibration clinique. Les traits de base influencent les capacités et les motivations. La force et la récupération déclinent avec l'âge. Différencier ultérieurement un tempérament héritable et des préférences acquises.

La cible biologique initiale est de 60 à 100 jours simulés. Le prototype tire une limite individuelle dans cette plage. L'objectif ultérieur est un risque de mortalité progressif. Les naissances viendront après la survie, en commençant par des familles prédéfinies. Le tableau indique les stades envisagés en jours simulés.

| Âge | Stade |
|---|---|
| 0 à moins de 2 | Nouveau-né dépendant |
| 2 à moins de 10 | Enfance |
| 10 à moins de 18 | Adolescence |
| 18 à moins de 60 | Adulte |
| À partir de 60 | Vieillesse |

Les parents pourront nourrir, protéger et accompagner l'enfant. Le soin sera motivé par la perception de son besoin. L'agent pourra risquer sa vie pour un proche. L'abandon, le vol et les conflits restent possibles. Tester l'apprentissage par imitation. Distinguer l'héritage génétique, les biens transmis et l'accès implicite aux compétences du réseau commun.

### Cerveau et objectif

Architecture cible B. Partager le modèle du monde et individualiser la décision avec des paramètres personnels légers. Les nouveau-nés démarrent sans souvenirs ni stratégies adultes copiées. Pour vérifier ce principe, comparer leurs compétences avant toute expérience à celles des adultes. Prévoir des mémoires immédiate, spatiale, épisodique et sociale avec oubli sélectif et rétention des souvenirs importants.

Utiliser la perte prédictive de LeWM avec SIGReg, adaptée à des observations locales vectorielles. Tester séparément les prédictions du corps et de la continuation. Ajouter un acteur et un critique entraînés sur de courtes trajectoires imaginées après validation sur transitions réelles. Le [PPO entraîné sur des transitions réelles](PPO.md) sert de référence indépendante. Mesurer la généralisation sur des graines réservées, le rang effectif latent, la prédiction multi-pas, le temps en déficit, la durée de vie et le gain des rêves à budget comparable.

La récompense visée combine réduction de l'inconfort, temps de vie, coût de décès et curiosité bornée. Évaluer le progrès de prédiction sur des expériences comparables au cours des consolidations. Favoriser l'exploration chez les jeunes et lorsque les besoins sont satisfaits. Éviter la récompense d'un bruit imprévisible. Viser initialement une constante d'actualisation de 180 secondes avec gamma = exp(-0,1/180) par décision. Tester la modulation par le stress séparément.

### Veille, sommeil et décès

Les poids restent gelés pendant l'activité. Suspendre le temps simulé pour une consolidation globale en fin de nuit. Pour E1, la convention de départ retenue est une contribution des dormeurs. Le marqueur de dix secondes de sommeil effectif après endormissement est provisoire. Le PPO de référence gèle les poids pendant la collecte et utilise les trajectoires de tous les agents contrôlés après deux nuits par défaut. Le filtrage individuel par sommeil concerne la consolidation expérimentale ultérieure. Pour E2, garder les expériences des défunts jusqu'à la prochaine consolidation, même s'ils n'ont pas dormi. Un décès ferme une trajectoire et ne lance aucun entraînement. Le registre d'expériences devra survivre à l'extinction du monde. Séparer identité de vie, emplacement du tenseur et identité ML-Agents.

Après la survie, introduire l'affect observable à quatre dimensions et le monologue privé, puis le langage volontaire. Démarrer avec 16 symboles dont le silence. Comparer les messages appris comme actions discrètes à Gumbel-Softmax dans un canal différentiable Python. Évaluer les partenaires inconnus et l'effet causal du retrait ou de la permutation des messages.

### Critères avant de passer à l'étape suivante

1. Vérifier les lois physiques, la conservation des stocks, les terminaisons et la reproductibilité du monde.
2. Comparer politique aléatoire, contrôleur de démonstration et PPO sur des cartes inédites.
3. Vérifier si LeWM prédit les événements rares et apporte un gain réel à la survie.
4. Comparer avec et sans consolidation, curiosité et modulation affective, à nombre de transitions et budget de calcul documentés.
5. Introduire les familles, la transmission et les relations. Mesurer les effets individuels du soin et de l'imitation.
6. Ajouter les deux canaux externes, l'économie et les lignées.

Les [repères et les mesures de survie](SURVIE.md) concernent la référence heuristique. Fixer les critères de réussite des politiques avant l'évaluation finale.