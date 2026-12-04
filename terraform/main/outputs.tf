output "cluster_name" {
  value = google_container_cluster.main.name
}

output "region" {
  value = var.region
}

output "artifact_repo" {
  value = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.main.repository_id}"
}

output "sql_connection_name" {
  value = google_sql_database_instance.main.connection_name
}

output "web_gsa_email" {
  value = google_service_account.web.email
}

output "db_iam_user" {
  value = google_sql_user.web.name
}
