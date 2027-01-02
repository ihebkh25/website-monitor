#!/usr/bin/env bash
# turns the google cloud setup on and off, it costs money while it is on
# usage: scripts/cloud.sh up|down|status
set -euo pipefail
cd "$(dirname "$0")/.."

PROJECT=website-monitor-516715
REGION=europe-west1
CLUSTER=website-monitor
SQL=website-monitor-db
NAMESPACE=website-monitor
TF=terraform/main
TARGET=google_container_cluster.main
PLAN=cloud.tfplan # gitignored, terraform saves it inside $TF

# always name the cluster, so we never touch the local kind one by accident
k() {
  kubectl --context "gke_${PROJECT}_${REGION}_${CLUSTER}" -n "$NAMESPACE" "$@"
}

find_cluster() {
  gcloud container clusters list --project "$PROJECT" --filter "name=$CLUSTER" --format "value(name)" --verbosity=error
}

sql_state() {
  gcloud sql instances describe "$SQL" --project "$PROJECT" --format "value(state)"
}

login() {
  gcloud container clusters get-credentials "$CLUSTER" --project "$PROJECT" --region "$REGION" --dns-endpoint
}

# stop if terraform wants to touch more than the cluster
check_plan() {
  if ! terraform -chdir="$TF" show -no-color "$PLAN" | grep -qF "$1"; then
    echo "the plan changes more than the cluster, stopping. check it with terraform plan"
    exit 1
  fi
}

up() {
  echo "starting the database..."
  gcloud sql instances patch "$SQL" --project "$PROJECT" --activation-policy=ALWAYS --quiet
  until [ "$(sql_state)" = RUNNABLE ]; do sleep 10; done

  cluster=$(find_cluster)
  if [ -z "$cluster" ]; then
    echo "creating the cluster, takes about 10 minutes..."
    terraform -chdir="$TF" plan -target="$TARGET" -out="$PLAN"
    check_plan "Plan: 1 to add, 0 to change, 0 to destroy."
    read -rp "create it? it costs money until you run down (yes/no) " answer
    if [ "$answer" != yes ]; then
      echo "stopped. the database is on, run down to turn it off"
      exit 1
    fi
    # google sometimes fails here and leaves a broken cluster behind
    if ! terraform -chdir="$TF" apply "$PLAN"; then
      echo "creating the cluster failed. run down, then try up again"
      exit 1
    fi
  fi

  login
  k apply -f k8s/namespace.yaml
  k apply -k k8s-gke
  k rollout status deploy/web --timeout=10m

  echo "app: http://localhost:8000 (ctrl+c only closes this connection)"
  echo "run scripts/cloud.sh down when you are done!"
  k port-forward svc/web 8000:80
}

down() {
  cluster=$(find_cluster)

  # app first, without the db it would only crash.
  # if this fails we go on, turning things off matters more
  if [ -n "$cluster" ]; then
    { login && k scale deploy/web --replicas=0; } || echo "could not stop the app, going on"
  fi

  echo "stopping the database..."
  gcloud sql instances patch "$SQL" --project "$PROJECT" --activation-policy=NEVER --quiet ||
    echo "could not stop the database, going on"

  if [ -n "$cluster" ]; then
    echo "deleting the cluster..."
    terraform -chdir="$TF" plan -destroy -target="$TARGET" -out="$PLAN"
    check_plan "Plan: 0 to add, 0 to change, 1 to destroy."
    terraform -chdir="$TF" apply "$PLAN"
  fi

  status
}

status() {
  cluster=$(find_cluster)
  state=$(sql_state)
  echo "cluster:  ${cluster:-none}"
  echo "database: $state"
  if [ -n "$cluster" ]; then
    replicas=$(k get deploy web -o jsonpath='{.spec.replicas}' 2>/dev/null) || replicas=unknown
    echo "web pods: $replicas"
  fi

  if [ -z "$cluster" ] && [ "$state" = STOPPED ]; then
    echo "=> off"
  else
    echo "=> RUNNING, costs money"
  fi
}

case "${1:-}" in
  up) up ;;
  down) down ;;
  status) status ;;
  *)
    echo "usage: scripts/cloud.sh up|down|status"
    exit 1
    ;;
esac
