resource "google_artifact_registry_repository" "main" {
  repository_id = "website-monitor"
  location      = var.region
  format        = "DOCKER"

  # keep storage small: last 10 images, untagged ones go after a week
  cleanup_policies {
    id     = "keep-recent"
    action = "KEEP"
    most_recent_versions {
      keep_count = 10
    }
  }

  cleanup_policies {
    id     = "delete-untagged"
    action = "DELETE"
    condition {
      tag_state  = "UNTAGGED"
      older_than = "604800s" # 7 days
    }
  }

  depends_on = [google_project_service.apis]
}
