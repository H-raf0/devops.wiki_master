# Wiki Master — V1

Un MVP de collection de cartes issues de Wikipédia, réalisé pour le projet DevOps ISIMA. L'interface cherche des articles via l'API MediaWiki et permet d'ajouter ou de retirer des cartes d'une collection partagée. Les données sont conservées dans PostgreSQL, y compris après un redémarrage des services.

## Architecture

Navigateur → Nginx (HTML/CSS/JS et proxy) → Flask/Gunicorn → PostgreSQL. Le backend interroge l'API MediaWiki de Wikipédia en français. Compose démarre les trois services ; seul Nginx expose un port sur la machine. Les images applicatives utilisent des utilisateurs non-root. Il n'y a pas de comptes ni d'échanges : la collection est commune à tous les visiteurs.

## Démarrage local

Prérequis : Docker et Docker Compose v2, connexion Internet pour construire les images et interroger Wikipédia.

```sh
cp .env.example .env
# Modifier POSTGRES_PASSWORD dans .env : choisir un mot de passe alphanumérique long.
docker compose up --build -d
```

Ouvrir http://localhost:8080. Changer `PORT` dans `.env` si nécessaire. Pour arrêter : `docker compose down`. Le volume `postgres_data` reste présent ; `docker compose down -v` le supprime **avec la collection**. Changer le mot de passe dans `.env` après initialisation du volume ne modifie pas automatiquement celui déjà enregistré dans PostgreSQL.

## API et observabilité

- `GET /api/search?q=...` : recherche Wikipédia ; `GET /api/cards` : collection.
- `POST /api/cards` : ajouter une carte renvoyée par la recherche ; `DELETE /api/cards/<page_id>` : retirer une carte. Un ajout répété ne crée pas de doublon.
- `GET /health/live` : processus actif ; `GET /health/ready` : base accessible et table initialisée. Le service peut démarrer avant la base, et la readiness devient positive quand elle est prête.
- `GET /metrics` : métriques Prometheus, notamment compteurs et durées HTTP, ainsi que métriques Python. Les chemins sont accessibles via Nginx sur le port 8080. Gunicorn utilise un seul worker et plusieurs threads pour conserver des métriques cohérentes par processus ; une architecture multi-workers ou multi-réplicas nécessitera une agrégation adaptée.

La recherche dépend de la disponibilité de Wikipédia. Elle utilise un délai maximal de 8 secondes et signale les erreurs à l'utilisateur. Les images et articles restent hébergés par Wikipédia/Wikimedia ; leurs licences et crédits sont indiqués sur les pages sources.

## Tests

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements.txt pytest
PYTHONPATH=backend pytest backend/tests
```

Pour vérifier la persistance : ajouter une carte, exécuter `docker compose down`, puis `docker compose up -d` et vérifier la collection. Les secrets dans `.env` sont destinés au développement local : pour un déploiement réel, utiliser un gestionnaire de secrets, restreindre l'accès et ajouter authentification, TLS, sauvegardes et migrations. Terraform, Ansible, Kubernetes, CI/CD et Grafana font partie des objectifs du sujet mais ne sont pas inclus dans cette V1 locale.
