# EIDOS • Plan de développement

## Objectif

Obtenir des agents qui survivent et développent des façons de réagir reconnaissables, liées à leur histoire. La question centrale est de savoir si les choix futurs d'un individu deviennent plus prévisibles quand on connaît son vécu, à tempérament initial, besoins et perceptions comparables.

Les étapes ci-dessous sont ordonnées par dépendance. Chaque expérience conserve la limite de 16 agents neuronaux simultanés par monde. LeWM et la mémoire GRU constituent la base. PPO reste une expérience séparée.

## État des phases 7.2 et 8

Le [bilan à J40](SOMMEIL.md) décrit le mode expérimental stable, avec humeur persistante, préférences à deux vitesses et rejeu au sommeil profond. La persistance des préférences progresse. Les essais suivants évaluent la survie et la diversité sur plusieurs cartes avant les relations sociales de la phase 10.

## Phase 8.1 • Face au danger

Le [bilan des essais appariés](MENACES.md) décrit l'apprentissage des déplacements face aux prédateurs, le réglage de l'humeur et le poids des préférences individuelles. La [validation à J40](VALIDATION_40J.md) montre moins de décès par attaque et davantage de décès par faim. Avant de donner à LeWM une influence supplémentaire sur les décisions, tester l'approche des ressources visibles, la cueillette et l'utilisation du stock. Mesurer la distance aux fruits, les entrées à portée, les récoltes réussies et les tentatives de manger à vide, sans imposer de trajectoire ni de séquence d'actions.

## Phase 9.1 • Anticiper les conséquences d'un geste alimentaire

Le [bilan des expériences sur la nourriture](IMAGINATION.md) compare des actions à état identique et teste une nouvelle décision à chaque seconde dans des copies Unity. La session persistante dispose d'un mode d'observation seule. Le suivi porte sur les occasions de cueillir, les récoltes, les vrais repas, les tentatives à vide, les collisions et la sécurité.

## Phase 9.2 • Planifier cinq gestes et anticiper les émotions

Le [bilan de la planification](PLANIFICATION.md) compare la phase 9.1 à trois prédicteurs de trajectoire entraînés sur GPU. Les essais Unity couvrent les obstacles, la faim, la soif, la sécurité, le transfert à J6, J11 et J21 et cinq jours avec consolidation. Le mode actif reste expérimental.

## Phase 9.3 • Menaces, blessures et hydratation

Le [bilan des risques et de l’hydratation](RISQUES.md) couvre les 40 jours de la phase 9.2, l’entraînement sur 24 cartes réparties entre apprentissage, validation et test, puis les essais 9.3. Les agents anticipent les morsures et le démarrage des actions de boisson. La fuite progresse en rencontre contrôlée. Les morsures augmentent en vie libre dans la variante C. Conserver l’activation facultative.

## Phase 9.4 • Agir malgré la peur

Le [bilan de la régulation émotionnelle](REGULATION.md) distingue l’alarme ressentie, le danger prévu et le geste choisi. L’urgence et les expériences individuelles peuvent atténuer l’hésitation. Les souvenirs de menace restent localisés dans la biographie Unity et se modifient lors de retours sans incident. La phase 9.4 teste aussi les interruptions de gestes en cours.

## Phase 9.5 • Mesurer les différences individuelles

Le [bilan des tests à vécu contrôlé](INDIVIDUS.md) montre des préférences motrices individuelles persistantes entre J5 et J10 dans deux populations. L’effet est surtout visible face aux menaces. Les essais Unity ne montrent pas de réduction nette des morsures attribuable à ces préférences. Sur Hunt 43, un seul survivant à J10 empêche une comparaison entre individus.

## Phase 9.6 • Réviser les souvenirs de danger

Le [bilan de résilience](RESILIENCE.md) sépare la propension à courir, l’orientation du mouvement et les morsures réellement subies. Des expériences contradictoires changent la préférence pour la course. La confiance retrouvée dans un lieu se consolide pendant le sommeil profond. L’option demeure expérimentale.

**Recherche d’eau** • Les essais séparés de mémoire et de fuite sur Normal 45 indiquent un risque de déshydratation dans les variantes avec ajustement de fuite. Le [test de recherche locale à J5](mesures/plan96Water45-j5.html) retrouve 15 survivants sur 16, avec davantage de morsures.

## Phase 9.7 • Autonomie comportementale

Le [rapport de navigation](AUTONOMIE.md) et le [tableau de bord](mesures/autonomie.html) couvrent les comparaisons entre trois cartes, les rencontres dos au mur et la continuité des décisions jusqu’à J20. L’option `--autonomy` reste expérimentale. Le contournement latéral réduit nettement les morsures en arène. L’exploration n’empêche pas les pertes pendant les pénuries.

**Prochaine expérience** • Étudier l’anticipation des coupures à partir des indices locaux. Suivre la fabrication des gourdes, leur remplissage et le moment de consommation. Comparer les coûts des recherches infructueuses à ceux d’une économie d’effort, sans fournir de calendrier global. Mesurer aussi la découverte de nourriture sur une carte où les essais de cueillette sont assez nombreux. Conserver les témoins et les tests de continuité individuelle.

## 1. Distinguer une émotion, une habitude et un trait durable

**Disponible** • [Mémoire des événements, rappel et consolidation](PROFILS.md), état affectif individuel, prévisions à cinq secondes, sauvegarde et tableau de bord. Le [bilan de la politique gelée à J30](mesures/profils-j30.html) a motivé la [première adaptation émotionnelle commune et individuelle](DECISIONS.md). Les essais sur deux cartes montrent une sensibilité aux émotions qui reste faible pour le soin et la confiance.

**À étendre** • Le premier test contrôlé de la phase 9.5 porte sur la course face au danger. La phase 9.6 teste les expériences contradictoires successives. Étendre le même protocole aux autres dimensions du tableau.

| Situation | Mesure principale | Contrôle |
| --- | --- | --- |
| Retour après une attaque | Peur maximale, délai de retour au calme, distance d'évitement | Même agent dans un lieu inédit |
| Rencontre après un don | Confiance, temps d'approche et probabilité de partage | Inconnu dans la même situation |
| Échecs puis réussite | Frustration, nombre de nouvelles tentatives, temps avant abandon | Autre geste au même endroit |
| Exploration sans danger | Distance parcourue et variété des lieux visités | Soif, fatigue et visibilité comparables |
| Retour après une séparation | Changement d'activation, de valence et de comportement | Retour d'un voisin quelconque |

Comparer quatre branches issues du même instantané. Garder toute la mémoire dans la première, retirer le rappel local dans la deuxième, figer les traits dans la troisième et retirer les deux mécanismes dans la dernière. Séparer aussi les effets de la mémoire GRU. Pour le diagnostic, rejouer les mêmes perceptions et mesurer les probabilités d'action avant échantillonnage.

**Critère de passage proposé** • Un effet du vécu doit se retrouver dans les décisions sur des cartes réservées, après plusieurs cycles de sommeil et une fois l'émotion immédiate dissipée. Publier les dispersions entre graines, la survie, les cas d'extinction et les différences entre individus. Comparer les variations chez le même agent aux écarts entre agents. Une différence de score dans l'interface seule ne suffit pas.

## 2. Renforcer le sommeil, la régulation et la mémoire

- Comparer consolidation normale, consolidation suspendue et même quantité d'apprentissage à un autre moment, en conservant la récupération physique. Mesurer ce qui persiste après un, cinq et dix jours.
- Étudier la coexistence des souvenirs récents, récurrents et anciens. Tester l'extinction et la réapparition d'une peur après une nouvelle menace.
- Remplacer progressivement les coefficients de changement de traits par des paramètres appris sur les conséquences vécues. Tester une petite mémoire adaptative privée pour limiter l'uniformisation par le réseau partagé.
- Mesurer séparément le retour au calme, le soulagement, la surprise agréable et la surprise désagréable. Surveiller la rumination et les boucles autoentretenues de stress.

**Critère de passage proposé** • Les changements persistent sans saturer les traits ni rendre la peur irréversible. L'expérience d'un individu influence davantage ses propres choix que ceux d'un individu qui n'y a pas assisté.

## 3. Anticiper et choisir avec LeWM

- Revoir le détecteur de montées de peur. Compter les épisodes de danger distincts, le délai d'alerte et les fausses alertes par heure. Le garder sans influence tant que sa fiabilité demeure insuffisante.
- Évaluer en parallèle plusieurs gestes réalisables à contexte identique. Commencer en observation seule. Confronter les prédictions aux conséquences de chaque geste dans des copies Unity du même monde.
- Quand les alternatives sont fiables, tester une décision tenant compte du risque, de la réduction des besoins, du plaisir anticipé et du progrès de prédiction. Mesurer les compromis entre survie et qualité de vie.

**Critère de passage proposé** • Le classement des actions doit prédire leurs résultats sur des situations inédites et la survie doit rester viable. Suivre les effets indésirables comme l'immobilité, la recherche de sensations nocives et la peur systématique.

## 4. Construire des relations durables, puis des familles

1. Étendre la mémoire des personnes aux relations réciproques. Tester préférences, entraide, attachement, séparation et retrouvailles. Ne pas supposer que deux agents partagent les mêmes sentiments.
2. Introduire les enfants avec besoins, vulnérabilité et capacités qui évoluent avec l'âge. Ajouter des moyens de soin et mesurer si la protection s'apprend.
3. Séparer transmission des dispositions initiales et apprentissage culturel par observation. Un nouveau-né commence avec des souvenirs personnels et un état GRU vides. Comparer enfants élevés par les parents, adoptés et témoins pour distinguer imitation et héritage.
4. Valider les identités de vie lors des naissances et des décès et la continuité d'une lignée sur plusieurs générations. Aucun entraînement au décès.

## 5. Étudier la communication

Conserver le signal affectif continu perceptible localement. Évaluer son utilité en masquant puis en permutant les signaux. Ajouter ensuite le canal discret Gumbel-Softmax avec des échanges entre proches puis inconnus. Mesurer l'effet d'un message sur les décisions du destinataire, la coordination et la transmission entre générations.

## 6. Étendre le monde jusqu’aux civilisations

Attendre une simulation viable sur plusieurs générations avec sommeil, liens affectifs, famille et communication. À ce stade, ajouter progressivement de nouveaux objets, activités, habitats et formes d'organisation. Chaque extension doit permettre de tester une hypothèse sur le comportement et préserver les scénarios de référence. Observer ensuite les formes d'organisation collective sur plusieurs générations, jusqu'à l'apparition éventuelle de civilisations.

## 7. Après les civilisations, observer les spécialisations spontanées

Laisser les individus développer des pratiques récurrentes et complémentaires suivant leurs aptitudes, leur vécu, leurs préférences, les ressources et les échanges. Aucun métier, nom de rôle, classe, quota, récompense de spécialisation ni comportement associé ne sera défini dans le moteur, les observations ou l'interface.

Étudier hors simulation les actions et leur contexte, les outils utilisés, les échanges, la transmission et l'évolution dans le temps. Conserver des descriptions quantitatives sans attribuer de noms aux individus ou aux groupes. Vérifier si une régularité persiste à possibilités d'action comparables et si elle évolue quand les conditions changent. La polyvalence et l'absence de spécialisation restent des résultats possibles.

## 8. Après les civilisations et les spécialisations, rendre le monde modulaire et plus complexe

À cette dernière étape, permettre d'ajouter ou de retirer indépendamment un biome, un cycle saisonnier, un matériau, un outil, une construction ou une interaction. Chaque module décrit dans Unity ses conditions physiques, ses coûts, sa durée, ses effets perceptibles et ses dépendances. Conserver des scénarios minimaux reproductibles et versionner les sauvegardes ainsi que le contrat d'observation et d'action avec Python.

- **Soins de soi et des autres.** Étendre les blessures, la fatigue et la récupération existantes. Permettre d'observer les signes de détresse, d'aider un proche à rejoindre un abri, d'apporter à boire ou à manger, de prodiguer un soin et d'en constater les effets différés. Modéliser le coût en temps, en ressources, en exposition et en effort ainsi que le risque d'échec.
- **Objets et milieux.** Combiner des propriétés simples comme la chaleur, l'usure, la capacité et la protection. Étendre progressivement la fabrication, l'entretien, la conservation et le partage. Relier climat, dégradation des abris, ressources, santé et mobilité.
- **Apprentissage et diversité.** Les modules définissent les possibilités et conséquences locales. Les agents découvrent comment s'en servir, seuls ou à plusieurs. Garder les spécialisations libres, sans noms de métiers, classes ni récompenses dédiées. Observer si des pratiques de soin se transmettent et évoluent quand les ressources changent.
- **Validation.** Activer un module à la fois sur les mêmes graines. Mesurer survie, douleur, récupération, entraide spontanée, temps disponible et coût de simulation. Une fois désactivé, le module doit laisser les scénarios de référence reproductibles.