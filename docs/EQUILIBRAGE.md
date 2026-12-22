# Équilibrage initial du monde EIDOS

> Mesures historiques réalisées avant la refonte du sommeil, de l'alimentation et des phases sèches. Les nouvelles mesures se trouvent dans [Survie](SURVIE.md).

## Comment lire les essais

Le banc évalue l'heuristique locale C# de `ReferencePolicy.cs` dans le même moteur de simulation que le mode interactif. Les résultats décrivent à la fois les lois du monde et les limites de cette politique. Aucun modèle n'apprend pendant les essais. Les cartes sont les unités de comparaison. Les habitants d'une carte partagent ses ressources et ses dangers.

La série de réglage utilisait les graines 42 à 46, puis 200 à 209. Les profils ordinaires avaient initialement huit prédateurs. Sur les cartes 200 à 209, 85 individus sur 160 passaient le dixième jour, avec 72 morts par attaque sur 75. Le réglage retenu ramène les prédateurs à cinq dans Normal, Drought, Famine, Scarcity et Crowd. Hunt et LongNight gardent leur pression spécifique.

Avec 16 buissons et une repousse à 12 %, le premier essai Famine laissait 2 survivants sur 48 au troisième jour. Le réglage retenu utilise 29 buissons, une repousse à 32 %, 22 herbivores et une pêche limitée. Plusieurs paramètres ont changé ensemble. Ces essais ne mesurent donc pas l'effet causal isolé d'un seul paramètre.

## Validation à dix jours

Les repères de conception sont une survie supérieure à 90 % à J1 et comprise entre 60 et 85 % à J10 dans Normal, au moins 95 % à J10 dans Eden, 20 à 35 % du temps en sommeil, deux à quatre repas et une à trois prises d'eau par jour. Ces fourchettes servent au réglage de la simulation.

| Profil | Graines | J1 | J10 | Sommeil | Temps critique | Repas/j | Boissons/j |
|---|---|---|---|---|---|---|---|
| Normal | 500–529 | 472/480 (98,3 %) | 368/480 (76,7 %) | 29,68 % | 0,56 % | 2,74 | 1,95 |
| Eden | 500–509 | 160/160 (100 %) | 157/160 (98,1 %) | 29,42 % | 0,12 % | 2,72 | 1,94 |

**Les moyennes atteignent les repères.** Une seconde exécution de la graine 500 en mode Normal a reproduit à l'identique les dix lignes de mesures quotidiennes. La survie dans Normal varie de 8 à 16 individus sur 16 selon la carte. Les attaques causent 100 décès sur 112, la soif 7 et la faim 5. Dans Eden, les trois décès sont liés à la soif (1) et à la faim (2). Sur cette durée, aucune mort n'est attribuée directement à la maladie ou à l'âge. Les effets indirects de la maladie ne sont pas isolés.

Avec le lecteur final, le pont LLAPI a également effectué 200 pas avec 16 places contrôlées dans une population de 500, soit 3 200 transitions. Un essai de collecte d'un cycle sur une version de réglage précédente du même contrat a produit 96 000 transitions pour 16 individus. Les heuristiques C# et Python sont distinctes.

## Comparaison des huit environnements

Chaque profil utilise les graines 42 à 44 pendant trois jours. La graine commune fixe le relief de base. Les sources, les ressources et les points d'apparition peuvent différer selon le profil. Le banc simule 16 individus par carte, sauf Crowd qui en simule 100.

| Profil | Variation | Vivants J3 | Observation |
|---|---|---|---|
| Normal | Référence | 43/48 | 1,92 prise d'eau par jour |
| Eden | Abondance, aucun prédateur | 48/48 | Aucun décès |
| Drought | Deux sources, canicule fréquente, soif accrue | 40/48 | 2,87 prises d'eau par jour |
| Famine | Nourriture rare, repousse et pêche réduites | 38/48 | Six morts de faim |
| Hunt | 30 prédateurs | 22/48 | 25 morts par attaque |
| LongNight | Crépuscule avancé, 12 prédateurs | 30/48 | 16 morts par attaque |
| Scarcity | Ressources en groupes, peu d'abris et de sources | 40/48 | 0,92 % de temps critique |
| Crowd | 100 habitants | 274/300 | 18 morts par attaque |

Les scénarios de stress servent à distinguer les contraintes. Dans Drought, l'heuristique compense une partie de la difficulté en buvant davantage. Dans Famine, le temps critique atteint 2,33 %, contre 0,67 % dans Normal. Trois cartes par profil suffisent pour repérer les effets les plus marqués, avec une forte incertitude sur le classement.

## Réglages à expérimenter dans l'inspecteur

Pour isoler un effet, conserver les graines, le nombre de jours et la population. Archiver le CSV et son JSON avant de modifier une seule valeur. Lorsqu'une ressource change de position, vérifier aussi les points d'apparition.

| Question | Réglage initial | Mesures à surveiller |
|---|---|---|
| Le repérage de l'eau est-il trop facile ? | Réduire Water Cue de 18 à 12 | Rives jamais vues, morts de soif, distance |
| Les attaques laissent-elles le temps de fuir ? | Augmenter Attack Delay de 2,5 à 3 s | Attaques mortelles, interruptions |
| La forêt rend-elle la nourriture inaccessible ? | Augmenter Forest Density de 0,29 à 0,35 | Repas, faim, temps critique |
| Le repos en plein air suffit-il ? | Réduire Outdoor Rest de 0,0051 à 0,004 | Sommeil, temps critique, survie |
| Le stockage est-il avantageux ? | Déposer des fruits dans deux abris dont un avec coffre | Le coffre passe de 5 à 20 places et multiplie le délai de péremption par quatre |

Dans la prairie, l'agent peut bâtir. La forêt raccourcit sa vue et accélère la repousse des fruits. Une rive donne accès à l'eau et à la pêche. Les hauteurs ralentissent la marche et augmentent le coût énergétique du froid nocturne. Les marais ralentissent aussi l'agent et augmentent le risque de maladie. Une grotte protège des attaques à proximité. Un feu apporte cette protection à un abri ordinaire et améliore la récupération.

La référence utilise la lumière comme indice de repos et de danger. Le sommeil reste une action libre. Pour tester une interruption, mettre en pause près d'un arbre, ouvrir **Objets**, choisir **Couper**, reprendre à vitesse ×1 puis choisir **Annuler** avant la fin de la barre. Le bois ne doit apparaître qu'après une coupe complète. Avec une hache, la durée de base est multipliée par 0,46.

## Reproduire les mesures

Dans Unity, ouvrir **EIDOS → Réglages du monde**. Les modifications s'appliquent au lancement suivant. Le bouton de comparaison évalue tous les profils. Le menu **EIDOS → Vérifier le simulateur** vérifie aussi la reproductibilité, les interactions, la concurrence sur un stock, les perceptions et la mortalité. Pour cibler un seul profil, utiliser le lecteur Windows compilé. Dans PowerShell à la racine du dépôt, attendre la fin de chaque exécution.

```powershell
New-Item -ItemType Directory -Force runs | Out-Null
$player = (Resolve-Path .\builds\Eidos\Eidos.exe).Path
& $player -batchmode -nographics --balance "$PWD\runs\profils.csv" --scenario all --seed 42 --seeds 3 --days 3 -logFile "$PWD\runs\profils.log" | Out-Null
& $player -batchmode -nographics --balance "$PWD\runs\normal.csv" --scenario Normal --seed 500 --seeds 30 --days 10 -logFile "$PWD\runs\normal.log" | Out-Null
& $player -batchmode -nographics --balance "$PWD\runs\eden.csv" --scenario Eden --seed 500 --seeds 10 --days 10 -logFile "$PWD\runs\eden.log" | Out-Null
.\.venv\Scripts\python.exe python\balance.py runs\profils.csv runs\normal.csv runs\eden.csv
```

Le script Python fonctionne aussi sur les [rapports versionnés](mesures/). Il vérifie la présence de toutes les cartes et de tous les jours, les doublons, les valeurs finies, la somme des décès et la cohérence des compteurs. Les colonnes de chaque ligne sont cumulées depuis le début du monde. Un monde éteint conserve ses totaux aux jours suivants.

- **Survie** se calcule sur la population initiale. La cause de décès est le mécanisme terminal. Une blessure peut avoir contribué à une mort classée comme déshydratation.
- **Sommeil** et **temps critique** utilisent les pas réellement vécus. Un pas est critique si eau ou énergie passent sous 15 %, santé sous 25 % ou repos sous 10 %.
- **Boissons et repas** sont exprimés par journée de vie cumulée. Une dose de gourde compte pour une prise. Les taux publiés sont des moyennes des taux par carte.
- **no_water_seen** compte les individus qui n'ont jamais eu de rive en vue, y compris les défunts. **mean_distance** est la distance totale par individu initial. Les autres compteurs mesurent interruptions, broutage, péremption et pêche.

## Limites et prochaine décision

- Le contrôleur C# ne teste spontanément qu'une partie de l'artisanat. Tester la construction et le stockage via **Objets**. La politique de test Python utilise des règles plus simples et sert principalement à vérifier le contrat.
- Les poissons se renouvellent dans une réserve commune à toutes les rives. Les fibres sont disponibles au contact d'un arbre ou d'un buisson garni. Les agents peuvent se superposer. Les grottes sont des refuges ponctuels.
- Les mesures à dix jours ne valident ni la sénescence à 60–100 jours, ni les naissances. Le test à 500 porte sur le fonctionnement du pont. La comparaison de foule sur trois jours porte sur 100 habitants.
- Pour préparer PPO, conserver ces rapports comme référence, réserver de nouvelles graines pour comparer les politiques et commencer par Eden puis Normal. Suivre séparément les morts par attaque, les besoins critiques et les cartes où personne ne trouve d'eau.