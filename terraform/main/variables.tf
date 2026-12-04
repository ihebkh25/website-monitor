variable "project_id" {
  type    = string
  default = "website-monitor-516715"
}

variable "region" {
  type    = string
  default = "europe-west1"
}

# no defaults: set in terraform.tfvars (gitignored)
variable "billing_account" {
  type = string
}

variable "alert_email" {
  type = string
}
