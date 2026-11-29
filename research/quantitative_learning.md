# Programme quantitatif — Gégé Wall Street

## Mission et contraintes

Gégé Wall Street doit **étudier les méthodes publiques et documentées**, puis formuler et tester des hypothèses mesurables. Il ne doit ni prétendre copier des algorithmes privés ni confondre célébrité d'un trader et preuve de performance.

**Invariants :** simulation uniquement ; capital expérimental de 20 EUR ; objectif x50 / 1 000 EUR purement exploratoire ; aucun ordre réel, wallet, effet de levier, short réel, clé privée ou API payante. Guardian conserve son veto. L'abstention et le maintien en cash sont des résultats valides. Une promotion vers l'exécution réelle nécessiterait une décision distincte de l'utilisateur et une architecture séparée.

## Références à étudier, sans prétendre reproduire leurs résultats

| Inspiration | Hypothèse exploitable | Test falsifiable |
| --- | --- | --- |
| Jim Simons / recherche statistique | Certaines régularités persistent après frais | Comparaison hors échantillon à cash, buy-and-hold et signaux aléatoires |
| Edward Thorp / probabilité et gestion du risque | Une limite d'exposition peut améliorer la survie | Distribution de drawdown et pertes sous chocs |
| Richard Dennis / règles systématiques | Une règle simple de tendance est réplicable | Breakout vs momentum vs cash selon les régimes |
| Marcos López de Prado / validation robuste | La sélection excessive crée des faux gagnants | Purge des données chevauchantes, tests chronologiques et correction des essais multiples |
| AQR / recherche sur les tendances | La tendance peut dépendre de l'horizon et des coûts | Tests multi-périodes, avec spreads et friction |

Ces références sont des **pistes de recherche**, jamais des stratégies officielles attribuées à ces personnes ou organisations. Les sources, dates et conditions d'utilisation doivent être consignées avant d'en dériver un signal.

## Cycle autonome, en réutilisant les organes existants

1. **Observer** : collecter des cours et conserver horodatages, provenance, trous et fraîcheur.
2. **Cortex** : documenter une hypothèse, son mécanisme supposé, sa source et les conditions qui l'invalideraient.
3. **Gauss / evolution** : comparer paramètres et stratégies en entraînement, en journalisant *tous* les essais, y compris les échecs.
4. **Darwin** : sélectionner pour *recherche prospective seulement* avec comparaison à cash et buy-and-hold.
5. **Guardian** : opposer un veto aux données douteuses, coûts manquants, risques ou conditions non satisfaites.
6. **Simulation / forward** : tester sur des observations postérieures à la sélection, sans ordre réel.
7. **Mémoire / Nerfs** : conserver rapports reproductibles, hypothèses réfutées et anomalies.

## Critères minimaux avant qualification d'une stratégie

- Découpage chronologique explicite en entraînement, validation, test ; ne jamais regarder le test pour ajuster les paramètres.
- Exécuter après le signal connu, sans anticiper les bougies ; vérifier absences, biais de survie et fuite de données.
- Déduire frais, spread, slippage et restrictions de liquidité. Ne pas traiter les shorts hypothétiques comme exécutables.
- Comparer aux baselines cash et buy-and-hold sur **les mêmes fenêtres temporelles**.
- Rapporter nombre de trades clôturés, rendement net, drawdown maximum, turnover, incertitude et résultats par régime.
- Chercher les échecs sur plusieurs périodes indépendantes ; signaler les essais multiples, les petits échantillons et les dépendances.
- Ne pas qualifier une stratégie de « gagnante » ou « apprise » à partir d'une seule hausse de capital virtuel.
- Exiger une observation prospective suffisante avant toute conclusion ; **aucune promotion automatique dans le moteur paper**, et jamais dans le réel.

## Constat sur le moteur au 29/11/2026

Le dépôt comporte `historical_lab.py`, `evolution.py`, `darwin.py`, `guardian.py`, `forward.py` et leurs tests. Il comporte donc davantage qu'une simple charte, contrairement à l'ancien état décrit dans `research/mission.md`. Cependant :

- `historical_lab.py` compare des règles fixes et une fenêtre historique limitée.
- `evolution.py` sélectionne des candidats sur un découpage 60/20/20 ; ses clôtures horaires et ses shorts sont explicitement approximatifs.
- `darwin.py` produit un classement **exploratoire**, pas une preuve de généralisation.
- `forward.py` fonctionne en paper spot avec coûts supposés, sans ordres ni fills réels.

**Étape suivante** : intégrer progressivement une bibliothèque de stratégies versionnées et un registre d'expériences avec résultats hors échantillon. Ne pas brancher automatiquement les gagnants historiques sur `forward.py`. Ajouter des tests de non-régression avant toute modification du moteur.

## Définition de « ça fonctionne »

Un cycle n'est réussi que si les données sont fraîches, le rapport reproductible, le journal complet, les alertes visibles et les tests réussis. Une belle interface et une tâche planifiée ne prouvent ni l'exécution ni la rentabilité. L'objectif est l'autonomie **observable**, sans surveillance quotidienne de l'utilisateur.
