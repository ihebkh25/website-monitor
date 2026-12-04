# run once: creates the bucket that holds the state of terraform/main.
# this root keeps its own (tiny) state locally, it's just this one bucket.
terraform {
  required_version = ">= 1.9"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 7.0"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_storage_bucket" "tfstate" {
  name     = "${var.project_id}-tfstate"
  location = upper(var.region)

  # old state versions stay, so a broken apply can be rolled back
  versioning {
    enabled = true
  }

  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  # state holds sensitive data, never delete it by accident
  force_destroy = false
}
