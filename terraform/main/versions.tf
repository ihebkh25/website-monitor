terraform {
  required_version = ">= 1.9"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 7.0"
    }
  }

  # bucket comes from terraform/bootstrap
  backend "gcs" {
    bucket = "website-monitor-516715-tfstate"
    prefix = "main"
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
  # budget api needs a quota project when using user credentials
  user_project_override = true
  billing_project       = var.project_id
}
