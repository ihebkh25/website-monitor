resource "google_sql_database_instance" "main" {
  name             = "website-monitor-db"
  region           = var.region
  database_version = "POSTGRES_17"
  # course project: terraform destroy must work after grading
  deletion_protection = false

  settings {
    tier              = "db-f1-micro"
    edition           = "ENTERPRISE" # f1-micro only exists in this edition
    disk_type         = "PD_SSD"
    disk_size         = 10
    disk_autoresize   = false
    availability_type = "ZONAL"

    # private ip only, reachable from our vpc
    ip_configuration {
      ipv4_enabled    = false
      private_network = google_compute_network.main.id
    }

    # lets the app log in with its google identity, no password
    database_flags {
      name  = "cloudsql.iam_authentication"
      value = "on"
    }

    backup_configuration {
      enabled = true
    }
  }

  lifecycle {
    # scripts/cloud.sh starts and stops the instance, not terraform
    ignore_changes = [settings[0].activation_policy]
  }

  depends_on = [google_service_networking_connection.sql]
}

resource "google_sql_database" "main" {
  name     = "website_monitor"
  instance = google_sql_database_instance.main.name
}
