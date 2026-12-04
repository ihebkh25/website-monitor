resource "google_container_cluster" "main" {
  name     = "website-monitor"
  location = var.region

  # google manages the nodes, we pay per pod request
  enable_autopilot = true
  # course project: terraform destroy must work after grading
  deletion_protection = false

  network    = google_compute_network.main.id
  subnetwork = google_compute_subnetwork.main.id

  ip_allocation_policy {
    cluster_secondary_range_name  = "pods"
    services_secondary_range_name = "services"
  }

  release_channel {
    channel = "REGULAR"
  }

  # nodes get no public ip
  private_cluster_config {
    enable_private_nodes = true
  }

  # kubectl goes through the dns endpoint: access is checked by google iam,
  # not by ip, so it works from home, uni wifi and the professor's laptop
  control_plane_endpoints_config {
    dns_endpoint_config {
      allow_external_traffic = true
    }
    ip_endpoints_config {
      enabled = false
    }
  }
}
