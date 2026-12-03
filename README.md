# Website Monitor

Cloud-native project: add websites, check their HTTPS certificate and security headers, see the results. Runs on Google Kubernetes Engine (GKE).

## Stack

Python 3.13, FastAPI, PostgreSQL, Docker, GKE, Terraform, GitHub Actions.

## Run locally

Needs a `.env` (gitignored) with `ENV`, `DEBUG`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` and `DATABASE_URL`.

```bash
docker compose up --build
```

App: http://localhost:8000 (health check: `/healthz`). The app container runs `alembic upgrade head` before it starts, so the tables are always up to date.

Tests use a SQLite file, no Postgres needed.

Without Docker:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install            # secret scan before every commit
pytest
ruff check .
```

## Security rules for this repo

- No secrets in Git. Locally they go in `.env`, on GCP in Secret Manager.
- GitHub Actions logs into GCP with Workload Identity Federation, no service account key files.
- Pods get GCP access through GKE Workload Identity, not mounted keys.
- Passwords are hashed with Argon2id, never stored or logged in plain text.
- All checks and DB access run server side. The browser only gets rendered HTML.
- The scanner fetches user-supplied URLs, so it blocks private and internal IPs (SSRF), including the GCP metadata server `169.254.169.254`.
- Terraform state is kept in a GCS bucket, not in the repo.

## Roadmap

1. App + the two checks (TLS, headers) with tests, running in Docker Compose
2. Database models + migrations
3. Kubernetes manifests, tested on a local kind cluster
4. Terraform for GKE + Artifact Registry
5. CI/CD with GitHub Actions
