# Mesures et figures TinyInsta

Extraire les trois fichiers à la racine du dépôt (à côté de main.py). Les
fichiers raw/part1_*.csv du protocole déjà commencé sont réutilisables. Vérifier
les fichiers existants avant de reprendre un lot. Un CSV existant est préservé.

## Partie 1 et capacité N = 1

Pendant que fixed1 fonctionne, terminer la partie 1, puis lancer la capacité.
Si les 26 CSV de la partie 1 sont complets, passer directement à la capacité.

    bash measure.sh part1
    bash measure.sh capacity 1
    gcloud app versions stop fixed1 --service=default --project=tinyinsta-2026-515715

## Capacité N = 2 et N = 4

Exécuter une version à la fois et vérifier la réussite du déploiement avant
d’utiliser son URL. Les sept niveaux de concurrence sont 1, 2, 4, 8, 16, 32, 64.
Chaque essai dure 45 secondes et utilise le jeu base.

    bash deploy_fixed.sh 2 --project=tinyinsta-2026-515715
    bash measure.sh capacity 2
    gcloud app versions stop fixed2 --service=default --project=tinyinsta-2026-515715

    bash deploy_fixed.sh 4 --project=tinyinsta-2026-515715
    bash measure.sh capacity 4
    gcloud app versions stop fixed4 --service=default --project=tinyinsta-2026-515715

## Partie 3

Ce lot correspond à une comparaison de capacité avec N = 1. Vérifier d’abord
que les résultats de capacité justifient une modification à tester. Si la
configuration Gunicorn paraît limiter la concurrence, préparer un YAML séparé
à partir du YAML de fixed1. Par exemple, tester `--threads 4` sur la ligne
entrypoint de Gunicorn, avec le même type et le même nombre d’instances.
Déployer la version modifiée sous un nom distinct, avec `--no-promote`. Utiliser
l’URL exacte de cette version et l’arrêter en fin de mesure.

    bash measure.sh after "URL_DE_LA_VERSION_MODIFIEE"

Fig. 3 compare ces données avec les fichiers part2_n1. Si le goulot retenu
relève d’un autre protocole, adapter la série comparée avant de tracer Fig. 3.

## Générer les livrables

Installer Matplotlib une fois dans le venv existant.

    ~/tinyinsta-venv/bin/python -m pip install matplotlib

Pour produire les figures 1a et 1b dès que la première série est prête :

    ~/tinyinsta-venv/bin/python make_figures.py --parts 1

Pour produire toutes les figures et leurs CSV en une commande :

    ~/tinyinsta-venv/bin/python make_figures.py

Les fichiers PNG et CSV se trouvent dans figures/. Les médianes utilisent les
réponses HTTP 200 sans erreur et les temps serveur disponibles. Le débit mesure
les requêtes réussies sur l’intervalle allant du départ de la première requête
à la fin de la dernière observée. Cette estimation inclut le début de l’essai.
La loi de Little concerne la moyenne à l’équilibre. Fig. 2b montre la
comparaison avec la médiane demandée dans le sujet. L’écart client−serveur
inclut les autres surcoûts hors du chronométrage serveur.

Le CSV controle_mesures.csv donne le nombre d’instances observées, les codes
HTTP, les échecs et l’écart médian client−serveur par exécution. Une différence
entre le nombre d’instances prévu et celui observé doit apparaître dans la
discussion. Pour les figures, afficher les images dans README.md, par exemple
`![Latence en fonction de F](figures/fig1b.png)`.

### Déploiement de la variante Gunicorn si cette hypothèse est retenue

Le script du cours utilise un fichier YAML temporaire et l’efface après le
déploiement. Pour reproduire sa configuration et changer uniquement la
concurrence de Gunicorn, créer une copie du script qui change l’entrypoint
et le nom de version. Exécuter depuis la racine du dépôt.

    sed -e 's/^entrypoint: gunicorn /entrypoint: gunicorn --threads 4 /' \
        -e 's/--version "fixed/--version "threads/' \
        deploy_fixed.sh > deploy_threads.sh
    diff -u deploy_fixed.sh deploy_threads.sh

Vérifier les deux changements affichés, puis déployer et utiliser l’URL
exacte affichée. La version créée doit s’appeler threads1.

    bash deploy_threads.sh 1 --project=tinyinsta-2026-515715
    bash measure.sh after "URL_DE_THREADS1"
    gcloud app versions stop threads1 --service=default --project=tinyinsta-2026-515715

Conserver deploy_threads.sh dans le dépôt si cette variante a été testée.
