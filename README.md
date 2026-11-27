
# TinyInsta 2026

## 1. Montage

J’ai déployé TinyInsta sur Google App Engine dans le projet `tinyinsta-2026-515715`, en région `europe-west`. L’application utilise Firestore en mode Datastore. J’ai réalisé les mesures le 26 novembre 2026 depuis Google Cloud Shell avec Locust 2.47.0.

J’ai utilisé `fixed1`, `fixed2` et `fixed4` pour tester une, deux et quatre instances fixes. La version `threads1` a servi à tester quatre threads Gunicorn sur une seule instance B1. Le jeu de référence `base` contient 1 000 utilisateurs, 20 publications par utilisateur et 20 comptes suivis par utilisateur.

[Application déployée](https://tinyinsta-2026-515715.ew.r.appspot.com/)

## 2. Résultats

### Partie 1 — Coût d’une timeline

Je m’attendais à ce que le nombre total d’utilisateurs `U` ait peu d’effet, car la timeline porte sur un utilisateur et les comptes qu’il suit. Pour `P`, le nombre de publications par utilisateur, je m’attendais aussi à un effet limité grâce à l’index par auteur et par date et à la limite de 20 résultats. Je m’attendais à un effet plus marqué pour `F`, le nombre de comptes suivis.

J’ai fait varier un facteur à la fois sur `fixed1`, avec un utilisateur Locust et des essais de 45 secondes.

![Temps serveur selon U et P](figures/fig1a.png)

De 100 à 10 000 utilisateurs, le temps serveur médian reste entre 26,4 et 27,7 ms. De 10 à 1 000 publications par utilisateur, il passe de 26,7 à 28,2 ms. L’effet de `U` et de `P` est donc faible sur les plages testées.

![Temps serveur et latence client selon F](figures/fig1b.png)

Le temps serveur médian passe de 26,6 ms à `F = 25` à 586,3 ms à `F = 30`, puis atteint 1 750,8 ms à `F = 100`. En relisant `get_timeline`, j’ai vu que le code ajoute l’utilisateur lui-même à la liste des auteurs. Avec 30 comptes suivis, la requête `IN` contient donc 31 auteurs et dépasse la limite de 30 valeurs de Datastore. En cas d’échec de la requête groupée, le code récupère jusqu’à 20 publications par auteur, puis trie le tout en Python. Le saut entre `F = 25` et `F = 30` correspond au seuil où la requête groupée devrait échouer. Je n’ai pas enregistré directement le chemin pris par chaque requête.

Je compte une lecture pour l’entité `User`, puis les entités `Post` retournées. Dans le chemin groupé, cela donne 21 entités par timeline pour les jeux `U` et `P` et pour les valeurs de `F` testées jusqu’à 25. Dans le chemin par auteur, cela donne `1 + (F + 1) × min(P, 20)`.

| Cas | Entités par timeline | Entités pour un million de timelines | Coût estimé |
|---|---:|---:|---:|
| Requête groupée | 21 | 21 000 000 | 12,60 USD |
| F = 30, P = 20 | 621 | 621 000 000 | 372,60 USD |
| F = 100, P = 20 | 2 021 | 2 021 000 000 | 1 212,60 USD |

Pour la base située en Europe 3 (`eur3`), je prends comme tarif de référence 0,06 USD pour 100 000 lectures. Cette estimation porte sur les entités retournées, hors quota gratuit, crédits et éventuelles lectures d’index facturées séparément. [Tarifs Datastore](https://cloud.google.com/datastore/pricing)

### Partie 2 — Capacité

Je m’attendais à ce que le débit augmente avec le nombre d’instances, puis plafonne quand la concurrence devient trop forte. J’ai utilisé le jeu `base` et testé `C = 1, 2, 4, 8, 16, 32, 64` utilisateurs Locust, pendant 45 secondes par essai.

![Débit selon la concurrence](figures/fig2a.png)

Avec une instance, le débit reste entre 21 et 24 requêtes réussies par seconde. La latence augmente dès les premiers niveaux de concurrence. Avec deux instances, le débit atteint environ 39 requêtes réussies par seconde à `C = 32` et reste à ce niveau à `C = 64`. Avec quatre instances, le maximum observé est de 81,67 requêtes réussies par seconde à `C = 32`. C’est 3,38 fois le maximum mesuré avec une instance. Avec une instance, le débit est déjà proche de son plafond à `C = 1` et le maximum observé se situe à `C = 8`. Avec deux instances, le débit plafonne autour de `C = 32`. Avec quatre instances, le débit atteint son maximum à `C = 32` puis baisse légèrement à `C = 64`. La configuration Gunicorn de départ utilise un worker synchrone, ce qui peut expliquer une partie de l’attente quand plusieurs demandes arrivent ensemble.

![Latence médiane et estimation par la loi de Little](figures/fig2b.png)

À `N = 1`, `C = 64`, la latence médiane mesurée est de 2 585,8 ms et l’estimation `C / débit` donne 2 722,3 ms. À `N = 4`, `C = 64`, les valeurs sont de 539,4 et 826,1 ms. La loi de Little concerne une moyenne en régime stable. À `C = 64`, l’estimation est proche de la médiane avec une instance, mais l’écart est plus marqué avec quatre instances. Comme les essais sont courts et que la figure compare l’estimation à une médiane, cette comparaison ne permet pas à elle seule de vérifier la loi de Little.

### Partie 3 — Effet du nombre de threads Gunicorn

Avec une seule instance, j’ai remarqué que le temps serveur restait autour de 30 ms alors que la latence client augmentait fortement. J’ai testé `--threads 4` pour voir si une seule instance pouvait traiter plus de demandes en parallèle. J’ai gardé le jeu `base`, une instance B1, les mêmes niveaux de concurrence et la même durée de 45 secondes.

![Débit et latence avant et après la modification](figures/fig3.png)

Avec quatre threads, le débit augmente et la latence médiane baisse aux sept niveaux testés. À `C = 2`, le débit passe de 21,27 à 30,17 requêtes réussies par seconde et la latence de 91,9 à 64,0 ms. À `C = 64`, le débit passe de 23,51 à 26,38 requêtes réussies par seconde, soit environ 12 % de plus. La latence passe de 2 585,8 à 2 325,8 ms, soit environ 10 % de moins.

Le gain à forte concurrence reste limité. Entre `C = 4` et `C = 64`, la variante tourne autour de 26 à 27 requêtes réussies par seconde et la latence continue d’augmenter. Le changement porte sur un paramètre de lancement de Gunicorn. Le type d’instance et les données restent identiques. Je n’ai pas mesuré séparément l’effet sur le CPU ou la mémoire.

## 3. Tableau des verdicts

| Paramètre | Verdict | Plage observée | Explication | Figure |
|---|---|---|---|---|
| U | Oui sur la plage testée | Jusqu’à 10 000 utilisateurs | La timeline interroge les comptes suivis par un utilisateur donné. | 1a |
| P | Oui sur la plage testée | Jusqu’à 1 000 publications par utilisateur | La requête indexée limite le nombre de résultats. | 1a |
| F | Oui jusqu’au dernier point stable | De 5 à 25 comptes suivis | À 30 comptes suivis, les 31 auteurs dépassent la limite de `IN`. Le saut observé est compatible avec le passage à une requête par auteur. | 1b |
| N | Partiellement | Jusqu’à quatre instances testées | Le débit maximal est multiplié par 3,38 entre une et quatre instances. | 2a |

## 4. Validité

J’ai vérifié le chemin demandé en publiant un message, puis en contrôlant que `GET /api/timeline` le renvoyait avec un statut HTTP 200, un identifiant `X-Instance` et un temps `Server-Timing`. J’ai compté les instances qui ont répondu à partir de l’en-tête `X-Instance`. J’en ai observé une pour chacun des 26 essais de la partie 1. Dans la partie 2, j’ai observé une instance pour chacun des sept essais sur `fixed1`, deux sur `fixed2` et quatre sur `fixed4`. Après la modification, une seule instance a répondu à chacun des sept essais de la partie 3. Le détail par essai se trouve dans `figures/controle_mesures.csv`.

Les essais ont été lancés dans un ordre fixe, avec un seul passage par configuration. Le démarrage des instances et les variations du réseau peuvent donc influencer les résultats. À faible concurrence, l’écart médian entre le temps client et le temps serveur est souvent de 13 à 15 ms. Il inclut le réseau et les autres délais hors du chronométrage serveur. À forte concurrence, il peut aussi inclure de l’attente avant le traitement.

J’ai compté comme échec toute requête sans réponse HTTP 200 ou avec une erreur Locust. Les médianes utilisent les requêtes réussies. Le débit correspond au nombre de réponses réussies divisé par la durée observée dans le CSV. Le statut `0` indique une absence de réponse HTTP dans le journal. J’ai notamment observé des erreurs DNS et des connexions refusées. Après le passage à quatre threads, j’ai relevé six échecs DNS sur 1 187 requêtes à `C = 64`.

Pour `fixed4` à `C = 1`, j’ai enregistré 1 963 réponses HTTP 500 sur 2 563 requêtes. L’essai suivant à `C = 2` n’a enregistré aucun échec. J’ai gardé le point initial dans la figure et je le traite comme un résultat atypique. Le détail par essai est dans [controle_mesures.csv](figures/controle_mesures.csv).

## 5. Coût de la campagne

Les jeux finaux représentent 394 800 entités écrites. Ce total exclut les écritures de la première tentative de génération de `p1000`. Après son interruption, j’ai supprimé 65 000 entités avant de reconstruire ce jeu.

Les autres postes de coût sont les lectures Datastore et le temps de fonctionnement des instances App Engine. J’ai arrêté les versions à instances fixes après leurs mesures. J’ai configuré une alerte budgétaire à 20 USD sur le compte Education. Le montant de l’alerte est un seuil de notification. Le 27 novembre 2026, le rapport Cloud Billing de novembre affichait 1,84 USD de coût pour App Engine avant réductions, puis 0,00 USD après application de 1,84 USD dans la catégorie « Other savings ». Le rapport ne présentait pas de ligne distincte pour Datastore.

Je n’ai pas relevé séparément le nombre total de lectures Datastore ni les heures d’instance sur l’ensemble de la campagne.

## Reproduire les figures

Les journaux Locust sont dans `raw/`. Les figures et les CSV des valeurs tracées sont dans `figures/`. Avec Matplotlib installé, la commande suivante recrée les cinq figures à partir des journaux.

    python make_figures.py

Les commandes de mesure et de déploiement sont décrites dans [GUIDE.md](GUIDE.md).
