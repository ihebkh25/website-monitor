data "google_project" "main" {}

resource "google_monitoring_notification_channel" "budget_email" {
  display_name = "budget alerts"
  type         = "email"
  labels = {
    email_address = var.alert_email
  }
}

# the professor's budget is 50 eur for the whole period, not per month.
# billing account is in usd, so 55 usd (a bit under 50 eur).
# only sends emails, it does not stop anything.
resource "google_billing_budget" "main" {
  billing_account = var.billing_account
  display_name    = "website-monitor until end of january"

  budget_filter {
    projects = ["projects/${data.google_project.main.number}"]
    # education credits would hide the spend, so count cost before credits
    credit_types_treatment = "EXCLUDE_ALL_CREDITS"

    custom_period {
      start_date {
        year  = 2026
        month = 12
        day   = 4
      }
      end_date {
        year  = 2027
        month = 1
        day   = 31
      }
    }
  }

  amount {
    specified_amount {
      currency_code = "USD"
      units         = "55"
    }
  }

  dynamic "threshold_rules" {
    for_each = [0.25, 0.5, 0.75, 0.9, 1.0]
    content {
      threshold_percent = threshold_rules.value
    }
  }

  all_updates_rule {
    monitoring_notification_channels = [google_monitoring_notification_channel.budget_email.id]
    disable_default_iam_recipients   = true
  }
}
