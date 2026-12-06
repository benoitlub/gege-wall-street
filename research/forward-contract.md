# Contrats des observations prospectives

Forward suit un seul portefeuille fictif. Swarm suit des stratégies aux capitaux indépendants de 20 €, à partir de clôtures horaires. Son prix de clôture sert de proxy de simulation et ses shorts sont hypothétiques.

## Collecte v1

Chaque tentative enregistre `collection.attempted_at`, l'état `ok`, `partial`, `failed` ou `unchanged`, et les diagnostics par paire. `last_success_at` désigne la dernière tentative qui a apporté de nouvelles données valides pour au moins une paire. Par paire, `data_at` date la cotation locale constatée par Forward ou la clôture horaire de Swarm. `collected_at` date sa réception locale. `assets` donne l'état courant et l'âge au moment de la tentative. `last_valid` conserve le dernier instantané valide de chaque paire, même si sa collecte échoue ensuite. Le tableau de bord recalcule l'âge à l'ouverture.

Les alias `observed_at` et `updated` évoluent uniquement sur réception de nouvelles données. Les dates héritées d'avant la v1 restent dans les fichiers et le tableau de bord indique que leur état de collecte est inconnu. Les données héritées ne remplissent pas `last_valid` sans validation. Forward utilise les cotations de la tentative courante pour ses décisions. Swarm ne rejoue pas une clôture déjà traitée. Une clôture horaire répétée dans deux cycles de 30 minutes peut donner `unchanged` avec un code de sortie zéro. Les clôtures futures, plus anciennes que la dernière clôture traitée, vieilles de plus de trois heures, non contiguës, dupliquées dans un même historique ou invalides sont rejetées. Pour Forward, Kraken ne fournit pas d'heure de cotation dans cette réponse Ticker. `data_at` date sa réception.

En cas d'échec complet, chaque script écrit son rapport puis renvoie un code non nul. Le workflow collecte les deux rapports, publie le commit de diagnostic, puis vérifie les résultats des deux scripts. Un échec de publication rend également le workflow rouge. Une collecte partielle reste visible dans les rapports.

## Horizon

En production, Forward conserve l'espacement minimal de 1 800 secondes entre événements et clôture à la première cotation admissible suivante pour la paire ouverte. Les entrées demandent une collecte complète. Le bid sert à la sortie et l'ask à l'entrée, avec 0,3 % de frais présumés par côté. Le stop qualifie une baisse observée d'au moins 25 %. Aucun mouvement entre cotations n'est observable. Les clôtures indiquent la durée réelle et le nombre de tentatives en erreur sur la paire ouverte, le cas échéant. Swarm avance sur la prochaine clôture horaire acceptée et journalise les cycles horaires manquants et, pour une position clôturée, sa durée réelle.

## Comptabilité

Le modèle v2 calcule le résultat Forward en Decimal et comptabilise le résultat net au quantum de 0,00000001 €, au plus proche avec départage au pair. Le budget continue à être déterminé par Guardian et arrondi au centime inférieur. Les pertes consomment d'abord la réserve, puis le capital, et augmentent le déficit. Les gains réduisent d'abord le déficit en créditant le capital. Pour le surplus, la réserve et le payable reçoivent chacun 25 %, tronqués au quantum comptable. Le capital reçoit le reste. Un paiement fictif transfère le payable vers le payé. Sur chaque clôture, la variation de capital + réserve + payable + payé vaut le résultat net comptabilisé. Le déficit est suivi à part.

Les anciens événements Forward et le solde d'ouverture restent tels qu'ils ont été comptabilisés. Les nouvelles clôtures portent la version 2. Le registre `paper_ledger.py` rejoue les écritures sans version avec la précision et la répartition historiques au centime. La version s'applique à la trésorerie Forward et au registre de comptabilité. Swarm conserve les calculs historiques de simulation indépendants.

## Cadence Actions observée

Fenêtre du 25 novembre 2026 à 00:00 UTC inclus au 1er décembre à 00:00 UTC exclu. La requête GitHub Actions par workflow filtre la branche `main`, l'événement `schedule` et les dates de création du 25 au 30 novembre UTC. Le dénominateur est le nombre de créneaux calculé à partir du cron versionné. Les intervalles se basent sur `created_at` des exécutions retournées.

| Workflow | Créneaux attendus | Exécutions visibles | Intervalle médian | Intervalle maximal |
| --- | ---: | ---: | ---: | ---: |
| Forward et Swarm | 288 | 16 | 499 min | 1 021 min |
| Lab | 42 | 7 | 1 408 min | 1 452 min |
| Early Bird | 576 | 17 | 500 min | 698 min |

Toutes les exécutions visibles portent la conclusion `success`. La comparaison mesure les exécutions créées et visibles, sans établir la cause de l'écart ni valider la fraîcheur des données publiées.

- [Forward, première exécution de la fenêtre](https://github.com/benoitlub/gege-wall-street/actions/runs/45555126371) · [dernière](https://github.com/benoitlub/gege-wall-street/actions/runs/46448351660)
- [Lab, première exécution de la fenêtre](https://github.com/benoitlub/gege-wall-street/actions/runs/45620758238) · [dernière](https://github.com/benoitlub/gege-wall-street/actions/runs/46433608192)
- [Early Bird, première exécution de la fenêtre](https://github.com/benoitlub/gege-wall-street/actions/runs/45555573063) · [dernière](https://github.com/benoitlub/gege-wall-street/actions/runs/46454842627)

### Relais de collecte

Le cron `:11 / :41` reste le déclencheur principal. En secours, la fin réussie d’un cycle **planifié** de Gauss, Copy Hunter, Early Bird ou Concorde sur `main` du même dépôt peut déclencher une nouvelle collecte si la dernière **tentative** date d’au moins 45 minutes. Les exécutions manuelles de ces workflows, branches, forks et PR ne déclenchent pas le relais. Forward relit `main` après entrée dans le groupe de concurrence partagé. Une tentative récente, même échouée, évite un doublon de secours. Une date illisible/future bloque le relais et le signale dans Actions.

Ce second chemin n’est pas une horloge indépendante : GitHub peut retarder ou manquer aussi les autres cycles. Il prend uniquement des observations courantes, sans combler l’historique ni modifier la comptabilité, les signaux ou les ordres (toujours simulés). Vérifier dans Actions les exécutions `workflow_run` qui atteignent *Collect Forward*, puis leur horodatage publié ; une exécution qui saute les collectes n’est pas un relevé.
