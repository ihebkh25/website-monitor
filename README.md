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

## Run on Google Cloud (GKE)

On Google Cloud the app runs in a GKE cluster and the database is Cloud SQL. Terraform creates everything. The files in `k8s-gke/` reuse `k8s/` and only change what is different on Google Cloud. Docker Compose and kind still work like before.

**This costs money while it is on.** Always run `scripts/cloud.sh down` when you are done. Our budget is 50 EUR in total until 31 January 2027. Google sends an email when we get close to it, but it does not stop anything.

You need `gcloud` (with the `gke-gcloud-auth-plugin` component), `terraform`, `kubectl` and Docker. On Windows use Git Bash. If `gcloud` says your Python is too old, set `CLOUDSDK_PYTHON` to the path of a newer `python.exe`.

### First time only

1. Log in:

   ```bash
   gcloud auth login
   gcloud auth application-default login
   gcloud auth configure-docker europe-west1-docker.pkg.dev
   ```

2. Create the bucket for the Terraform state:

   ```bash
   terraform -chdir=terraform/bootstrap init
   terraform -chdir=terraform/bootstrap apply
   ```

3. Copy the example file and fill in your billing account and email:

   ```bash
   cp terraform/main/terraform.tfvars.example terraform/main/terraform.tfvars
   ```

4. Create the rest (this also turns on the cluster and the database):

   ```bash
   terraform -chdir=terraform/main init
   terraform -chdir=terraform/main apply
   ```

### Turn it on and off

```bash
scripts/cloud.sh up       # start the database, create the cluster, start the app
scripts/cloud.sh status   # is it on or off?
scripts/cloud.sh down     # stop the database, delete the cluster
```

`up` takes about 10 minutes and asks before it creates the cluster. When it is ready, open http://localhost:8000. Ctrl+C only closes the connection, the app keeps running until you run `down`.

`down` deletes the cluster because a cluster can't be paused. The websites you added are not lost, they are in the database. A small cost stays for storage.

### Put a new version online

1. Commit your change, then build and upload the image:

   ```bash
   TAG=$(git rev-parse --short HEAD)
   IMAGE=europe-west1-docker.pkg.dev/website-monitor-516715/website-monitor/web:$TAG
   docker build --platform linux/amd64 -t "$IMAGE" .
   docker push "$IMAGE"
   ```

2. Write the new tag in `k8s-gke/kustomization.yaml` (`newTag`).
3. Run `scripts/cloud.sh up`.

### How it works

- The app has no database password. A small helper container (Cloud SQL Auth Proxy) logs in with the Google identity of the pod.
- The database has no public IP. Only our own network can reach it.
- The app is not public yet, you can only open it through `cloud.sh up`.

### Delete everything

After the project is graded. This also deletes the database with all data:

```bash
terraform -chdir=terraform/main destroy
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

1. App + the two checks (TLS, headers) with tests, running in Docker Compose (done)
2. Database models + migrations (done)
3. Kubernetes manifests, tested on a local kind cluster (done)
4. Terraform for GKE + Artifact Registry (done)
5. CI/CD with GitHub Actions (tests run on every push, deploy is still manual)
