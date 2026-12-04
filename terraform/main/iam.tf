# google identity of the web pods (via gke workload identity, no key file)
resource "google_service_account" "web" {
  account_id   = "website-monitor-web"
  display_name = "website-monitor web pods"
}

# only what the cloud sql proxy needs: connect + iam login
resource "google_project_iam_member" "web" {
  for_each = toset(["roles/cloudsql.client", "roles/cloudsql.instanceUser"])

  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.web.email}"
}

# k8s service account website-monitor/web may act as the google one
resource "google_service_account_iam_member" "web_workload_identity" {
  service_account_id = google_service_account.web.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project_id}.svc.id.goog[website-monitor/web]"
}

# db user for that identity. name = sa email without ".gserviceaccount.com"
resource "google_sql_user" "web" {
  instance = google_sql_database_instance.main.name
  name     = trimsuffix(google_service_account.web.email, ".gserviceaccount.com")
  type     = "CLOUD_IAM_SERVICE_ACCOUNT"
  # postgres 15+ only lets the owner create tables in public, alembic needs that
  database_roles = ["cloudsqlsuperuser"]
}
