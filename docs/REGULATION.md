# Phase 9.4 • Agir malgré la peur

[Tableau de bord A](mesures/plan94a-j5.html) · [Tableau de bord B](mesures/plan94b-j5.html) · [Mesures](mesures/regulation-bilan.json) · [Phase 9.3](RISQUES.md)

**Choix de travail** — Utiliser la variante A pour les prochaines expériences. Elle permet de poursuivre un objectif malgré une alarme élevée. Il reste à démontrer l’effet propre de l’apprentissage individuel. La planification et la variante B demandent toujours une activation explicite.

## Pourquoi intervenir

La phase 9.3 pouvait écarter une alternative alimentaire à 12 % de peur et exclure la situation à 25 %. Le geste initial de la GRU restait disponible. Un bruit de prédateur pouvait aussi limiter la comparaison aux déplacements.

En 9.4, la peur n’enlève aucun geste du masque de comparaison. L’état physique, l’activité en cours, les perceptions locales et les besoins déterminent quelles possibilités méritent une évaluation. L’agent peut estimer qu’il vaut mieux finir un repas, approcher de l’eau ou s’éloigner. La GRU garde toujours son choix initial parmi les candidats.

- **Ressenti.** Unity conserve la peur, la mémoire autobiographique des lieux dangereux et l’atténuation des souvenirs lors de retours sans incident. Le planificateur reçoit leurs effets par les sensations et affects locaux, sans coordonnées globales.
- **Décision.** Le risque de blessure et l’hésitation ont deux coûts distincts. L’urgence et les expériences réussies atténuent le second. Une personne peut avoir peur tout en jugeant l’action utile. Ces règles d’arbitrage sont conçues à la main. Aucun bonus de bravoure ni personnalité prédéfinie.
- **Expérience individuelle.** Chaque personne accumule des résultats par geste, pondérés par la peur au départ. Le modèle suit les gains alimentaires et hydriques, la mise en sommeil et le retour à la sécurité après un déplacement. Une blessure pèse davantage qu’un simple échec. La mise à jour des associations individuelles est bornée et se fait uniquement à l’entrée en sommeil profond. Les personnes décédées quittent la mémoire d’apprentissage. Les poids des prédicteurs 9.3 restent fixes.
- **Variante B.** En cas de demande de sprint ou d’annulation pendant un geste alimentaire ou de boisson, le module peut comparer l’interruption au bénéfice restant. Le danger et la possibilité de fuir sont conservés. B reste expérimentale.

## À état identique

[512 perceptions issues des cartes de test](mesures/regulation-peur.json), sélectionnées en présence d’indices alimentaires, sans danger immédiat ni soif pressante. Même état GRU et même proposition initiale immobile. Seule l’intensité d’alarme fournie au planificateur varie. Les associations individuelles sont neutres. Le tableau compte les propositions de cueillette ou de repas, avant exécution.

| Peur simulée | 9.3 C | 9.4 A |
| --- | ---: | ---: |
| 0 % | 408 | 413 |
| 11,9 % | 372 | 400 |
| 12,1 % | 0 | 399 |
| 40 % | 0 | 366 |
| 80 % | 0 | 273 |

Les deux anciens seuils ont disparu. Ce test isole le classement des possibilités, sans démontrer que l’agent réussit le geste ou acquiert du courage par l’expérience.

## Rencontres contrôlées dans Unity

Sur les [256 rencontres de huit secondes](mesures/regulation-fuite.json), 55 comportent une morsure avec la 9.4 A, contre 74 pour la [9.3 C](mesures/risques-fuite-adaptatif.json) et 229 pour le contrôleur adaptatif sans planification. Le mur derrière l’agent reste le cas difficile avec 43 rencontres sur 64 entraînant une morsure dans les deux versions actives. Les contacts avec les obstacles passent de 0,82 à 0,88 par rencontre. Ces scènes n’évaluent pas la fréquence à laquelle l’agent s’expose.

## Cinq jours continus, scénario Normal, graine 42

| Mesure | 9.3 C | 9.4 A | 9.4 B |
| --- | ---: | ---: | ---: |
| Survivants | 14 / 16 | 15 / 16 | 13 / 16 |
| Morsures | 23 | 29 | 31 |
| Décès par attaque | 2 | 0 | 3 |
| Décès par maladie | 0 | 1 | 0 |
| Temps en soif critique | 0,30 % | 0,16 % | 0 % |
| Repas | 169 | 184 | 193 |
| Stress moyen | 22,08 % | 21,28 % | 20,08 % |

Dans A, 62 gestes de cueillette, repas ou boisson ont été tentés avec au moins 25 % de peur. Ce seuil est réservé aux compteurs. 34 ont démarré, dont 24 suivis d’une demande de course ou d’annulation. Le bilan individuel compte 9 gains observés sans blessure. Un agent explique à lui seul une grande partie des interruptions. Une demande de course ne prouve pas que la peur en est la cause. Les résultats peuvent être enregistrés le lendemain du choix.

Dans B, la poursuite est préférée dans 290 des 352 interruptions réévaluées toutes intensités de peur confondues. Seulement neuf tentatives commencent avec au moins 25 % de peur. La trajectoire des populations diverge vite et trois personnes meurent sous les attaques. Ces effectifs ne suffisent pas à établir que B favorise la persévérance sans danger.

## Six journées rejouées sur trois populations

Les copies de [J6](mesures/regulation-transfert-j6.json) et [J11](mesures/regulation-transfert-j11.json) reprennent séparément les sauvegardes originales de Normal 42, Normal 45 et Hunt 43, sans apprentissage et avec associations neutres. Le groupe témoin est identique entre essais. Les morsures passent de 27 à 2 entre 9.3 C et 9.4 A. Les deux variantes comptent deux décès, et la faim critique augmente de 1,45 % à 2,53 %. Ces résultats contrastent avec la hausse des morsures sur la session continue. L’effet sur la sécurité en vie libre reste incertain.

## Reproduire

Depuis la racine du projet, avec le lecteur Unity, les traces et les modèles de la 9.3.

```powershell
.\.venv\Scripts\python.exe python\check_coping.py
.\.venv\Scripts\python.exe python\probe_coping.py --output tmp/peur94.json
.\.venv\Scripts\python.exe python\probe_escape.py --adaptive --coping --output tmp/fuite94.json
.\.venv\Scripts\python.exe python\life.py --run essai94 --seed 42 --population 16 --days 5 --lewm runs/lewm/affects02/lewm-alert.pt --adapt-lewm --emotion-policy adaptive --planner runs/imagination/hazard03/planner.pt --coping --execute-plan --risk-trace --open
```

Ajouter `--follow-through` à la création pour B. Retirer `--execute-plan` pour observer les propositions. La sauvegarde contient le mode et les associations. La reprise de A après J2 a été vérifiée. Le script `python/report_coping.py` reprend les sessions locales publiées ici et vérifie l’identité des témoins des essais appariés.

**Étape suivante** — Comparer les mêmes situations avec les associations personnelles acquises, neutralisées et permutées entre individus. Séparer les décisions où la peur est utile des épisodes de blocage. Tester plusieurs graines avant de conclure à l’émergence de différences durables.