# Académie Wall Feuch — v1

## Audit du dépôt (main 82b96de)

- `historical_lab.py` / `ema_atr_exam.py` exploitent les bougies Kraken, mais leurs rapports conservent surtout des agrégats, pas une base brute réutilisable.
- `quantum_gauss.py` fournit des probabilités historiques et `gauss_prospective.json` des prédictions prospectives; leurs fenêtres glissantes peuvent se chevaucher.
- `forward.json` contient des observations et décisions paper irrégulières; `early_bird.json` contient des observations de tokens, pas des OHLC horaires homogènes; `copy_memory.json` n'établit pas de transactions vérifiées.
- `twelve_geges.py` recense les preuves disponibles par agent, mais un résultat comptable paper n'est pas une mesure de capacité prédictive. L'issue #24 impose une qualification prospective avant toute décision humaine sur le réel.

L'Académie est indépendante : aucun import de Forward, Swarm, Concorde, trésorerie, carnet d'ordres, exécution ou promotion. Aucun scheduler ni changement de règles du championnat. Les six spécialités sont des règles déterministes de recherche, pas six agents LLM autonomes.

## Protocole préétabli v1

- Univers fixe, Kraken spot EUR: BTC, ETH, SOL, XRP, LINK, AVAX. Six marchés, pas 100; aucun faux leurre. Collecte publique horaire, dernière bougie non terminée retirée, erreurs/gaps/doublons/données futures refusés.
- Comparaison simultanée, mêmes heures, même devise, plus grand groupe de volatilités historiques compatibles (ratio max 4), minimum trois actifs. Cohorte sélectionnée **avant** de consulter le résultat. Ce n'est pas un appariement de capitalisations ni de profondeur.
- 24 bougies visibles, puis 24 heures invisibles. OHLC divisés par l'ouverture initiale, volumes par la moyenne passée; aucune date, aucun symbole, aucun prix ou volume absolu; identifiants aléatoires renouvelés et ordre mélangé. La normalisation ne garantit pas la non-réidentification de séries publiques.
- Une victoire unique requiert +2% de clôture à clôture, deuxième candidat sous +2%, écart d'au moins 0,5 point. Si aucun n'atteint +2%: sans gagnant. Sinon ambigu: non noté pour le test de classement, mais les abstentions restent comptées. Il ne faut pas fabriquer un gagnant ni sélectionner uniquement les journées gagnantes.
- Blocs chronologiques discovery, holdout A, holdout B séparés par un embargo de 24h; fenêtres de 48h sans recouvrement, y compris les cibles. Toutes les prédictions verrouillées avant le dévoilement. Aucun ajustement du seuil à partir du premier rapport.
- Radar volume (accélération du volume), Early Bird breakout (compression et cassure), Sonar momentum (accélération), Sherlock accumulation (proxy de pression volume/bougie), Gauss force relative (performance passée face aux pairs), Copy Hunter liquidité (abstention faute de profondeur historique). Seuils et écarts minimum fixes dans le code; aucune valeur inventée. L'accumulation n'observe pas des flux acheteurs réels.
- Statistiques: tentatives sur gagnant unique, réussites, abstentions, couverture, faux choix sur jours sans gagnant, espérance uniforme 1/N, queue de Poisson-binomiale et intervalle de Wilson nominal. Le hasard conditionnel ne représente pas les coûts de trading; dépendances temporelles et cross-market limitent l'inférence. Aucun résultat n'est une preuve de rentabilité.
- Mémoire partagée JSON accessible en lecture, ne propose une leçon que si la même règle passe **les deux** holdouts: au moins 20 tentatives, couverture ≥25%, p nominal ≤0,05/12, au moins 10 examens sans gagnant et ≤10% de faux choix sur ceux-ci. Ce sont des garde-fous de recherche, pas une qualification au réel. Aucune leçon n'est inscrite si les preuves manquent. Un nouveau batch exige une période entièrement postérieure au dernier bloc déjà dévoilé; ne jamais réutiliser découverte/holdouts révélés. Pas d'agrégation automatique entre batches ni de modification des stratégies.

## Usage local isolé

Créer deux emplacements séparés, un réservé à l'examinateur (raw + key) et un pour les règles aveugles (blind + lock). Utiliser un timestamp UTC entier fixé avant collecte. Ne pas mettre de clé API.

```sh
python wall_feuch_academy.py collect /private/raw --as-of "$UTC_EPOCH"
python wall_feuch_academy.py prepare /private/raw /blind/exam.json /private/key.json --as-of "$UTC_EPOCH"
python wall_feuch_academy.py lock /blind/exam.json /blind/locked.json
python wall_feuch_academy.py grade /blind/exam.json /private/key.json /blind/locked.json /private/report.json /private/shared-memory.json
```

Le paquet aveugle contient l'engagement SHA-256 du corrigé salé; le verrou contient l'empreinte du paquet et des décisions. Création exclusive, pas de réécriture; le correcteur vérifie les empreintes, la règle fixe et toutes les prédictions avant de noter. Cela protège contre les modifications accidentelles, pas contre un opérateur qui contrôle la machine et recrée les fichiers. Séparation logique uniquement; pour une certification future, utiliser deux comptes/processus réellement isolés, stockage append-only et horodatage externe, plus un jeu non utilisé lors du développement. Le script ne lit pas la mémoire pour ajuster les règles. Les rapports agrégés de cette PR sont partageables; aucun corrigé ni paquet aveugle n'est publié.

## Premier essai réel

Six réponses publiques Kraken, 720 bougies clôturées chacune. Douze examens à six candidats, quatre dans chaque période; neuf sans gagnant, trois ambigus, zéro gagnant unique. Le test de classement est donc **non évaluable** (pas un score de zéro); aucun apprentissage prédictif validé. Liquidité s'abstient 12/12. Le seuil de 2% est conservé même si les données ne permettent pas d'évaluer ce test; un éventuel protocole v2 devra être déclaré avant de collecter de nouvelles périodes. Par défaut, la CLI exclut toute période jusqu'à la fin du premier rapport archivé. Fournir aussi chaque nouveau rapport dévoilé via `--after-report chemin.json`; les tests unitaires auditent le batch archivé sans en faire une nouvelle preuve. Le retour Kraken est limité à ~720 heures; archiver régulièrement de nouvelles bougies et chercher des données historiques fiables plus longues avant d'envisager 100 candidats ou la puissance statistique minimale. Les empreintes de réponses sont dans le rapport; les réponses brutes du batch clos ont été archivées dans `first-source.json.gz` pour audit, jamais à réutiliser comme examen aveugle.

Ce premier lot est une démonstration historique du pipeline, pas un test externe prospectif ni une garantie de gains. Aucun ordre réel ou simulé créé.

## Enrichissement : archive publique Binance, janvier–octobre 2026

Le second lot est un **audit rétrospectif séparé**, plus ancien que le lot Kraken et hors qualification. La règle v1 pour les futurs examens (périodes postérieures au dernier bloc révélé) reste intacte. Aucune modification des seuils, des six spécialités ou des portefeuilles. Univers identique en EUR spot, autre plateforme : ne pas agréger les scores.

- 60 ZIP horaires (six marchés × dix mois complets), 60 fichiers CHECKSUM récupérés via `data.binance.vision`, 43 776 bougies réelles fermées et contiguës, 7 296 par actif, du 1er janvier au 1er novembre 2026 UTC exclu.
- Vérification SHA-256 du fournisseur, nom exact, contenu CSV unique, couverture complète du mois, unité temporelle ms/µs, heure d'ouverture et de clôture exactes, cohérence OHLC et volumes. Aucun gap comblé, aucune bougie simulée. La source publique peut être révisée : le manifeste doit alors signaler une différence et la reproduction s'arrête.
- Les URL et empreintes des 60 ZIP figurent dans `binance-archive-report.json`, pas les réponses brutes (recollecte vérifiable à la demande).
- Les 150 examens comptent 4 à 6 candidats comparables. Sur 150 : 17 gagnants uniques, 95 sans gagnant, 38 ambigus. 50 examens par bloc, sans recouvrement. Le taux de réussite conditionnel ne mesure pas un gain net. Aucun spécialiste ne satisfait les deux holdouts; la mémoire reste vide. La liquidité reste non évaluable (pas de carnet historique).
- Audit réel : toutes les cibles cachées ont été perturbées dans une copie réservée au test, sans modifier une seule courbe visible ni un groupe de candidats. Les résultats agrégés réels sont reproduits par le moteur. Ces données modifiées ne sont jamais notées comme observations.
- Un lot antérieur ne peut pas être promu, même si les critères statistiques nominaux étaient satisfaits. Son objectif est le diagnostic de recherche; la mémoire qualifiée reste indépendante. Le garde-fou du correcteur s'appuie sur le but inclus dans le corrigé engagé.

Recollecte et audit reproductible (sans lancer de nouvel examen ni dupliquer le lot révélé) :

```sh
python academy_archive.py collect /private/binance-raw
python academy_archive.py audit /private/binance-raw research/academy/binance-archive-report.json
```

`academy_archive.py prepare` refuse un lot dont les dates chevauchent la source Kraken ou un rapport déjà publié (dont ce lot Binance); les audits de reproduction ne sont pas de nouvelles preuves. Le correcteur dédié inscrit un rapport historique et une mémoire explicitement non qualifiante. Les archives sont publiques et leurs empreintes attestent l'intégrité, pas une certification indépendante des cours. Les contrôles sont locaux; pas de preuve prédictive prospective ni de garantie financière.

## Promotion diversifiée : 2025, univers spot EUR élargi

Protocole `binance-eur-wide-2025-v1` : période fixe du 1er janvier au 31 décembre 2025 UTC, 36 symboles candidats déclarés dans `academy_wide.py`, dont certains aujourd'hui non cotés. Pas de filtrage en fonction des performances observées. Les mois absents, incomplets ou non vérifiables sont exclus et inventoriés; le biais de sélection lié à la disponibilité/listing demeure. Aucune bougie fabriquée ni aucun remplissage de trou.

Les mêmes seuils v1 et spécialités sont conservés. Pour exploiter davantage d'actifs sans imposer un nombre excessif de gagnants simultanés, les candidats disponibles sur les 24 heures passées sont classés par volatilité et répartis en cohortes distinctes de 3 à 8 candidats (ratio maximum de volatilité 4). Un candidat ne figure qu'une fois par fenêtre; une cohorte dont une cible est manquante est intégralement écartée, sans refaire les groupes. Les cohortes d'une même fenêtre restent **corrélées**, donc leur nombre n'est pas assimilable à celui d'observations indépendantes. Les régimes hausse/baisse/stable sont définis par la médiane des rendements passés (seuil ±1%), jamais par les rendements futurs.

Les trois blocs et pauses sont inchangés dans leur principe; période 2025 disjointe des archives Kraken et Binance 2026. Rapport et mémoire d'audit uniquement, jamais qualifiants. Le moteur de classement n'a reçu aucune modification de seuils. L'audit reconstitue exactement le manifeste publié (même si d'autres archives deviennent accessibles ensuite) et perturbe les cibles pour contrôler les fuites temporelles; la commande de préparation refuse les périodes déjà révélées.

```sh
python academy_wide.py collect /private/wide-2025
python academy_wide.py audit /private/wide-2025 research/academy/wide-2025-report.json
```

### Résultats observés (lot clos, non réutilisable en examen)

- 36 marchés recherchés, 30 disposant de séries vérifiées; 359 mois-actifs complets, 72 absents et un fichier rejeté par contrôle de complétude/cohérence. 262 056 bougies sur l'année 2025.
- 721 examens, dont 105 gagnants uniques, 326 sans gagnant et 290 ambigus. 180 fenêtres temporelles distinctes, 60 par bloc. Les examens d'une même fenêtre ne sont pas indépendants. Les trois régimes apparaissent dans chaque bloc. Aucun candidat n'a été remplacé sur la base de sa cible.
- Holdouts : volume 8/40, momentum 9/24, accumulation 7/37, force relative 13/49; cassure et liquidité 0 tentative sur gagnant unique. Ces résultats conditionnels n'incluent pas les nombreux faux choix les jours sans gagnant; aucun spécialiste ne passe les critères. Pas de leçon qualifiée.
- Audit reproductible : 359 SHA-256 fournisseur vérifiés, 721 examens inchangés après perturbation de toutes les cibles, scores agrégés identiques à la précision numérique près. Correction de la comparaison flottante (tolérance 1e-12 relative / 1e-15 absolue, comptes exacts) et de la copie du manifeste durant la reproduction; aucune modification des signaux, décisions initiales ou seuils. Les 359 URL et empreintes sont conservées dans le rapport; les archives brutes restent disponibles auprès du fournisseur.
- Total des trois lots : 310 152 bougies, 883 examens et 122 gagnants uniques, couvrant janvier 2025 à décembre 2026 avec des périodes distinctes et un trou en novembre 2026. Ne pas additionner ces résultats comme s'ils étaient des essais indépendants ni revendiquer trois années de données. Le lot 2024 reste à collecter pour l'objectif de profondeur; aucune interaction avec le championnat.
