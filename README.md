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

## Run on Kubernetes (kind)

Manifests are in `k8s/` (Kustomize). The secret is made from your `.env`, so it never lands in a file in the repo.

kind's default network plugin ignores NetworkPolicies, so `k8s/kind.yaml` turns it off and Calico is installed instead. Without it the cluster still works, but nothing is blocked.

```bash
kind create cluster --name website-monitor --config k8s/kind.yaml
kubectl apply --server-side -f https://raw.githubusercontent.com/projectcalico/calico/v3.29.3/manifests/calico.yaml
kubectl -n kube-system rollout status ds/calico-node
docker build -t website-monitor:dev .
kind load docker-image website-monitor:dev --name website-monitor
kubectl apply -f k8s/namespace.yaml
kubectl -n website-monitor create secret generic website-monitor-env --from-env-file=.env
kubectl apply -k k8s
kubectl -n website-monitor port-forward svc/web 8000:80
```

What the manifests do:

- Namespace enforces the `restricted` Pod Security level: no root, no privilege escalation, all capabilities dropped, read-only root filesystem.
- `web`: 2 replicas, an init container runs `alembic upgrade head`, health probes on `/healthz`.
- `db`: Postgres StatefulSet with a 1Gi volume. The Service is called `db`, so `DATABASE_URL` is the same as in Compose.
- NetworkPolicies deny all traffic by default. Only `web` can reach `db`, and `web` can only reach DNS, the db and public IPs on ports 80/443 (a second SSRF wall behind the URL guard).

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
