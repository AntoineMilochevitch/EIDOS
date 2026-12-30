# Phase 9.7 • Autonomie comportementale

[Tableau de bord comparatif](mesures/autonomie.html) · [Simulation à J20](mesures/p97AutoNormal-j20.html) · [Données](mesures/autonomie-bilan.json) · [Décisions individuelles](mesures/autonomie-individus.json)

La variante `--autonomy` est expérimentale. Le test le plus concluant concerne les fuites dos au mur. En sécheresse, la recherche d’eau entraîne encore des pertes importantes. La version 9.6 et les anciennes sauvegardes restent accessibles.

## Ce qui change

- **Mémoire personnelle des ressources.** Unity conserve au maximum douze endroits où l’individu a effectivement bu à une source ou cueilli des fruits. Il rapproche les visites à moins de deux unités, oublie progressivement, renforce les souvenirs récents au sommeil profond et déprécie les lieux revisités sans indice. L’agent perçoit au plus un souvenir de chaque type dans un rayon de 32 unités. Une gourde consommée loin de sa source ne crée aucun faux point d’eau.
- **Exploration.** En l’absence de menace actuelle, le planificateur peut comparer des mouvements pour rechercher de l’eau ou de la nourriture. La direction d’un souvenir, la poursuite d’un trajet et les changements de direction constituent trois caractéristiques. Les recherches infructueuses augmentent la propension à explorer, modulée par la curiosité. L’algorithme de choix, les seuils et les coûts sont programmés.
- **Apprentissage individuel.** Une seule tentative par individu peut être en cours. Après un mouvement réellement demandé, une perception de la ressource recherchée dans les six secondes fournit un résultat positif. Le délai écoulé sans découverte fournit un résultat négatif plus faible. Une alerte ou le sommeil interrompt l’évaluation. Au sommeil profond uniquement, les résultats ajustent trois coefficients par ressource et par personne. Cet apprentissage associatif porte sur la découverte. La consommation et la survie se mesurent séparément.
- **Fuite.** Si un signal de menace et un obstacle rendent le recul difficile, un coût local privilégie les voies latérales libres. L’agent conserve l’option initiale et l’estimation de morsure reste active. Cette correction est programmée. Elle ne constitue pas un apprentissage spontané du contournement.

La GRU de survie reste gelée, avec LeWM et l’adaptation émotionnelle actifs. Les décisions utilisent les perceptions locales et les souvenirs personnels selon le [contrat EidosMind3](CONTRAT.md). Les tests en situation contrôlée ne modifient aucune sauvegarde.

## Deux séries de 256 rencontres

Sur chaque série, 16 mondes contiennent chacun 16 rencontres de huit secondes. Les branches utilisent les mêmes situations initiales et tirages, avec les ajustements communs de la politique adaptive et des mémoires personnelles neutralisées. Les témoins sans intervention reproduisent les mêmes résultats. Une rencontre compte au maximum une fois dans ce tableau.

| Série | Rencontres avec morsure en 9.6 | En 9.7 | Dont dos au mur, 9.6 → 9.7 |
| --- | ---: | ---: | ---: |
| Historique | 47 / 256 | 7 / 256 | 40 → 0 sur 64 |
| Inédite | 44 / 256 | 9 / 256 | 40 → 5 sur 64 |

Dans la série inédite, les 35 rencontres améliorées concernent toutes le mur. Le terrain dégagé (0), la faible endurance (3) et le prédateur dans le dos (1) donnent le même nombre de rencontres avec morsure dans les deux versions. La géométrie des scènes est contrôlée et répétitive.

## Vies libres à J2

Même graine et 16 individus par variante sur chaque carte. La colonne « recherche » active la règle de recherche d’eau 9.6. La 9.7 conserve cette règle et ajoute les trois mécanismes de navigation. Les chiffres indiquent les survivants, puis les morsures cumulées entre parenthèses.

| Carte | 9.6 | 9.6 + recherche | 9.7 |
| --- | ---: | ---: | ---: |
| Normal 97041 | 14 (11) | 12 (11) | 14 (13) |
| Hunt 97042 | 14 (30) | 14 (46) | 15 (21) |
| Drought 97043 | 12 (21) | 8 (10) | 8 (10) |

La baisse des morsures sur Drought accompagne une forte mortalité précoce. Elle ne démontre pas une meilleure fuite. Les variantes partagent les mêmes paramètres de départ, puis les trajectoires divergent. Une carte par scénario suffit pour détecter une régression locale. La généralisation reste à vérifier.

### Quand l’eau disparaît

Sur Drought, le code Unity rend toutes les sources indisponibles pendant 247,5 secondes par jour. Pour l’analyse hors simulation, le calendrier est recalculé à partir de la graine et de la durée sauvegardée. L’absence de toute observation visuelle d’eau pendant ces fenêtres est vérifiée dans les traces.

À la première coupure, 2 des 14 survivants de la 9.7 possèdent au moins une dose, contre 4 sur 15 en 9.6 sans recherche. Quatre agents de la 9.7 encore vivants et sans réserve au début de la coupure meurent de soif avant la fin du jour. Pendant la coupure, 569 des 1 234 décisions de recherche d’eau concernent un lieu mémorisé. Le souvenir est parfois valide à long terme alors que la source est temporairement indisponible. Le lien avec les décès reste à tester.

## Continuité individuelle à J20

La simulation normale a été reprise à J2 sans réinitialiser les individus. Les comparaisons utilisent les états J5, J10 et J20, uniquement chez les survivants communs. Les contextes viennent de six cartes distinctes des vies étudiées. La même politique commune de référence et les mêmes tirages sont utilisés à toutes les dates.

Pour le danger, on varie les ajustements affectifs privés et les associations par geste sur 640 contextes répétés avec quatre tirages. Pour l’eau, on varie uniquement les coefficients acquis sur 559 situations de soif, avec une proposition initiale identique et un souvenir synthétique commun. La comparaison avec et sans ce souvenir mesure directement son influence. L’échantillon ne contient aucune recherche de nourriture répondant aux mêmes critères. Les conclusions sur l’eau ne s’étendent donc pas à la cueillette.

Une différence de choix porte sur le verbe ou la proposition de déplacement sélectionnée. L’écart de stabilité compare le taux de choix différents pour une même identité au fil du temps à celui obtenu en échangeant les identités. Le fichier de résultats inclut un test par 4 999 permutations des historiques entiers. La persistance des poids peut refléter un faible nombre d’occasions de les mettre à jour.

### Ce qui persiste

À J20, 12 individus sur 16 vivent encore. Deux sont morts de soif et deux par attaque. Aucun décès supplémentaire n’a eu lieu après J7. Sur 150 089 décisions, on compte 35 morsures, 183 recherches évaluées, 25 découvertes dans la fenêtre de six secondes et 15 consolidations de navigation. Un souvenir de ressource est disponible lors de 488 décisions de recherche, dont 283 orientent le geste vers ce lieu. Aucun témoin n’a été prolongé au-delà de J2 sur cette carte.

| Contextes identiques | Dates | Choix différents, même agent | Choix différents, autre agent | Écart |
| --- | --- | ---: | ---: | ---: |
| Danger | J5 → J20 | 8,17 % | 12,88 % | 4,71 points |
| Danger | J10 → J20 | 6,62 % | 14,33 % | 7,71 points |
| Eau | J5 → J20 | 0,79 % | 2,75 % | 1,96 point |
| Eau | J10 → J20 | 0,83 % | 3,03 % | 2,20 points |

À J20, les agents choisissent de courir dans 25,5 à 72,2 % des mêmes décisions de danger. Leurs commandes orientées à l’opposé de la menace varient beaucoup moins, de 64,4 à 66,1 %. Cela indique surtout une différence persistante de préférence motrice.

Sur les 559 contextes de soif, un lieu synthétique commun fait passer les mouvements vers ce lieu de 31,3 % à 53,8 %. Le souvenir change 28,8 % des choix. À souvenir identique, la variation attribuable aux coefficients de navigation individuels atteint seulement 1,68 % en moyenne sur les trois dates. Le mécanisme spatial programmé a donc un effet bien plus important que l’ajustement appris dans cet essai. Les dispositions observées ne suffisent pas à établir une personnalité générale.

## Reproduire les essais

Compiler `Eidos.Editor.Build.WindowsAutonomy` en mode batch Unity pour produire `builds/Eidos97/Eidos.exe`. Le projet conserve les lecteurs 9.6 et historiques. Les commandes suivantes utilisent les modèles locaux et supposent des noms de session disponibles.

```powershell
$python = ".\.venv\Scripts\python.exe"
$common = @("--population","16","--days","2","--lewm","runs/lewm/affects02/lewm-alert.pt","--adapt-lewm","--emotion-policy","adaptive","--planner","runs/imagination/hazard03/planner.pt","--coping","--execute-plan","--risk-trace","--resilience")
$worker = 191
foreach ($variant in "Base","Water","Auto") {
    $options = @()
    if ($variant -ne "Base") { $options += "--water-search" }
    if ($variant -eq "Auto") { $options += "--autonomy" }
    $seed = 97041
    foreach ($scenario in "Normal","Hunt","Drought") {
        & $python python/life.py --run "p97$variant$scenario" --scenario $scenario --seed $seed --worker $worker @common @options
        if ($LASTEXITCODE -ne 0) { throw "Simulation interrompue" }
        $seed++
        $worker++
    }
}
& $python python/life.py --run p97AutoNormal --resume --days 20 --worker 197
& $python python/check_autonomy.py
& $python python/probe_escape.py --adaptive --coping --resilience --autonomy --output docs/mesures/autonomie-fuite.json
& $python python/probe_escape.py --adaptive --coping --resilience --seed 297000 --output docs/mesures/autonomie-temoin-inedit.json
& $python python/probe_escape.py --adaptive --coping --resilience --autonomy --seed 297000 --output docs/mesures/autonomie-fuite-inedit.json
& $python python/probe_autonomy.py runs/life/p97AutoNormal --output docs/mesures/autonomie-individus.json
& $python python/report_autonomy.py
```

Le rapport utilise aussi la référence historique `resilience-fuite.json`. Les mesures n’influencent jamais les poids des agents.